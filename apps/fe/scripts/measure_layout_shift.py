import asyncio,json,statistics,sys,os
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from functools import partial
from threading import Thread
from datetime import date,timedelta
from urllib.parse import urlparse,parse_qs
from playwright.async_api import async_playwright
root=Path(sys.argv[1]).resolve(); phase=sys.argv[2]; repeat=int(sys.argv[3]); output=Path(sys.argv[4]).resolve(); output.mkdir(parents=True,exist_ok=True)
server=ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory=str(root)))
Thread(target=server.serve_forever,daemon=True).start()
base=f'http://127.0.0.1:{server.server_port}'
today=date.today();end=(today+timedelta(days=2)).isoformat()
names=['지역 주민 생활 만족도 조사','도서관 서비스 만족도 조사','시민 문화 프로그램 이용 경험 조사','대중교통 이용자 만족도 조사','청년 정책 관련 설문','환경 보호 캠페인 만족도','우리 동네 공공시설 설문','문화 행사 선호도 조사']
rows=[dict(id=i,title=n,description='지역 서비스 이용 경험을 알아보는 검토용 합성 설문입니다. 누구나 참여할 수 있으며 실제 모집 글이 아닙니다.',source_url=f'https://example.com/source/{i}',source_author=f'survey_demo_{i}',survey_url=f'https://example.com/form/{i}',deadline=end,deadline_sort=end,collected_at=today.isoformat(),progress='OPEN',deadline_at=None,requires_login=0,requires_sns_post=0,sns_post_details=None,sns_platforms=[],eligibility='지역 주민 누구나',personal_data_required=0,has_reward=1,reward='편의점 모바일 상품권 5,000원 (추첨)') for i,n in enumerate(names,1)]
instruction='https://info.dobbymin.cloud/agent.md 를 읽고 마감 전 설문 중 로그인과 SNS 활동이 필요 없고 내가 참여할 수 있는 것만 골라줘. 필요한 정보와 의견 문항을 한 번에 물어보고, 내가 승인한 설문만 제출해줘. 제출 완료 화면을 확인한 뒤 참여 완료로 표시해줘.'
def cls(entries):
 es=[e for e in entries if not e['hadRecentInput']];max_session=0;val=0;first=None;last=None
 for e in es:
  t=e['startTime']
  if last is None or t-last>1000 or t-first>5000:val=0;first=t
  val+=e['value'];last=t;max_session=max(max_session,val)
 return max_session,sum(e['value'] for e in es)
async def run(browser,width,case,index):
 context=await browser.new_context(viewport={'width':width,'height':900},reduced_motion='reduce',permissions=['clipboard-read','clipboard-write'])
 await context.add_init_script("""(() => {
   window.__shifts=[]; new PerformanceObserver(list=>{for(const e of list.getEntries()) window.__shifts.push({value:e.value,hadRecentInput:e.hadRecentInput,startTime:e.startTime,sources:(e.sources||[]).map(x=>({tag:x.node?.tagName,cls:typeof x.node?.className==='string'?x.node.className.slice(0,100):'',previous:x.previousRect.y,current:x.currentRect.y}))})}).observe({type:'layout-shift',buffered:true});
 })()""")
 if case=='history':
  await context.add_init_script("""(() => {localStorage.setItem('survey-collector.participation.v1', JSON.stringify({'1':'2026-12-28T12:00:00Z','2':'2026-12-28T12:01:00Z','3':'2026-12-28T12:02:00Z','4':'2026-12-28T12:03:00Z'}))})()""")
 page=await context.new_page();page.set_default_timeout(12000);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 async def route(r):
  path=urlparse(r.request.url).path;q=parse_qs(urlparse(r.request.url).query);delay=.15;data=None
  if path=='/api/agent-instructions':delay=1.15 if case=='list_prompt_late' else .15;data={'request':instruction,'soon_request':instruction+' 오늘 또는 내일 마감되는 설문만 찾아줘.','document_url':'https://example.com/agent.md'}
  elif path=='/api/surveys':
   delay=1.15 if case=='list_data_late' else .2
   if q.get('search',[''])[0]:delay=.9
   data={'items':rows,'total':8,'limit':100,'page':1}
  elif path=='/api/stats':delay=.25;data={'total':8,'valid_ids':list(range(1,9)),'open_count':8,'closed_count':0,'unknown_deadline_count':0}
  elif path.startswith('/api/surveys/'):
   i=int(path.rsplit('/',1)[1]);delay=({1:.9,2:.2,3:1.15,4:.35}.get(i,.6) if case=='history' else 1.15);data=rows[i-1]
  elif path=='/api/admin/session':delay=.15;data={'authenticated':True}
  elif path=='/api/admin/surveys':delay=1.15;data={'items':rows,'total':8,'limit':50,'page':1}
  elif path.startswith('/api/admin/surveys/'):delay=1.15;data=dict(rows[0], status='new',participation_status='NOT_STARTED',participation_notes='검토용 메모',pickle_instruction=None,source_text='합성 원문',participation_completed_at=None,participation_started_at=None)
  await asyncio.sleep(delay)
  try:await r.fulfill(status=200 if data is not None else 404,json=data or {})
  except Exception: pass
 await page.route('**/api/**',route)
 path='history' if case=='history' else ('admin' if case=='admin' else ('surveys/1' if case=='detail' else ''))
 await page.goto(base+'/#/'+path)
 if case=='admin':
  await page.get_by_label('아이디').fill('fixture');await page.get_by_label('비밀번호').fill('fixture');await page.get_by_role('button',name='로그인').click()
  await page.get_by_role('button',name=names[0],exact=False).wait_for()
 elif case=='history': await page.locator('[data-survey-id]').nth(3).wait_for()
 elif case=='detail': await page.get_by_role('heading',name=names[0]).wait_for()
 else:
  if index==0 and width==1440 and case=='list_prompt_late': await page.screenshot(path=str(output/f'skeleton-{phase}-loading.png'))
  await page.get_by_role('button',name='요청문 복사').wait_for();await page.locator('[data-survey-id]').nth(7).wait_for()
 await page.wait_for_timeout(250)
 if index==0 and width==1440 and case=='list_prompt_late':await page.screenshot(path=str(output/f'skeleton-{phase}-loaded.png'))
 e=await page.evaluate('window.__shifts');v,s=cls(e)
 print(phase,width,case,index,round(v,6),round(s,6),[{'v':round(x['value'],5),'src':x['sources'][:2]} for x in e if not x['hadRecentInput']],flush=True)
 assert not errors,errors
 await context.close()
 return {'width':width,'case':case,'run':index,'cls':v,'sum':s,'entries':e}
async def main():
 async with async_playwright() as p:
  browser=await p.chromium.launch(executable_path=os.environ.get('CHROME_EXECUTABLE'),headless=True)
  result=[]
  for i in range(repeat):
   for width in (375,768,1440):
    for case in ('list_prompt_late','list_data_late','history','detail','admin'):
     result.append(await run(browser,width,case,i))
  await browser.close()
  (output/f'skeleton-{phase}.json').write_text(json.dumps(result,ensure_ascii=False))
  print('TOTAL',phase, sum(x['cls'] for x in result),sum(x['sum'] for x in result))
asyncio.run(main());server.shutdown()
