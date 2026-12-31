"""Run twice clean and verify every negative control independently."""
import json, subprocess, sys
from pathlib import Path
if not __debug__:
    raise SystemExit("Run without -O or -OO to preserve validation checks")
root=Path(__file__).resolve().parent
payload=json.loads((root/"cases.json").read_text(encoding="utf-8"))
def run(*args):
    p=subprocess.run([sys.executable,"-B",str(root/"run_evals.py"),*args],capture_output=True,text=True,check=False,timeout=90)
    return p.returncode,json.loads(p.stdout)
a,first=run()
records=[]
for ident in payload["negative_controls"]:
    status,res=run("--inject",ident)
    assert status==1 and res["failed"]==[ident], res
    records.append({"case":ident,"exit":status,"failed":res["failed"]})
status,legacy=run("--legacy-date")
expected=[c["id"] for c in payload["cases"] if c["rule"]=="agenda" and c["args"]==[1,1,[],"2030-01-01","2030-01-02"]]
assert len(expected)==1 and status==1 and legacy["failed"]==expected
b,last=run()
assert a==b==0 and first==last and first["passed"]==len(payload["cases"])
result={"clean_first":first,"clean_last":last,"injected_controls":records,"legacy_date_control":legacy}
if result != json.loads((root/"RESULTS.json").read_text(encoding="utf-8")):
    raise SystemExit("Battery differs from the reviewed release, including negative controls")
print(json.dumps(result,indent=2,sort_keys=True))
