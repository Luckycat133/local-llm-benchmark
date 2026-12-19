"""Exercise the prepare CLI's real staging and replacement using offline source rows."""

import contextlib
import copy
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import types
from typing import ClassVar
import unittest
from unittest.mock import patch

from scripts.benchmark import prepare_speedbench as prepare


class Source(list):
    def __getitem__(self, key):
        if key == "category":
            return [row[key] for row in self]
        return super().__getitem__(key)


class UnavailableResolver:
    def _fetch_all_turns_data(self, row, config_name):
        raise TimeoutError("synthetic upstream timeout")


class PrepareEmptyTests(unittest.TestCase):
    _blocked_template: ClassVar[dict] = {"question_id": "remote", "category": "chat", "turns": [prepare.TURNS_PLACEHOLDER]}
    _good_template: ClassVar[dict] = {"question_id": "local", "category": "coding", "turns": ["What is two plus two?"]}

    def setUp(self):
        self.blocked = copy.deepcopy(self._blocked_template)
        self.good = copy.deepcopy(self._good_template)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.split = self.root / "qualitative"
        self.split.mkdir()
        self.old = {self.split / "test.jsonl": b'{"question_id":"older","turns":["keep me"]}\n',
                    self.split / "meta.json": b'{"resolved_rows":1}\n'}
        for path, content in self.old.items():
            path.write_bytes(content)
        helper = self.root / ".hf_cache" / "_specdec_helper"
        helper.mkdir(parents=True)
        (helper / "speed.py").touch()  # The upstream helper need not be downloaded.

    def run_prepare(self, rows, *flags, resolver_cls=UnavailableResolver):
        upstream = types.SimpleNamespace(load_dataset=lambda *args, **kw: Source(rows))
        resolver = types.SimpleNamespace(SPEEDBench=resolver_cls)
        with (patch.dict(sys.modules, {"datasets": upstream, "_specdec_helper.speed": resolver}),
              patch.object(sys, "path", sys.path.copy()), patch.dict(os.environ),
              patch.object(prepare, "_has_hf_deps", return_value=True),
              contextlib.redirect_stdout(io.StringIO()) as out):
            self.assertEqual(prepare.main(["--output-dir", str(self.root), *flags]), 0)
        return json.loads(out.getvalue())

    def test_all_unavailable_preserves_both_existing_outputs(self):
        with self.assertRaisesRegex(RuntimeError, "No.*resolved"):
            self.run_prepare([self.blocked])
        for path, content in self.old.items():
            self.assertEqual(path.read_bytes(), content)
        self.assertEqual(set(self.split.iterdir()), set(self.old))

    def test_empty_fresh_split_does_not_publish_success(self):
        for path in self.old:
            path.unlink()
        with self.assertRaisesRegex(RuntimeError, "No.*resolved"):
            self.run_prepare([])
        self.assertEqual(list(self.split.iterdir()), [])

    def test_some_available_still_publishes_valid_rows_and_gated_count(self):
        report = self.run_prepare([self.blocked, self.good])["prepared"][0]
        self.assertEqual((report["resolved_rows"], report["skipped_gated_count"]), (1, 1))
        self.assertEqual(json.loads((self.split / "test.jsonl").read_text())["turns"], self.good["turns"])
        self.assertEqual(json.loads((self.split / "meta.json").read_text()), report)

    def test_nonpositive_cap_refused_before_dependency_resolution(self):
        for cap in ("0", "-1"):
            with (self.subTest(cap=cap),
                  patch.object(prepare, "_has_hf_deps", return_value=False) as deps,
                  patch.object(prepare, "_reexec_with_uvx", return_value=0),
                  contextlib.redirect_stderr(io.StringIO())):
                with self.assertRaises(SystemExit) as exc:
                    prepare.main(["--output-dir", str(self.root), "--num-samples", cap])
                self.assertEqual(exc.exception.code, 2)
                deps.assert_not_called()
                for path, content in self.old.items():
                    self.assertEqual(path.read_bytes(), content)

    def test_malformed_selected_turns_never_publish_a_corrupt_split(self):
        for turns in ("AB", {"A": "B"}, ["good", 9], [], None):
            with self.subTest(turns=turns):
                row = {**self.good, "question_id": "broken", "turns": turns}
                with self.assertRaisesRegex(ValueError, "turns.*broken"):
                    self.run_prepare([self.good, row])
                self.assertEqual({p: p.read_bytes() for p in self.split.iterdir()}, self.old)

    def test_malformed_resolver_result_cannot_turn_one_prompt_into_letters(self):
        class ShapeChangingResolver:
            def _fetch_all_turns_data(self, row, config_name):
                return {**row, "turns": "AB"}

        with self.assertRaisesRegex(ValueError, "turns.*remote"):
            self.run_prepare([self.blocked], resolver_cls=ShapeChangingResolver)
        self.assertEqual({p: p.read_bytes() for p in self.split.iterdir()}, self.old)

    def test_malformed_unselected_row_does_not_poison_a_capped_refresh(self):
        broken = {**self.good, "question_id": "broken", "turns": "AB"}
        report = self.run_prepare([self.good, broken], "--num-samples", "1")["prepared"][0]
        self.assertEqual(report["resolved_rows"], 1)
        self.assertEqual(json.loads((self.split / "test.jsonl").read_bytes())["turns"], self.good["turns"])

    def test_resolved_multi_turn_text_is_preserved_exactly(self):
        turns = ["A", "后续完整句子\n第二行"]

        class MultiTurnResolver:
            def _fetch_all_turns_data(self, row, config_name):
                return {**row, "turns": turns}

        self.run_prepare([self.blocked], resolver_cls=MultiTurnResolver)
        row = json.loads((self.split / "test.jsonl").read_bytes())
        self.assertEqual(row["turns"], turns)
        self.assertTrue(row["multiturn"])
