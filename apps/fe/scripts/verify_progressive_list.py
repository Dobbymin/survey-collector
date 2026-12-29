"""Prove the early list is real, usable, secure and replaced without duplicate requests."""
import asyncio, os, sys
from datetime import date,timedelta
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urlparse
from playwright.async_api import async_playwright
from spa_test_server import SPAHandler

dist=Path(sys.argv[1]).resolve()
fragment=Path(sys.argv[3]).read_text()
class ServerPreviewHandler(SPAHandler):
 def do_GET(self):
  if urlparse(self.path).path=='/':
   body=(dist/'index.html').read_text().replace('<!--# include virtual="/_survey_initial" stub="survey_initial_empty" -->',fragment).encode()
   self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body);return
  return super().do_GET()
server=ThreadingHTTPServer(("127.0.0.1",0),partial(ServerPreviewHandler,directory=dist))
Thread(target=server.serve_forever,daemon=True).start()
base=f"http://127.0.0.1:{server.server_port}"
day=(date.today()+timedelta(days=3)).isoformat()
rows=[dict(id=i,title=f"합성 설문 {i}" if i!=2 else '<img src=x onerror=alert(1)>', description="fixture",
 source_url=f"https://example.test/source/{i}",source_author="fixture",survey_url="javascript:alert(1)" if i==3 else f"https://example.test/form/{i}",deadline=day,deadline_sort=day,collected_at=day,progress="OPEN",deadline_at=None,
 requires_login=0,requires_sns_post=0,sns_platforms=[],eligibility="누구나",personal_data_required=0,has_reward=1,reward="합성 상품권 5,000원") for i in range(1,13)]

async def main():
 async with async_playwright() as p:
  browser=await p.chromium.launch(executable_path=os.getenv("CHROME_EXECUTABLE"))
  for width in (375,1440):
   ctx=await browser.new_context(viewport={"width":width,"height":900},reduced_motion="reduce")
   await ctx.add_init_script("localStorage.setItem('survey-collector.participation.v1',JSON.stringify({'1':'2026-12-29T00:00:00Z'}))")
   await ctx.add_init_script("""window.__previewShifts=[]; new PerformanceObserver(list=>{for(const e of list.getEntries()) if(!e.hadRecentInput) window.__previewShifts.push(e.value)}).observe({type:"layout-shift",buffered:true})""")
   page=await ctx.new_page();page.set_default_timeout(12000)
   api_calls=[];errors=[];release=asyncio.Event()
   page.on("pageerror",lambda e:errors.append(str(e)))
   async def api(route):
    path=urlparse(route.request.url).path;api_calls.append(path)
    await route.fulfill(status=200,json={"items":rows,"total":12,"page":1,"limit":12})
   async def main_chunk(route):
    await release.wait();await route.continue_()
   await page.route("**/api/**",api)
   await page.route("**/assets/main-*.js",main_chunk)
   await page.goto(base,wait_until="commit")
   preview=page.locator(".survey-initial-preview")
   await preview.wait_for()
   cards=preview.locator("[data-survey-id]")
   assert await cards.count()==11
   assert await preview.locator('[data-survey-id="1"]').count()==0
   assert await preview.locator('[data-survey-id="2"] img').count()==0
   assert (await preview.locator('[data-survey-id="2"]').inner_text()).find("<img src=x onerror=alert(1)>")>=0
   assert await preview.locator('[data-survey-id="3"] a[target="_blank"]').count()==0
   detail=preview.locator('[data-survey-id="4"] a[href="/surveys/4"]')
   assert await detail.is_visible()
   assert await preview.locator('[data-survey-id="4"] a[target="_blank"]').get_attribute("href")=="https://example.test/form/4"
   assert await preview.locator('[data-survey-id="4"] button').is_disabled()
   await detail.focus()
   assert await page.evaluate("document.activeElement.getAttribute('href')")=="/surveys/4"
   assert api_calls==[]
   if len(sys.argv)>2:await page.screenshot(path=f"{sys.argv[2]}/preview-{width}.png")
   release.set()
   await preview.wait_for(state="detached")
   await page.locator('[data-survey-id="4"] button:not(:disabled)').wait_for()
   assert api_calls==[],api_calls
   assert await page.locator("[data-survey-id]").count()==11
   assert await page.locator('[data-survey-id="1"]').count()==0
   assert await page.evaluate("document.activeElement.getAttribute('href')")=="/surveys/4"
   if len(sys.argv)>2:await page.screenshot(path=f"{sys.argv[2]}/react-{width}.png")
   await page.wait_for_timeout(100)
   shifts=await page.evaluate("window.__previewShifts")
   assert sum(shifts)<0.01,shifts
   print("CLS",width,sum(shifts))
   await page.locator('[data-survey-id="4"] button').click()
   assert await page.locator('[data-survey-id="4"]').count()==0
   assert not errors,errors
   print("PASS",width,"actual first list, completed filtering, safe URLs, focus, React takeover, zero initial API")
   await ctx.close()
  ctx=await browser.new_context();page=await ctx.new_page()
  async def api2(route): await route.fulfill(status=200,json={"items":rows,"total":12,"page":1,"limit":12})
  await page.route("**/api/**",api2)
  await page.route("**/assets/main-*.js",lambda r:r.abort())
  await page.goto(base,wait_until="domcontentloaded")
  await page.get_by_text("화면을 불러오지 못했어요. 새로고침해 주세요.").wait_for()
  print("PASS main failure shows fallback")
  await ctx.close();await browser.close()
try:asyncio.run(main())
finally:server.shutdown()
