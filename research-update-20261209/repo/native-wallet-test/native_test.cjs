const fs=require('fs'), crypto=require('crypto'), path=require('path');
const d=__dirname, spec=JSON.parse(fs.readFileSync(path.join(d,'protocol.json')));
const hash=b=>crypto.createHash('sha256').update(b).digest('hex');
const b=fs.readFileSync(process.env.BUNDLE_PATH||path.join(d,'../evidence/20261209T092247Z/wallet-bundle.js'));
const w=fs.readFileSync(process.env.WASM_PATH||path.join(d,'crypto.wasm'));
if(hash(b)!==spec.bundle_sha256||hash(w)!==spec.wasm_sha256)throw Error('Artifact hash mismatch');
const s=b.toString(), marker=s.indexOf('globalThis.Go=class'), a=s.lastIndexOf('(()=>{let e=()=>{let e=Error(',marker), z=s.indexOf('var zJ=',marker);
if(a<0||z<0)throw Error('Go runtime not located');
const runtime=s.slice(a,z); eval(runtime);
const go=new globalThis.Go();
const ok=x=>{if(!x||x.error)throw Error(x?.error||'empty');return x};
const eq=(a,b)=>Buffer.from(a).equals(Buffer.from(b));
const mutate=x=>{let y=new Uint8Array(x);y[0]^=1;return y};
const rejects=f=>{try{return !!f()?.error}catch{return true}};
const u=n=>new Uint8Array(Buffer.from(n.toString(16).padStart(64,'0'),'hex'));
const started=new Date().toISOString();
(async()=>{
 const {instance}=await WebAssembly.instantiate(w,go.importObject);go.run(instance).catch(e=>console.error('WASM runtime exit:',e.message));
 const api=globalThis.enygmaCrypto;if(!api)throw Error('native API missing');
 const derive=()=>ok(api.deriveKeys(new Uint8Array(crypto.randomBytes(32))));
 const rows=[];
 for(let session=1;session<=spec.sessions;session++){
   const auditor=derive(), outsider=derive();
   for(let i=0;i<spec.samples_per_session;i++){
     const recipient=derive(), amount=BigInt(Math.round(Number(spec.amounts[i])*100))*10n**16n, token=BigInt(spec.token_ids[i%2]);
     const cap=ok(api.encryptViewKeyForAuditor(auditor.viewPk,recipient.viewSk));
     const ac=cap.mlKemAuditCt||cap.capsule, ae=cap.aesAuditCt||cap.encNote;
     if(!ac||!ae)throw Error('unknown audit return fields '+Object.keys(cap).join(','));
     const recovered=ok(api.auditorDecryptViewKey(auditor.viewSk,ac,ae)).viewKeySeed;
     const note=ok(api.encryptNote(recipient.viewPk,u(token),u(amount)));
     const nr=ok(api.decryptNote(recipient.viewSk,note.capsule,note.encNote));
     const na=ok(api.decryptNote(recovered,note.capsule,note.encNote));
     const match=n=>eq(n.amount,u(amount))&&eq(n.tokenId,u(token))&&eq(n.salt,note.salt);
     const c1=ok(api.noteCommitment(recipient.spendPk,note.salt,u(amount),u(token))).commitment;
     const c2=ok(api.noteCommitment(recipient.spendPk,na.salt,na.amount,na.tokenId)).commitment;
     const checks={audit_seed_matches:eq(recovered,recipient.viewSk),recipient_note_matches:match(nr),auditor_note_matches:match(na),outsider_escrow_rejected:rejects(()=>api.auditorDecryptViewKey(outsider.viewSk,ac,ae)),outsider_note_rejected:rejects(()=>api.decryptNote(outsider.viewSk,note.capsule,note.encNote)),tampered_escrow_rejected:rejects(()=>api.auditorDecryptViewKey(auditor.viewSk,ac,mutate(ae))),tampered_note_rejected:rejects(()=>api.decryptNote(recipient.viewSk,note.capsule,mutate(note.encNote))),commitment_matches:eq(c1,c2),audit_lengths_match:ac.length===1088&&ae.length===92,note_lengths_match:note.capsule.length===1088&&note.encNote.length===108};
     rows.push({session,sample:i+1,amount:spec.amounts[i],synthetic_token_id:String(token),checks,observed_lengths:[ac.length,ae.length,note.capsule.length,note.encNote.length]});
   }
 }
 const totals=Object.fromEntries(spec.expected.map(k=>[k,rows.filter(r=>r.checks[k]===true).length]));
 const result={started,ended:new Date().toISOString(),node:process.version,wasm_sha256:hash(w),bundle_sha256:hash(b),protocol_sha256:hash(fs.readFileSync(path.join(d,'protocol.json'))),runner_sha256:hash(fs.readFileSync(__filename)),runtime_sha256:hash(runtime),rows,totals,scope:spec.scope};
 fs.writeFileSync(path.join(d,'results.json'),JSON.stringify(result,null,2),{flag:'wx'});
 console.log('Native WASM',result.wasm_sha256,'samples',rows.length,'totals',totals,'lengths',rows[0].observed_lengths);
 if(Object.values(totals).some(n=>n!==rows.length))process.exitCode=1;
 process.exit(process.exitCode||0)
})().catch(e=>{console.error(e.message);process.exit(1)});
