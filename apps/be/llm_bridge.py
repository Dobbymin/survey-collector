"""도구 없는 단일 LLM 요청. Hermes 런타임의 Python으로 실행한다 (프로젝트 venv 아님).

`hermes -z`는 도구·메모리를 불러오고 승인을 자동 통과시키므로, 외부 게시물이 섞인
프롬프트에는 쓰지 않는다. 여기서는 call_llm에 tools를 넘기지 않아 모델 응답으로
실행되는 것이 없다. stdin: 프롬프트, stdout: 응답 본문.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.expanduser("~"), ".hermes", "hermes-agent"))
sys._hermes_pin_default_home = True

import hermes_bootstrap  # noqa: E402,F401  (Hermes 의존성 경로 설정)
from hermes_constants import get_default_hermes_root  # noqa: E402

os.environ.setdefault("HERMES_HOME", str(get_default_hermes_root()))

from hermes_cli.env_loader import load_hermes_dotenv  # noqa: E402

load_hermes_dotenv()

from agent.auxiliary_client import call_llm, extract_content_or_reasoning  # noqa: E402


def main() -> int:
    try:
        response = call_llm(messages=[{"role": "user", "content": sys.stdin.read()}], timeout=150)
    except Exception as exc:
        # collect.run_hermes가 이 문구로 rate limit을 구분한다.
        if getattr(exc, "status_code", None) == 429:
            print("HTTP 429", file=sys.stderr)
        raise
    text = (extract_content_or_reasoning(response) or "").strip()
    if not text:
        return 1
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
