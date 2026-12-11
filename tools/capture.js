// Render every Readymag page (desktop + phone) and dump layout HTML + CSS sources to ../capture/
const puppeteer=require('puppeteer-core');const {KnownDevices}=puppeteer;const fs=require('fs');
const OUT='../capture';fs.mkdirSync(OUT,{recursive:true});
const pages=JSON.parse(fs.readFileSync('../pages.json'));
(async()=>{
const b=await puppeteer.launch({executablePath:'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless:'new'});
for(const pg of pages){
 for(const mode of ['desktop','phone']){
  const p=await b.newPage();
  if(mode==='phone') await p.emulate(KnownDevices['iPhone 13']); else await p.setViewport({width:1440,height:900});
  const url='https://www.sebastian.blue/'+(pg.uri==='home'?'':pg.uri+'/');
  try{
   await p.goto(url,{waitUntil:'networkidle0',timeout:90000});
   await new Promise(r=>setTimeout(r,1500));
   // scroll through to trigger lazy loading / scroll animations
   await p.evaluate(async()=>{const s=document.querySelector('article.center-page .content-scroll-wrapper');if(!s)return;
     for(let y=0;y<s.scrollHeight;y+=400){s.scrollTop=y;await new Promise(r=>setTimeout(r,120));}
     s.scrollTop=0;});
   await p.waitForNetworkIdle({idleTime:800,timeout:30000}).catch(()=>{});
   await new Promise(r=>setTimeout(r,1000));
   const data=await p.evaluate(()=>{
    const art=document.querySelector('article.center-page');
    const pcc=art.querySelector('.page-content-container');
    const q=s=>{const e=art.querySelector(s);return e?e.innerHTML:''};
    const sheets=[...document.styleSheets].map(s=>s.href?{href:s.href}:{text:s.ownerNode.textContent});
    return {
      htmlClass:document.documentElement.className,
      title:document.title,
      meta:[...document.querySelectorAll('meta[name=description],meta[property^="og:"],meta[name^="twitter:"]')].map(m=>m.outerHTML),
      artBg:getComputedStyle(art).backgroundColor,
      bg:q('.page-fixed-bg-container'),
      fixedTop:q('.fixed-position-container-top'),
      fixed:q('.fixed-position-container'),
      pccStyle:pcc.getAttribute('style'),
      pcc:pcc.outerHTML,
      w:pcc.offsetWidth,h:pcc.offsetHeight,
      sheets,
      types:[...new Set([...art.querySelectorAll('.rmwidget')].map(w=>[...w.classList].find(c=>c.startsWith('widget-'))))],
    };
   });
   fs.writeFileSync(`${OUT}/${pg.uri}.${mode}.json`,JSON.stringify(data));
   await p.screenshot({path:`${OUT}/${pg.uri}.${mode}.png`});
   console.log(pg.uri,mode,data.w,data.h,data.types.join(','));
  }catch(e){console.log('FAIL',pg.uri,mode,e.message)}
  await p.close();
 }
}
await b.close();})();
