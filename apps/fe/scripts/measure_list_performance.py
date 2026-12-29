import asyncio,json,statistics,os,sys
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from functools import partial
from threading import Thread
from datetime import date,timedelta
from urllib.parse import urlparse,parse_qs
from playwright.async_api import async_playwright
root=Path(sys.argv[1]).resolve();label=sys.argv[2];repeat=int(sys.argv[3]);out=Path(sys.argv[4]);out.mkdir(parents=True,exist_ok=True)
server=ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory=str(root)));Thread(target=server.serve_forever,daemon=True).start();base=f'http://127.0.0.1:{server.server_port}'
d=date.today().isoformat();t=(date.today()+timedelta(days=2)).isoformat()
rows=[dict(id=i,title=f'지역 주민 생활 만족도 조사 {i}',description='합성 데이터로 작성한 검토용 설명입니다. '*5,source_url=f'https://example.com/source/{i}',source_author=f'survey_demo_{i}',survey_url=f'https://example.com/form/{i}',deadline=t,deadline_sort=t,collected_at=d,progress='OPEN',deadline_at=None,requires_login=0,requires_sns_post=0,sns_post_details=None,sns_platforms=[],eligibility='지역 주민 누구나',personal_data_required=0,has_reward=1,reward='편의점 모바일 상품권 5,000원 (추첨)') for i in range(1,101)]
prompt='https://info.dobbymin.cloud/agent.md 를 읽고 마감 전 설문 중 로그인과 SNS 활동이 필요 없고 내가 참여할 수 있는 것만 골라줘. 필요한 정보와 의견 문항을 한 번에 물어보고, 내가 승인한 설문만 제출해줘. 제출 완료 화면을 확인한 뒤 참여 완료로 표시해줘.'
instrument="""(() => {
 window.__metrics={apiEnd:null,firstPaint:null,interactivePaint:null,firstFromPreview:null,paintRows:null,domNodes:null,lcp:null,longTasks:0,shifts:[]};
 let seen=false,interactive=false;const observe=new MutationObserver(()=>{const row=document.querySelector('[data-survey-id]');if(!row)return;if(!seen){seen=true;window.__metrics.firstFromPreview=!!row.closest('.survey-initial-preview');requestAnimationFrame(()=>requestAnimationFrame(()=>{const visible=document.querySelector('[data-survey-id]');if(visible&&visible.getBoundingClientRect().height>0){window.__metrics.firstPaint=performance.now();window.__metrics.paintRows=document.querySelectorAll('[data-survey-id]').length;window.__metrics.domNodes=document.querySelectorAll('*').length;}}));}if(!interactive&&row.querySelector('button:not(:disabled)')){interactive=true;requestAnimationFrame(()=>requestAnimationFrame(()=>{window.__metrics.interactivePaint=performance.now()}));}});observe.observe(document,{childList:true,subtree:true});
 const originalJSON=Response.prototype.json; Response.prototype.json=function(...args){const self=this;return originalJSON.call(self,...args).then(data=>{if(new URL(self.url,location.href).pathname==='/api/surveys'&&window.__metrics.apiEnd===null)window.__metrics.apiEnd=performance.now();return data;});};
 const old=XMLHttpRequest.prototype.open; XMLHttpRequest.prototype.open=function(m,u,...args){old.call(this,m,u,...args); if(String(u).includes('/surveys')&&!String(u).includes('/surveys/'))this.addEventListener('loadend',()=>{if(window.__metrics.apiEnd===null)window.__metrics.apiEnd=performance.now();},{once:true});};
 try{new PerformanceObserver(list=>{for(const e of list.getEntries())window.__metrics.lcp=e.startTime}).observe({type:'largest-contentful-paint',buffered:true});new PerformanceObserver(list=>{for(const e of list.getEntries()) window.__metrics.longTasks+=e.duration}).observe({type:'longtask',buffered:true});new PerformanceObserver(list=>{for(const e of list.getEntries()) if(!e.hadRecentInput)window.__metrics.shifts.push(e.value)}).observe({type:'layout-shift',buffered:true});}catch(e){}
})()"""
async def run(b,w,i):
 c=await b.new_context(viewport={'width':w,'height':900},reduced_motion='reduce');await c.add_init_script(instrument)
 page=await c.new_page();page.set_default_timeout(15000)
 cdp=await c.new_cdp_session(page);await cdp.send('Emulation.setCPUThrottlingRate',{'rate':4})
 # Same device and delayed fixed synthetic API response. API returns exactly the requested limit.
 transfer={'bytes':0,'limit':0}
 async def route(r):
  p=urlparse(r.request.url).path;q=parse_qs(urlparse(r.request.url).query)
  if p=='/api/surveys':
   n=int(q.get('limit',['100'])[0]);page_no=int(q.get('page',['1'])[0]);data={'items':rows[(page_no-1)*n:page_no*n],'total':100,'limit':n,'page':page_no}
   if page_no==1:transfer['bytes']=len(json.dumps(data,ensure_ascii=False,separators=(',',':')).encode());transfer['limit']=n
  elif p=='/api/agent-instructions':data={'request':prompt,'soon_request':prompt,'document_url':'https://example.com/agent.md'}
  else:data={}
  await asyncio.sleep(.08);await r.fulfill(status=200,json=data)
 await page.route('**/api/**',route)
 await page.goto(base,wait_until='domcontentloaded')
 await page.wait_for_function('window.__metrics?.firstPaint !== null && window.__metrics?.interactivePaint !== null',timeout=15000)
 await page.wait_for_timeout(350)
 metrics=await page.evaluate('window.__metrics');assert metrics['apiEnd'] is not None,metrics
 metrics['renderMs']=max(0,metrics['firstPaint']-metrics['apiEnd']);metrics['width']=w;metrics['run']=i;metrics.update(transfer)
 # Initial page structure, visible controls and same total; more pages tested separately.
 assert metrics['paintRows']==transfer['limit']
 print(label,w,i,{k:round(v,3) if isinstance(v,float) else v for k,v in metrics.items() if k!='shifts'},flush=True)
 await c.close();return metrics
async def main():
 async with async_playwright() as p:
  b=await p.chromium.launch(executable_path=os.environ.get('CHROME_EXECUTABLE'))
  result=[]
  for i in range(repeat):
   for w in [375,1440]:result.append(await run(b,w,i))
  await b.close()
  (out/f'{label}.json').write_text(json.dumps(result))
  print('MEDIANS',label,{key:statistics.median(r[key] for r in result if r[key] is not None) for key in ['firstPaint','interactivePaint','renderMs','lcp','longTasks','paintRows','domNodes','bytes']})
asyncio.run(main());server.shutdown()
