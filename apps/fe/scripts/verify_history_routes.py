"""Verify address-bar routing, legacy hashes and navigation using synthetic data."""
import asyncio
import os
import sys
from pathlib import Path
from urllib.parse import urlparse
from http.server import ThreadingHTTPServer
from threading import Thread
from functools import partial
from playwright.async_api import async_playwright
from spa_test_server import SPAHandler

dist=Path(sys.argv[1]).resolve()
server=ThreadingHTTPServer(("127.0.0.1",0),partial(SPAHandler,directory=dist))
Thread(target=server.serve_forever,daemon=True).start()
base=f"http://127.0.0.1:{server.server_port}"
row=dict(id=1,title="합성 설문 1",description="합성 설명",source_url="https://example.test/source",source_author="fixture",
         survey_url="https://example.test/form",deadline="2999-12-31",deadline_sort="2999-12-31",collected_at="2026-12-29",
         progress="OPEN",deadline_at=None,requires_login=0,requires_sns_post=0,sns_platforms=[],
         eligibility="누구나",personal_data_required=0,has_reward=1,reward="합성 상품권")

async def run(browser):
    async def setup():
        ctx=await browser.new_context(viewport={"width":375,"height":900})
        page=await ctx.new_page()
        page.set_default_timeout(12000)
        calls=[]
        errors=[]
        page.on("pageerror",lambda e:errors.append(str(e)))
        async def mock(route):
            path=urlparse(route.request.url).path
            calls.append(path)
            if path=="/api/surveys":
                await route.fulfill(status=200,json={"items":[row],"total":1,"page":1,"limit":12})
            elif path=="/api/surveys/1":
                await route.fulfill(status=200,json=row)
            elif path=="/api/stats":
                await route.fulfill(status=200,json={"valid_ids":[],"total":1,"open_count":1,"closed_count":0,"unknown_deadline_count":0})
            else:
                await route.fulfill(status=401,json={"detail":"fixture"})
        await page.route("**/api/**",mock)
        return ctx,page,calls,errors

    for initial, target, kind in [
        ("/surveys/1","/surveys/1","detail"),
        ("/#/surveys/1?filter=fixture","/surveys/1?filter=fixture","detail"),
        ("/history","/history","history"),
        ("/#/history","/history","history"),
        ("/admin","/admin","admin"),
        ("/#/admin","/admin","admin"),
        ("/#/dashboard","/","list"),
        ("/#//example.test/unsafe","/","list"),
        ("/surveys","/surveys","list"),
    ]:
        ctx,page,calls,errors=await setup()
        await page.goto(base+initial)
        if kind=="detail":
            await page.get_by_role("heading",name="합성 설문 1",exact=True).wait_for()
        elif kind=="history":
            await page.get_by_text("아직 참여 완료한 설문이 없어요.").wait_for()
        elif kind=="admin":
            await page.get_by_label("아이디").wait_for()
        else:
            await page.locator("[data-survey-id]").first.wait_for()
        assert page.url==base+target,(initial,page.url)
        if kind!="list":
            assert "/api/surveys" not in calls,(initial,calls)
        else:
            assert calls.count("/api/surveys")==1,(initial,calls)
        await page.reload()
        if kind=="detail":
            await page.get_by_role("heading",name="합성 설문 1",exact=True).wait_for()
        elif kind=="history":
            await page.get_by_text("아직 참여 완료한 설문이 없어요.").wait_for()
        elif kind=="admin":
            await page.get_by_label("아이디").wait_for()
        else:
            await page.locator("[data-survey-id]").first.wait_for()
        assert page.url==base+target and not errors,(initial,page.url,errors)
        print("PASS",initial,"->",target)
        await ctx.close()

    ctx,page,calls,errors=await setup()
    await page.goto(base+"/")
    await page.get_by_role("link",name="설문 상세 보기: 합성 설문 1").click()
    await page.get_by_role("heading",name="합성 설문 1",exact=True).wait_for()
    assert page.url==base+"/surveys/1"
    await page.go_back()
    await page.locator("[data-survey-id]").first.wait_for()
    assert page.url==base+"/"
    await page.go_forward()
    await page.get_by_role("heading",name="합성 설문 1",exact=True).wait_for()
    assert page.url==base+"/surveys/1" and not errors
    print("PASS link navigation, browser back and forward")
    await ctx.close()


async def main():
    async with async_playwright() as p:
        browser=await p.chromium.launch(executable_path=os.environ.get("CHROME_EXECUTABLE"))
        await run(browser)
        await browser.close()


try:
    asyncio.run(main())
finally:
    server.shutdown()
