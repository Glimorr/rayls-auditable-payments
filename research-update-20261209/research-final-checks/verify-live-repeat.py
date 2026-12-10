#!/usr/bin/env python3
"""Repeat trial verifier: owned-account public records only. Saves exact response bytes."""
import pathlib,sys,json,datetime,hashlib,urllib.request,decimal,concurrent.futures,re
root=pathlib.Path(__file__).resolve().parent
run=pathlib.Path(sys.argv[1]).resolve()
out=run/"verified-public-evidence";out.mkdir(exist_ok=False)
records=[];rpc="https://testnet-rpc.rayls.com/";api="https://testnet-explorer.rayls.com/api/v2/"
def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def get(name,url,payload=None):
    req=urllib.request.Request(url,data=json.dumps(payload).encode() if payload else None,headers={"Content-Type":"application/json","User-Agent":"Glimor-research-readonly/1.0"})
    start=utc()
    with urllib.request.urlopen(req,timeout=25) as res: raw=res.read()
    f=out/(name+".json");f.write_bytes(raw)
    records.append({"file":f.name,"url":url,"request":payload,"started_utc":start,"utc":utc(),"sha256":hashlib.sha256(raw).hexdigest()})
    return json.loads(raw)
def node(name,method,params):
    r=get(name,rpc,{"jsonrpc":"2.0","id":1,"method":method,"params":params});assert "error" not in r and r.get("result") is not None,r;return r["result"]
def explorer(name,path):return get(name,api+path)
def aligned(text,needle):
    s=text.lower().removeprefix("0x");n=needle.lower().removeprefix("0x")
    return any(s[i:i+len(n)]==n for i in range(0,len(s)-len(n)+1,2))
def hexnorm(x):return x.lower()
log=json.loads((run/"run-log.json").read_text());accounts=json.loads((run/"accounts.json").read_text());a,b=[accounts[x]["address"].lower() for x in ("C","D")]
pays=[x for x in log if x["event"]=="payment submitted"];shields=[x for x in log if x["event"]=="shield submitted"]
assert int(node("chain-id","eth_chainId",[]),16)==7295799
# Public transfer listing identifies funding and registry transactions without guessing hashes.
hashes={}
for id,addr in [("C",a),("D",b)]:
    listing=explorer(id+"-transfers","addresses/"+addr+"/token-transfers")
    assert listing.get("next_page_params") is None,"incomplete controlled-account transfer listing"
    for t in listing["items"]:
        h=t.get("transaction_hash")
        if h:hashes.setdefault(h,{"label":"account-lifecycle","source":"owned account token transfer list"})
for x in shields:hashes[x["hash"]]={"label":"shield","source":"wallet submission"}
# The first failed run logged a stale shield link. Exclude any duplicate shield hash, never relabel it as a payment.
for x in pays:
    if x["hash"] in {s["hash"] for s in shields}:continue
    hashes[x["hash"]]={"label":x["label"],"source":"wallet submission","amount":x["amount"],"mode":x["mode"]}
