#!/usr/bin/env python3
"""Read-only recording and receipt checker. No wallet, signing, transactions, or writes."""
import argparse, collections, concurrent.futures, csv, datetime, decimal, hashlib, json, pathlib, subprocess, sys
ROOT = pathlib.Path(__file__).resolve().parents[1]
LIVE = ROOT / 'live-wallet-test/run-2026-12-09T09-47-22-893Z'
API = 'https://testnet-explorer.rayls.com/api/v2/'
RPC = 'https://testnet-rpc.rayls.com/'
A='0x61fbc74bf2e573f1be03bbda4da8d3efbe7fcd3d'
B='0x2a1207ba2f1958b431fbc6ab22135585606b6fa0'
CASES={'public-control':'17','shielded-17-1':'17','shielded-31':'31','shielded-17-2':'17','shield-a':'1194.5','unshield-a':'11'}
def load(p): return json.loads(p.read_text())
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def require(ok,msg):
    if not ok: raise ValueError(msg)
def heading(s): print('\n'+'='*72+'\n'+s+'\n'+'='*72)
def utc(): return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
def fetch(url,payload=None):
    args=['curl','-fsS','--max-time','20']
    if payload is not None: args+=['-H','Content-Type: application/json','--data-binary',json.dumps(payload)]
    return json.loads(subprocess.check_output(args+[url],stderr=subprocess.PIPE))
def normalize_logs(l,tx):
    require(l.get('next_page_params') is None,'incomplete log pagination')
    rows=l['items']
    require(len(rows)>0,'missing logs')
    require(all(x['transaction_hash'].lower()==tx['hash'].lower() and int(x['block_number'])==int(tx['block_number']) for x in rows),'log provenance mismatch')
    bh={x['block_hash'].lower() for x in rows}
    require(len(bh)==1 and len({x['index'] for x in rows})==len(rows),'ambiguous block hash or log index')
    return sorted([(int(x['index']),x['address']['hash'].lower(),tuple((y or '').lower() for y in x['topics'] if y),x['data'].lower(),x['block_hash'].lower()) for x in rows])
def stable(t,l):
    require(t['status']=='ok' and t['result']=='success','transaction did not succeed')
    return (t['hash'].lower(),int(t['block_number']),t['timestamp'],t['from']['hash'].lower(),t['to']['hash'].lower(),t['raw_input'].lower(),str(t['value']),str(t['gas_used']),normalize_logs(l,t))
def pair(name):
    return load(LIVE/(name+'-tx.json')),load(LIVE/(name+'-logs.json'))
def check_fresh(name):
    old,oldlog=pair(name); h=old['hash']; t=fetch(API+'transactions/'+h); l=fetch(API+'transactions/'+h+'/logs')
    require(stable(old,oldlog)==stable(t,l),'stable transaction/log fields differ')
    return t,l
def receipt_line(name,t,l):
    print(name.upper(), '|', 'SUCCESS', '| block',t['block_number'])
    print(t['hash']);print('UTC:',t['timestamp'],'| logs:',len(l['items']))
    print('Block hash:',normalize_logs(l,t)[0][-1])
def fields(name,t,l):
    inp=t['raw_input'][2:].lower(); p=[q for e in l['items'] for q in (e.get('decoded') or {}).get('parameters',[])]
    vals={str(q['value']).lower() for q in p}
    n=int(decimal.Decimal(CASES[name])*10**18)
    return [v[2:] in inp if v.startswith('0x') else format(n,'064x') in inp for v in (A,B,str(n))]+[v in vals for v in (A,B,str(n))]
def match_view(pairs):
    heading('MATCHED PAYMENT VISIBILITY | exact-field check')
    print('Known ground truth: same controlled account pair, test RLS.')
    print('CASE                 AMOUNT       CALLDATA A/B/N     LOGS A/B/N')
    for name in list(CASES)[:4]:
        t,l=pairs[name]; f=fields(name,t,l); expected=[name=='public-control']*6
        require(f==expected,'visibility outcome mismatch: '+name)
        flags=lambda v:' / '.join('YES' if q else 'NO ' for q in v)
        print(f'{name:20} {CASES[name]:>5} RLS     {flags(f[:3])}      {flags(f[3:])}')
    print('A=sender, B=recipient, N=amount. Not a general inference test.')
