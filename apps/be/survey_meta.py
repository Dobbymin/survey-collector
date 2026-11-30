"""설문 메타데이터 정규화: 중복 판별 키, 보상 여부, SNS/유튜브 플랫폼.

네트워크를 쓰지 않는 순수 함수만 둔다. 단축 URL 해제는 collect.resolve_short_url 담당.
"""

import json
import re
from urllib.parse import parse_qsl, urlencode, urlparse

# ---- 중복 판별 키 ---------------------------------------------------------

# 설문 내용과 무관한 추적·공유용 파라미터: 같은 설문이 다른 URL로 보이게 만든다.
_TRACKING_PARAMS = frozenset(
    {"usp", "fbclid", "gclid", "igshid", "si", "s", "t", "ref", "ref_src", "feature", "from", "share"}
)
_TRACKING_PREFIXES = ("utm_",)

_GOOGLE_FORM_RE = re.compile(r"^/forms/d/(e/)?([A-Za-z0-9_-]{10,})")
_NAVER_FORM_RE = re.compile(r"^/response/([A-Za-z0-9_-]{6,})")


def survey_url_key(url: object) -> str | None:
    """같은 설문이면 같은 값을 돌려주는 정규화 키. 판별 불가하면 None.

    - 스킴·대소문자·www·끝 슬래시·fragment 차이를 무시한다.
    - 추적 파라미터(utm_*, usp, fbclid 등)를 제거하고 나머지 쿼리는 정렬한다.
    - Google Forms(viewform/formResponse/edit 등)와 Naver Form은 폼 ID로 묶는다.
    """
    if not isinstance(url, str) or not url.strip():
        return None
    parsed = urlparse(url.strip())
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return None

    host = parsed.netloc.lower().split("@")[-1].split(":")[0]
    if host.startswith("www."):
        host = host[4:]
    path = re.sub(r"/{2,}", "/", parsed.path or "/")

    if host == "docs.google.com":
        m = _GOOGLE_FORM_RE.match(path)
        if m:
            return f"google-form:{'e/' if m.group(1) else ''}{m.group(2)}"
    if host in ("form.naver.com", "m.form.naver.com"):
        m = _NAVER_FORM_RE.match(path)
        if m:
            return f"naver-form:{m.group(1)}"

    query = sorted(
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=True)
        if k.lower() not in _TRACKING_PARAMS and not k.lower().startswith(_TRACKING_PREFIXES)
    )
    path = path.rstrip("/") or "/"
    return f"{host}{path}" + (f"?{urlencode(query)}" if query else "")


# ---- 보상 여부 ------------------------------------------------------------

_TRUE = {"true", "1", "yes", "y", "있음", "예"}
_FALSE = {"false", "0", "no", "n", "없음", "아니오", "아니요"}


def derive_has_reward(llm_value: object, reward_text: object) -> int:
    """보상 여부를 항상 1/0으로 확정한다 (NULL 없음).

    보상 설명이 있으면 1. 없으면 AI 판단을 따르고, 판단이 없으면 게시물에
    보상 언급이 없는 것으로 보고 0.
    """
    if isinstance(reward_text, str) and reward_text.strip():
        return 1
    if llm_value is True or (isinstance(llm_value, str) and llm_value.strip().lower() in _TRUE):
        return 1
    if llm_value is False or (isinstance(llm_value, str) and llm_value.strip().lower() in _FALSE):
        return 0
    return 0


# ---- SNS / 유튜브 플랫폼 ----------------------------------------------------

# 표시 순서 = 이 목록 순서. "youtube"는 UI에서 따로 강조한다.
SNS_PLATFORMS = ("x", "instagram", "youtube", "facebook", "tiktok", "threads", "naver_blog", "kakao", "other")

_PLATFORM_PATTERNS = (
    ("x", re.compile(r"(?<![0-9a-z])x(?![0-9a-z])|트위터|twitter|리트윗|리포스트|retweet|repost|알티|\brt\b", re.I)),
    ("instagram", re.compile(r"인스타|instagram|insta\b", re.I)),
    ("youtube", re.compile(r"유튜브|youtube|you tube|유튭", re.I)),
    ("facebook", re.compile(r"페이스북|facebook|\bfb\b", re.I)),
    ("tiktok", re.compile(r"틱톡|tiktok|tik tok", re.I)),
    ("threads", re.compile(r"스레드|threads", re.I)),
    ("naver_blog", re.compile(r"블로그|blog", re.I)),
    ("kakao", re.compile(r"카카오|카톡|kakao", re.I)),
)


def platforms_from_text(text: object) -> list[str]:
    """자유 텍스트(sns_post_details 등)에서 플랫폼을 찾아 정해진 순서로 돌려준다."""
    if not isinstance(text, str) or not text.strip():
        return []
    found = {name for name, pattern in _PLATFORM_PATTERNS if pattern.search(text)}
    return [p for p in SNS_PLATFORMS if p in found]


def normalize_sns_platforms(value: object, details_text: object = None) -> list[str]:
    """AI가 준 플랫폼 목록(문자열/배열)과 상세 텍스트를 합쳐 정규화한다."""
    items: list[str] = []
    if isinstance(value, str):
        items = [value]
    elif isinstance(value, (list, tuple)):
        items = [v for v in value if isinstance(v, str)]
    found: set[str] = set()
    for raw in items:
        key = raw.strip().lower().replace(" ", "_")
        if key in SNS_PLATFORMS:
            found.add(key)
        else:
            matched = platforms_from_text(raw)
            found.update(matched or (["other"] if key else []))
    found.update(platforms_from_text(details_text))
    if len(found) > 1:
        found.discard("other")
    return [p for p in SNS_PLATFORMS if p in found]


def dump_platforms(platforms: list[str]) -> str:
    return json.dumps(platforms)


def load_platforms(raw: object) -> list[str]:
    if not isinstance(raw, str) or not raw:
        return []
    try:
        value = json.loads(raw)
    except json.JSONDecodeError:
        return []
    return [p for p in value if p in SNS_PLATFORMS] if isinstance(value, list) else []
