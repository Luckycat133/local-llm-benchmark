"""Read-only, prompt-free host/resource samples for passive Splash observation.

Resource sampling never invokes a model endpoint or power recorder. A caller
may explicitly start MactopFeed or supply a collected mactop observation;
otherwise power, temperature and energy remain unavailable, not zero.
"""
from __future__ import annotations

import copy
import json
import math
import os
import platform
import re
import subprocess
import time
import tempfile
import threading
from datetime import datetime, timezone

GIB = 1024 ** 3


def _command(argv):
    result = subprocess.run(
        argv, capture_output=True, text=True, check=False, timeout=3,
        env={"PATH": os.environ.get("PATH", "/usr/bin:/bin:/usr/sbin:/sbin"),
             "LC_ALL": "C", "LANG": "C"},
    )
    if result.returncode:
        raise subprocess.CalledProcessError(result.returncode, argv)
    return result.stdout.strip()


def _read(argv, runner):
    try:
        value = (runner or _command)(argv)
        return value if isinstance(value, str) else None, None
    except subprocess.TimeoutExpired:
        return None, "command_timeout"
    except PermissionError:
        return None, "permission_denied"
    except (FileNotFoundError, NotADirectoryError):
        return None, "command_unavailable"
    except (OSError, subprocess.CalledProcessError):
        return None, "command_failed"


def _number(value):
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        try:
            if math.isfinite(value) and value >= 0:
                return value
        except OverflowError:
            pass
    return None


def _integer(text):
    if isinstance(text, str) and re.fullmatch(r"\s*\d+\s*", text):
        return int(text)
    return None


def parse_vm_stat(text):
    """Return physical page counters; compressor occupancy is not stored size."""
    if not isinstance(text, str):
        return {}
    match = re.search(r"page size of (\d+) bytes", text)
    if not match or int(match[1]) <= 0:
        return {}
    page_size = int(match[1])
    values = {key.strip().strip('"'): int(value)
              for key, value in re.findall(r'^([^:\n]+):\s*(\d+)\.?\s*$', text, re.M)}
    fields = {
        "machine_memory_free_bytes": "Pages free",
        "machine_memory_active_bytes": "Pages active",
        "machine_memory_inactive_bytes": "Pages inactive",
        "machine_memory_speculative_bytes": "Pages speculative",
        "machine_memory_wired_bytes": "Pages wired down",
        "machine_memory_compressed_bytes": "Pages occupied by compressor",
        "machine_memory_compressor_stored_bytes": "Pages stored in compressor",
        "machine_memory_purgeable_bytes": "Pages purgeable",
    }
    return {"memory_page_size_bytes": page_size,
            **{dest: values[source] * page_size
               for dest, source in fields.items() if source in values}}


def parse_swapusage(text):
    """sysctl uses binary K/M/G units, including genuine measured zero."""
    if not isinstance(text, str):
        return {}
    units = {"B": 1, "K": 1024, "M": 1024 ** 2,
             "G": GIB, "T": 1024 ** 4}
    output = {}
    for key in ("total", "used", "free"):
        match = re.search(rf"\b{key}\s*=\s*(\d+(?:\.\d+)?)\s*([BKMGT])\b", text, re.I)
        if match:
            output[f"swap_{key}_bytes"] = round(float(match[1]) * units[match[2].upper()])
    return output


def parse_process_rss(text, pid):
    """One ps snapshot, no command strings or user names; RSS is KiB on macOS.

    Descendant RSS is a sum, not unique physical memory: shared mappings may be
    counted more than once.  It includes the native engine child, unlike the
    Python HTTP frontend's RSS alone.
    """
    if not isinstance(pid, int) or isinstance(pid, bool) or pid <= 0:
        return {}
    processes = {}
    for line in (text or "").splitlines():
        if re.fullmatch(r"\s*\d+\s+\d+\s+\d+\s*", line):
            child, parent, rss = map(int, line.split())
            if child > 0:
                processes[child] = (parent, rss * 1024)
    if pid not in processes:
        return {}
    descendants = {pid}
    while True:
        found = {child for child, (parent, _) in processes.items()
                 if parent in descendants}
        expanded = descendants | found
        if expanded == descendants:
            break
        descendants = expanded
    return {"frontend_rss_bytes": processes[pid][1],
            "process_tree_rss_bytes": sum(processes[child][1] for child in descendants),
            "process_tree_process_count": len(descendants)}