assert len(hashes)<=15,"unexpected number of transactions, stop"
results=[]
def check(item):
    h,m=item; tag=m["label"]+"-"+h[2:12]
    tx=node(tag+"-rpc-tx","eth_getTransactionByHash",[h]);rc=node(tag+"-rpc-receipt","eth_getTransactionReceipt",[h]);blk=node(tag+"-rpc-block","eth_getBlockByNumber",[rc["blockNumber"],False]);et=explorer(tag+"-explorer-tx","transactions/"+h);el=explorer(tag+"-explorer-logs","transactions/"+h+"/logs")
    assert tx["hash"]==rc["transactionHash"]==et["hash"]==h
    assert rc["status"]=="0x1" and et["status"]=="ok" and et["result"]=="success"
    assert int(rc["blockNumber"],16)==int(tx["blockNumber"],16)==et["block_number"] and tx["blockHash"]==rc["blockHash"]==blk["hash"] and h in blk["transactions"]
    assert tx["input"].lower()==et["raw_input"].lower() and tx["from"].lower()==et["from"]["hash"].lower() and tx["to"].lower()==et["to"]["hash"].lower()
    assert int(rc["gasUsed"],16)==int(et["gas_used"]) and int(tx["value"],16)==int(et["value"])
    assert el.get("next_page_params") is None
    rl=sorted((int(l["logIndex"],16),l["address"].lower(),tuple(x.lower() for x in l["topics"]),l["data"].lower(),l["blockHash"].lower()) for l in rc["logs"])
    xl=sorted((int(l["index"]),l["address"]["hash"].lower(),tuple(x.lower() for x in l["topics"] if x),l["data"].lower(),l["block_hash"].lower()) for l in el["items"])
    assert rl==xl and all(l["transactionHash"]==h and not l.get("removed",False) for l in rc["logs"])
    result={"hash":h,**m,"block":et["block_number"],"block_hash":blk["hash"],"utc":et["timestamp"],"logs":len(rl),"matched":True}
    if "mode" in m:
        needles=[a,b,format(int(m["amount"])*10**18,"064x")]
        raw=[x for l in rc["logs"] for x in l["topics"]+[l["data"]]]
        result["calldata"]=[aligned(tx["input"],n) for n in needles]
        result["raw_logs"]=[any(aligned(x,n) for x in raw) for n in needles]
        expected=[m["mode"]=="public"]*3
        assert result["calldata"]==result["raw_logs"]==expected,result
        if m["mode"]=="public":
            topic="0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
            transfer=[l for l in rc["logs"] if l["address"].lower()=="0x07e17e17e17e17e17e17e17e17e17e17e17e17ea" and len(l["topics"])==3 and l["topics"][0].lower()==topic and l["topics"][1][-40:].lower()==a[2:] and l["topics"][2][-40:].lower()==b[2:] and int(l["data"],16)==m["amount"]*10**18]
            assert len(transfer)==1;result["exact_public_transfer"]=True
    return result
try:
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        for r in pool.map(check,hashes.items()):
            results.append(r);print(json.dumps(r),flush=True)
    # Confirm recipient's own UI balance against predeclared transfer sequence; no fresh private balance queries.
    def balance(label):
        f=run/(label+".json")
        if not f.exists():return None
        text=json.loads(f.read_text())["text"];part=text.split("$RLS\n\nPays gas")[-1]
        m=re.search(r"Public\n([\d,.]+)\n\nShield\n\nShielded\n([\d,.]+)",part)
        return [str(decimal.Decimal(x.replace(",",""))) for x in m.groups()] if m else None
    balances={k:balance(k) for k in ["D-registered","public-23-recipient","shielded-23-a-recipient","shielded-41-recipient","shielded-23-b-recipient"]}
    report={"utc":utc(),"scope":"Fresh official RPC and explorer checks, same operator ecosystem. Separate account pair from original. Exact field scan only; no statistical anonymity inference.","accounts":accounts,"receipts":results,"matched_receipts":len(results),"matched_payment_cases":sum("mode" in r for r in results),"completed_ui":any(x["event"]=="complete" for x in log),"recipient_balances":balances}
    if report["completed_ui"]:
        assert report["matched_payment_cases"]==4
        assert all(v is not None for v in balances.values()),balances
        base=decimal.Decimal(balances["D-registered"][0]);priv=decimal.Decimal(balances["D-registered"][1])
        expected=[("public-23-recipient",23,0),("shielded-23-a-recipient",23,23),("shielded-41-recipient",23,64),("shielded-23-b-recipient",23,87)]
        assert all(decimal.Decimal(balances[k][0])==base+public and decimal.Decimal(balances[k][1])==priv+shielded for k,public,shielded in expected),balances
        report["recipient_reconciled"]=True
    (out/"verification-report.json").write_text(json.dumps(report,indent=2))
    print("SUMMARY",json.dumps({k:v for k,v in report.items() if k!="receipts"}))
finally:
    (out/"raw-manifest.json").write_text(json.dumps(sorted(records,key=lambda x:x["file"]),indent=2))
