"""Fail-closed administrator boundary. HTTPS terminates at the reverse proxy."""
import os
import secrets
from urllib.parse import urlsplit
from fastapi import Depends, HTTPException, Request, Response
from fastapi.security import HTTPBasic, HTTPBasicCredentials

basic = HTTPBasic(auto_error=False, realm="Survey administration")


def require_admin(request: Request, response: Response, credentials: HTTPBasicCredentials | None = Depends(basic)):
    username = os.environ.get("SURVEY_ADMIN_USERNAME")
    password = os.environ.get("SURVEY_ADMIN_PASSWORD")
    if not username or not password:
        raise HTTPException(503, "운영자 인증이 설정되지 않았습니다.", headers={"Cache-Control": "no-store"})
    valid_user = credentials is not None and secrets.compare_digest(credentials.username.encode(), username.encode())
    valid_password = credentials is not None and secrets.compare_digest(credentials.password.encode(), password.encode())
    if not valid_user or not valid_password:
        raise HTTPException(401, "운영자 인증이 필요합니다.", headers={"WWW-Authenticate": 'Basic realm="Survey administration"', "Cache-Control": "no-store"})
    if request.method not in ("GET", "HEAD"):
        origin = request.headers.get("origin")
        if origin is not None:
            try:
                parsed = urlsplit(origin)
                _ = parsed.port
            except ValueError:
                raise HTTPException(403, "유효하지 않은 출처입니다.")
            local = parsed.hostname in ("127.0.0.1", "localhost", "::1")
            if parsed.netloc != request.headers.get("host") or parsed.scheme not in (("http", "https") if local else ("https",)) or parsed.path or parsed.query or parsed.fragment:
                raise HTTPException(403, "다른 출처의 쓰기 요청은 허용하지 않습니다.")
        if request.headers.get("sec-fetch-site") == "cross-site":
            raise HTTPException(403, "다른 출처의 쓰기 요청은 허용하지 않습니다.")
    response.headers["Cache-Control"] = "no-store"
