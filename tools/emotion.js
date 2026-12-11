const puppeteer=require('puppeteer-core');const fs=require('fs');
const pages=JSON.parse(fs.readFileSync('../pages.json'));
(async()=>{const b=await puppeteer.launch({executablePath:'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless:'new'});
const rules=new Map();
for(const [W,H,mob] of [[1440,900,false],[390,844,true]])for(const pg of pages){
const p=await b.newPage();await p.setViewport({width:W,height:H,isMobile:mob,hasTouch:mob,deviceScaleFactor:1});
if(mob)await p.setUserAgent('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1');
try{await p.goto('https://www.sebastian.blue/'+(pg.uri==='home'?'':pg.uri+'/'),{waitUntil:'networkidle2',timeout:60000});await new Promise(r=>setTimeout(r,1500));
const got=await p.evaluate(()=>{const out=[];const visit=(list)=>{for(const r of list){if(r.cssRules&&!r.selectorText){if(r.media)out.push('@media '+r.media.mediaText+'{'+[...r.cssRules].filter(x=>/\.css-[a-z0-9]+/.test(x.selectorText||'')).map(x=>x.cssText).join('')+'}');else visit(r.cssRules)}else if(/\.css-[a-z0-9]+/.test(r.selectorText||''))out.push(r.cssText)}};for(const s of document.styleSheets){try{visit(s.cssRules)}catch(e){}}return out.filter(x=>!/\{\}$/.test(x))});
got.forEach(r=>rules.set(r,1));}catch(e){console.error(pg.uri,e.message)}
await p.close();}
fs.writeFileSync('../emotion.css',[...rules.keys()].join('\n')+'\n');console.log('rules',rules.size);
await b.close()})();
