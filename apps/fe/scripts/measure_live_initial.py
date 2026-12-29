"""Measure first public survey-list paint on the actual site without submitting forms."""
import asyncio, json, os, statistics, sys
from pathlib import Path
from urllib.parse import urlparse
from playwright.async_api import async_playwright

url, label, output = sys.argv[1:4]
repeat = int(sys.argv[4]) if len(sys.argv)>4 else 5
instrument = """(() => {
window.__metric = {paint:null,lcp:null};
let seen=false;
new MutationObserver(()=>{
 if(seen||!document.querySelector('[data-survey-id]')) return;
 seen=true;
 requestAnimationFrame(()=>requestAnimationFrame(()=>{window.__metric.paint=performance.now()}));
}).observe(document,{childList:true,subtree:true});
new PerformanceObserver(list=>{
 for(const e of list.getEntries()) window.__metric.lcp=e.startTime;
}).observe({type:'largest-contentful-paint',buffered:true});
})()"""

async def main():
 async with async_playwright() as p:
  b=await p.chromium.launch(executable_path=os.environ.get('CHROME_EXECUTABLE'))
  result=[]
  for k in range(repeat):
   for w in (375,1440):
    c=await b.new_context(viewport={'width':w,'height':900},reduced_motion='reduce')
    await c.add_init_script(instrument)
    page=await c.new_page()
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    cdp=await c.new_cdp_session(page)
    await cdp.send('Emulation.setCPUThrottlingRate',{'rate':4})
    await page.goto(url,wait_until='domcontentloaded')
    await page.wait_for_function('window.__metric?.paint !== null',timeout=15000)
    await page.wait_for_timeout(350)
    values=await page.evaluate("""() => {
      const api = performance.getEntriesByType('resource').filter(x=>new URL(x.name).pathname==='/api/surveys');
      return {...window.__metric,apiCount:api.length,apiMs:api[0]?.duration,apiStart:api[0]?.startTime}
    }""")
    assert values['apiCount']==1 and not errors,(values,errors)
    values.update(width=w,run=k);result.append(values)
    await c.close()
  await b.close()
  Path(output).write_text(json.dumps(result))
  print(label,{key:round(statistics.median(r[key] for r in result if r[key] is not None),2) for key in ('paint','lcp','apiMs','apiStart')})
asyncio.run(main())
