const fs=require('fs'),crypto=require('crypto'),path=require('path');
const root=__dirname, base=path.join(root,'../pre-video-audit-20261209/native-repeat'), spec=JSON.parse(fs.readFileSync(path.join(root,'spend-proof-fixture-protocol.json')));
const bytes=n=>new Uint8Array(Buffer.from(n.toString(16).padStart(64,'0'),'hex'));
const hex=x=>'0x'+Buffer.from(x).toString('hex'),big=x=>BigInt(hex(x)),eq=(a,b)=>Buffer.from(a).equals(Buffer.from(b)),sha=x=>crypto.createHash('sha256').update(x).digest('hex');
const ok=x=>{if(!x||x.error)throw Error(x?.error||'empty');return x};
const artifact=(name,expected)=>{const x=fs.readFileSync(name);if(sha(x)!==expected)throw Error('Hash mismatch '+name);return x;};
const np=JSON.parse(fs.readFileSync(path.join(base,'protocol.json'))), bundle=artifact(path.join(base,'wallet-bundle.js'),np.bundle_sha256).toString(), cw=artifact(path.join(base,'crypto.wasm'),np.wasm_sha256), pw=artifact(path.join(root,'proof-assets/prover.wasm'),spec.artifacts.prover), pk=artifact(path.join(root,'proof-assets/Transfer2in.pk'),spec.artifacts.provingKey);
const marker=bundle.indexOf('globalThis.Go=class'), start=bundle.lastIndexOf('(()=>{let e=()=>{let e=Error(',marker), end=bundle.indexOf('var zJ=',marker);if(start<0||end<0)throw Error('runtime extraction');eval(bundle.slice(start,end));
const rows=[], started=new Date().toISOString();
async function boot(w){let g=new globalThis.Go(),{instance}=await WebAssembly.instantiate(w,g.importObject);g.run(instance).catch(e=>console.error('Go exit',e.message));}
async function main(){
 await boot(cw);await boot(pw);const api=globalThis.enygmaCrypto,prover=globalThis.enygmaProver;if(!api||!prover)throw Error('native exports absent');
 ok(prover.loadProver('Transfer2in',new Uint8Array(pk),spec.artifacts.provingKey));
 const deps=process.env.REGISTRY_DEPS;if(!deps)throw Error('REGISTRY_DEPS missing');process.env.HARDHAT_CONFIG=path.join(root,'hardhat.config.cjs');process.env.HARDHAT_EXPERIMENTAL_ALLOW_NON_LOCAL_INSTALLATION='true';const hre=require(deps+'/hardhat'),{ethers}=require(deps+'/ethers');
 const provider=new ethers.BrowserProvider(hre.network.provider),v=JSON.parse(fs.readFileSync(path.join(root,'proof-assets/verifier-source.json'))),address=spec.artifacts.verifier;
 const raw=JSON.parse(fs.readFileSync(path.join(root,'proof-assets/verifier-rpc-code.json'))).result;if(!raw||raw.toLowerCase()!==v.deployed_bytecode.toLowerCase())throw Error('verifier code mismatch');
 await hre.network.provider.send('hardhat_setCode',[address,raw]);const verifier=new ethers.Contract(address,v.abi,provider);if(await verifier.circuit()!=='Transfer2in')throw Error('verifier circuit mismatch');
 const derive=()=>ok(api.deriveKeys(new Uint8Array(crypto.randomBytes(32))));
 const report={started,scope:spec.scope,chain:(await provider.getNetwork()).chainId.toString(),node:process.version,verifier_runtime_sha256:sha(Buffer.from(raw.slice(2),'hex')),rows};
 const save=()=>fs.writeFileSync(path.join(root,'spend-proof-fixture-results.json'),JSON.stringify(report,null,2));
 for(let session=1;session<=spec.sessions;session++){
  const owner=derive(),recipient=derive(),auditor=derive(),other=derive(),token=bytes(1n);
  const env=ok(api.encryptViewKeyForAuditor(auditor.viewPk,owner.viewSk)),recovered=ok(api.auditorDecryptViewKey(auditor.viewSk,env.mlKemAuditCt||env.capsule,env.aesAuditCt||env.encNote)).viewKeySeed;
  const notes=[19n,31n].map(value=>{const note=ok(api.encryptNote(owner.viewPk,token,bytes(value)));return {...note,value,commitment:ok(api.noteCommitment(owner.spendPk,note.salt,bytes(value),token)).commitment};});
  const recoveredNotes=notes.map(n=>ok(api.decryptNote(recovered,n.capsule,n.encNote)));
  const read=eq(recovered,owner.viewSk)&&recoveredNotes.every((n,i)=>big(n.amount)===notes[i].value&&eq(n.salt,notes[i].salt)&&eq(n.tokenId,token));
  const leaves=notes.map(n=>n.commitment),paths=notes.map((n,i)=>ok(api.merklePath(leaves,i,16)));if(!eq(paths[0].root,paths[1].root))throw Error('roots differ');
  const rootValue=big(paths[0].root);
  const outs=[[recipient,23n],[owner,27n]].map(([k,value])=>{const n=ok(api.encryptNote(k.viewPk,token,bytes(value)));return {...n,spendPk:k.spendPk,value:bytes(value)};});
  const ch=ok(api.ciphertextHash(outs.map(n=>n.capsule),outs.map(n=>n.encNote))).hash;
  const request=key=>({circuit:'Transfer2in',contractAddress:bytes(0x1234n),ciphertextHash:ch,tokenId:token,inputs:notes.map((n,i)=>({spendSk:new Uint8Array(key),value:bytes(n.value),salt:n.salt,treeNumber:bytes(0n),leafIndex:bytes(BigInt(i)),siblings:paths[i].siblings})),outputs:outs.map(n=>({spendPk:n.spendPk,value:n.value,salt:n.salt}))});
  async function attempt(label,key){
   let result;try{result=prover.prove(request(key));}catch(e){return {label,proverAccepted:false,error:String(e).slice(0,400)};}
   if(!result||result.error)return {label,proverAccepted:false,error:String(result?.error||'empty').slice(0,400)};
   const p=result.proof,inputs=result.publicInputs.map(big),rootMatches=inputs.includes(rootValue);
   let verified=false,error,tamperedRootAccepted=null;try{verified=await verifier.verify({a:{x:big(p.a[0]),y:big(p.a[1])},b:{x:p.b[0].map(big),y:p.b[1].map(big)},c:{x:big(p.c[0]),y:big(p.c[1])}},inputs);}catch(e){error=String(e.shortMessage||e.message).slice(0,250);}
   if(verified&&rootMatches){const changed=inputs.slice();changed[3]=(changed[3]+1n)%21888242871839275222246405745257275088548364400416034343698204186575808495617n;try{tamperedRootAccepted=await verifier.verify({a:{x:big(p.a[0]),y:big(p.a[1])},b:{x:p.b[0].map(big),y:p.b[1].map(big)},c:{x:big(p.c[0]),y:big(p.c[1])}},changed);}catch(e){tamperedRootAccepted=false;}}const fixture=label==='owner_spend_key'?{proof:{a:{x:big(p.a[0]).toString(),y:big(p.a[1]).toString()},b:{x:p.b[0].map(x=>big(x).toString()),y:p.b[1].map(x=>big(x).toString())},c:{x:big(p.c[0]).toString(),y:big(p.c[1]).toString()}},publicInputs:inputs.map(x=>x.toString()),expectedRoot:rootValue.toString(),rootInputIndices:[3,4],tamperedInputIndex:3}:undefined;return {label,proverAccepted:true,verified,rootMatches,tamperedRootAccepted,fixture,rootIndices:inputs.map((x,i)=>x===rootValue?i:-1).filter(i=>i>=0),publicInputs:inputs.length,error};
  }
  const positive=await attempt('owner_spend_key',owner.spendSk),view=await attempt('recovered_view_seed',recovered),wrong=await attempt('unrelated_valid_spend_key',other.spendSk);
  // Positive proves both the fixture and verifier actually work; negative may fail at proof creation, verification, or root binding.
  const valid=x=>x.proverAccepted&&x.verified&&x.rootMatches;
  const derived=ok(api.deriveKeys(new Uint8Array(crypto.createHash('sha256').update(recovered).digest())));const derivedView=await attempt('valid_format_spend_key_derived_from_view_seed_hash',derived.spendSk);const row={session,read,positive,view,wrong,derivedView,passed:read&&valid(positive)&&positive.tamperedRootAccepted===false&&!valid(view)&&!valid(wrong)&&!valid(derivedView)};rows.push(row);save();console.log(JSON.stringify(row));
  if(!row.passed)throw Error('Expected result not met; stop and preserve');
 }
 report.finished=new Date().toISOString();report.passed=rows.filter(r=>r.passed).length;report.total=spec.sessions;save();console.log('SESSIONS',report.passed,'/',report.total);process.exit(0);
}
main().catch(e=>{console.error(String(e.stack||e));process.exit(1)});