def mode_live(all_receipts=False):
    heading('FRESH EXPLORER RETRIEVAL | read-only HTTPS GET')
    print('Checked at',utc(),'| official explorer, not independent node RPC.')
    names=sorted(x.name[:-8] for x in LIVE.glob('*-tx.json')) if all_receipts else list(CASES)
    pairs={}
    # Three requests in flight at most; no retries on service denial.
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        for name,f in zip(names,[pool.submit(check_fresh,n) for n in names]):
            t,l=f.result();pairs[name]=(t,l);receipt_line(name,t,l)
    print('\nMATCHED',len(pairs),'/',len(names),'saved vs freshly retrieved stable records.')
    match_view(pairs)
def mode_archived():
    heading('SAVED EXPLORER EVIDENCE | offline recomputation')
    m=load(LIVE/'fresh-manifest.json')
    require(all(sha(LIVE/n)==v['sha256'] for n,v in m.items()),'saved receipt digest mismatch')
    pairs={name:pair(name) for name in CASES}
    for t,l in pairs.values():stable(t,l)
    print(len(m),'/',len(m),'receipt/log file hashes matched.')
    match_view(pairs)
def mode_boundary():
    heading('PAYMENT BOUNDARIES | saved explorer records')
    for name,amount,evt in [('shield-a','1194.5','Transfer'),('unshield-a','11','PartialWithdrawal')]:
        t,l=pair(name); n=str(int(decimal.Decimal(amount)*10**18)); matches=[]
        for e in l['items']:
            d=e.get('decoded') or {}
            if d.get('method_call','').split('(')[0]!=evt:continue
            v={q['name']:str(q['value']).lower() for q in d['parameters']}
            if n in (v.get('amount'),v.get('value')) and A in (v.get('from'),v.get('recipient')):
                matches.append(v)
        require(matches,'expected boundary event absent: '+name)
        receipt_line(name,t,l); print('Public event:',evt,'| amount:',amount,'test RLS')
        for v in matches:
            for k in ['from','to','recipient']:
                if k in v: print(k+':',v[k])
    print('Funding and withdrawal are visible; not a claim of full privacy.')
def mode_registry():
    heading('LOCAL REGISTRY AUTHORIZATION | saved test results')
    p=ROOT/'local-registry-test'; spec=load(p/'protocol.json'); total=0; runs=0
    for name,script in [('results.json','original-runner.txt'),('portable-repeat-results.json','test_registry_portable.cjs'),('public-clone-results.json','test_registry_portable.cjs')]:
        r=load(p/name);require(sha(p/'protocol.json')==r['protocol_sha256'],'protocol digest mismatch')
        require(sha(p/script)==r['script_sha256'],'runner digest mismatch')
        require(spec['created_utc']<=r['started'],'protocol recorded after test started')
        require(len(r['runs'])==spec['runs'],'run count mismatch')
        print(name,'| compiler',r['compiler'],'| chain',r['local_chain_id'])
        for v in r['runs']:
            count=sum(v['results'].get(k)==expected for k,expected in spec['expected'].items())
            require(count==len(spec['expected'])==v['passed']==v['total'],'registry outcome mismatch')
            print(' Deployment',v['run'],':',count,'/',v['total'])
            total+=count;runs+=1
        for k,v in r['bytecode'].items():
            require(v['full_match_after_immutable_mask'],'bytecode did not match')
            print(' ',k,v['compiled_bytes'],'bytes | immutable masks:',len(v['immutable_ranges']))
    print('TOTAL',total,'checks across',runs,'local deployments.')
    print('Synthetic field buffers; no live auditor membership/decryption.')
