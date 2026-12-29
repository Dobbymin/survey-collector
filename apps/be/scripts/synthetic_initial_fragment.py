"""Create a public initial HTML fragment using a temporary SQLite fixture only."""
import sys,sqlite3,tempfile
from datetime import datetime,timedelta
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import main,collect
from init_db import init_db
from migrate_db import migrate_db
from public_catalog import KST

target=Path(sys.argv[1]); mode=sys.argv[2]; day=(datetime.now(KST).date()+timedelta(days=3)).isoformat()
with tempfile.TemporaryDirectory(prefix="survey-boot-fixture-") as tmp:
    db=Path(tmp)/"surveys.db";main.DB_PATH=collect.DB_PATH=db
    with sqlite3.connect(db) as conn:
        init_db(conn);migrate_db(conn)
        for i in range(1,(13 if mode=="functional" else 101)):
            title=('<img src=x onerror=alert(1)>' if i==2 else f'합성 설문 {i}') if mode=="functional" else f'지역 주민 생활 만족도 조사 {i}'
            reward="합성 상품권 5,000원" if mode=="functional" else "편의점 모바일 상품권 5,000원 (추첨)"
            url="javascript:alert(1)" if mode=="functional" and i==3 else f"https://example.test/form/{i}"
            conn.execute("INSERT INTO surveys(source_url,source_text,title,description,survey_url,deadline,deadline_sort,requires_login,requires_sns_post,has_reward,reward,source_author,sns_platforms) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                 (f"https://example.test/source/{i}","fixture",title,"fixture",url,day,day,0,0,1,reward,"fixture","[]"))
    target.write_bytes(main.initial_list_data().body)
