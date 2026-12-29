"""Synthetic browser tests for the HTML-embedded first page and public API fallback."""
import asyncio,json,os,sys
from datetime import date,timedelta
from http.server import ThreadingHTTPServer
from functools import partial
from threading import Thread
from pathlib import Path
from urllib.parse import urlparse,parse_qs
from playwright.async_api import async_playwright
from spa_test_server import SPAHandler

dist=Path(sys.argv[1]).resolve();day=(date.today()+timedelta(days=2)).isoformat()
rows=[dict(id=i,title=f"합성 설문 {i}",description="fixture",source_url=f"https://example.test/s/{i}",source_author="fixture",
 survey_url=f"https://example.test/f/{i}",deadline=day,deadline_sort=day,collected_at=day,progress="OPEN",deadline_at=None,
 requires_login=0,requires_sns_post=0,sns_platforms=[],eligibility="누구나",personal_data_required=0,has_reward=1,reward="합성 상품권") for i in range(1,13)]
data={"items":rows,"total":24,"page":1,"limit":12}

class EmbeddedHandler(SPAHandler):
 def do_GET(self):
  url=urlparse(self.path)
  if url.path in ("/","/surveys","/surveys/"):
   payload=json.dumps({"items":None} if "bad" in parse_qs(url.query) else data,ensure_ascii=False).replace("<","\\u003c")
   html=(dist/"index.html").read_text().replace('<!--# include virtual="/_survey_initial" stub="survey_initial_empty" -->',
         '<script type="application/json" id="survey-initial-data">'+payload+'</script>')
   body=html.encode();self.send_response(200);self.send_header("Content-Type","text/html; charset=utf-8");self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body);return
  return super().do_GET()

server=ThreadingHTTPServer(("127.0.0.1",0),partial(EmbeddedHandler,directory=dist))
Thread(target=server.serve_forever,daemon=True).start()
base=f"http://127.0.0.1:{server.server_port}"

async def main():
 async with async_playwright() as p:
  browser=await p.chromium.launch(executable_path=os.getenv("CHROME_EXECUTABLE"))
  for path,expected in (("/",0),("/?bad=1",1),("/#/surveys/1",1)):
   ctx=await browser.new_context(viewport={"width":375,"height":900})
   page=await ctx.new_page();calls=[];page.set_default_timeout(12000)
   async def api(route):
    u=urlparse(route.request.url);calls.append(u.path)
    if u.path=="/api/surveys/1":return await route.fulfill(status=200,json=rows[0])
    q=parse_qs(u.query);n=int(q.get("page",["1"])[0])
    page_data=data if n==1 else {"items":[{**r,"id":r["id"]+12} for r in rows],"total":24,"page":2,"limit":12}
    await route.fulfill(status=200,json=page_data)
   await page.route("**/api/**",api)
   await page.goto(base+path)
   if path.endswith("/surveys/1"):
    await page.get_by_role("heading",name="합성 설문 1",exact=True).wait_for()
    assert calls==["/api/surveys/1"]
   else:
    await page.locator('[data-survey-id="1"] button:not(:disabled)').wait_for()
    assert len(calls)==expected,calls
    assert await page.locator("[data-survey-id]").count()==12
    assert bool(await page.evaluate("window.__surveyEmbeddedList"))==(expected==0)
    await page.get_by_role("button",name="더 보기").click()
    await page.locator('[data-survey-id="24"]').wait_for()
    assert len(calls)==expected+1,calls
   print("PASS",path,"calls",calls);await ctx.close()
  await browser.close()
try:asyncio.run(main())
finally:server.shutdown()
