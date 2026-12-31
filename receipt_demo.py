"""Offline counterexample: a cached receipt can disagree with a destination."""
import argparse
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

# One synthetic print job. Columns have no affinity so a type change stays visible.
JOB = ("tile-7", 1, "indigo")


def create_store(path):
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE records (job, revision, shade)")


def append(path, record):
    """One local transaction. The destination deliberately allows duplicates."""
    # SQLite binds True as integer 1. Reject it before the conversion is lost.
    job, revision, shade = record
    if (type(revision) is not int or revision < 1 or
            any(type(s) is not str or not s.strip() for s in (job, shade))):
        raise ValueError("invalid job")
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("INSERT INTO records VALUES (?, ?, ?)", (job, revision, shade))


def read_rows(path):
    """A new, read-only connection observes only committed records."""
    uri = path.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        return db.execute(
            "SELECT job, revision, shade FROM records WHERE job = ?", (JOB[0],)
        ).fetchall()


def reconcile(destination, receipt, *, trust_cache=False):
    """Read only. A pending result never schedules another write."""
    try:
        if trust_cache and read_rows(receipt):
            return "confirmed"  # Intentionally wrong policy for the red run.
        rows = read_rows(destination)
    except (OSError, sqlite3.Error):
        return "pending"
    if not rows:
        return "pending"
    if len(rows) > 1:
        return "duplicate"
    row = rows[0]
    if type(row[1]) is not int or row != JOB:
        return "conflict"
    return "confirmed"


def fail_receipt_write(path):
    """Abort the local transaction after staging a row, before commit."""
    with closing(sqlite3.connect(path)) as db:
        try:
            with db:
                db.execute("BEGIN")
                db.execute("INSERT INTO records VALUES (?, ?, ?)", JOB)
                raise OSError("synthetic receipt failure")
        except OSError:
            pass  # The connection context rolled back the staged row.


def observe(destination, receipt, trust_cache):
    """Commit once, fail separately and simulate a temporary read outage."""
    append(destination, JOB)
    fail_receipt_write(receipt)
    unavailable = destination.with_suffix(".unavailable")
    destination.rename(unavailable)
    try:
        yield "read outage", reconcile(destination, receipt, trust_cache=trust_cache)
    finally:
        unavailable.rename(destination)
    yield "recovery", reconcile(destination, receipt, trust_cache=trust_cache)
    yield "repeat read", reconcile(destination, receipt, trust_cache=trust_cache)


def evidence(path):
    """Independent judge: count all rows and exact typed effects, without the policy."""
    uri = path.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        return db.execute(
            "SELECT count(*), count(CASE WHEN job=? AND typeof(revision)='integer' "
            "AND revision=? AND shade=? THEN 1 END) FROM records", JOB
        ).fetchone()


def run(trust_cache):
    failures = []

    def judge(label, decision, expected, target, cache, effects, receipts):
        actual = evidence(target)
        stored = evidence(cache)
        ok = (decision == expected and actual == (effects, effects)
              and stored == (receipts, receipts))
        if not ok:
            failures.append(label)
        print(f"{'PASS' if ok else 'FAIL'}  {label:<14} "
              f"state={decision:<9} effects={actual[0]} receipts={stored[0]}")

    with TemporaryDirectory() as scratch:
        root = Path(scratch)
        dest, memo = root / "empty.db", root / "stale.db"
        create_store(dest)
        create_store(memo)
        append(memo, JOB)
        decision = reconcile(dest, memo, trust_cache=trust_cache)
        judge("stale receipt", decision, "pending", dest, memo, 0, 1)

        dest, memo = root / "target.db", root / "receipt.db"
        create_store(dest)
        create_store(memo)
        for label, decision in observe(dest, memo, trust_cache):
            offline = label == "read outage"
            physical = dest.with_suffix(".unavailable") if offline else dest
            judge(label, decision, "pending" if offline else "confirmed", physical, memo, 1, 0)
    return int(bool(failures))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--trust-cache", action="store_true",
                        help="run the defective policy and expect exit status 1")
    raise SystemExit(run(parser.parse_args().trust_cache))
