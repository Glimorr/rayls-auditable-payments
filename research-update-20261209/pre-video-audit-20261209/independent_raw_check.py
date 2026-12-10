"""Independent raw-RPC-only replay. No network or writes to source checkout.
Falsifiers: any hash mismatch, missing transaction/block, failed receipt, or
literal presence/absence mismatch relative to prepayment amendment.
Raw log scan checks topics and data, not explorer decoding.
"""
import csv, json, hashlib, pathlib, datetime, sys
from decimal import Decimal
root=pathlib.Path(__file__).parent/'repo'
d=next((root/'evidence/rpc-raw').glob('*/manifest.json')).parent
m=json.loads((d/'manifest.json').read_text())
assert len(m['records'])==52
records={}
for x in m['records']:
    b=(d/x['file']).read_bytes()
    assert hashlib.sha256(b).hexdigest()==x['sha256'], x['file']
    j=json.loads(b); assert 'error' not in j and 'result' in j
    if x["request"]["method"] not in ("eth_chainId","eth_getTransactionByHash","eth_getTransactionReceipt","eth_getBlockByNumber"): continue
    k=(x['request']['method'], tuple(x['request']['params']))
    if k in records: assert records[k]==j["result"], k
    records[k]=j['result']
assert int(records['eth_chainId',()],16)==7295799
run=next((root/'live-wallet-test').glob('run-*'))
amend=json.loads((run/'protocol-amendment.json').read_text())
A,B=(amend[k].lower()[2:] for k in ('A','B'))
pairs=list(csv.DictReader((run/'payment-comparison.csv').open()))
txs={k[1][0]:v for k,v in records.items() if k[0]=='eth_getTransactionByHash'}
receipts={k[1][0]:v for k,v in records.items() if k[0]=='eth_getTransactionReceipt'}
blocks={int(k[1][0],16):v for k,v in records.items() if k[0]=='eth_getBlockByNumber'}
assert len(txs)==len(receipts)==12 and txs.keys()==receipts.keys()
for h,t in txs.items():
    r=receipts[h]; n=int(r['blockNumber'],16); blk=blocks[n]
    assert t['hash']==r['transactionHash']==h and r['status']=='0x1'
    assert t['blockHash']==r['blockHash']==blk['hash']
    assert int(t['blockNumber'],16)==n and h in blk['transactions']
    assert t['from'].lower()==r['from'].lower() and t['to'].lower()==r['to'].lower()
    assert all(l['transactionHash']==h and l['blockHash']==blk['hash'] and not l.get('removed',False) for l in r['logs'])
print('12 unique successful receipts, block membership and log provenance verified.')
def fields(hexstrings,amount):
    v=f'{int(Decimal(amount)*10**18):064x}'
    return [any(x in h.removeprefix('0x').lower() for h in hexstrings) for x in (A,B,v)]
out=[]
for row in pairs[:4]:
    h=row['hash']; t=txs[h]; r=receipts[h]
    raw=[v for l in r['logs'] for v in l['topics']+[l['data']]]
    a=fields([t['input']],row['known_amount_rls']); b=fields(raw,row['known_amount_rls'])
    expected=[row['case']=='public-control']*3
    assert a==b==expected,(row['case'],a,b)
    out.append({'case':row['case'],'tx':h,'amount':row['known_amount_rls'],'calldata':a,'raw_log_topics_data':b})
    print(row['case'], 'calldata', a, 'raw logs', b)
# Positive control: exact standard Transfer event from A to B of 17 RLS.
transfer='0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef'
control=receipts[pairs[0]['hash']]
matches=[l for l in control['logs'] if len(l['topics'])==3 and l['topics'][0].lower()==transfer and l['topics'][1][-40:].lower()==A and l['topics'][2][-40:].lower()==B and int(l['data'],16)==17*10**18 and l['address'].lower()=='0x07e17e17e17e17e17e17e17e17e17e17e17e17ea']
assert len(matches)==1
print('Exact RLS Transfer positive control verified; 1 matched event.')
# Scan sensitivity on constructed in-memory fixtures, never modify evidence.
assert fields(['0x'+A+B+f'{17*10**18:064x}'],'17')==[True]*3
assert fields(['0x'+'00'*96],'17')==[False]*3
print('Two raw-scan fixtures passed. Not protocol resistance.')
print(json.dumps({'source_commit':'5d873893e043b515d8cc0471e83374029befe6ca','utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'unique_receipts':len(txs),'raw_response_hashes':len(m['records']),'cases':out,'erc20_control_events':len(matches),'scope':'Saved RPC raw replay; independent script, same host; no fresh chain calls or inference guarantee.'},indent=2))
