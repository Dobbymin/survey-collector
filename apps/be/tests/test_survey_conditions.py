"""#9 설문 중복 방지 + 보상·로그인·SNS/유튜브 조건 회귀 테스트."""

import json
import sqlite3

import pytest

import collect
import collect_x
import main
from init_db import init_db
from migrate_db import migrate_db
from survey_meta import derive_has_reward, normalize_sns_platforms, survey_url_key

GF = "https://docs.google.com/forms/d/e/1FAIpQLSc_ABCDEFGHIJKLMNOP/viewform"


# ---- survey_url_key -------------------------------------------------------
@pytest.mark.parametrize(
    "variant",
    [
        GF,
        GF + "?usp=sf_link",
        GF.replace("https://", "http://"),
        "https://docs.google.com/forms/d/e/1FAIpQLSc_ABCDEFGHIJKLMNOP/formResponse",
        "https://DOCS.google.com/forms/d/e/1FAIpQLSc_ABCDEFGHIJKLMNOP/viewform/?utm_source=x#top",
    ],
)
def test_google_form_variants_share_one_key(variant):
    assert survey_url_key(variant) == "google-form:e/1FAIpQLSc_ABCDEFGHIJKLMNOP"


def test_naver_form_and_generic_url_keys():
    a = survey_url_key("https://form.naver.com/response/AbCdEf123456?attachType=link")
    b = survey_url_key("http://m.form.naver.com/response/AbCdEf123456")
    assert a == b == "naver-form:AbCdEf123456"
    assert survey_url_key("https://www.example.com/survey/?utm_campaign=a&id=7") == "example.com/survey?id=7"
    assert survey_url_key("https://example.com/survey?id=8") != survey_url_key("https://example.com/survey?id=7")
    assert survey_url_key(None) is None and survey_url_key("not a url") is None


# ---- 보상 / SNS 정규화 ------------------------------------------------------
def test_has_reward_is_always_decided():
    assert derive_has_reward(None, "커피 쿠폰 100명") == 1
    assert derive_has_reward(True, None) == 1
    assert derive_has_reward("false", "") == 0
    assert derive_has_reward(None, None) == 0  # 보상 언급 없음 → 없음 (NULL 아님)


def test_sns_platforms_normalization():
    assert normalize_sns_platforms(None, "유튜브 구독 + 좋아요·댓글 인증") == ["youtube"]
    assert normalize_sns_platforms(None, "X(리트윗) 및 인스타그램 팔로우") == ["x", "instagram"]
    assert normalize_sns_platforms(["YouTube", "트위터"], None) == ["x", "youtube"]
    assert normalize_sns_platforms(None, "참여자 중 10x 확률 당첨") == []  # '10x'는 X가 아니다
    assert normalize_sns_platforms(["other", "instagram"], None) == ["instagram"]
    assert normalize_sns_platforms("밴드", None) == ["other"]


def test_extracted_item_gets_reward_and_platforms(monkeypatch):
    hermes = json.dumps({"is_survey": True, "surveys": [{
        "title": "설문", "survey_url": GF, "reward": None, "has_reward": None,
        "requires_sns_post": None, "sns_platforms": [], "sns_post_details": "유튜브 채널 구독 인증",
    }]})
    monkeypatch.setattr(collect.subprocess, "run", lambda *a, **k: collect.subprocess.CompletedProcess(a[0], 0, hermes, ""))
    item = collect.extract_surveys("https://x.com/u/status/1", "본문")[0]
    assert item["has_reward"] == 0
    assert item["sns_platforms"] == ["youtube"]
    assert item["requires_sns_post"] == 1


# ---- 저장 시 중복 금지 -------------------------------------------------------
def test_save_survey_rejects_same_survey_from_another_post(client):
    collect.save_survey("https://x.com/a/status/1", "본문", {"title": "A", "survey_url": GF})
    with pytest.raises(collect.DuplicateSurveyError) as exc:
        collect.save_survey("https://x.com/b/status/2", "본문", {"title": "A2", "survey_url": GF + "?usp=sf_link"})
    assert exc.value.existing_id == 1
    # 같은 게시물 재저장(갱신)은 허용
    collect.save_survey("https://x.com/a/status/1", "수정 본문", {"title": "A 수정", "survey_url": GF})
    assert client.get("/api/surveys").json()["total"] == 1


def test_short_url_is_resolved_before_dedup(client, monkeypatch):
    monkeypatch.setattr(collect, "_head_location", lambda url, timeout: GF + "?usp=send_form" if "forms.gle" in url else None)
    assert collect.resolve_short_url("https://forms.gle/abc123") == GF + "?usp=send_form"


def test_api_collect_duplicate_returns_409(client, monkeypatch):
    collect.save_survey("https://x.com/a/status/1", "본문", {"title": "A", "survey_url": GF})
    monkeypatch.setattr(main, "extract_survey", lambda url, text: {"is_survey": True, "title": "A", "survey_url": GF + "?usp=sf_link"})
    res = client.post("/api/admin/collect", json={"source_url": "https://x.com/b/status/9", "source_text": "본문"})
    assert res.status_code == 409
    assert res.json()["detail"]["existing_id"] == 1
    assert client.get("/api/surveys").json()["total"] == 1


# ---- API: 로그인 필터, 응답 필드 ------------------------------------------------
def _seed_login_variants():
    for i, login in enumerate((1, 0, None), start=1):
        collect.save_survey(
            f"https://x.com/s/status/{i}", "본문",
            {"title": f"S{i}", "survey_url": f"https://example.com/s/{i}", "requires_login": login,
             "reward": "기프티콘" if i == 1 else None, "sns_post_details": "유튜브 구독" if i == 2 else None},
        )


