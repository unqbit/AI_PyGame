"""소셜 로그인, 첫 로그인(가입), 로그아웃."""

import secrets

from fastapi import APIRouter, Body, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse, Response
from psycopg import errors

from api import companies, counts, db, loginlog, members, nickname, settings, signing, terms
from api.me import me_body

router = APIRouter()

LOGIN_COOKIE = "login"
SIGNUP_COOKIE = "signup"
LOGIN_PATH = "/api/auth/"  # 로그인 쿠키는 이 아래 주소에만 간다


def go(path):
    """페이지로 보내는 응답. 302다."""
    return RedirectResponse(path, status_code=302)


def need_company(company):
    if company not in companies.COMPANIES:
        raise HTTPException(404, "company")


@router.get("/api/auth/{company}")
def start_login(company: str):
    need_company(company)
    state = secrets.token_urlsafe(24)
    verifier = secrets.token_urlsafe(48)
    response = go(companies.login_url(company, state, verifier))
    values = {"company": company, "state": state, "verifier": verifier}
    response.set_cookie(
        LOGIN_COOKIE,
        signing.sign(LOGIN_COOKIE, values, settings.LOGIN_MINUTES),
        max_age=settings.LOGIN_MINUTES * 60,
        path=LOGIN_PATH,
        secure=True,
        httponly=True,
        samesite="lax",
    )
    return response


def forget_login(response):
    """로그인 도중에 쓴 쿠키를 지운다."""
    response.delete_cookie(LOGIN_COOKIE, path=LOGIN_PATH, secure=True, httponly=True)


def failed(company):
    with db.connect() as conn:
        counts.add(conn, "login_failed", company)
    loginlog.note(company, None, loginlog.FAILURE)
    response = go("/login.html?error=login")
    forget_login(response)
    return response


@router.get("/api/auth/{company}/callback")
def finish_login(company: str, request: Request):
    """회사에서 돌아온 로그인을 마친다.

    회원이면 로그인하고, 처음 온 사람이면 첫 로그인으로 보낸다.
    """
    need_company(company)
    user = company_user(company, request)
    if user is None:
        return failed(company)
    with db.connect() as conn:
        member = db.one(
            conn,
            "SELECT m.* FROM links l JOIN members m ON m.id = l.member_id"
            " WHERE l.company = %s AND l.company_user_id = %s",
            (company, user),
        )
        if member is None:
            response = first_visit(conn, company, user)
        else:
            response = member_login(conn, company, member)
    forget_login(response)
    return response


def company_user(company, request):
    """로그인 쿠키와 회사가 돌려준 state, code를 맞춰 보고 그 회사의 사용자 번호를 받는다.
    맞지 않거나 회사에서 받지 못하면 None이다."""
    saved = signing.unsign(LOGIN_COOKIE, request.cookies.get(LOGIN_COOKIE))
    state = request.query_params.get("state", "")
    code = request.query_params.get("code", "")
    if not saved or saved["company"] != company or not code:
        return None
    if not secrets.compare_digest(saved["state"], state):
        return None
    try:
        return companies.user_id(company, code, saved["verifier"])
    except Exception:  # 회사 쪽 어떤 오류든 로그인 실패로 알린다
        return None


def first_visit(conn, company, user):
    """처음 온 사람을 보낸다.

    다시 가입을 막은 계정이면 막은 번호를 보이고, 아니면 첫 로그인 페이지로 보낸다.
    """
    blocked = blocked_number(conn, company, user)
    if blocked is not None:
        counts.add(conn, "signup_blocked")
        loginlog.note(company, None, loginlog.FAILURE)
        return go(f"/login.html?blocked={blocked}")
    counts.add(conn, "signup_start", company)
    response = go("/welcome.html")
    values = {"company": company, "user": user}
    response.set_cookie(
        SIGNUP_COOKIE,
        signing.sign(SIGNUP_COOKIE, values, settings.LOGIN_MINUTES),
        max_age=settings.LOGIN_MINUTES * 60,
        path="/api/",
        secure=True,
        httponly=True,
        samesite="lax",
    )
    return response


