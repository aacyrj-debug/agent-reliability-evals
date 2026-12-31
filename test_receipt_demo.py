"""Regression tests separate from the frozen Q01-Q57 catalog."""
import sqlite3
import subprocess
from contextlib import closing
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import receipt_demo as demo
from rules import continuity
from validation import same_value


class ReceiptTests(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.target = Path(scratch.name) / "target.db"
        self.receipt = Path(scratch.name) / "receipt.db"
        for path in (self.target, self.receipt):
            demo.create_store(path)

    def test_command_contract(self):
        script = Path(demo.__file__)
        for opts, status in (([], 0), (["--trust-cache"], 1)):
            with self.subTest(opts=opts):
                result = subprocess.run([sys.executable, "-I", "-B", str(script), *opts],
                                        capture_output=True, text=True, timeout=15)
                self.assertEqual((result.returncode, result.stderr), (status, ""))
                rows = [" ".join(line.split()) for line in result.stdout.splitlines()]
                self.assertEqual(rows, [
                    ("FAIL stale receipt state=confirmed effects=0 receipts=1" if opts else
                     "PASS stale receipt state=pending effects=0 receipts=1"),
                    "PASS read outage state=pending effects=1 receipts=0",
                    "PASS recovery state=confirmed effects=1 receipts=0",
                    "PASS repeat read state=confirmed effects=1 receipts=0",
                ])

    def test_rollback_preserves_prior_receipts(self):
        demo.append(self.receipt, ("different", 1, "blue"))
        demo.fail_receipt_write(self.receipt)
        self.assertEqual(demo.evidence(self.receipt), (1, 0))

    def test_missing_destination_stays_missing(self):
        demo.append(self.receipt, demo.JOB)
        absent = self.target.with_suffix(".absent")
        self.assertEqual(demo.reconcile(absent, self.receipt), "pending")
        self.assertFalse(absent.exists())

    def test_unrelated_record_is_not_evidence(self):
        demo.append(self.target, ("other", 1, "indigo"))
        self.assertEqual(demo.reconcile(self.target, self.receipt), "pending")
        self.assertEqual(demo.evidence(self.target), (1, 0))

    def test_duplicate_is_observable(self):
        for _ in range(2):
            demo.append(self.target, demo.JOB)
        self.assertEqual(demo.reconcile(self.target, self.receipt), "duplicate")
        self.assertEqual(demo.evidence(self.target), (2, 2))

    def test_types_checked_before_sqlite_binding(self):
        for field in (True, False, 1.0, "1", None, 0):
            with self.subTest(revision=field), self.assertRaises(ValueError):
                demo.append(self.target, ("tile-7", field, "indigo"))
        self.assertEqual(demo.evidence(self.target), (0, 0))

    def test_conflicting_effect_blocks_confirmation(self):
        for index, (revision, shade) in enumerate(((2, "indigo"), ("1", "indigo"), (1.0, "indigo"), (1, "red"))):
            with self.subTest(revision=revision, shade=shade):
                path = self.target.with_name(f"test-{index}.db")
                demo.create_store(path)
                # Seed inconsistent storage independently of the input checks.
                with closing(sqlite3.connect(path)) as db, db:
                    db.execute("INSERT INTO records VALUES (?, ?, ?)", ("tile-7", revision, shade))
                self.assertEqual(demo.reconcile(path, self.receipt), "conflict")
                self.assertEqual(demo.evidence(path), (1, 0))


class ContractTests(unittest.TestCase):
    def test_nested_json_types(self):
        self.assertTrue(same_value({"n": [1], "ok": True}, {"ok": True, "n": [1]}))
        for wrong in (True, 1.0, "1", None):
            with self.subTest(wrong=wrong):
                self.assertFalse(same_value({"n": [1]}, {"n": [wrong]}))

    def test_completion_requires_boolean_proof(self):
        view = [{"id": "a", "status": "done"}]
        for proof in ("false", 1, False, [True], None):
            self.assertEqual(continuity([dict(view[0], proof=proof)], view, 1, 1), "invalid")
        self.assertEqual(continuity([dict(view[0], proof=True)], view, 1, 1), "matched")

    def test_revision_and_identity_contract(self):
        for bad in (True, "1", -1, 1.0):
            self.assertEqual(continuity([], [], bad, bad), "invalid")
        for ident in (1, [], "", "  "):
            view = [{"id": ident, "status": "open"}]
            self.assertEqual(continuity([dict(view[0], proof=False)], view, 0, 0), "invalid")
        self.assertEqual(continuity({}, {}, 0, 0), "invalid")
        self.assertEqual(continuity([], [], 1, 0), "stale")
