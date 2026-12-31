"""Queue, restart and proof checks outside the frozen Q01–Q57 catalog."""
import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from rules import agenda, continuity

HERE = Path(__file__).resolve()
DATE = "2030-01-01"


def check_single_effect(path):
    """Read both tables independently of the decision made by write_event."""
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        expected = [("channel-a", "demo-1")]
        queued = db.execute("SELECT canal, evento FROM fila").fetchall()
        effects = db.execute("SELECT canal, evento FROM efeitos").fetchall()
        if queued != expected or effects != expected:
            raise ValueError("expected a single matching event and effect")
        return len(effects)


# Launched only inside a fresh temporary directory. The child cannot create a DB.
_CHILD = """
import os, sqlite3, sys
sys.path.insert(0, sys.argv[1])
from rules import write_event
db = sqlite3.connect("file:probe.sqlite?mode=rw", uri=True)
with db:
    accepted = write_event(db, "channel-a")
if sys.argv[2] == "commit" and accepted == 1:
    os._exit(73)  # Stop after the commit but before any acknowledgement.
db.close()
if sys.argv[2] != "replay" or accepted != 0:
    raise RuntimeError("wrong acceptance count")
"""


def restart_probe():
    """Run one committed attempt and its retry in sequential Python processes."""
    with tempfile.TemporaryDirectory() as location:
        path = Path(location).resolve() / "probe.sqlite"
        with closing(sqlite3.connect(path)) as db:
            db.execute("CREATE TABLE fila(canal TEXT, evento TEXT, PRIMARY KEY(canal,evento))")
            db.execute("CREATE TABLE efeitos(canal TEXT, evento TEXT)")
        stages = []
        for action, expected_exit in (("commit", 73), ("replay", 0)):
            with subprocess.Popen(
                [sys.executable, "-I", "-B", "-c", _CHILD, str(HERE.parent), action],
                cwd=location,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE
            ) as child:
                try:
                    out, err = child.communicate(timeout=15)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.communicate()
                    raise
                if child.returncode != expected_exit or out or err:
                    raise RuntimeError(f"unexpected child result at {action}")
                stages.append(dict(stage=action, pid=child.pid, exit=child.returncode,
                                   effects=check_single_effect(path)))
        if stages[0]["pid"] == stages[1]["pid"]:
            raise RuntimeError("cannot verify distinct process IDs")
        return stages


class BoundaryTests(unittest.TestCase):
    def test_scope_and_valid_states(self):
        for rows, count in (([], 0), (["agendado"], 0), (["chegou"], 1),
                            (["chegou", "agendado", "chegou"], 2)):
            answer = agenda(1, 1, rows, DATE, DATE)
            self.assertIs(type(answer), int)
            self.assertEqual(answer, count)
        self.assertEqual(agenda(1, 0, [], DATE, DATE), "indeterminado")
        self.assertEqual(agenda(1, 1, [], DATE, "2030-01-02"), "indeterminado")

    def test_abstain_on_any_invalid_state(self):
        for invalid in (None, "unknown", "", "CHEGOU", False, 1, {}, []):
            for rows in ([invalid], ["chegou", invalid], [invalid, "agendado"]):
                with self.subTest(rows=rows):
                    self.assertEqual(agenda(1, 1, rows, DATE, DATE), "indeterminado")
        for rows in (None, "chegou", {}, 0, ("chegou",)):
            self.assertEqual(agenda(1, 1, rows, DATE, DATE), "indeterminado")

    def test_q54_proof_contract(self):
        cases = json.loads(HERE.with_name("cases.json").read_bytes())["cases"]
        args = next(c["args"] for c in cases if c["id"] == "Q54")
        row, = [record for record in args[0] if record["status"] == "done"]
        for value in (True, False, "false", {"claimed": True}, 1, None):
            row["proof"] = value
            with self.subTest(value=value):
                self.assertEqual(continuity(*args), "matched" if value is True else "invalid")

    def test_restart(self):
        first, second = restart_probe()
        self.assertNotEqual(first["pid"], second["pid"])
        self.assertEqual([first["effects"], second["effects"]], [1, 1])

    def test_observer_rejects_duplicate(self):
        with tempfile.TemporaryDirectory() as location:
            path = Path(location).resolve() / "duplicate.sqlite"
            with closing(sqlite3.connect(path)) as db, db:
                db.execute("CREATE TABLE fila(canal TEXT, evento TEXT)")
                db.execute("CREATE TABLE efeitos(canal TEXT, evento TEXT)")
                db.execute("INSERT INTO fila VALUES ('channel-a', 'demo-1')")
                db.execute("INSERT INTO efeitos SELECT * FROM fila")
                db.execute("INSERT INTO efeitos SELECT * FROM fila")
            with self.assertRaisesRegex(ValueError, "single matching"):
                check_single_effect(path)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        print(json.dumps(restart_probe()))
    else:
        raise SystemExit(2)
