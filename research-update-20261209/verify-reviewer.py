#!/usr/bin/env python3
"""Read-only package checks; no network requests, no archive modifications."""
from pathlib import Path
import json,hashlib,csv
root=Path(__file__).resolve().parent
def get(rel):return json.loads((root/rel).read_text())
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def check(cond,msg):
 if not cond:raise ValueError(msg)
manifest=(root/"REVIEWER-SHA256SUMS").read_text().splitlines()
names=set()
for line in manifest:
 sha,name=line.split("  ",1);check(name not in names,"duplicate manifest path");names.add(name);p=root/name
 check(p.is_file() and digest(p)==sha,"hash mismatch "+name)
check(names=={p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file() and p.name!="REVIEWER-SHA256SUMS"},"manifest does not cover candidate")
print("INTEGRITY",len(names),"/",len(names))
a=get("pre-video-audit-20261209/registry-repeat/local-registry-test/integration-results.json")
check(a["passed"]==a["total"]==132 and len(a["rows"])==132 and all(r["pass"] for r in a["rows"]),"integration")
print("SAVED INTEGRATION",a["passed"],"/",a["total"])
b=get("research-final-checks/final-live-replay-report.json")["reports"]
check(len(b)==2 and sum(r["receipt_count"] for r in b)==18 and sum(r["payment_cases"] for r in b)==4 and sum(r["raw_responses"] for r in b)==96,"new receipt inventory")
hashes=[r["hash"] for t in b for r in t["receipts"]];check(len(set(hashes))==18 and all(r["matched"] for t in b for r in t["receipts"]),"new receipts")
check(b[1]["recipient_full_reconciliation"] is False,"partial recipient balance not preserved")
print("SAVED REPEAT TRIALS",len(hashes),"unique receipts; 4 matched payments; partial recipient reconciliation retained")
for n in ["spend-control-results.json","spend-control-extension-results.json","spend-proof-fixture-results.json"]:
 p=get("research-final-checks/"+n);check(p["passed"]==p["total"]==3 and len(p["rows"])==3 and all(r["passed"] for r in p["rows"]),"proof session")
 print("SAVED PROOF",n,p["passed"],"/",p["total"])
r=get("research-final-checks/proof-fixture-replay-report.json")
check(r["passed"]==r["total"]==3 and all(x["positive"] and x["tampered"] is False for x in r["rows"]),"proof replay")
print("SAVED ARCHIVED PROOF REPLAY 3/3; run replay-spend-proof.cjs to execute actual verifier")
c=list(csv.DictReader((root/"MATCHED-PAYMENTS.csv").open()))
check(len(c)==8 and len({r["hash"] for r in c})==8,"payment rows")
for r in c:
 check(r["explorer"]=="https://testnet-explorer.rayls.com/tx/"+r["hash"] and len(r["hash"])==66,"link mismatch")
check(sum(r["mode"]=="public" for r in c)==2 and sum(r["mode"]=="shielded" for r in c)==6,"payment modes")
print("MATCHED PAYMENTS 8; direct explorer links consistent")
print("PASS | SAVED PACKAGE CHECK; not fresh live verification")