def member_login(conn, company, member):
    """회원: 새 로그인을 열고 보드로 보낸다. 탈퇴를 기다리거나 약관이 바뀌었으면 로그인 페이지로
    보내 페이지가 물을 것을 띄우게 한다."""
    token = members.new_session(conn, member["id"])
    if token is None:
        # 다른 곳에 살아 있던 로그인과 함께 이 로그인도 끝냈다
        loginlog.note(company, member["id"], loginlog.BOTH_OUT)
        response = go("/login.html?error=both")
        members.clear_session_cookie(response)
        return response
    counts.add(conn, "login", company)
    counts.visit(conn, member)
    loginlog.note(company, member["id"], loginlog.SUCCESS)
    if member["leave_at"] is None and terms.terms_ok(conn, member["id"]):
        response = go("/board.html")
    else:
        response = go("/login.html")
    members.set_session_cookie(response, token)
    return response


def blocked_number(conn, company, user):
    """영구 정지로 다시 가입을 막은 소셜 계정이면 막은 번호, 아니면 None이다."""
    row = db.one(conn, "SELECT blocked_number(%s, %s) AS number", (company, user))
    return row["number"]


def read_agree(body):
    """가입할 때 보낸 동의: 나이 확인과 {종류: 판}."""
    agree = body.get("agree")
    if not isinstance(agree, dict) or agree.get("age") is not True:
        raise HTTPException(400, "agree")
    return {kind: version for kind, version in agree.items() if kind != "age"}


@router.post("/api/signup", status_code=201)
def signup(request: Request, body: dict = Body(...)):  # noqa: B008
    saved = signing.unsign(SIGNUP_COOKIE, request.cookies.get(SIGNUP_COOKIE))
    if not saved:
        raise HTTPException(401, "signup")
    name = nickname.clean(body.get("nickname"))
    sent = read_agree(body)
    with db.connect() as conn:
        # 첫 로그인 쿠키를 받은 뒤 막았을 수도 있어 가입할 때도 본다
        if blocked_number(conn, saved["company"], saved["user"]) is not None:
            counts.add(conn, "signup_blocked")
            conn.commit()
            raise HTTPException(403, "blocked")
        result, now = terms.check_versions(conn, sent)
        if result == "missing":
            raise HTTPException(400, "agree")
        if result == "old":
            raise HTTPException(409, "terms_old")
        nickname.lock_name(conn, name)
        nickname.check_free(conn, name)
        try:
            member = db.one(conn, "INSERT INTO members (nickname) VALUES (%s) RETURNING *", (name,))
            conn.execute(
                "INSERT INTO links (company, company_user_id, member_id) VALUES (%s, %s, %s)",
                (saved["company"], saved["user"], member["id"]),
            )
        except errors.UniqueViolation as err:
            if "links" in str(err.diag.table_name):
                raise HTTPException(409, "already_member") from None
            raise HTTPException(409, "nickname_taken") from None
        terms.agree(conn, member["id"], now)
        counts.add(conn, "signup", saved["company"])
        counts.visit(conn, member)
        token = members.new_session(conn, member["id"])
        loginlog.note(saved["company"], member["id"], loginlog.SUCCESS)
        response = JSONResponse(me_body(conn, member), status_code=201)
    members.set_session_cookie(response, token)
    response.delete_cookie(SIGNUP_COOKIE, path="/api/", secure=True, httponly=True)
    return response


@router.post("/api/logout", status_code=204)
def logout(request: Request):
    with db.connect() as conn:
        members.need_member(
            conn, request, leaving_ok=True, old_terms_ok=True, stopped_ok=True, rename_ok=True
        )
        members.delete_session(conn, request)
    response = Response(status_code=204)
    members.clear_session_cookie(response)
    return response
