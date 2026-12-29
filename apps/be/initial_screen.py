"""Inert, read-only first-page HTML. State-changing controls stay disabled until React mounts."""
from datetime import date, datetime
from html import escape
from string import Template
from urllib.parse import urlsplit
import re

from public_catalog import KST, safe_url, AGENT_REQUESTS

SHELL = Template(
    '<span class="sr-only" role="status">설문 목록을 표시했어요. 조작 기능을 준비하는 중이에요.</span>'
    '<div class="min-h-dvh bg-[var(--surface-primary)] text-[var(--text-primary)]">'
    '<header class="sticky top-0 z-20 border-b border-[var(--border-subtle)] bg-white">'
    '<div class="survey-header mx-auto max-w-4xl px-4 sm:px-6">'
    '<a class="survey-brand" href="/" aria-label="설문 모아보기 홈">설문 모아보기</a>'
    '<nav class="survey-navigation" aria-label="주 내비게이션">'
    '<a class="survey-nav-link is-current" href="/" aria-current="location">설문</a>'
    '<a class="survey-nav-link" href="/history">내 참여 기록</a>'
    '</nav>'
    '<a class="seed-action-button seed-action-button--variant_neutralOutline seed-action-button--size_medium seed-action-button--layout_withText seed-action-button--size_medium-layout_withText survey-button survey-outline-action survey-admin-link" href="/admin">운영자</a>'
    '</div>'
    '</header>'
    '<main class="survey-main mx-auto w-full max-w-4xl px-4 sm:px-6" id="main-content">'
    '<section class="survey-page space-y-4">'
    '<div class="flex flex-wrap items-baseline justify-between gap-2">'
    '<h1 class="survey-page-title">설문 목록</h1>'
    '<p class="survey-count-slot text-xs font-medium text-[var(--text-secondary)] tabular-nums">표시 ${count}건 / 조회 ${total}건</p>'
    '</div>'
    '<div class="survey-segment-group survey-scope-segments">'
    '<button class="survey-segment" type="button" disabled="" aria-pressed="true">기본 추천</button>'
    '<button class="survey-segment" type="button" disabled="" aria-pressed="false">오늘 또는 내일 마감</button>'
    '<button class="survey-segment" type="button" disabled="" aria-pressed="false">전체 설문</button>'
    '</div>'
    '<section class="survey-agent-panel space-y-3">'
    '<div class="flex flex-wrap items-center justify-between gap-2">'
    '<h2 class="survey-section-title">AI에게 설문 참여 맡기기</h2>'
    '<a class="survey-document-link" href="/agent.md" target="_blank" rel="noopener noreferrer">설문 안내 문서</a>'
    '</div>'
    '<p class="survey-agent-preview break-words text-sm text-[var(--text-secondary)] line-clamp-3">$prompt</p>'
    '<div class="survey-agent-actions flex flex-wrap gap-2">'
    '<button class="seed-action-button seed-action-button--variant_brandSolid seed-action-button--size_medium seed-action-button--layout_withText seed-action-button--size_medium-layout_withText survey-button survey-primary-action" type="button" disabled="">요청문 복사</button>'
    '<button class="seed-action-button seed-action-button--variant_neutralOutline seed-action-button--size_medium seed-action-button--layout_withText seed-action-button--size_medium-layout_withText survey-button survey-outline-action" type="button" disabled="">전문 보기</button>'
    '</div>'
    '</section>'
    '<div class="space-y-3">'
    '<div class="survey-segment-group survey-status-segments">'
    '<button class="survey-segment" type="button" disabled="" aria-pressed="false">전체</button>'
    '<button class="survey-segment" type="button" disabled="" aria-pressed="true">미참여</button>'
    '<button class="survey-segment" type="button" disabled="" aria-pressed="false">참여 완료</button>'
    '</div>'
    '<div class="flex flex-wrap items-center gap-2">'
    '<input class="survey-input min-w-0 basis-full sm:basis-auto sm:min-w-48 flex-1" disabled="" type="search" placeholder="설문 제목이나 내용 검색">'
    '<select class="survey-input survey-filter-select" disabled="">'
    '<option>마감일순</option>'
    '</select>'
    '</div>'
    '</div>'
    '<div class="survey-list">$rows</div>$more</section>'
    '</main>'
    '</div>'
)
ROW = Template(
    '<article class="seed-list-item__root seed-list-item__root--highlighted_false survey-row" data-survey-id="$id" data-status="NOT_STARTED" data-progress="OPEN" data-deadline="$date" data-source="$source" data-reward="$raw_reward" data-has-reward="$has_reward" data-requires-login="0" data-sns-platforms="$platforms">'
    '<div class="seed-list-item__content seed-list-item__content--highlighted_false min-w-0">'
    '<p class="survey-reward line-clamp-2 break-words sm:line-clamp-1 $reward_class" title="$reward">$reward</p>'
    '<div class="survey-meta min-w-0">'
    '<a class="seed-list-item__title seed-list-item__title--highlighted_false survey-row-title" href="/surveys/$id" title="$title" aria-label="설문 상세 보기: $title">$title</a>'
    '<div class="flex flex-wrap items-center gap-1.5">'
    '<div class="survey-condition" aria-label="참여 조건">'
    '<span class="survey-condition-label">조건</span>'
    '<span class="$condition_class">$condition</span>'
    '</div>'
    '</div>'
    '</div>'
    '</div>'
    '<p class="survey-deadline text-right tabular-nums">'
    '<span class="block text-sm font-bold $deadline_class">$deadline_label</span>'
    '<time class="block max-w-28 truncate text-xs text-[var(--text-muted)]" datetime="$date" title="$date">$date</time>'
    '</p>'
    '<div class="survey-row-actions flex flex-wrap items-center justify-end gap-2">$open_link<button class="seed-action-button seed-action-button--variant_neutralOutline seed-action-button--size_medium seed-action-button--layout_withText seed-action-button--size_medium-layout_withText survey-button survey-outline-action" type="button" disabled="" aria-label="참여 완료로 표시: $title">'
    '<span class="survey-action-desktop">완료 처리</span>'
    '<span class="survey-action-mobile" aria-hidden="true">완료</span>'
    '</button>'
    '</div>'
    '</article>'
)
OPEN_LINK = Template(
    '<a class="seed-action-button seed-action-button--variant_neutralWeak seed-action-button--size_medium seed-action-button--layout_withText seed-action-button--size_medium-layout_withText survey-button survey-weak-action" href="$survey_url" aria-label="설문 열기: $title" target="_blank" rel="noopener noreferrer">'
    '<span class="survey-action-desktop">설문 열기</span>'
    '<span class="survey-action-mobile" aria-hidden="true">열기</span>'
    '</a>'
)

