from fastapi import Header

from app.errors import ApiError


# shortcut: accepts any non-empty bearer token, replace with Supabase Auth in F7-1
def require_token(authorization: str | None = Header(None)) -> str:
    scheme, _, token = (authorization or "").partition(" ")
    if scheme != "Bearer" or not token.strip():
        raise ApiError(401, "UNAUTHORIZED", "인증 토큰이 필요합니다.")
    return token.strip()
