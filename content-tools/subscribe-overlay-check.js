const puppeteer = require('puppeteer-core');
(async () => {
  const b = await puppeteer.launch({executablePath: '/usr/bin/google-chrome', args:['--no-sandbox']});
  const p = await b.newPage();
  await p.setViewport({width:390,height:844,isMobile:true,deviceScaleFactor:2});
  await p.setUserAgent('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1');
  await p.goto('https://scaryhourspodcast.com/?nocache='+Date.now(), {waitUntil:'networkidle2', timeout:60000});
  await new Promise(r=>setTimeout(r,14000));
  const info = await p.evaluate(() => {
    const ov = document.querySelector('.jetpack-subscribe-overlay');
    if(!ov) return 'no overlay';
    const cs = getComputedStyle(ov);
    const out = {cls: ov.className, bg: cs.backgroundColor, color: cs.color};
    const h2 = ov.querySelector('h2'); if(h2){const c=getComputedStyle(h2); out.h2={text:h2.innerText,color:c.color,vis:c.visibility,op:c.opacity}}
    const pp = ov.querySelector('p.wp-block-paragraph'); if(pp){const c=getComputedStyle(pp); out.p={color:c.color}}
    const inp = ov.querySelector('input[type=email]'); if(inp){const c=getComputedStyle(inp); out.input={color:c.color,bg:c.backgroundColor,border:c.borderColor}}
    const btn = ov.querySelector('button, input[type=submit]'); if(btn){const c=getComputedStyle(btn); out.btn={tag:btn.tagName,color:c.color,bg:c.backgroundColor,border:c.borderColor}}
    return out;
  });
  console.log(JSON.stringify(info,null,1));
  await p.screenshot({path:'popup.png'});
  await b.close();
})();