PLATFORM_LABELS = {"x":"X","instagram":"인스타그램","youtube":"유튜브","facebook":"페이스북","tiktok":"틱톡","threads":"스레드","naver_blog":"네이버 블로그","kakao":"카카오","other":"기타 SNS"}
MORE = '<button class="seed-action-button seed-action-button--variant_neutralOutline seed-action-button--size_medium seed-action-button--layout_withText seed-action-button--size_medium-layout_withText survey-button survey-outline-action w-full" type="button" disabled>더 보기</button>'


def condition_text(row):
    platforms = row["sns_platforms"] or []
    youtube = "youtube" in platforms
    sns = [p for p in platforms if p != "youtube"]
    login = {1: "로그인 필요", 0: "로그인 불필요"}.get(row["requires_login"], "로그인 미확인")
    if sns:
        sns_label = "SNS 필요 (" + ", ".join(PLATFORM_LABELS.get(p,p) for p in sns) + ")"
    elif row["requires_sns_post"] == 1 and not youtube:
        sns_label = "SNS 필요"
    elif row["requires_sns_post"] == 0 and not platforms:
        sns_label = "SNS 불필요"
    elif not youtube:
        sns_label = "SNS 미확인"
    else:
        sns_label = ""
    if row["requires_login"] == 0 and row["requires_sns_post"] == 0 and not platforms:
        return "로그인, SNS 불필요", ""
    labels = [login, sns_label, "유튜브 필요" if youtube else ""]
    required = row["requires_login"] == 1 or bool(platforms) or row["requires_sns_post"] == 1
    return " / ".join(x for x in labels if x), "survey-condition-required" if required else ""


def render_row(row, today):
    # Only normal first-page rows are previewed; otherwise defer to the full app.
    raw = row["deadline_sort"]
    if (row["progress"] != "OPEN" or not isinstance(raw, str)
            or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw)):
        raise ValueError("unsupported initial row")
    days = (date.fromisoformat(raw) - today).days
    if days < 0 or not isinstance(row["id"], int) or row["id"] <= 0:
        raise ValueError("unsupported initial row")
    title = escape((row["title"] or "").strip() or "제목 없는 설문")
    raw_reward = row["reward"] or ""
    has_reward = row["has_reward"] == 1
    reward = (raw_reward.strip() or "보상 있음 (내용 미기재)") if has_reward else "보상 없음"
    author = (row["source_author"] or "").strip()
    if author:
        source = author if author.startswith("@") else "@" + author
    else:
        host = urlsplit(row["source_url"] or "").hostname
        source = host.removeprefix("www.") if host else "출처 미상"
    condition, condition_class = condition_text(row)
    href = safe_url(row["survey_url"])
    open_link = OPEN_LINK.substitute(title=title,survey_url=escape(href)) if href else ""
    return ROW.substitute(id=row["id"], title=title,date=raw,source=escape(source),raw_reward=escape(raw_reward),
                          has_reward=int(has_reward),platforms=escape(",".join(row["sns_platforms"] or [])),
                          reward=escape(reward),reward_class="text-[var(--text-primary)]" if has_reward else "text-[var(--text-muted)]",
                          condition=escape(condition),condition_class=condition_class,deadline_label="D-Day" if days==0 else f"D-{days}",
                          deadline_class="text-red-600" if days<=1 else "text-[var(--text-primary)]",open_link=open_link)


def render_initial_screen(page, now=None):
    if not page["items"]:
        return ""
    today=(now or datetime.now(KST)).date()
    try:
        rows="".join(render_row(row,today) for row in page["items"])
    except (ValueError,TypeError,KeyError):
        return ""
    content=SHELL.substitute(count=len(page["items"]), total=page["total"],prompt=escape(AGENT_REQUESTS["request"]),
                             rows=rows,more=MORE if page["total"]>len(page["items"]) else "")
    return '<template id="survey-initial-screen">'+content+'</template>'
