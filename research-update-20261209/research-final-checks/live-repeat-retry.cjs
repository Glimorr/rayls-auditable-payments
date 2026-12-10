const {chromium}=require('./browser-deps/node_modules/playwright-core');const fs=require('fs'),crypto=require('crypto'),path=require('path');
const root=__dirname, dir=path.join(root,'live-repeat-'+new Date().toISOString().replace(/[:.]/g,'-'));fs.mkdirSync(dir);const rows=[];
const save=(label,obj)=>fs.writeFileSync(path.join(dir,label+'.json'),JSON.stringify(obj,null,2));
const log=(event,details={})=>{const o={utc:new Date().toISOString(),event,...details};rows.push(o);save('run-log',rows);console.log(JSON.stringify(o));};
const txLink=p=>p.locator('a[href*="testnet-explorer.rayls.com/tx/"]').first();
const snapshot=async(p,label)=>{const links=await p.locator('a[href*="testnet-explorer.rayls.com/"]').evaluateAll(a=>a.map(x=>x.href));const text=(await p.locator('body').innerText()).split('Scroll to learn more')[0];if(/Registered with Enygma \(\d+\)\n@/.test(text))throw Error('Directory displayed; not recording unrelated users');save(label,{utc:new Date().toISOString(),text,links:[...new Set(links)]});await p.screenshot({path:path.join(dir,label+'.png')});return {text,links};};
const button=(p,name)=>p.getByRole('button',{name,exact:true});
const link=(p,name)=>p.getByRole('link',{name,exact:true});
const timeout=60000;
async function main(){
 const browser=await chromium.launch({executablePath:process.env.CHROME_PATH,headless:true,args:['--no-sandbox']});
 try{
 async function create(id){
  const c=await browser.newContext({viewport:{width:1440,height:1000}}),p=await c.newPage(),s=await c.newCDPSession(p);
  await s.send('WebAuthn.enable');await s.send('WebAuthn.addVirtualAuthenticator',{options:{protocol:'ctap2',ctap2Version:'ctap2_1',transport:'internal',hasResidentKey:true,hasUserVerification:true,isUserVerified:true,automaticPresenceSimulation:true,hasPrf:true}});
  const name='glw2r'+crypto.randomBytes(4).toString('hex');
  await p.goto('https://enygma-testnet.rayls.com/',{waitUntil:'domcontentloaded',timeout});
  await button(p,'Connect').click();await button(p,'Create account').click();await p.getByPlaceholder('anonymoususername').fill(name);await p.getByRole('button',{name:'Create with a passkey'}).click();
  await button(p,'Get test $USDr and $RLS').waitFor({timeout});log('created',{id,name});
  // Normal faucet once only per newly created account.
  await button(p,'Get test $USDr and $RLS').click();
  await button(p,'Register my keys as @'+name).waitFor({timeout});log('faucet completed',{id});
  await button(p,'Register my keys as @'+name).click();await p.getByText('Shield some $RLS to send.',{exact:false}).waitFor({timeout});
  const o=await snapshot(p,id+'-registered');const address=o.links.find(x=>/\/address\/0x[0-9a-f]{40}$/i.test(x))?.split('/').pop();if(!address)throw Error('no own EVM link');
  log('registered',{id,name,address});return {p,name,address};
 }
 const a=await create('C'),b=await create('D');save('accounts',{C:{address:a.address,name:a.name},D:{address:b.address,name:b.name}});
 await link(a.p,'Shield $RLS').click({timeout});
 const confirm=a.p.getByRole('button',{name:/^Shield [0-9,.]+ \$RLS$/});await confirm.waitFor({timeout});await confirm.click();await txLink(a.p).waitFor({timeout});const shield=(await txLink(a.p).getAttribute('href'));log('shield submitted',{hash:shield.split('/').pop()});await snapshot(a.p,'C-shield');await link(a.p,'Done').click({timeout});
 async function pay(label,amount,mode){
  await a.p.bringToFront(); await link(a.p,'Send').click({timeout});await a.p.getByPlaceholder('@username or 0x…').waitFor({timeout});
  if(mode==='public')await link(a.p,'Public').click({timeout});
  await a.p.getByPlaceholder('@username or 0x…').fill(b.address);await a.p.getByPlaceholder('0.00',{exact:true}).fill(String(amount));
  const name='Send '+amount+' $RLS'+(mode==='public'?' publicly':'');
  const control=button(a.p,name);await control.waitFor({timeout});await a.p.waitForTimeout(2500); const before=new Set(await a.p.locator('a[href*="testnet-explorer.rayls.com/tx/"]').evaluateAll(as=>as.map(x=>x.href)));await snapshot(a.p,label+'-intent');await control.click();
  let href;try{await a.p.waitForFunction(old=>Array.from(document.querySelectorAll('a[href*="testnet-explorer.rayls.com/tx/"]')).some(x=>!old.includes(x.href)),[...before],{timeout});href=(await a.p.locator('a[href*="testnet-explorer.rayls.com/tx/"]').evaluateAll(as=>as.map(x=>x.href))).find(x=>!before.has(x));}catch(e){await snapshot(a.p,label+'-timeout');throw e;}log('payment submitted',{label,amount,mode,hash:href.split('/').pop(),sender:a.address,recipient:b.address});
  await a.p.getByText('Sent '+amount+' $RLS',{exact:false}).first().waitFor({timeout});await snapshot(a.p,label+'-result');
  await link(a.p,'Done').click({timeout});await b.p.waitForTimeout(2500);await snapshot(b.p,label+'-recipient');
 }
 await pay('public-23',23,'public');await pay('shielded-23-a',23,'shielded');await pay('shielded-41',41,'shielded');await pay('shielded-23-b',23,'shielded');log('complete');
 }finally{await browser.close();}
}
main().catch(e=>{log('STOP',{error:String(e).split('\n').slice(0,6).join('\n')});process.exitCode=1});
