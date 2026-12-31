"""Strict input contract for this frozen edition, independent of the runner."""
import json
from pathlib import Path

CASE_IDS = tuple(f"Q{i:02d}" for i in range(1, 58))
CONTROLS = ("Q03", "Q07", "Q15", "Q20", "Q24", "Q28",
            "Q35", "Q40", "Q45", "Q50", "Q51", "Q54")


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def _invalid_number(value):
    raise ValueError("Non-finite JSON number")


def strict_json(text):
    return json.loads(text, object_pairs_hook=_unique, parse_constant=_invalid_number)


def same_value(left, right):
    """Compare JSON values without Python's implicit bool/int/float equality."""
    if type(left) is not type(right):
        return False
    if isinstance(left, list):
        return len(left) == len(right) and all(same_value(a, b) for a, b in zip(left, right))
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(same_value(left[k], right[k]) for k in left)
    return left == right


def load_cases():
    payload = strict_json(Path(__file__).with_name("cases.json").read_text(encoding="utf-8"))
    cases, wrong = payload["cases"], payload["negative_controls"]
    if (type(cases) is not list or tuple(c["id"] for c in cases) != CASE_IDS or
            type(wrong) is not dict or len(wrong) != 12 or tuple(wrong) != CONTROLS):
        raise ValueError("Expected the 57 ordered cases and 12 distinct frozen controls")
    for case in cases:
        ident = case["id"]
        if ident in wrong and same_value(wrong[ident], case["expected"]):
            raise ValueError("Negative control matches the expected answer")
    return cases, wrong
