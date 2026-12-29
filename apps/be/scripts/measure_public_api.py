"""Repeatable public API benchmark against synthetic SQLite only."""
import hashlib
import json
import sqlite3
import statistics
import sys
import tempfile
import time
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
import main
import collect
from init_db import init_db
from migrate_db import migrate_db
from public_catalog import KST

NOW = datetime(2026, 12, 29, 20, 0, tzinfo=KST)
class FixedDatetime(datetime):
    @classmethod
    def now(cls, tz=None):
        return NOW

main.datetime = FixedDatetime
cases = {
    "recommended": "/api/surveys?scope=recommended&sort=deadline&limit=12",
    "all": "/api/surveys?scope=all&sort=deadline&limit=12",
    "search": "/api/surveys?sort=deadline&search=synthetic&limit=12",
    "stats": "/api/stats",
    "events": "/event.json",
}

def main_bench():
    with tempfile.TemporaryDirectory(prefix="survey45-db-") as tmp:
        db = Path(tmp) / "surveys.db"
        main.DB_PATH = collect.DB_PATH = db
        with sqlite3.connect(db) as conn:
            init_db(conn)
            migrate_db(conn)
            for i in range(1000):
                # 900 expired, 80 future, 20 unknown; mix conditions.
                day = (NOW.date() + timedelta(days=-10-i%40 if i<900 else 1+i%12)).isoformat() if i<980 else None
                raw = day if i%2==0 or not day else day+" 18:00"
                conn.execute("INSERT INTO surveys (source_url,source_text,title,description,survey_url,deadline,deadline_sort,requires_login,requires_sns_post,has_reward,sns_platforms,collected_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                    (f"https://example.test/source/{i}","fixture",f"synthetic {i}","fixture description "*8,f"https://example.test/form/{i}",raw,day,0 if i%4 else 1,0 if i%5 else None,1,"[]","2026-12-20 10:00:00"))
        with TestClient(main.app) as client:
            result={}
            for label,path in cases.items():
                samples=[]
                ids=None
                for _ in range(31):
                    start=time.perf_counter();res=client.get(path);ms=(time.perf_counter()-start)*1000
                    res.raise_for_status()
                    data=res.json()
                    digest=hashlib.sha256(json.dumps(data,ensure_ascii=False,sort_keys=True).encode()).hexdigest()
                    if ids is None:ids=digest
                    assert digest==ids
                    samples.append(ms)
                result[label]={"median_ms":statistics.median(samples[1:]),"first_ms":samples[0],"digest":ids,"count":data["total"]}
            print(json.dumps(result,indent=2))
            if len(sys.argv)>1:Path(sys.argv[1]).write_text(json.dumps(result,indent=2))
if __name__=="__main__":
    main_bench()
