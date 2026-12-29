"""빌드된 UI에서 공유 요청문과 복사 기능, 네트워크 제거를 검증한다."""
import asyncio
import json
import os
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urlparse

from playwright.async_api import async_playwright

shared = json.loads((Path(__file__).resolve().parents[2] / 'be' / 'agent_requests.json').read_text(encoding='utf-8'))
dist = Path(sys.argv[1]).resolve()
server = ThreadingHTTPServer(('127.0.0.1', 0), partial(SimpleHTTPRequestHandler, directory=dist))
Thread(target=server.serve_forever, daemon=True).start()
base = f'http://127.0.0.1:{server.server_port}'


async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(executable_path=os.environ.get('CHROME_EXECUTABLE'))
        for width in (375, 1440):
            context = await browser.new_context(viewport={'width': width, 'height': 900}, permissions=['clipboard-read', 'clipboard-write'])
            page = await context.new_page()
            page.set_default_timeout(10000)
            calls = []
            list_release = asyncio.Event()

            async def mock(route):
                path = urlparse(route.request.url).path
                calls.append(path)
                if path == '/api/surveys':
                    await list_release.wait()
                    await route.fulfill(status=200, json={'items': [], 'total': 0, 'limit': 12, 'page': 1})
                else:
                    await route.fulfill(status=503, json={'detail': '사용할 수 없는 합성 API'})

            await page.route('**/api/**', mock)
            await page.goto(base, wait_until='domcontentloaded')
            panel = page.locator('.survey-agent-panel')
            await panel.locator('.survey-agent-preview').wait_for()
            assert await panel.locator('.survey-agent-preview').text_content() == shared['request']
            assert await panel.locator('[data-loading-skeleton]').count() == 0
            assert await page.locator('.survey-row-skeleton').count() > 0
            assert await panel.get_by_role('link', name='설문 안내 문서').get_attribute('href') == '/agent.md'
            await panel.get_by_role('button', name='요청문 복사').click()
            assert await page.evaluate('navigator.clipboard.readText()') == shared['request']
            await page.get_by_role('button', name='오늘 또는 내일 마감').click()
            assert await panel.locator('.survey-agent-preview').text_content() == shared['soon_request']
            await panel.get_by_role('button', name='요청문 복사').click()
            assert await page.evaluate('navigator.clipboard.readText()') == shared['soon_request']
            await page.get_by_role('button', name='전체 설문').click()
            await panel.wait_for(state='hidden')
            await page.get_by_role('button', name='기본 추천').click()
            assert await panel.locator('.survey-agent-preview').text_content() == shared['request']
            list_release.set()
            await page.get_by_text('조건에 맞는 설문이 없어요.').wait_for()
            assert '/api/agent-instructions' not in calls, calls
            assert '/api/surveys' in calls, calls
            print(f'PASS {width}px: 공유 문자열 2종, 즉시 복사, 안내 링크, API 호출 0회, 목록 로딩 유지')
            await context.close()
        await browser.close()


try:
    asyncio.run(main())
finally:
    server.shutdown()