def _sample_epoch(value):
    if isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
        return parsed.timestamp() if parsed.tzinfo is not None else None
    value = _number(value)
    if value is None:
        return None
    if value >= 1e17:
        return value / 1e9
    if value >= 1e14:
        return value / 1e6
    if value >= 1e11:
        return value / 1e3
    return value


def _sanitized_mactop(sample):
    """Only public numeric telemetry crosses the subprocess trust boundary."""
    if not isinstance(sample, dict):
        return None
    epoch = _sample_epoch(sample.get("timestamp"))
    if epoch is None:
        return None
    result = {"timestamp": epoch}
    for group, fields in (
        ("soc_metrics", ("cpu_power", "gpu_power", "ane_power", "dram_power",
                         "total_power", "system_power", "soc_temp", "gpu_active")),
        ("memory", ("used", "total", "free", "swap_used", "swap_total")),
    ):
        raw = sample.get(group)
        if isinstance(raw, dict):
            result[group] = {key: value for key in fields
                             if (value := _number(raw.get(key))) is not None}
    return result if result.get("soc_metrics") else None


class _MactopObjects:
    """Bounded object framing for arrays, NDJSON and pretty printed JSON.

    Only one top-level object is retained; arbitrary non-JSON text is discarded.
    Oversized objects are discarded in their entirety, including nested objects.
    """
    def __init__(self, limit=256 * 1024):
        self.limit = limit
        self.depth = 0
        self.quoted = False
        self.escaped = False
        self.buffer = []
        self.length = 0

    def feed(self, text):
        for character in text:
            if self.depth == 0:
                if character != "{":
                    continue
                self.depth = 1
                self.quoted = self.escaped = False
                self.buffer = [character]
                self.length = 1
                continue
            self.length += 1
            if self.length <= self.limit:
                self.buffer.append(character)
            else:
                self.buffer.clear()
            if self.quoted:
                if self.escaped:
                    self.escaped = False
                elif character == "\\":
                    self.escaped = True
                elif character == '"':
                    self.quoted = False
            elif character == '"':
                self.quoted = True
            elif character == "{":
                self.depth += 1
            elif character == "}":
                self.depth -= 1
                if self.depth == 0 and self.buffer:
                    payload = "".join(self.buffer)
                    self.buffer.clear()
                    try:
                        yield json.loads(payload)
                    except (ValueError, RecursionError):
                        pass


