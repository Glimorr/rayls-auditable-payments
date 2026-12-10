const fs0=require('fs'), path0=require('path');
const src=fs0.readFileSync(path0.join(__dirname,'test_registry_portable.cjs'),'utf8');
const prefix=src.split('async function main(){')[0];
// Same pinned compiler and explorer sources; this new runner has its own assertions.
eval(prefix+`
const protocol=JSON.parse(fs.readFileSync(path.join(__dirname,'integration-protocol.json')));
const nativeProtocol=JSON.parse(fs.readFileSync('../../native-repeat/protocol.json'));
const wb=fs.readFileSync('../../native-repeat/wallet-bundle.js'), wasm=fs.readFileSync('../../native-repeat/crypto.wasm');
if(sha(wb)!==nativeProtocol.bundle_sha256 || sha(wasm)!==nativeProtocol.wasm_sha256)throw Error('native artifact mismatch');
const text=wb.toString(), marker=text.indexOf('globalThis.Go=class'), begin=text.lastIndexOf('(()=>{let e=()=>{let e=Error(',marker), end=text.indexOf('var zJ=',marker);
if(begin<0||end<0)throw Error('runtime extraction failed');
eval(text.slice(begin,end));
const go=new globalThis.Go(), rows=[], started=new Date().toISOString();
const check=(deployment,subject,name,pass)=>{rows.push({deployment,subject,name,pass:!!pass}); if(!pass)console.error('FAIL',deployment,subject,name);};
const ok=x=>{if(!x||x.error)throw Error(x?.error||'empty');return x;};
const equal=(a,b)=>Buffer.from(a).equals(Buffer.from(b));
const rejects=f=>{try{return !!f()?.error;}catch{return true;}};
const b32=n=>new Uint8Array(Buffer.from(n.toString(16).padStart(64,'0'),'hex'));
const bytes=ethers.getBytes;
const mutate=x=>{let v=new Uint8Array(x);v[0]^=1;return v;};
const escrow=(pk,sk)=>{let x=ok(api.encryptViewKeyForAuditor(pk,sk));return [x.mlKemAuditCt||x.capsule,x.aesAuditCt||x.encNote];};
let api;
(async()=>{
 const {instance}=await WebAssembly.instantiate(wasm,go.importObject);go.run(instance).catch(e=>console.error('WASM exit',e.message));api=globalThis.enygmaCrypto;if(!api)throw Error('native API missing');
 const derive=()=>ok(api.deriveKeys(new Uint8Array(crypto.randomBytes(32))));
 const provider=new ethers.BrowserProvider(hre.network.provider);
 const keys=Array.from({length:protocol.deployments},derive);
 const outsider=derive();
 const out=[];
 for(let j=0;j<protocol.deployments;j++){
  const dep=j+1, master=keys[j], other=keys[(j+1)%keys.length], invite=derive();
  const [owner,first,second,observer,userA,userB]=await Promise.all(Array.from({length:6},(_,i)=>provider.getSigner(i)));
  const [oa,fa,sa,ba,ua,ub]=await Promise.all([owner,first,second,observer,userA,userB].map(x=>x.getAddress()));
  check(dep,'registry','bytecode_match',bytecode.registry.full_match_after_immutable_mask&&bytecode.proxy.full_match_after_immutable_mask);
  const impl=await new ethers.ContractFactory(I.abi,'0x'+I.evm.bytecode.object,owner).deploy(ethers.ZeroAddress,ethers.ZeroAddress);await impl.waitForDeployment();
  const proxy=await new ethers.ContractFactory(P.abi,'0x'+P.evm.bytecode.object,owner).deploy(await impl.getAddress(),iface.encodeFunctionData('initialize',[master.viewPk,fa]));await proxy.waitForDeployment();
  const c=new ethers.Contract(await proxy.getAddress(),I.abi,owner), mine=async t=>(await (await t).wait()).status===1;
  check(dep,'registry','initial_auditor_active',await c.isAuditor(fa));
  check(dep,'registry','outsider_not_auditor',!(await c.isAuditor(ba)));
  const inv=await mine(c.connect(first).addAuditor(sa));
  check(dep,'registry','authorized_invite_pending',inv&&!(await c.isAuditor(sa))&&(await c.getAuditorAccounts()).includes(sa));
  const pkOK=await mine(c.connect(second).setPersonalKey(invite.viewPk));
  const pending=await c.getAuditorEntry(sa);check(dep,'registry','pending_personal_key_recorded',pkOK&&equal(bytes(pending[1]),invite.viewPk));
  const [hc,he]=escrow(invite.viewPk,master.viewSk);
  let reason='NO_REVERT';try{await c.connect(observer).giveAuditorKey.staticCall(sa,hc,he);}catch(e){let d=e.data||e.info?.error?.data?.data||e.info?.error?.data;if(typeof d==='object')d=d.data;try{reason=iface.parseError(d)?.name||'UNKNOWN';}catch{reason='UNKNOWN';}}
  check(dep,'registry','unauthorized_handover_rejected',reason==='NotAuditor');
  const handover=await mine(c.connect(first).giveAuditorKey(sa,hc,he));
  const entry=await c.connect(observer).getAuditorEntry(sa);
  check(dep,'registry','authorized_handover_active',handover&&await c.isAuditor(sa)&&entry[0]);
  const shared=ok(api.auditorDecryptViewKey(invite.viewSk,bytes(entry[2]),bytes(entry[3]))).viewKeySeed;
  check(dep,'registry','recovered_deployment_key_matches',equal(shared,master.viewSk));
  for(let i=0;i<2;i++){
   const subject='account-'+(i+1), signer=[userA,userB][i], address=[ua,ub][i], person=derive();
   const [ac,ae]=escrow(master.viewPk,person.viewSk);
   const spend=BigInt(ethers.hexlify(person.spendPk)); // actual native key representation, no substitutes
   const reg=await mine(c.connect(signer).register(spend,person.viewPk,ac,ae,'audit'+dep+'u'+i));
   check(dep,subject,'registered',reg&&await c.isRegistered(address));
   const ct=await c.connect(observer).getAuditCiphertexts(address), cap=bytes(ct[0]), env=bytes(ct[1]);
   check(dep,subject,'public_registry_ciphertext_matches',equal(cap,ac)&&equal(env,ae));
   const r1=ok(api.auditorDecryptViewKey(master.viewSk,cap,env)).viewKeySeed,r2=ok(api.auditorDecryptViewKey(shared,cap,env)).viewKeySeed;
   check(dep,subject,'initial_auditor_recovered_view_key',equal(r1,person.viewSk));
   check(dep,subject,'second_auditor_recovered_view_key',equal(r2,person.viewSk));
   check(dep,subject,'outsider_escrow_rejected',rejects(()=>api.auditorDecryptViewKey(outsider.viewSk,cap,env)));
   check(dep,subject,'wrong_deployment_escrow_rejected',rejects(()=>api.auditorDecryptViewKey(other.viewSk,cap,env)));
   for(const amount of protocol.amounts){
    const tag=subject+'-'+amount, token=b32(1n), value=b32(BigInt(amount)*10n**18n), note=ok(api.encryptNote(person.viewPk,token,value));
    const match=n=>equal(n.amount,value)&&equal(n.tokenId,token)&&equal(n.salt,note.salt);
    const ownerNote=ok(api.decryptNote(person.viewSk,note.capsule,note.encNote));
    const n1=ok(api.decryptNote(r1,note.capsule,note.encNote)),n2=ok(api.decryptNote(r2,note.capsule,note.encNote));
    check(dep,tag,'recipient_note_matches',match(ownerNote));
    check(dep,tag,'initial_auditor_note_matches',match(n1));
    check(dep,tag,'second_auditor_note_matches',match(n2));
    check(dep,tag,'outsider_note_rejected',rejects(()=>api.decryptNote(outsider.viewSk,note.capsule,note.encNote)));
    check(dep,tag,'tampered_note_rejected',rejects(()=>api.decryptNote(r2,note.capsule,mutate(note.encNote))));
    const c1=ok(api.noteCommitment(person.spendPk,note.salt,value,token)).commitment,c2=ok(api.noteCommitment(person.spendPk,n2.salt,n2.amount,n2.tokenId)).commitment;
    check(dep,tag,'recomputed_commitment_matches',equal(c1,c2));
   }
  }
  out.push({deployment:dep,registry:await proxy.getAddress(),implementation:await impl.getAddress(),local_chain:'31337'});
  console.log('DEPLOYMENT',dep,rows.filter(r=>r.deployment===dep&&r.pass).length,'/',rows.filter(r=>r.deployment===dep).length);
 }
 const totals=Object.fromEntries(protocol.expected.map(k=>[k,{passed:rows.filter(r=>r.name===k&&r.pass).length,total:rows.filter(r=>r.name===k).length}]));
 const expectedCount=protocol.deployments*(8+protocol.accountsPerDeployment*6+protocol.accountsPerDeployment*protocol.notesPerAccount*6);
 const result={started,finished:new Date().toISOString(),node:process.version,chain_id:(await provider.getNetwork()).chainId.toString(),compiler:solc.version(),protocol_sha256:sha(fs.readFileSync(path.join(__dirname,'integration-protocol.json'))),runner_sha256:sha(fs.readFileSync(path.join(__dirname,'integration.cjs'))),wasm_sha256:sha(wasm),bundle_sha256:sha(wb),bytecode,deployments:out,rows,totals,passed:rows.filter(r=>r.pass).length,total:rows.length,expectedCount,scope:protocol.scope};
 fs.writeFileSync(path.join(__dirname,'integration-results.json'),JSON.stringify(result,null,2),{flag:'wx'});
 console.log('TOTAL',result.passed,'/',result.total,'EXPECTED',expectedCount,JSON.stringify(totals));
 process.exit(rows.length===expectedCount&&rows.every(r=>r.pass)&&Object.values(totals).every(x=>x.total>0)?0:1);
})().catch(e=>{console.error(e.stack||e);process.exit(1);});
`);
