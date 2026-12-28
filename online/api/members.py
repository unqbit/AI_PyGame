"""로그인 상태(세션)와 회원 찾기.

쿠키 `session`의 값은 무작위 글자이고, DB에는 그 SHA-256만 둔다.
DB가 새어도 그 값으로 로그인할 수 없다.
"""

import hashlib
import secrets

from fastapi import HTTPException

from api import db, settings, terms

SESSION_COOKIE = "session"


def token_hash(token):
    return hashlib.sha256(token.encode("utf-8")).digest()


def new_session(conn, member_id):
    """세션을 하나 만들고 쿠키에 넣을 값을 돌려준다.

    한 회원에 로그인은 하나다. 이미 살아 있는 세션이 있으면 그것도 지우고 None을 돌려준다.
    그래서 다른 곳에서 로그인한 쪽도, 지금 로그인하려는 쪽도 로그아웃된다. 지난 세션은 없는
    것으로 본다. 거의 같은 때 둘이 로그인해도 UNIQUE가 뒤의 것을 기다리게 해 결과가 같다.
    """
    conn.execute("DELETE FROM sessions WHERE member_id = %s AND expires_at <= now()", (member_id,))
    token = secrets.token_urlsafe(32)
    made = conn.execute(
        "INSERT INTO sessions (token_hash, member_id, expires_at)"
        " VALUES (%s, %s, now() + make_interval(days => %s))"
        " ON CONFLICT (member_id) DO NOTHING RETURNING member_id",
        (token_hash(token), member_id, settings.SESSION_DAYS),
    ).fetchone()
    if made is None:
        delete_all_sessions(conn, member_id)
        return None
    return token


def set_session_cookie(response, token):
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=settings.SESSION_DAYS * 24 * 3600,
        path="/api/",
        secure=True,
        httponly=True,
        samesite="lax",
    )


def clear_session_cookie(response):
    response.delete_cookie(SESSION_COOKIE, path="/api/", secure=True, httponly=True)


def find_member(conn, request):
    """쿠키의 세션으로 회원 줄을 찾는다. 세션이 없거나 지났으면 None이다."""
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        return None
    return db.one(
        conn,
        "SELECT m.* FROM sessions s JOIN members m ON m.id = s.member_id"
        " WHERE s.token_hash = %s AND s.expires_at > now()",
        (token_hash(token),),
    )


def need_member(
    conn, request, leaving_ok=False, old_terms_ok=False, stopped_ok=False, rename_ok=False
):
    """로그인한 회원 줄. 없으면 401 login이다.

    탈퇴를 요청한 회원은 leaving_ok인 곳에서만, 최신 약관에 동의하지 않은 회원은
    old_terms_ok인 곳에서만, 이용이 정지된 회원은 stopped_ok인 곳에서만, 운영자가
    닉네임을 바꾸라고 한 회원은 rename_ok인 곳에서만 받는다. 이 차례로 본다.
    """
    member = find_member(conn, request)
    if member is None:
        raise HTTPException(401, "login")
    if member["leave_at"] is not None and not leaving_ok:
        raise HTTPException(409, "leaving")
    if not old_terms_ok and not terms.terms_ok(conn, member["id"]):
        raise HTTPException(409, "terms_old")
    if not stopped_ok and is_stopped(conn, member["id"]):
        raise HTTPException(403, "stopped")
    if member["rename_at"] is not None and not rename_ok:
        raise HTTPException(409, "rename")
    return member


def is_stopped(conn, member_id):
    """영구 정지되었는가. 정지 중에는 내 정보 보기, 약관, 로그아웃, 탈퇴만 된다."""
    return db.one(conn, "SELECT 1 FROM bans WHERE member_id = %s", (member_id,)) is not None


def delete_session(conn, request):
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        conn.execute("DELETE FROM sessions WHERE token_hash = %s", (token_hash(token),))


def delete_all_sessions(conn, member_id):
    conn.execute("DELETE FROM sessions WHERE member_id = %s", (member_id,))
