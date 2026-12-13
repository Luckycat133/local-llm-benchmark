"""Pure policy for a host adapter, and offline summaries of desktop MCP exchanges."""
from collections import Counter
import json
import re

TOOLS = ("list_windows", "get_window_state", "click", "scroll")


class InboxGate:
    """All identity, token and read-state facts must come from the trusted host."""

    def __init__(self, identity):
        self.identity = identity
        self.rows = set()
        self.panes = set()
        self._verify(identity)

    def _verify(self, identity):
        bundle, pid, birth, window = identity
        if (identity != self.identity or bundle != "com.apple.mail" or
                any(type(i) is not int or i < 1 for i in [pid, window]) or not birth):
            self.consume()
            raise ValueError("mail identity changed")

    def consume(self):
        self.rows.clear()
        self.panes.clear()

    def snapshot(self, identity, windows, read_rows, panes):
        self.consume()
        self._verify(identity)
        _, pid, _, wid = identity
        candidates = [w for w in windows if w["pid"] == pid and w["layer"] == 0
                      and w["is_on_screen"] is True and
                      re.search(r"收件箱|收件匣|\bInbox\b", w["title"], re.I)]
        if len(candidates) != 1 or candidates[0]["window_id"] != wid:
            raise ValueError("ambiguous inbox")
        # Only positively confirmed visible, already-read rows may be clicked.
        self.rows = {t for t, read in read_rows.items() if t and read is True}
        self.panes = set(panes)

    def authorize(self, identity, name, args):
        self._verify(identity)
        _, pid, _, wid = identity
        scope = {"pid": pid, "window_id": wid}
        if name in TOOLS[:2] and args == {}:
            self.consume()
            return scope
        try:
            if not isinstance(args, dict) or not isinstance(args.get("element_token"), str):
                raise ValueError("missing token")
            token = args["element_token"]
            if name == "click" and set(args) == {"element_token"} and token in self.rows:
                return dict(scope, element_token=token, count=1, button="left")
            if (name == "scroll" and set(args) == {"element_token", "direction"} and
                    token and token in self.panes and args["direction"] in ("up", "down")):
                return dict(scope, **args)
            raise ValueError("operation denied")
        finally:
            self.consume()


def _states(path):
    result = {}
    for row in json.loads(path.read_text(encoding="utf-8")):
        key = row["id"]
        if (not key or type(key) not in (int, str) or key in result or
                type(row["read"]) is not bool):
            raise ValueError("invalid mail state")
        result[key] = row["read"]
    if not result:
        raise ValueError("empty inbox snapshot")
    return result


def audit(log, before, after):
    initial, final = _states(before), _states(after)
    calls = Counter()
    successful = Counter()
    errors = outside = snapshots = 0
    with log.open(encoding="utf-8") as stream:
        for line in stream:
            item = json.loads(line)
            req = item["request"]
            if req["method"] != "tools/call":
                if req["method"] not in ("initialize", "tools/list", "notifications/initialized"):
                    outside += 1
                continue
            name = req["params"]["name"]
            if name not in TOOLS:
                outside += 1
                continue
            calls[name] += 1
            response = item["response"]
            result = response.get("result") or {}
            content = result.get("content")
            if ("error" in response or result.get("isError") or not isinstance(content, list)
                    or (not content and name in TOOLS[:2])):
                errors += 1
            else:
                successful[name] += 1
                snapshots += name == "get_window_state"
    return {"calls": dict(calls), "successful": dict(successful), "errors": errors, "observations": snapshots,
            "outside_allowlist": outside, "ids_changed": initial.keys() != final.keys(),
            "read_state_changes": sum(initial[k] != final[k] for k in initial.keys() & final.keys())}
