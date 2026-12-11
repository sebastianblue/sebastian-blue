// Screenshot live vs local at the same scroll offsets, desktop + phone.
const puppeteer=require('puppeteer-core');const {KnownDevices}=puppeteer;const fs=require('fs');
const pages=JSON.parse(fs.readFileSync('../pages.json'));const OUT='../cmp2';fs.mkdirSync(OUT,{recursive:true});
const only=process.argv[2]?process.argv[2].split(','):null;
(async()=>{
const b=await puppeteer.launch({executablePath:'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless:'new'});
async function open(url,mode){const p=await b.newPage();if(mode==='phone')await p.emulate(KnownDevices['iPhone 13']);else await p.setViewport({width:1440,height:900});
  await p.goto(url,{waitUntil:'networkidle2',timeout:90000}).catch(()=>{});await new Promise(r=>setTimeout(r,3500));return p;}
for(const pg of pages){ if(only&&!only.includes(pg.uri))continue;
 for(const mode of ['desktop','phone']){
  const path=pg.uri==='home'?'':pg.uri+'/';
  const live=await open('https://www.sebastian.blue/'+path,mode), loc=await open('http://localhost:8765/'+path,mode);
  const H=await loc.evaluate(()=>document.documentElement.scrollHeight), vh=mode==='phone'?664:900;
  for(let y=0,i=0;y<H&&i<12;y+=vh*0.9,i++){
    await live.evaluate(async y=>{const s=document.querySelector('article.center-page .content-scroll-wrapper');s.scrollTop=y-60;await new Promise(r=>setTimeout(r,200));s.scrollTop=y;},y);
    await loc.evaluate(async y=>{scrollTo(0,y-60);await new Promise(r=>setTimeout(r,200));scrollTo(0,y)},y);
    await new Promise(r=>setTimeout(r,1300));
    await live.screenshot({path:`${OUT}/${pg.uri}.${mode}.${i}.live.png`});await loc.screenshot({path:`${OUT}/${pg.uri}.${mode}.${i}.local.png`});
  }
  await live.close();await loc.close();console.log(pg.uri,mode);
 }}
await b.close();console.log('done')})();