class MactopFeed:
    """Opt-in owned mactop process; no raw output, user config or model changes.

    interval is seconds. start() is nonblocking; latest() returns None until a
    fresh timestamped observation exists. stop() targets only the Popen created
    here and waits at most three seconds for process/thread shutdown.
    """
    def __init__(self, binary, interval=2):
        if not isinstance(binary, (str, os.PathLike)) or not os.fspath(binary):
            raise ValueError("mactop binary is required")
        if _number(interval) is None or not 0.1 <= interval <= 60:
            raise ValueError("mactop interval must be between 0.1 and 60 seconds")
        self.binary = os.fspath(binary)
        self.interval = interval
        self.process = None
        self.availability = "not_started"
        self._temporary = None
        self._thread = None
        self._lock = threading.Lock()
        self._sample = None
        self._stopped = False
        self._stop_complete = False

    def start(self):
        if self.process is not None or self._stopped:
            return self
        self._temporary = tempfile.TemporaryDirectory(prefix="splash-mactop-")
        root = self._temporary.name
        environment = {"PATH": os.environ.get("PATH", "/usr/bin:/bin:/usr/sbin:/sbin"),
                       "LC_ALL": "C", "LANG": "C", "HOME": root}
        for key in ("XDG_STATE_HOME", "XDG_CONFIG_HOME", "XDG_CACHE_HOME", "XDG_DATA_HOME"):
            directory = os.path.join(root, key.lower())
            os.mkdir(directory)
            environment[key] = directory
        try:
            self.process = subprocess.Popen(
                [self.binary, "--headless", "--count", "0", "--interval",
                 str(round(self.interval * 1000)), "--format", "json"],
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL, env=environment, bufsize=0,
            )
        except (OSError, ValueError):
            self.availability = "start_failed"
            self._temporary.cleanup()
            self._temporary = None
            return self
        self.availability = "awaiting_sample"
        self._thread = threading.Thread(target=self._read, name="splash-mactop", daemon=True)
        self._thread.start()
        return self

    def _read(self):
        parser = _MactopObjects()
        try:
            while True:
                chunk = self.process.stdout.read(8192)
                if not chunk:
                    break
                for raw in parser.feed(chunk.decode("utf-8", errors="replace")):
                    sample = _sanitized_mactop(raw)
                    if sample is not None:
                        with self._lock:
                            self._sample = sample
                            self.availability = "available"
        except (OSError, ValueError):
            if not self._stopped:
                self.availability = "read_failed"
        finally:
            if not self._stopped:
                self.availability = "process_exited"

    def latest(self):
        with self._lock:
            sample = copy.deepcopy(self._sample)
        if sample is None:
            return None
        age = time.time() - sample["timestamp"]
        if not -1 <= age <= 5:
            self.availability = "sample_not_current"
            return None
        return sample

    def stop(self):
        if self._stop_complete:
            return
        self._stopped = True
        process = self.process
        if process is not None and process.poll() is None:
            try:
                process.terminate()
                process.wait(timeout=1)
            except subprocess.TimeoutExpired:
                process.kill()
                try:
                    process.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    self.availability = "stop_timeout"
            except ProcessLookupError:
                pass
        if self._thread is not None:
            self._thread.join(timeout=1)
        if process is not None and process.stdout is not None and not (
                self._thread is not None and self._thread.is_alive()):
            process.stdout.close()
        if self._temporary is not None:
            self._temporary.cleanup()
            self._temporary = None
        if self.availability != "stop_timeout":
            self.availability = "stopped"
        self._stop_complete = True


def mactop_metrics(sample, *, now=None, max_age_seconds=5):
    """Extract an allowlisted fresh explicit mactop sample, never start mactop."""
    now = time.time() if now is None else now
    if not isinstance(sample, dict):
        return {}, "not_sampled"
    epoch = _sample_epoch(sample.get("timestamp"))
    if epoch is None:
        return {}, "sample_timestamp_unavailable"
    if not -1 <= now - epoch <= max_age_seconds:
        return {}, "sample_not_current"
    soc = sample.get("soc_metrics")
    if not isinstance(soc, dict):
        return {}, "sample_metrics_unavailable"
    fields = {"total_power_watts": "total_power", "gpu_power_watts": "gpu_power",
              "cpu_power_watts": "cpu_power", "soc_temperature_celsius": "soc_temp",
              "gpu_active_percent": "gpu_active"}
    result = {dest: number for dest, source in fields.items()
              if (number := _number(soc.get(source))) is not None}
    memory = sample.get("memory")
    if isinstance(memory, dict):
        used = _number(memory.get("used"))
        if used is not None:
            result["mactop_machine_memory_used_gib"] = used / GIB
    return result, "available" if result else "sample_metrics_unavailable"


