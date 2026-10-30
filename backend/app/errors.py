import httpx
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

_HTTP_ERRORS = {
    404: ("NOT_FOUND", "요청한 주소를 찾을 수 없습니다."),
    405: ("METHOD_NOT_ALLOWED", "허용되지 않는 요청 방식입니다."),
}


class ApiError(Exception):
    def __init__(self, status_code: int, code: str, message: str):
        self.status_code = status_code
        self.code = code
        self.message = message


def _error(status_code: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(status_code=status_code, content={"error": {"code": code, "message": message}})


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _api_error(_: Request, exc: ApiError) -> JSONResponse:
        return _error(exc.status_code, exc.code, exc.message)

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        code, message = _HTTP_ERRORS.get(exc.status_code, ("HTTP_ERROR", "요청을 처리하지 못했습니다."))
        return _error(exc.status_code, code, message)

    # One error envelope for the whole API instead of FastAPI's default 422 body (API.md 공통)
    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, __: RequestValidationError) -> JSONResponse:
        return _error(400, "INVALID_REQUEST", "요청 값이 올바르지 않습니다.")

    # Supabase calls go through httpx; without this they surface as a bare 500 that skips CORS headers
    @app.exception_handler(httpx.ConnectError)
    @app.exception_handler(httpx.TimeoutException)
    @app.exception_handler(httpx.RemoteProtocolError)
    async def _db_unavailable(_: Request, __: httpx.HTTPError) -> JSONResponse:
        return _error(503, "DB_UNAVAILABLE", "잠시 저장소에 연결하지 못했습니다. 다시 시도해 주세요.")
