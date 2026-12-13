import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts.benchmark.native_frontend_eval import client_path
from scripts.benchmark.warm_multineedle_probe import facts_and_queries, parse_grade
from scripts.report.build_qwen4_report import followup_html
from scripts.report.qwen4 import package


class ReleaseTests(unittest.TestCase):
    def test_uncompressed_drive_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp) / "drive"
            files = {"sub/a.txt": b"a"}
            package.publish_tree(d, files)
            self.assertEqual((d / "sub/a.txt").read_bytes(), b"a")
            self.assertIn(package.sha(b"a"), (d / "SHA256SUMS.txt").read_text())
            with self.assertRaises(FileExistsError):
                package.publish_tree(d, files)
            with self.assertRaises(ValueError):
                package.publish_tree(d / "escape", {"../wrong": b""})
            names = {
                package.demo_name(key) for key in json.loads(package.INDEX.read_bytes())
            }
            self.assertEqual(len(names), 21)

    def test_pinned_client_cannot_fall_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            client = root / "claude"
            client.touch(mode=0o700)
            with patch.dict("os.environ", PATH=str(root)):
                self.assertEqual(client_path(root), str(client))
                with self.assertRaises(RuntimeError):
                    client_path(root / "absent")

    def test_warm_question_requires_fresh_values(self):
        facts, (cold, warm) = facts_and_queries()
        answer = json.dumps(
            {
                "single": {x["id"]: x[cold["field"]] for x in facts},
                "cross_total": sum(facts[i]["amount"] for i in cold["pair"]),
            }
        )
        self.assertEqual(parse_grade(answer, facts, cold)["single_hits"], 4)
        self.assertEqual(parse_grade(answer, facts, cold)["cross_hits"], 1)
        self.assertEqual(parse_grade(answer, facts, warm)["single_hits"], 0)
        self.assertEqual(parse_grade("no JSON", facts, warm)["cross_hits"], 0)

    def test_rebuild_includes_all_reviewed_cohorts(self):
        note, html = followup_html(package.REPORT)
        self.assertIn("625.3", note)
        self.assertEqual(html.count("<section"), html.count("</section>"))
        for section in (
            "dec13",
            "phase2-increment",
            "low-ocean-train-20261212",
            "q8-ocean-20261212",
            "office-mac",
        ):
            self.assertEqual(html.count(f'id="{section}"'), 1)
        for label in (
            "Putnam逐题复核.md",
            "AIME II",
            "量化与游戏逐请求.csv",
            "96K",
            "1,758",
            "办公四题复核.json",
        ):
            self.assertIn(label, html)

    def test_inventory_matches_published_checksums(self):
        root = package.REPORT
        manifest = json.loads((root / "manifest.json").read_bytes())
        names = {row["path"] for row in manifest["files"]}
        for name in ("海洋Q8对照", "海洋火车Low补测"):
            self.assertIn(name + "/manifest.json", names)
        for row in manifest["files"]:
            blob = package.checked(root, row["path"], row["sha256"])
            self.assertEqual(len(blob), row["bytes"])
        self.assertEqual(len(json.loads(package.INDEX.read_bytes())), 21)

    def test_no_private_or_unreviewed_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            f = root / "sample"
            f.write_text("example")
            (root / "other").symlink_to(f)
            for name in ("../sample", "other", "runs/data", ".env"):
                with self.assertRaises(ValueError):
                    package.checked(root, name)
            h = hashlib.sha256(f.read_bytes()).hexdigest()
            self.assertEqual(package.checked(root, "sample", h), b"example")
            f.write_text("changed")
            with self.assertRaises(ValueError):
                package.checked(root, "sample", h)
            f.write_text("Bearer " + "a" * 30)
            with self.assertRaises(ValueError):
                package.checked(root, "sample")