@pytest.mark.parametrize("value,titles", [("true", ["S1"]), ("false", ["S2"]), ("unknown", ["S3"])])
def test_list_filters_by_requires_login(client, value, titles):
    _seed_login_variants()
    body = client.get(f"/api/surveys?requires_login={value}").json()
    assert [i["title"] for i in body["items"]] == titles
    assert body["total"] == 1


def test_list_rejects_invalid_login_filter(client):
    assert client.get("/api/surveys?requires_login=maybe").status_code == 422


def test_list_and_detail_expose_reward_and_platforms(client):
    _seed_login_variants()
    items = {i["title"]: i for i in client.get("/api/surveys").json()["items"]}
    assert (items["S1"]["has_reward"], items["S2"]["has_reward"]) == (1, 0)
    assert items["S2"]["sns_platforms"] == ["youtube"] and items["S2"]["requires_sns_post"] == 1
    assert items["S3"]["sns_platforms"] == []
    detail = client.get(f"/api/surveys/{items['S2']['id']}").json()
    assert detail["sns_platforms"] == ["youtube"]


# ---- 수집기: 정규화 키 기준 중복 차단 ----------------------------------------------
def test_collector_skips_url_variants_and_in_post_duplicates(tmp_path, monkeypatch):
    db_path = tmp_path / "c.db"
    monkeypatch.setattr(collect, "DB_PATH", db_path)
    with sqlite3.connect(db_path) as conn:
        init_db(conn)
        migrate_db(conn)
    collect.save_survey("https://x.com/old/status/1", "본문", {"title": "기존", "survey_url": GF})

    items = [{"id": i, "text": "설문", "username": "t", "permanentUrl": f"https://x.com/t/status/{i}"} for i in ("71", "72")]
    monkeypatch.setattr(collect_x, "run_x_search",
                        lambda kw, limit=10: {"ok": True, "items": items} if kw == "설문조사" else {"ok": True, "items": []})
    other = "https://example.com/new-survey"

    def extract(url, text, **kw):
        if url.endswith("/71"):  # 기존 설문의 URL 변형
            return [{"title": "변형", "survey_url": GF + "?usp=sf_link"}]
        return [{"title": "새 설문", "survey_url": other}, {"title": "같은 글 중복", "survey_url": other + "/"}]

    monkeypatch.setattr(collect, "extract_surveys", extract)
    code, summary = collect_x.run_collection(accounts=(), include_following=False,
                                             data_dir=tmp_path / "d", db_path=db_path)
    assert summary["saved"] == 1
    with sqlite3.connect(db_path) as conn:
        titles = [r[0] for r in conn.execute("SELECT title FROM surveys ORDER BY id")]
    assert titles == ["기존", "새 설문"]


# ---- 마이그레이션 백필 ------------------------------------------------------------
def test_migration_backfills_existing_rows_and_reports_duplicates(tmp_path, capsys):
    db_path = tmp_path / "m.db"
    with sqlite3.connect(db_path) as conn:
        init_db(conn)
        # 새 컬럼이 없던 시절의 행 (survey_url_key/has_reward/sns_platforms 없음)
        conn.executemany(
            "INSERT INTO surveys (source_url, source_text, survey_url, reward, sns_post_details, requires_sns_post) VALUES (?,?,?,?,?,?)",
            [
                ("https://x.com/a/status/1", "t", GF, "상품권", "X: 리포스트 및 하트", 1),
                ("https://x.com/b/status/2", "t", GF + "?usp=sf_link", None, None, None),  # 기존 중복
                ("https://x.com/c/status/3", "t", "https://example.com/z", None, None, 1),
            ],
        )
        migrate_db(conn)
        rows = conn.execute("SELECT id, survey_url_key, has_reward, sns_platforms FROM surveys ORDER BY id").fetchall()
        statuses = [r[0] for r in conn.execute("SELECT status FROM surveys ORDER BY id")]
        indexes = {r[1] for r in conn.execute("PRAGMA index_list(surveys)")}
    assert rows[0] == (1, "google-form:e/1FAIpQLSc_ABCDEFGHIJKLMNOP", 1, '["x"]')
    assert rows[1] == (2, None, 0, "[]")  # 기존 중복은 삭제하지 않고 키만 비운다
    assert rows[2] == (3, "example.com/z", 0, '["other"]')
    assert "idx_surveys_survey_url_key" in indexes
    assert statuses == ["active", "duplicate", "active"]
    assert "id=2 duplicates id=1" in capsys.readouterr().out

    with sqlite3.connect(db_path) as conn:  # 멱등
        migrate_db(conn)


def test_marked_duplicates_hidden_from_list_and_stats(client):
    collect.save_survey("https://x.com/a/status/1", "본문", {"title": "원본", "survey_url": GF})
    collect.save_survey("https://x.com/b/status/2", "본문", {"title": "중복", "survey_url": "https://example.com/q"})
    with sqlite3.connect(collect.DB_PATH) as conn:
        conn.execute("UPDATE surveys SET status = 'duplicate' WHERE title = '중복'")
    assert [i["title"] for i in client.get("/api/surveys").json()["items"]] == ["원본"]
    assert client.get("/api/stats").json()["total"] == 1
    assert client.get("/api/surveys/2").status_code == 404  # 공개 상세에서도 중복은 제외
    assert client.get("/api/admin/surveys/2").status_code == 200
