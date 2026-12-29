"""Exercise early fetch adoption, errors and route isolation on a built app."""
import asyncio
import os
import sys
from datetime import date, timedelta
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import parse_qs, urlparse
from playwright.async_api import async_playwright
from spa_test_server import SPAHandler

dist = Path(sys.argv[1]).resolve()
server = ThreadingHTTPServer(("127.0.0.1", 0), partial(SPAHandler, directory=dist))
Thread(target=server.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{server.server_port}"
day = (date.today() + timedelta(days=2)).isoformat()
rows = [
    dict(id=i, title=f"합성 설문 {i}", description="합성 설명", source_url=f"https://example.test/source/{i}",
         source_author="fixture", survey_url=f"https://example.test/form/{i}", deadline=day,
         deadline_sort=day, collected_at=day, progress="OPEN", deadline_at=None,
         requires_login=0, requires_sns_post=0, sns_platforms=[], eligibility="누구나",
         personal_data_required=0, has_reward=1, reward="합성 상품권")
    for i in range(1, 26)
]


async def exercise(browser, mode):
    ctx = await browser.new_context(viewport={"width": 375, "height": 900}, reduced_motion="reduce")
    page = await ctx.new_page()
    page.set_default_timeout(12000)
    calls = []
    first_list = asyncio.Event()
    release_modules = asyncio.Event()

    async def mock(route):
        parsed = urlparse(route.request.url)
        q = parse_qs(parsed.query, keep_blank_values=True)
        calls.append(parsed.path)
        if parsed.path == "/api/surveys":
            first_list.set()
            if mode == "malformed" and calls.count("/api/surveys") == 1:
                return await route.fulfill(status=200, content_type="application/json", body="invalid-json")
            if mode in ("400", "500") and calls.count("/api/surveys") == 1:
                return await route.fulfill(status=int(mode), json={"detail": "합성 조회 오류"})
            n = int(q["limit"][0])
            number = int(q["page"][0])
            data = {"items": rows[(number-1)*n:number*n], "total": len(rows), "page": number, "limit": n}
        elif parsed.path == "/api/surveys/1":
            data = rows[0]
        elif parsed.path == "/api/stats":
            data = {"total": len(rows), "valid_ids": list(range(1, 26)), "open_count": len(rows), "closed_count": 0, "unknown_deadline_count": 0}
        else:
            return await route.fulfill(status=401, json={"detail": "fixture"})
        await route.fulfill(status=200, json=data)

    await page.route("**/api/**", mock)
    if mode == "early":
        async def hold_modules(route):
            await release_modules.wait()
            await route.continue_()
        await page.route("**/assets/*.js", hold_modules)
        await page.goto(base, wait_until="commit")
        # The API must start before any app module is allowed to load.
        await asyncio.wait_for(first_list.wait(), timeout=10)
        assert await page.locator(".survey-boot[data-loading-skeleton]").count()==1
        await page.wait_for_function("window.__surveyInitialRequest?.ready?.parsed === true")
        release_modules.set()
    else:
        route = {"history": "history", "detail": "surveys/1", "admin": "admin"}.get(mode, "")
        await page.goto(base + "/" + route, wait_until="domcontentloaded")
    if mode in ("early","400","500","malformed"):
        cards=page.locator("[data-survey-id]")
        if mode in ("400","malformed"):
            await page.get_by_text("합성 조회 오류" if mode=="400" else "응답 데이터를 읽지 못했어요.").wait_for()
            assert calls.count("/api/surveys")==1
            await page.get_by_role("button",name="다시 시도").click()
        await cards.nth(11).wait_for()
        assert calls.count("/api/surveys")==(1 if mode=="early" else 2),calls
        if mode=="early":
            assert await cards.count()==12
            await page.get_by_role("button",name="더 보기").click()
            await cards.nth(23).wait_for()
            await page.get_by_role("button",name="더 보기").click()
            await cards.nth(24).wait_for()
            assert calls.count("/api/surveys")==3
            await cards.nth(0).get_by_role("button",name="참여 완료로 표시: 합성 설문 1").click()
            assert await page.locator('[data-survey-id="1"]').count()==0
    else:
        if mode=="history":
            await page.get_by_role("heading",name="내 참여 기록").wait_for()
            await page.get_by_text("아직 참여 완료한 설문이 없어요.").wait_for()
        elif mode=="detail":
            await page.get_by_role("heading",name="합성 설문 1",exact=True).wait_for()
        else:
            await page.get_by_label("아이디").wait_for()
        assert "/api/surveys" not in calls,calls
    await page.wait_for_timeout(150)
    assert "/api/agent-instructions" not in calls
    print("PASS",mode,"calls",calls)
    await ctx.close()


async def main():
    async with async_playwright() as p:
        browser=await p.chromium.launch(executable_path=os.environ.get("CHROME_EXECUTABLE"))
        for case in ("early","400","500","malformed","history","detail","admin"):
            await exercise(browser,case)
        await browser.close()


try:
    asyncio.run(main())
finally:
    server.shutdown()
