"""Independently predict every result for the frozen release."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from validation import CONTROLS, load_cases, strict_json


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False)


def expected_report(cases, wrong, injected=None):
    # Rebuild the expected trace from the fixtures without executing the rules.
    state = []
    for case in cases:
        ident = case["id"]
        answer = case["expected"]
        state.append({"id": ident, "ok": ident != injected, "expected": answer,
                      "observed": wrong[ident] if ident == injected else answer})
    failed = [] if injected is None else [injected]
    return {"total": len(cases), "passed": len(cases) - len(failed), "failed": failed,
            "state_sha256": hashlib.sha256(canonical(state).encode("utf-8")).hexdigest()}


def run(expected, *args):
    script = Path(__file__).with_name("run_evals.py")
    child = subprocess.run([sys.executable, "-B", str(script), *args], capture_output=True,
                           encoding="utf-8", timeout=90, check=False)
    require(child.returncode == int(bool(expected["failed"])) and not child.stderr,
            "Unexpected child exit or diagnostic")
    observed = strict_json(child.stdout)
    require(canonical(observed) == canonical(expected),
            "Unexpected counts, failure IDs, fields or state fingerprint")
    return observed


def main():
    if len(sys.argv) != 1:
        print("Usage: python run_battery.py", file=sys.stderr)
        return 2
    require(__debug__, "Run without -O or -OO to preserve validation checks")
    cases, wrong = load_cases()
    frozen = strict_json(Path(__file__).with_name("RESULTS.json").read_text(encoding="utf-8"))
    clean = expected_report(cases, wrong)
    first = run(clean)
    records = []
    for ident in CONTROLS:
        report = run(expected_report(cases, wrong, ident), "--inject", ident)
        records.append({"case": ident, "exit": 1, "failed": report["failed"]})
    legacy_case = [c["id"] for c in cases if c["rule"] == "agenda" and
                   c["args"] == [1, 1, [], "2030-01-01", "2030-01-02"]]
    require(legacy_case == ["Q07"], "Unexpected legacy control")
    legacy = run(expected_report(cases, wrong, "Q07"), "--legacy-date")
    last = run(clean)
    result = {"clean_first": first, "clean_last": last, "injected_controls": records,
              "legacy_date_control": legacy}
    require(canonical(result) == canonical(frozen), "Battery differs from the reviewed release")
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, KeyError, TypeError, OSError, subprocess.TimeoutExpired) as error:
        raise SystemExit("Invalid release input or child response: " + type(error).__name__) from None
