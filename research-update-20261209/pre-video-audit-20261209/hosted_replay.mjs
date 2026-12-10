// Replay of the four original cases from saved raw RPC bodies at a pinned public commit.
// Run: node hosted_replay.mjs [local-repo-directory]; if omitted, fetch raw GitHub files.
// Hosted tool run used equivalent arithmetic and connector file retrieval; this file is
// the portable standalone version. No live-chain requests or wallet keys.
import fs from 'node:fs/promises';
import path from 'node:path';
const ref='5d873893e043b515d8cc0471e83374029befe6ca';
const base='evidence/rpc-raw/20261209T132828Z/';
const cases=[['public-control','17','014','016','018'],['shielded-17-1','17','023','026','029'],['shielded-31','31','030','032','035'],['shielded-17-2','17','028','031','033']];
const read=async p=>{
 if(process.argv[2]) return JSON.parse(await fs.readFile(path.join(process.argv[2],p),'utf8'));
 const r=await fetch('https://raw.githubusercontent.com/Glimorr/rayls-auditable-payments/'+ref+'/'+p);
 if(!r.ok)throw Error('HTTP '+r.status+' '+p);return r.json();
};
const a=await read('live-wallet-test/run-2026-12-09T09-47-22-893Z/protocol-amendment.json');
const A=a.A.slice(2).toLowerCase(),B=a.B.slice(2).toLowerCase();
function contains(s,x){s=s.replace(/^0x/,'').toLowerCase();for(let i=0;i+x.length<=s.length;i+=2)if(s.slice(i,i+x.length)===x)return true;return false;}
const results=[];
for(const [name,amount,tn,rn,bn] of cases){
 const t=(await read(base+tn+'-eth_getTransactionByHash.json')).result;
 const r=(await read(base+rn+'-eth_getTransactionReceipt.json')).result;
 const b=(await read(base+bn+'-eth_getBlockByNumber.json')).result;
 const needles=[A,B,(BigInt(amount)*10n**18n).toString(16).padStart(64,'0')];
 const fields=ss=>needles.map(n=>ss.some(s=>contains(s,n)));
 const calldata=fields([t.input]),logs=fields(r.logs.flatMap(l=>[...l.topics,l.data]));
 const membership=t.hash===r.transactionHash&&t.blockHash===r.blockHash&&r.blockHash===b.hash&&b.transactions.includes(t.hash)&&r.status==='0x1';
 const expect=name==='public-control';
 results.push({name,amount,hash:t.hash,block:Number(BigInt(r.blockNumber)),membership,calldata,logs,passed:membership&&calldata.every(x=>x===expect)&&logs.every(x=>x===expect)});
}
console.log(JSON.stringify({commit:ref,cases:results,passed:results.filter(x=>x.passed).length,total:results.length,scope:'Portable raw archive replay; not independent live transactions.'},null,2));
if(!results.every(x=>x.passed))process.exitCode=1;
