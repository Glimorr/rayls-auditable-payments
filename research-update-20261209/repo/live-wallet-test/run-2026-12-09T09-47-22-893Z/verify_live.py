import json,pathlib,hashlib,collections,csv,decimal
p=pathlib.Path(__file__).resolve().parent
m=json.loads((p/'fresh-manifest.json').read_text())
assert all(hashlib.sha256((p/k).read_bytes()).hexdigest()==v['sha256'] for k,v in m.items())
A='0x61fbc74bf2e573f1be03bbda4da8d3efbe7fcd3d'; B='0x2a1207ba2f1958b431fbc6ab22135585606b6fa0'
cases={'public-control':17,'shielded-17-1':17,'shielded-31':31,'shielded-17-2':17,'shield-a':decimal.Decimal('1194.5'),'unshield-a':11}
rows=[]
for name,amount in cases.items():
 t=json.loads((p/(name+'-tx.json')).read_text());l=json.loads((p/(name+'-logs.json')).read_text())['items']; inp=t['raw_input'][2:].lower(); fields=[q for e in l for q in (e.get('decoded') or {}).get('parameters',[])]; names=collections.Counter((e.get('decoded') or {}).get('method_call','').split('(')[0] for e in l); vals=[str(q['value']).lower() for q in fields]; notes=[q for q in fields if q['name'] in ['ciphertextI','ciphertextII']]; fees=[q['value'] for e in l if (e.get('decoded') or {}).get('method_call','').startswith('FeeSettled(') for q in e['decoded']['parameters'] if q['name']=='amount']; n=int(decimal.Decimal(amount)*10**18)
 # A literal byte-pattern scan is a limited check, not a statistical inference or linkage test.
 row={'case':name,'known_amount_rls':str(amount),'hash':t['hash'],'block':t['block_number'],'timestamp':t['timestamp'],'status':t['status'],'outer_method':t['method'],'calldata_bytes':len(inp)//2,'sender_literal_in_input':A[2:] in inp,'recipient_literal_in_input':B[2:] in inp,'amount_32byte_literal_in_input':format(n,'064x') in inp,'sender_exact_decoded_log_value':A in vals,'recipient_exact_decoded_log_value':B in vals,'amount_exact_decoded_log_value':str(n) in vals,'nullifiers':names['Nullifier'],'commitments':names['Commitment'],'encrypted_notes':names['EncryptedNote'],'ciphertext_lengths':[(q['name'],(len(q['value'])-2)//2) for q in notes],'fee_settled_base_units':fees,'event_counts':dict(names)}
 rows.append(row)
print('integrity',len(m),'/',len(m));print(json.dumps(rows,indent=2));(p/'payment-comparison.json').write_text(json.dumps(rows,indent=2))
with (p/'payment-comparison.csv').open('w') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
print('unique successful own receipts',len({json.loads(x.read_text())['hash'] for x in p.glob('*-tx.json') if json.loads(x.read_text()).get('status')=='ok'}))

