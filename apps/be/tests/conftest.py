import sqlite3

import pytest
from fastapi.testclient import TestClient

import collect
import collect_x
import main
from init_db import init_db
from migrate_db import migrate_db


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("SURVEY_ADMIN_USERNAME", "fixture-admin")
    monkeypatch.setenv("SURVEY_ADMIN_PASSWORD", "fixture-password")
    db_path = tmp_path / "test_surveys.db"
    monkeypatch.setattr(collect, "DB_PATH", db_path)
    monkeypatch.setattr(main, "DB_PATH", db_path)

    with sqlite3.connect(db_path) as conn:
        init_db(conn)
        migrate_db(conn)

    with TestClient(main.app) as test_client:
        test_client.auth = ("fixture-admin", "fixture-password")
        yield test_client


def make_survey(client, source_url, title, survey_url=None, deadline=None):
    """extract_survey(Hermes 호출)를 거치지 않고 save_survey 경로로 데이터를 준비한다."""
    data = {
        "is_survey": True,
        "title": title,
        "description": f"{title} 설명",
        "survey_url": survey_url,
        "deadline": deadline,
    }
    collect.save_survey(source_url, "테스트 본문", data)
    with sqlite3.connect(collect.DB_PATH) as conn:
        return conn.execute(
            "SELECT id FROM surveys WHERE source_url = ?", (source_url,)
        ).fetchone()[0]


@pytest.fixture(autouse=True)
def _no_x_request_pacing(monkeypatch):
    """운영용 X 호출 간격(2초)을 테스트에서는 끈다."""
    monkeypatch.setattr(collect_x, "X_REQUEST_INTERVAL_SEC", 0)


@pytest.fixture(autouse=True)
def _no_short_url_network(monkeypatch):
    """단축 URL 해제(HEAD 요청)를 테스트에서 네트워크 없이 '리다이렉트 없음'으로 처리한다."""
    monkeypatch.setattr(collect, "_head_location", lambda url, timeout: None)


@pytest.fixture(autouse=True)
def _fixed_hermes_python(monkeypatch):
    """Hermes 설치 없이도(CI) 돌도록 런타임 Python 경로 조회를 고정한다."""
    monkeypatch.setattr(collect, "_hermes_python", lambda: "python3")