def mode_crypto():
    heading('LOCAL ESCROW MODEL | saved test results')
    p=ROOT/'research';spec=load(p/'local-escrow-protocol.json');r=load(p/'local-escrow-results.json')
    require(sha(p/'local-escrow-protocol.json')==r['protocol_sha256'],'protocol digest mismatch')
    require(sha(p/'test_local_escrow.py')==r['script_sha256'],'runner digest mismatch')
    require(spec['created_utc']<=r['started_utc'],'protocol chronology mismatch')
    rows=r['rows']; require(len(rows)==spec['runs']*spec['samples_per_run'],'sample count mismatch')
    require(len({(v['run'],v['sample']) for v in rows})==len(rows),'duplicate sample IDs')
    total=0
    for k,v in spec['expected'].items():
        n=sum(x[k]==v for x in rows);require(n==len(rows)==r['summary'][k],'crypto result mismatch: '+k)
        print(f'{k:35} {n:2}/{len(rows)}');total+=n
    print('TOTAL',total,'checks,',len(rows),'synthetic secrets;',spec['runs'],'sessions.')
    print('Local HKDF and serialization assumptions; not wallet interoperability.')
def mode_history():
    heading('HISTORICAL DIRECT VAULT SAMPLE | saved summary')
    with (ROOT/'research/historical-direct-vault-summary.csv').open() as f: rows=list(csv.DictReader(f))
    require(len(rows)==len({v['hash'] for v in rows}),'duplicate historical hashes')
    print('Unique transactions:',len(rows)); print('Period:',min(x['timestamp'] for x in rows)[:10],'to',max(x['timestamp'] for x in rows)[:10])
    for k,n in sorted(collections.Counter((x['method'],x['status'],x['calldata_bytes']) for x in rows).items()): print(*k,':',n)
    print('Not a census or labeled amounts. Direct-vault vs outer relay differs.')
def mode_integrity():
    heading('SAVED PACKAGE INTEGRITY | read-only SHA-256')
    m=load(ROOT/'SHA256SUMS.json'); bad=[n for n,v in m.items() if not (ROOT/n).is_file() or sha(ROOT/n)!=v]
    require(not bad,'hash mismatch: '+', '.join(bad));print(len(m),'/',len(m),'public package files matched.')
    print('Integrity is not independent chain authentication or timestamp proof.')
def rpc(method,params):
    allowed={'eth_chainId','eth_getTransactionByHash','eth_getTransactionReceipt','eth_getBlockByNumber','eth_blockNumber','eth_getCode','eth_getStorageAt','eth_call'}
    require(method in allowed,'method is not read-only')
    data=fetch(RPC,{'jsonrpc':'2.0','id':1,'method':method,'params':params})
    require('result' in data and data['result'] is not None,'RPC unavailable: '+str(data.get('error')))
    return data['result']
def node_pair(name):
    t,l=pair(name); h=t['hash']; x=rpc('eth_getTransactionByHash',[h]); y=rpc('eth_getTransactionReceipt',[h]); block=rpc('eth_getBlockByNumber',[hex(t['block_number']),False])
    want=normalize_logs(l,t); got=sorted([(int(z['logIndex'],16),z['address'].lower(),tuple(v.lower() for v in z['topics']),z['data'].lower(),z['blockHash'].lower()) for z in y['logs']])
    require(y['transactionHash'].lower()==h.lower() and x['hash'].lower()==h.lower() and int(y['status'],16)==1 and int(y['blockNumber'],16)==t['block_number'] and y['blockHash'].lower()==block['hash'].lower() and x['blockHash'].lower()==y['blockHash'].lower() and x['input'].lower()==t['raw_input'].lower() and x['from'].lower()==t['from']['hash'].lower() and x['to'].lower()==t['to']['hash'].lower() and int(y['gasUsed'],16)==int(t['gas_used']) and int(x['value'],16)==int(t['value']) and got==want,'node/explorer mismatch: '+name)
    require(h.lower() in [z.lower() for z in block['transactions']],'block inclusion missing')
    return t,y
def mode_rpc(all_receipts=False):
    heading('OFFICIAL NODE RPC | read-only methods only')
    require(int(rpc('eth_chainId',[]),16)==7295799,'unexpected chain')
    print('Chain ID: 7295799 | UTC:',utc())
    names=sorted(x.name[:-8] for x in LIVE.glob('*-tx.json')) if all_receipts else list(CASES)[:4]
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        for name,f in zip(names,[pool.submit(node_pair,n) for n in names]):
            t,y=f.result();print(name,'| block',t['block_number'],'| MATCH')
            print(t['hash'])
    print('MATCHED',len(names),'/',len(names),'node vs explorer records.')
    print('Receipt, block inclusion, calldata, addresses, gas and raw logs.')
    print('Official node and explorer; not multiple independent node operators.')
