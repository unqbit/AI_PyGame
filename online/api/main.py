"""API 앱. uvicorn이 `api.main:app`을 띄운다.

uvicorn --app-dir online api.main:app --uds /run/aipygame-api/api.sock
"""

import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException

from api import (
    auth,
    companies,
    counts,
    leave,
    me,
    my_records,
    notices,
    ping,
    recheck,
    records,
    rename,
    settings,
    stats,
    terms,
)

WRITES = {"POST", "PATCH", "DELETE"}


def check_secrets():
    """켜기 전에 비밀값이 모두 넘어왔는지 본다. 값은 찍지 않고 빠진 이름만 알린다.

    도우미가 회사의 비밀값을 쥐면 이 서버에는 쿠키 키와 클라이언트 ID만 있으면 된다.
    """
    names = ["cookie-key"]
    if not settings.LOGIN_HELPER:
        names += list(companies.COMPANIES)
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
    app.state.memories = recheck.load()
    app.state.game_version = recheck.game_version()
    yield
    write_counts()


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


def write_counts():
    """모은 요청 수와 응답 시간을 적는다. DB에 닿지 않아도 요청은 그대로 답한다."""
    try:
        counts.flush()
    except Exception:  # 통계를 못 적어도 게임은 돈다
        logging.getLogger("api").warning("writing request counts failed")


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


@app.middleware("http")
async def count(request: Request, call_next):
    """요청마다 상태와 응답 시간을 세고, 1분마다 숫자 표에 적는다.

    guard보다 뒤에 더해 바깥에서 돈다. 그래서 guard가 막은 요청도 센다.
    """
    started = time.monotonic()
    try:
        response = await call_next(request)
    except Exception:
        counts.note_request(500, round((time.monotonic() - started) * 1000))
        raise
    counts.note_request(response.status_code, round((time.monotonic() - started) * 1000))
    if counts.flush_due():
        await run_in_threadpool(write_counts)
    return response


@app.exception_handler(HTTPException)
async def fail(request: Request, err: HTTPException):
    """오류는 HTTP 상태와 {"error": "<코드>"}로 알린다."""
    return JSONResponse({"error": err.detail}, status_code=err.status_code)


@app.exception_handler(RequestValidationError)
async def bad_body(request: Request, err: RequestValidationError):
    """본문이 JSON 객체가 아니거나 주소의 값이 틀리다."""
    return JSONResponse({"error": "body"}, status_code=400)


for module in (auth, me, rename, leave, records, my_records, terms, notices, ping, stats):
    app.include_router(module.router)
