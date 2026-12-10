// Recheck archived synthetic proof coordinates and inputs against an exact copy
// of the public verifier runtime on a disposable local chain. No proving keys,
// secret witnesses, live transaction submission, or private account data needed.
const fs=require('fs'),path=require('path'),crypto=require('crypto');
const root=__dirname;const deps=process.env.REGISTRY_DEPS;if(!deps)throw Error('REGISTRY_DEPS required');
process.env.HARDHAT_CONFIG=path.join(root,'hardhat.config.cjs');process.env.HARDHAT_EXPERIMENTAL_ALLOW_NON_LOCAL_INSTALLATION='true';
const hre=require(deps+'/hardhat'),{ethers}=require(deps+'/ethers');
const read=n=>JSON.parse(fs.readFileSync(path.join(root,n)));
(async()=>{
 const source=read('proof-assets/verifier-source.json'),raw=read('proof-assets/verifier-rpc-code.json').result,fixture=read('spend-proof-fixture-results.json'),spec=read('spend-proof-fixture-protocol.json');
 const hash=crypto.createHash('sha256').update(Buffer.from(raw.slice(2),'hex')).digest('hex');
 if(raw.toLowerCase()!==source.deployed_bytecode.toLowerCase()||hash!==fixture.verifier_runtime_sha256)throw Error('code provenance mismatch');
 const provider=new ethers.BrowserProvider(hre.network.provider);if((await provider.getNetwork()).chainId!==31337n)throw Error('not local');
 await hre.network.provider.send('hardhat_setCode',[spec.artifacts.verifier,raw]);
 const c=new ethers.Contract(spec.artifacts.verifier,source.abi,provider),rows=[];
 for(const row of fixture.rows){
  const f=row.positive.fixture,inputs=f.publicInputs.map(BigInt);
  if(f.rootInputIndices.some(i=>inputs[i]!==BigInt(f.expectedRoot)))throw Error('root mismatch');
  const positive=await c.verify(f.proof,inputs);
  const changed=inputs.slice();changed[f.tamperedInputIndex]=(changed[f.tamperedInputIndex]+1n)%21888242871839275222246405745257275088548364400416034343698204186575808495617n;
  let tampered;try{tampered=await c.verify(f.proof,changed);}catch{tampered=false;}
  rows.push({session:row.session,positive,tampered,pass:positive===true&&tampered===false});
 }
 const report={scope:'Archived synthetic proof replay on local verifier runtime; no new proof generation or live transaction.',utc:new Date().toISOString(),verifierRuntimeSha256:hash,rows,passed:rows.filter(x=>x.pass).length,total:rows.length};
 fs.writeFileSync(path.join(root,'proof-fixture-replay-report.json'),JSON.stringify(report,null,2));console.log(JSON.stringify(report,null,2));process.exit(report.passed===report.total?0:1);
})().catch(e=>{console.error(e);process.exit(1)});
