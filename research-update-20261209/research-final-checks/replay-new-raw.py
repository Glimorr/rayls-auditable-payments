#!/usr/bin/env python3
"""Recompute new receipt checks offline from original raw files. Do not change failed capture results."""
import pathlib,json,hashlib,decimal,re,sys,datetime
def need(ok,msg):
    if not ok:raise AssertionError(msg)
def load(p):return json.loads(p.read_text())
def lit(s,n):
    s=s.lower().removeprefix("0x");n=n.lower().removeprefix("0x")
    return any(s[i:i+len(n)]==n for i in range(0,len(s)-len(n)+1,2))
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def replay(run):
    d=run/"verified-public-evidence";m=load(d/"raw-manifest.json")
    need(all(digest(d/r["file"])==r["sha256"] for r in m),"raw digest mismatch")
    account=load(run/"accounts.json");a,b=[account[x]["address"].lower() for x in ("C","D")]
    logs=load(run/"run-log.json");shield={x["hash"] for x in logs if x["event"]=="shield submitted"}
    pays={x["hash"]:x for x in logs if x["event"]=="payment submitted" and x["hash"] not in shield}
    rows=[]
    for f in sorted(d.glob("*-rpc-tx.json")):
        prefix=f.name.removesuffix("-rpc-tx.json")
        tx=load(f)["result"];rc=load(d/(prefix+"-rpc-receipt.json"))["result"];blk=load(d/(prefix+"-rpc-block.json"))["result"]
        et=load(d/(prefix+"-explorer-tx.json"));el=load(d/(prefix+"-explorer-logs.json"));h=tx["hash"]
        need(h==rc["transactionHash"]==et["hash"],h+" hash mismatch")
        need(rc["status"]=="0x1" and et["status"]=="ok" and et["result"]=="success",h+" status")
        need(tx["blockHash"]==rc["blockHash"]==blk["hash"] and int(tx["blockNumber"],16)==int(rc["blockNumber"],16)==et["block_number"] and h in blk["transactions"],h+" block")
        need(tx["input"].lower()==et["raw_input"].lower() and tx["from"].lower()==et["from"]["hash"].lower() and tx["to"].lower()==et["to"]["hash"].lower() and int(rc["gasUsed"],16)==int(et["gas_used"]) and int(tx["value"],16)==int(et["value"]),h+" tx fields")
        need(el.get("next_page_params") is None,h+" pagination")
        rl=sorted((int(l["logIndex"],16),l["address"].lower(),tuple(x.lower() for x in l["topics"]),l["data"].lower(),l["blockHash"].lower()) for l in rc["logs"])
        xl=sorted((int(l["index"]),l["address"]["hash"].lower(),tuple(x.lower() for x in l["topics"] if x),l["data"].lower(),l["block_hash"].lower()) for l in el["items"])
        need(rl==xl and all(l["transactionHash"]==h and not l.get("removed",False) for l in rc["logs"]),h+" logs")
        row={"hash":h,"block":et["block_number"],"utc":et["timestamp"],"matched":True,"label":"shield" if h in shield else "lifecycle"}
        if h in pays:
            pay=pays[h];n=[a,b,f'{pay["amount"]*10**18:064x}'];raw=[x for l in rc["logs"] for x in l["topics"]+[l["data"]]]
            x=[lit(tx["input"],v) for v in n];y=[any(lit(w,v) for w in raw) for v in n]
            need(x==y==[pay["mode"]=="public"]*3,h+" scan")
            row.update({"label":pay["label"],"amount":pay["amount"],"mode":pay["mode"],"calldata":x,"raw_logs":y})
            if pay["mode"]=="public":
                topic="0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
                match=[l for l in rc["logs"] if l["address"].lower()=="0x07e17e17e17e17e17e17e17e17e17e17e17e17ea" and len(l["topics"])==3 and l["topics"][0]==topic and l["topics"][1][-40:].lower()==a[2:] and l["topics"][2][-40:].lower()==b[2:] and int(l["data"],16)==pay["amount"]*10**18]
                need(len(match)==1,h+" public control");row["public_control_exact_event"]=True
        rows.append(row)
    need(len({x["hash"] for x in rows})==len(rows),"duplicate receipt")
    need(set(pays).issubset({x["hash"] for x in rows}),"missing payment receipt")
    balances={}
    for k in ["D-registered","public-23-recipient","shielded-23-a-recipient","shielded-41-recipient","shielded-23-b-recipient"]:
        f=run/(k+".json")
        if not f.exists():continue
        data=load(f);match=re.search(r"Public\n([\d,.]+)\n\nShield\n\nShielded\n([\d,.]+)",data["text"].split("$RLS\n\nPays gas")[-1])
        if match:balances[k]={"utc":data["utc"],"public":match[1].replace(",",""),"shielded":match[2].replace(",","")}
    complete=any(x["event"]=="complete" for x in logs)
    expected={"public-23-recipient":0,"shielded-23-a-recipient":23,"shielded-41-recipient":64,"shielded-23-b-recipient":87}
    checks={}
    if complete:
        p=decimal.Decimal(balances["D-registered"]["public"]);q=decimal.Decimal(balances["D-registered"]["shielded"])
        for k,v in expected.items():
            o=balances.get(k);checks[k]=bool(o and decimal.Decimal(o["public"])==p+23 and decimal.Decimal(o["shielded"])==q+v)
    return {"run":run.name,"raw_responses":len(m),"receipt_count":len(rows),"payment_cases":len(pays),"complete_ui_sequence":complete,"receipts":rows,"recipient_snapshots":balances,"recipient_checkpoint_matches":checks,"recipient_full_reconciliation":bool(complete and checks and all(checks.values())),"scope":"Receipt and raw-field comparison succeeded; recipient checkpoints separately evaluated. No private-state query or universal privacy claim."}
if __name__=="__main__":
    root=pathlib.Path(__file__).resolve().parent
    dirs=[root/x for x in sys.argv[1:]]
    reports=[replay(d) for d in dirs]
    r={"utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"reports":reports}
    (root/"final-live-replay-report.json").write_text(json.dumps(r,indent=2))
    for x in reports:print(json.dumps({k:v for k,v in x.items() if k!="receipts"},indent=2))
    print("TOTAL",sum(x["receipt_count"] for x in reports),"new unique receipt cases;",sum(x["payment_cases"] for x in reports),"matched payments;",sum(x["raw_responses"] for x in reports),"raw responses")
