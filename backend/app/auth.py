from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.errors import ApiError

# HTTPBearer (not a plain Header parameter) so that /docs shows the Authorize button:
# Swagger UI never sends a header parameter named Authorization.
_bearer = HTTPBearer(auto_error=False, description="F7 전 임시 토큰: 아무 값이나 넣는다 (예: test)")


# shortcut: accepts any non-empty bearer token, replace with Supabase Auth in F7-1
def require_token(credentials: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> str:
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials.strip():
        raise ApiError(401, "UNAUTHORIZED", "인증 토큰이 필요합니다.")
    return credentials.credentials.strip()
