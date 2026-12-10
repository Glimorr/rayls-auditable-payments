const fs=require('fs'),path=require('path'),crypto=require('crypto'),solc=require('solc');
const deps=path.join(__dirname,'node_modules');
process.env.HARDHAT_CONFIG=path.join(__dirname,'hardhat.config.cjs');
process.env.HARDHAT_EXPERIMENTAL_ALLOW_NON_LOCAL_INSTALLATION='true';
const hre=require(deps+'/hardhat'),{ethers}=require(deps+'/ethers');
const p=path.join(__dirname,'../evidence/20261209T092950Z');
const read=n=>JSON.parse(fs.readFileSync(path.join(p,n),'utf8'));
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
const spec=JSON.parse(fs.readFileSync(path.join(__dirname,'protocol.json')));
const impl=read('registry-implementation.json'),proxy=read('registry-proxy.json');
function compile(d,name){const sources={};for(const e of [{file_path:d.file_path,source_code:d.source_code},...d.additional_sources])sources[e.file_path]={content:e.source_code};const settings={...d.compiler_settings,outputSelection:{'*':{'*':['abi','evm.bytecode.object','evm.deployedBytecode.object','evm.deployedBytecode.immutableReferences']}}};const input={language:'Solidity',sources,settings};const out=JSON.parse(solc.compile(JSON.stringify(input)));const errs=(out.errors||[]).filter(e=>e.severity==='error');if(errs.length)throw Error(JSON.stringify(errs));return {artifact:out.contracts[d.file_path][name],input};}
const ic=compile(impl,'UserRegistry'),pc=compile(proxy,'UserRegistryProxy');const I=ic.artifact,P=pc.artifact,input=[ic.input,pc.input];
const iface=new ethers.Interface(I.abi);
const hex=n=>'0x'+crypto.randomBytes(n).toString('hex');
const strip=s=>s.replace(/^0x/,'').toLowerCase();
function compare(d,a){let x=strip(d.deployed_bytecode),y=a.evm.deployedBytecode.object.toLowerCase();let r=Object.values(a.evm.deployedBytecode.immutableReferences||{}).flat();for(const q of r){const i=q.start*2,l=q.length*2;x=x.slice(0,i)+'0'.repeat(l)+x.slice(i+l);y=y.slice(0,i)+'0'.repeat(l)+y.slice(i+l);}
const cut=s=>{const n=parseInt(s.slice(-4),16);return s.slice(0,-(n+2)*2);};
return {full_match_after_immutable_mask:x===y,executable_match_after_immutable_mask:cut(x)===cut(y),explorer_bytes:x.length/2,compiled_bytes:y.length/2,immutable_ranges:r};}
const bytecode={registry:compare(impl,I),proxy:compare(proxy,P)};
console.log('COMPILE',solc.version(),JSON.stringify(bytecode));
async function main(){
const started=new Date().toISOString(),provider=new ethers.BrowserProvider(hre.network.provider); const runs=[];
for(let j=0;j<spec.runs;j++){
 const [owner,auditor,user,observer,invitee,third]=await Promise.all(Array.from({length:6},(_,i)=>provider.getSigner(j*4+i)));
 const [oa,aa,ua,ba,na,ta]=await Promise.all([owner,auditor,user,observer,invitee,third].map(s=>s.getAddress()));
 const pk=hex(1184),vp=hex(1184),cap=hex(1088),env=hex(92),pk2=hex(1184),cap2=hex(1088),env2=hex(92);
 const a=await new ethers.ContractFactory(I.abi,'0x'+I.evm.bytecode.object,owner).deploy(ethers.ZeroAddress,ethers.ZeroAddress);await a.waitForDeployment();
 const b=await new ethers.ContractFactory(P.abi,'0x'+P.evm.bytecode.object,owner).deploy(await a.getAddress(),iface.encodeFunctionData('initialize',[pk,aa]));await b.waitForDeployment();
 const c=new ethers.Contract(await b.getAddress(),I.abi,owner); const results={};
 async function tx(n,pred,fn){const t=await fn();const r=await t.wait();results[n]=r.status===1 && (pred?await pred(r):true);}
 async function reject(n,fn){try{await fn();results[n]='NO_REVERT';}catch(e){let data=e.data||e.info?.error?.data?.data||e.info?.error?.data; if(typeof data==='object')data=data.data;try{results[n]=iface.parseError(data)?.name||'UNKNOWN_REVERT';}catch{results[n]='UNKNOWN_REVERT';}}}
 results.first_auditor_active=await c.isAuditor(aa);results.observer_inactive=!(await c.isAuditor(ba));
 await tx('ordinary_registration',()=>c.isRegistered(ua),()=>c.connect(user).register(1000+j,vp,cap,env,'localuser'+j));
 let ct=await c.connect(observer).getAuditCiphertexts(ua); results.public_ciphertexts_match=ct[0]===cap&&ct[1]===env;
 await reject('short_view_public_key_rejected',()=>c.connect(observer).register.staticCall(2000+j,hex(1183),cap,env,'observer'+j));
 await reject('short_audit_capsule_rejected',()=>c.connect(observer).register.staticCall(2000+j,vp,hex(1087),env,'observer'+j));
 await reject('short_audit_envelope_rejected',()=>c.connect(observer).register.staticCall(2000+j,vp,cap,hex(91),'observer'+j));
 await reject('observer_add_rejected',()=>c.connect(observer).addAuditor.staticCall(ba));
 await reject('owner_add_rejected',()=>c.connect(owner).addAuditor.staticCall(ba));
 await tx('authorized_add',async()=> (await c.getAuditorAccounts()).includes(na),()=>c.connect(auditor).addAuditor(na));
 results.pending_not_active=!(await c.isAuditor(na));
 await reject('pending_add_rejected',()=>c.connect(invitee).addAuditor.staticCall(ta));
 await reject('uninvited_personal_key_rejected',()=>c.connect(observer).setPersonalKey.staticCall(pk2));
 await tx('pending_personal_key',async()=> (await c.getAuditorEntry(na))[1]===pk2,()=>c.connect(invitee).setPersonalKey(pk2));
 await reject('observer_grant_rejected',()=>c.connect(observer).giveAuditorKey.staticCall(na,cap2,env2));
 await reject('short_grant_rejected',()=>c.connect(auditor).giveAuditorKey.staticCall(na,hex(1087),env2));
 await tx('auditor_grant',null,()=>c.connect(auditor).giveAuditorKey(na,cap2,env2));
 results.new_auditor_active=await c.isAuditor(na); const copy=await c.connect(observer).getAuditorEntry(na); results.public_encrypted_copy=copy[0]&&copy[1]===pk2&&copy[2]===cap2&&copy[3]===env2;
 await tx('new_auditor_can_add',async()=> (await c.getAuditorAccounts()).includes(ta),()=>c.connect(invitee).addAuditor(ta));
 await tx('owner_close_import',async()=> !(await c.importOpen()),()=>c.connect(owner).closeImport());
 await reject('import_after_close_rejected',()=>c.connect(owner).importAuditor.staticCall(ba,pk2,cap2,env2));
 const pass=Object.entries(spec.expected).filter(([k,v])=>results[k]===v).length;
 runs.push({run:j+1,local_registry:await b.getAddress(),local_implementation:await a.getAddress(),roles:{owner:oa,auditor:aa,user:ua,observer:ba,invitee:na,third:ta},results,passed:pass,total:Object.keys(spec.expected).length});console.log('RUN',j+1,pass+'/'+Object.keys(spec.expected).length,JSON.stringify(Object.entries(spec.expected).filter(([k,v])=>results[k]!==v)));
}
const result={started,finished:new Date().toISOString(),local_chain_id:(await provider.getNetwork()).chainId.toString(),compiler:solc.version(),source_input_sha256:sha(JSON.stringify(input)),protocol_sha256:sha(fs.readFileSync(path.join(__dirname,'protocol.json'))),script_sha256:sha(fs.readFileSync(__filename)),bytecode,runs,total_passed:runs.reduce((s,r)=>s+r.passed,0),total_checks:runs.reduce((s,r)=>s+r.total,0)};
fs.writeFileSync(path.join(__dirname,'portable-repeat-results.json'),JSON.stringify(result,null,2),{flag:'wx'}); console.log('TOTAL',result.total_passed,result.total_checks);
}
main().catch(e=>{console.error(e);process.exitCode=1});

