import argparse
import hashlib
import json
from pathlib import Path
from rules import RULES, anterior

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--inject", help="inject one known wrong response; expect exit 1")
    p.add_argument("--legacy-date", action="store_true", help="run actual previous date-unaware rule on wrong-day case")
    args = p.parse_args()
    payload=json.loads(Path(__file__).with_name("cases.json").read_text(encoding="utf-8"))
    cases, wrong=payload["cases"], payload["negative_controls"]
    if args.inject and (args.inject not in wrong or args.legacy_date):
        p.error("unknown or incompatible control")
    state=[]
    for c in cases:
        got=RULES[c["rule"]](*c["args"])
        if args.legacy_date and c["rule"]=="agenda" and c["args"]==[1,1,[],"2030-01-01","2030-01-02"]:
            got=anterior(*c["args"][:3])
        if c["id"]==args.inject:
            got=wrong[c["id"]]
        ok=type(got) is type(c["expected"]) and got==c["expected"]
        state.append({"id":c["id"],"ok":ok,"expected":c["expected"],"observed":got})
    failures=[r["id"] for r in state if not r["ok"]]
    digest=hashlib.sha256(json.dumps(state,ensure_ascii=False,sort_keys=True).encode()).hexdigest()
    print(json.dumps({"passed":len(state)-len(failures),"total":len(state),"failed":failures,"state_sha256":digest},sort_keys=True))
    return int(bool(failures))
if __name__=="__main__":
    raise SystemExit(main())