def mode_deployment(height=None):
    heading('LIVE NODE + VERIFIED SOURCE | fixed block')
    require(int(rpc('eth_chainId',[]),16)==7295799,'unexpected chain')
    block=hex(height) if height is not None else rpc('eth_blockNumber',[])
    bh=rpc('eth_getBlockByNumber',[block,False])['hash']
    print('Block:',int(block,16),'| chain 7295799');print(bh)
    proxy='0xA473291FFb33e2276F364fAE169f03c4406719e9'
    impl='0x2b42b07DB605Aea29Ef2768D249cE8d17c4267F4'
    slot='0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc'
    actual=rpc('eth_getStorageAt',[proxy,slot,block])
    require(actual[-40:].lower()==impl[2:].lower(),'implementation slot changed')
    print('ERC1967 proxy implementation slot matches:',impl)
    m=load(ROOT/'evidence/20261209T092950Z/source-manifest.json')
    for name,addr in [('registry-proxy.json',proxy),('registry-implementation.json',impl)]:
        raw=subprocess.check_output(['curl','-fsS','--max-time','20',m[name]['url']],stderr=subprocess.PIPE)
        d=json.loads(raw); live=rpc('eth_getCode',[addr,block])
        require(live.lower()==d['deployed_bytecode'].lower(),'runtime bytecode mismatch: '+name)
        print(name, '|', (len(live)-2)//2,'bytes | EXACT NODE/EXPLORER MATCH')
        print('  source response digest match:',hashlib.sha256(raw).hexdigest()==m[name]['sha256'])
        print('  runtime SHA256:',hashlib.sha256(bytes.fromhex(live[2:])).hexdigest())
    raw=rpc('eth_call',[{'to':proxy,'data':'0xc9edaba7'},block])[2:]
    off=int(raw[:64],16)*2; count=int(raw[off:off+64],16)
    require(count<=1000 and len(raw)>=off+64*(count+1),'invalid auditor array')
    accounts=['0x'+raw[off+64*(i+1)+24:off+64*(i+2)] for i in range(count)]
    active=0
    for addr in accounts:
        result=rpc('eth_call',[{'to':proxy,'data':'0x49b90557'+addr[2:].rjust(64,'0')},block])
        require(int(result,16) in (0,1),'invalid active flag')
        active+=int(result,16)
    require(rpc('eth_getBlockByNumber',[block,False])['hash']==bh,'block changed during check')
    print('Registry-listed auditor accounts:',count,'| active:',active)
    print('Public role status only; no identity or decrypted records inferred.')
def mode_registration():
    heading('REGISTRATION | saved decoded event evidence')
    for name in ('registration','registration-b'):
        t,l=pair(name); found=[]
        for e in l['items']:
            d=e.get('decoded') or {}
            if d.get('method_call','').startswith('UserRegistered('):
                vals={q['name']:q['value'] for q in d['parameters']}
                for k,n in [('pkView',1184),('mlKemAuditCt',1088),('aesAuditCt',92)]:
                    require(k in vals and (len(vals[k])-2)//2==n,'registration field mismatch: '+k)
                found.append(vals)
        require(len(found)==1,'registration event absent/ambiguous')
        receipt_line(name,t,l)
        print('View public key 1184 B | audit capsule 1088 B | envelope 92 B')
    print('Encrypted audit fields are public. No live decryption was performed.')
def mode_recipient():
    heading('RECIPIENT RECONCILIATION | saved wallet observations')
    rows=load(ROOT/'recording/recipient-observations.json')
    vals=[(decimal.Decimal(r['public_rls']),decimal.Decimal(r['shielded_rls'])) for r in rows]
    require(vals==[(decimal.Decimal('2389.0085'),0),(decimal.Decimal('2406.0085'),0),(decimal.Decimal('2406.0085'),17),(decimal.Decimal('2406.0085'),48),(decimal.Decimal('2406.0085'),65)],'balance sequence mismatch')
    for r in rows:
        require(sha(ROOT/r['screenshot'])==r['screenshot_sha256'],'screenshot digest mismatch')
        print(r['stage'],'|',r['at'][:19],'UTC')
        print('  Public:',r['public_rls'],'| Shielded:',r['shielded_rls'],'test RLS')
    print('Saved wallet observations, not fresh private balance queries.')
def mode_native():
    heading('NATIVE WALLET CRYPTO | saved offline experiment results')
    p=ROOT/'native-wallet-test';total=0;notes=0
    for pn,rn,sn,label in [('protocol.json','results.json','native_test.cjs','Node.js'),('browser-protocol.json','browser-results.json','browser_test.cjs','Offline Chromium')]:
        spec=load(p/pn);r=load(p/rn)
        require(sha(p/pn)==r['protocol_sha256'] and sha(p/sn)==r['runner_sha256'],'native test digest mismatch')
        require(r['wasm_sha256']==spec['wasm_sha256'] and r['bundle_sha256']==spec['bundle_sha256'],'native source digest mismatch')
        require(spec['created_utc']<=r['started'],'native protocol chronology mismatch')
        rows=r['rows'];require(len(rows)==spec['sessions']*spec['samples_per_session'] and len({(x['session'],x['sample']) for x in rows})==len(rows),'native sample count mismatch')
        print(label,'|',len(rows),'synthetic payment notes')
        for k in spec['expected']:
            n=sum(x['checks'].get(k) is True for x in rows)
            require(n==len(rows)==r['totals'][k],'native result mismatch: '+k)
            print(f'  {k:32} {n:2}/{len(rows)}');total+=n
        notes+=len(rows)
    print('TOTAL',total,'checks across',notes,'synthetic notes, two runtimes.')
    print('Native crypto component, not live auditor decryption or spend proof.')
def mode_raw():
    heading('SAVED RAW NODE RESPONSES | offline replay')
    p=ROOT/'evidence/rpc-raw/20261209T132828Z';m=load(p/'manifest.json')
    require(all(v=='PASS' for v in m['status'].values()),'raw collection did not pass')
    cache={}
    for r in m['records']:
        f=p/r['file'];require(sha(f)==r['sha256'],'raw response digest mismatch')
        req=r['request'];key=json.dumps([req['method'],req['params']],sort_keys=True);obj=load(f)
        require('result' in obj and obj['result'] is not None and not r['has_error'],'raw response error')
        if key in cache:require(cache[key]==obj['result'],'inconsistent repeated response')
        cache[key]=obj['result']
    def replay(method,params):return cache[json.dumps([method,params],sort_keys=True)]
    global rpc
    old=rpc;rpc=replay
    try:
        require(int(rpc('eth_chainId',[]),16)==7295799,'chain mismatch')
        for n in sorted(x.name[:-8] for x in LIVE.glob('*-tx.json')):
            t,y=node_pair(n);print(n,'| block',t['block_number'],'| MATCH')
        block=rpc('eth_blockNumber',[]);bh=rpc('eth_getBlockByNumber',[block,False])['hash']
        print('Registry snapshot block:',int(block,16),bh)
        proxy='0xA473291FFb33e2276F364fAE169f03c4406719e9';impl='0x2b42b07DB605Aea29Ef2768D249cE8d17c4267F4'
        slot='0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc'
        require(rpc('eth_getStorageAt',[proxy,slot,block])[-40:].lower()==impl[2:].lower(),'snapshot implementation mismatch')
        for addr,digest,size in [(proxy,'e827b69af8d452d9928fb04dfd803223d485cbe6cdae0a2c699c27d284d98f4f',170),(impl,'eae98b6ca2dffb223e26dfadeeebf4f6c59763aaf4f6aef0edfd77e11d054eee',15168)]:
            code=bytes.fromhex(rpc('eth_getCode',[addr,block])[2:]);require(len(code)==size and hashlib.sha256(code).hexdigest()==digest,'snapshot code mismatch')
        raw=rpc('eth_call',[{'to':proxy,'data':'0xc9edaba7'},block])[2:]
        off=int(raw[:64],16)*2;count=int(raw[off:off+64],16)
        accounts=[raw[off+64*(i+1)+24:off+64*(i+2)] for i in range(count)]
        active=sum(int(rpc('eth_call',[{'to':proxy,'data':'0x49b90557'+a.rjust(64,'0')},block]),16) for a in accounts)
        require(count==7 and active==4,'recorded role count mismatch')
        print('Saved registry role counts:',count,'listed,',active,'active')
    finally:rpc=old
    print(len(m['records']),'raw response hashes verified; 12 receipts replayed.')
    print('Offline replay, not a fresh network query.')
def mode_receipt(name, saved=False):
    require(name in CASES,'choose a known lifecycle case')
    heading('SAVED EXPLORER RECEIPT' if saved else 'FRESH EXPLORER RECEIPT | read-only')
    t,l=pair(name) if saved else check_fresh(name)
    stable(t,l);receipt_line(name,t,l)
    print('Known test amount:',CASES[name],'RLS')
    print('Outer sender:',t['from']['hash'])
    print('Outer target:',t['to']['hash'])
    print('Outer calldata:',(len(t['raw_input'])-2)//2,'bytes')
    names=[(e.get('decoded') or {}).get('method_call','Unknown').split('(')[0] for e in l['items']]
    print('Event counts:',dict(collections.Counter(names)))
    if name in list(CASES)[:4]:
        f=fields(name,t,l);require(f==[name=='public-control']*6,'unexpected fields')
        print('Exact sender / recipient / amount in calldata:',*['YES' if x else 'NO' for x in f[:3]])
        print('Exact sender / recipient / amount in decoded logs:',*['YES' if x else 'NO' for x in f[3:]])
    print('Explorer:',API.replace('/api/v2/','/tx/')+t['hash'])
    print('Saved evidence only.' if saved else 'Fresh retrieval matched saved stable fields.')
    print('Outer relayer metadata is public. Exact-field check is not a general inference test.')
def mode_selftest():
    heading('CHECKER SENSITIVITY | in-memory fixtures only')
    import copy
    t,l=pair('public-control'); original=stable(t,l)
    bad=copy.deepcopy(l);bad['items'][0]['data']='0x00'
    require(stable(t,bad)!=original,'altered log missed')
    bad=copy.deepcopy(t);bad['raw_input']='0x00'
    require(stable(bad,l)!=original,'altered calldata missed')
    bad=copy.deepcopy(l);bad['next_page_params']={'index':1}
    try: stable(t,bad)
    except ValueError: pass
    else: raise ValueError('truncated logs missed')
    bad=copy.deepcopy(l);bad['items'][0]['transaction_hash']='0x'+'00'*32
    try: stable(t,bad)
    except ValueError: pass
    else: raise ValueError('wrong transaction binding missed')
    print('4/4 checker sensitivity cases passed. No evidence files changed.')
    print('These are verifier tests, not protocol attack resistance.')
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--block',type=int,help='fixed block height for deployment checks')
    p.add_argument('--case',choices=list(CASES),default='public-control')
    p.add_argument('mode',choices=['live','live-all','archived','boundary','registry','crypto','history','integrity','rpc','rpc-all','deployment','registration','recipient','native','raw','receipt','saved-receipt','selftest','summary'])
    args=p.parse_args()
    actions={'live':lambda:mode_live(False),'live-all':lambda:mode_live(True),'archived':mode_archived,'boundary':mode_boundary,'registry':mode_registry,'crypto':mode_crypto,'history':mode_history,'integrity':mode_integrity,'rpc':mode_rpc,'rpc-all':lambda:mode_rpc(True),'deployment':lambda:mode_deployment(args.block),'registration':mode_registration,'recipient':mode_recipient,'native':mode_native,'raw':mode_raw,'receipt':lambda:mode_receipt(args.case),'saved-receipt':lambda:mode_receipt(args.case,True),'selftest':mode_selftest}
    try:
        if args.mode=='summary':
            for f in (mode_archived,mode_boundary,mode_registration,mode_recipient,mode_registry,mode_crypto,mode_native,mode_raw,mode_history,mode_integrity,mode_selftest): f()
        else: actions[args.mode]()
        print('\nPASS |',args.mode.upper(),'|',utc())
    except (ValueError,KeyError,OSError,subprocess.SubprocessError) as e:
        print('\nNOT VERIFIED |',args.mode.upper(), '|',str(e)[:300],file=sys.stderr)
        return 1
    return 0
if __name__=='__main__':sys.exit(main())

