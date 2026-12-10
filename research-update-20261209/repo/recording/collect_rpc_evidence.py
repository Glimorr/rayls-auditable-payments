#!/usr/bin/env python3
"""Explicit evidence collection (writes a NEW directory); never use for recording."""
import pathlib, json, hashlib, datetime, threading, subprocess, sys
sys.dont_write_bytecode=True
import verify_read_only as v
root=v.ROOT
stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
out=root/'evidence'/'rpc-raw'/stamp
out.mkdir(parents=True,exist_ok=False)
lock=threading.Lock(); records=[]
def capture(url,payload=None):
    if payload is None: return original(url,payload)
    method=payload['method']
    if method not in {'eth_chainId','eth_getTransactionByHash','eth_getTransactionReceipt','eth_getBlockByNumber','eth_blockNumber','eth_getCode','eth_getStorageAt','eth_call'}: raise ValueError('non-read method')
    start=v.utc()
    raw=subprocess.check_output(['curl','-fsS','--max-time','20','-H','Content-Type: application/json','--data-binary',json.dumps(payload),url],stderr=subprocess.PIPE)
    obj=json.loads(raw)
    with lock:
        i=len(records)+1
        n=f'{i:03d}-{method}.json'
        (out/n).write_bytes(raw)
        records.append({'file':n,'endpoint':url,'request':payload,'started_utc':start,'retrieved_utc':v.utc(),'sha256':hashlib.sha256(raw).hexdigest(),'has_error':'error' in obj})
    return obj
original=v.fetch;v.fetch=capture
status={}
for name,fn in [('receipts',lambda:v.mode_rpc(True)),('registry',v.mode_deployment)]:
    try:fn();status[name]='PASS'
    except Exception as e:status[name]='UNVERIFIED: '+str(e)
(out/'manifest.json').write_text(json.dumps({'scope':'Official node read-only JSON-RPC. Exact response bodies, public records only. Not independent node operators.','records':records,'status':status},indent=2))
print('ARCHIVE',out,'responses',len(records),'status',status)
if any(s!='PASS' for s in status.values()): sys.exit(1)