def sample_resources(pid=None, status=None, *, mactop_sample=None, runner=None,
                     system=None):
    """Return one bounded resource sample, with absent values and their reasons.

    machine_memory_used_gib is physical RAM minus vm_stat free pages.  It
    includes inactive/file-cache pages and is NOT silently interchangeable with
    mactop's memory.used or Activity Monitor's app-memory number.
    """
    started = time.monotonic()
    now = time.time()
    row = {"timestamp": datetime.fromtimestamp(now, timezone.utc).isoformat(),
           "machine_memory_total_bytes": None, "machine_memory_used_bytes": None,
           "machine_memory_free_bytes": None, "machine_memory_compressed_bytes": None,
           "swap_used_bytes": None, "swap_total_bytes": None,
           "frontend_rss_bytes": None, "process_tree_rss_bytes": None,
           "process_tree_process_count": None,
           "native_allocated_bytes": None, "native_current_bytes": None,
           "native_peak_bytes": None, "total_power_watts": None,
           "gpu_power_watts": None, "cpu_power_watts": None,
           "soc_temperature_celsius": None, "gpu_active_percent": None,
           "energy_wh": None, "thermal_state": None, "memory_pressure": None,
           "machine_memory_scope": "physical_nonfree_including_inactive_and_file_cache",
           "process_tree_rss_scope": "observed_frontend_and_descendant_sum_shared_pages_not_deduplicated",
           "power_scope": "mactop_soc_metrics_not_model_attributable_or_wall_socket",
           "availability": {}}
    availability = row["availability"]
    if (system or platform.system()) == "Darwin":
        total, total_error = _read(["sysctl", "-n", "hw.memsize"], runner)
        row["machine_memory_total_bytes"] = _integer(total)
        vm, vm_error = _read(["vm_stat"], runner)
        row.update(parse_vm_stat(vm))
        free, physical = row["machine_memory_free_bytes"], row["machine_memory_total_bytes"]
        if free is not None and physical is not None and 0 <= free <= physical:
            row["machine_memory_used_bytes"] = physical - free
        availability["machine_memory"] = ("available" if row["machine_memory_used_bytes"] is not None
                                           else vm_error or total_error or "counters_unavailable")
        swap, error = _read(["sysctl", "-n", "vm.swapusage"], runner)
        row.update(parse_swapusage(swap))
        availability["swap"] = ("available" if row["swap_used_bytes"] is not None
                                else error or "counter_unavailable")
        if isinstance(pid, int) and not isinstance(pid, bool) and pid > 0:
            process_text, error = _read(["ps", "-axo", "pid=,ppid=,rss="], runner)
            row.update(parse_process_rss(process_text, pid))
            availability["process_tree_rss"] = ("available" if row["process_tree_rss_bytes"] is not None
                                                 else error or "root_pid_not_observed")
        else:
            availability["process_tree_rss"] = "pid_not_supplied"
    else:
        availability.update(machine_memory="unsupported_platform", swap="unsupported_platform",
                            process_tree_rss="unsupported_platform")
    if isinstance(status, dict):
        memory = status.get("memory_actual")
        if isinstance(memory, dict):
            for key in ("allocated", "current", "peak"):
                row[f"native_{key}_bytes"] = _number(memory.get(key + "_bytes"))
        for key, choices in (("thermal_state", {"nominal", "fair", "serious", "critical"}),
                             ("memory_pressure", {"normal", "warning", "critical"})):
            value = status.get(key)
            if isinstance(value, str) and value in choices:
                row[key] = value
    availability["native_memory"] = ("available" if any(row[f"native_{key}_bytes"] is not None
                                                       for key in ("allocated", "current", "peak"))
                                      else "native_status_counter_unavailable")
    availability["thermal_state"] = "available" if row["thermal_state"] is not None else "native_status_unavailable"
    availability["memory_pressure"] = "available" if row["memory_pressure"] is not None else "native_status_unavailable"
    power, reason = mactop_metrics(mactop_sample, now=now)
    row.update(power)
    availability["power_temperature"] = reason
    availability["energy"] = "requires_timestamped_power_series_integration"
    for name, value in list(row.items()):
        if name.endswith("_bytes"):
            row[name[:-6] + "_gib"] = value / GIB if value is not None else None
    row["sampling_seconds"] = round(time.monotonic() - started, 6)
    return row


def hardware_snapshot(*, runner=None, system=None):
    """Record hardware/runtime facts, never a hostname, username or serial."""
    name = system or platform.system()
    result = {"os": name, "os_release": platform.release(),
              "architecture": platform.machine(), "cpu_model": None,
              "cpu_logical_cores": None, "memory_total_bytes": None,
              "macos_version": platform.mac_ver()[0] if name == "Darwin" else None,
              "availability": {}}
    if name != "Darwin":
        result["availability"]["hardware"] = "unsupported_platform"
        return result
    for field, key in (("cpu_model", "machdep.cpu.brand_string"),
                       ("cpu_logical_cores", "hw.ncpu"),
                       ("memory_total_bytes", "hw.memsize")):
        value, error = _read(["sysctl", "-n", key], runner)
        parsed = value.strip() if field == "cpu_model" and isinstance(value, str) else _integer(value)
        # A hardware label is a bounded printable line, not general command output.
        if field == "cpu_model" and parsed is not None:
            parsed = parsed if 0 < len(parsed) <= 120 and "\n" not in parsed else None
        result[field] = parsed
        result["availability"][field] = "available" if parsed is not None else error or "counter_unavailable"
    return result
