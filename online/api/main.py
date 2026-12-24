"""API 앱. uvicorn이 `api.main:app`을 띄운다.

uvicorn --app-dir online api.main:app --uds /run/aipygame-api/api.sock
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from api import auth, companies, me, official, public, records, settings

WRITES = {"POST", "PATCH", "DELETE"}


def check_secrets():
    """켜기 전에 비밀값이 모두 넘어왔는지 본다. 값은 찍지 않고 빠진 이름만 알린다."""
    names = ["cookie-key"] + list(companies.COMPANIES)
    missing = [name for name in names if not settings.secret(name)]
    missing += [
        f"AIPYGAME_{name.upper()}_CLIENT_ID"
        for name in companies.COMPANIES
        if not settings.client_id(name)
    ]
    if missing:
        raise RuntimeError("missing settings: " + ", ".join(missing))


@asynccontextmanager
async def lifespan(app):
    check_secrets()
    app.state.memories = official.load()
    app.state.game_version = official.game_version()
    yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def guard(request: Request, call_next):
    """쓰기 요청은 게임 페이지에서 온 것만, 본문은 정한 크기까지만 받는다."""
    if request.method in WRITES and request.headers.get("origin") != settings.ORIGIN:
        return JSONResponse({"error": "bad_origin"}, status_code=403)
    size = request.headers.get("content-length", "0")
    if not size.isdigit() or int(size) > settings.MAX_BODY:
        return JSONResponse({"error": "too_big"}, status_code=413)
    if "chunked" in request.headers.get("transfer-encoding", ""):
        return JSONResponse({"error": "too_big"}, status_code=413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(HTTPException)
async def fail(request: Request, err: HTTPException):
    """오류는 HTTP 상태와 {"error": "<코드>"}로 알린다."""
    return JSONResponse({"error": err.detail}, status_code=err.status_code)


@app.exception_handler(RequestValidationError)
async def bad_body(request: Request, err: RequestValidationError):
    """본문이 JSON 객체가 아니거나 주소의 값이 틀리다."""
    return JSONResponse({"error": "body"}, status_code=400)


for module in (auth, me, records, public):
    app.include_router(module.router)
