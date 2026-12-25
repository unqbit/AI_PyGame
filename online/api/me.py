"""내 정보, 닉네임 바꾸기, 바뀐 약관에 동의, 탈퇴 요청과 취소."""

from datetime import datetime, timedelta

from fastapi import APIRouter, Body, HTTPException, Request
from fastapi.responses import JSONResponse

from api import counts, db, members, nickname, settings, show, terms

router = APIRouter()


def nickname_change(member):
    """닉네임을 다시 바꿀 수 있는 때와 남은 시도 수."""
    now = datetime.now(settings.KST)
    after = member["nickname_set_at"] + timedelta(hours=settings.NICKNAME_LOCK_HOURS)
    since = member["nickname_tries_since"]
    counting = since is not None and since + timedelta(hours=24) > now
    tries_left = (
        settings.NICKNAME_TRIES - member["nickname_tries"] if counting else settings.NICKNAME_TRIES
    )
    if counting and tries_left <= 0:
        after = max(after, since + timedelta(hours=24))
    return {"after": show.when(after), "tries_left": max(tries_left, 0)}


def me_body(conn, member):
    """GET /api/me가 돌려주는 내 정보."""
    link = db.one(
        conn,
        "SELECT company FROM links WHERE member_id = %s ORDER BY company LIMIT 1",
        (member["id"],),
    )
    agreed = {}
    for row in terms.last_agreed(conn, member["id"]):
        agreed[row["kind"]] = {
            "version": row["version"],
            "effective": show.day(row["effective_on"]),
            "at": show.when(row["agreed_at"]),
        }
    rename = None
    if member["rename_at"] is not None:
        rename = {"at": show.day(member["rename_at"]), "reason": member["rename_reason"]}
    leaving = None
    if member["leave_at"] is not None:
        leaving = show.day(member["leave_at"] + timedelta(days=settings.LEAVE_DAYS))
    return {
        "nickname": member["nickname"],
        "company": link["company"] if link else None,
        "joined": show.day(member["joined_at"]),
        "nickname_change": nickname_change(member),
        "agreed": agreed,
        "terms_ok": terms.terms_ok(conn, member["id"]),
        "leaving": leaving,
        "stopped": members.is_stopped(conn, member["id"]),
        "restrictions": restrictions_of(conn, member["id"]),
        "rename": rename,
    }


def appeal_state(row):
    """이의가 없으면 None, 다루는 중이면 pending, 받아들이지 않았으면 rejected다."""
    if row["appeal_at"] is None:
        return None
    return row["appeal_result"] or "pending"


def restrictions_of(conn, member_id):
    """본인에게 보일 이용제한. 풀린 것은 빼고, 효력이 있거나 이의 기한이 남은 것만 보인다."""
    found = db.rows(
        conn,
        "SELECT *, starts_at + make_interval(days => %s) AS appeal_by FROM restrictions"
        " WHERE member_id = %s AND lifted_at IS NULL AND (kind = 'ban' OR ends_at > now()"
        "   OR starts_at > now() - make_interval(days => %s))"
        " ORDER BY starts_at, id",
        (settings.APPEAL_DAYS, member_id, settings.APPEAL_DAYS),
    )
    return [
        {
            "kind": row["kind"],
            "reason": row["reason"],
            "from": show.when(row["starts_at"]),
            "until": show.when(row["ends_at"]),
            "appeal_by": show.day(row["appeal_by"]),
            "appeal": appeal_state(row),
        }
        for row in found
    ]


def reload(conn, member_id):
    return db.one(conn, "SELECT * FROM members WHERE id = %s", (member_id,))


@router.get("/api/me")
def read_me(request: Request):
    with db.connect() as conn:
        member = members.need_member(
            conn, request, leaving_ok=True, old_terms_ok=True, stopped_ok=True, rename_ok=True
        )
        return me_body(conn, member)


def count_try(conn, member_id):
    """닉네임 바꾸기 시도를 하나 센다. 24시간 안에 이미 3번이면 False다."""
    counted = db.one(
        conn,
        "UPDATE members SET"
        " nickname_tries = CASE WHEN nickname_tries_since IS NULL"
        "   OR nickname_tries_since <= now() - interval '24 hours'"
        "   THEN 1 ELSE nickname_tries + 1 END,"
        " nickname_tries_since = CASE WHEN nickname_tries_since IS NULL"
        "   OR nickname_tries_since <= now() - interval '24 hours'"
        "   THEN now() ELSE nickname_tries_since END"
        " WHERE id = %s AND (nickname_tries_since IS NULL"
        "   OR nickname_tries_since <= now() - interval '24 hours'"
        "   OR nickname_tries < %s)"
        " RETURNING nickname_tries",
        (member_id, settings.NICKNAME_TRIES),
    )
    return counted is not None


@router.patch("/api/me")
def change_nickname(request: Request, body: dict = Body(...)):  # noqa: B008
    with db.connect() as conn:
        member = members.need_member(conn, request, rename_ok=True)
        # 운영자가 바꾸라고 했으면 정한 지 24시간이 안 되었어도 바꾼다
        forced = member["rename_at"] is not None
        unlock = member["nickname_set_at"] + timedelta(hours=settings.NICKNAME_LOCK_HOURS)
        if not forced and unlock > datetime.now(settings.KST):
            raise HTTPException(409, "nickname_locked")
        if not count_try(conn, member["id"]):
            raise HTTPException(429, "nickname_tries")
        conn.commit()  # 실패해도 센 시도는 남는다

        name = nickname.clean(body.get("nickname"))
        nickname.lock_name(conn, name)
        nickname.check_free(conn, name, member["id"])
        if not forced:
            conn.execute(
                "UPDATE members SET old_nickname = nickname,"
                " old_nickname_until = now() + make_interval(days => %s),"
                " nickname = %s, nickname_set_at = now() WHERE id = %s",
                (settings.NICKNAME_HOLD_DAYS, name, member["id"]),
            )
            counts.add(conn, "action", "rename")
            return me_body(conn, reload(conn, member["id"]))
        # 규칙을 어긴 이름은 보류하지 않는다. 그 이름은 운영자가 예약어로 막아 두었다
        conn.execute(
            "UPDATE members SET nickname = %s, nickname_set_at = now(),"
            " rename_at = NULL, rename_reason = NULL WHERE id = %s",
            (name, member["id"]),
        )
        counts.add(conn, "action", "rename")
        return me_body(conn, reload(conn, member["id"]))


@router.post("/api/me/agree")
def agree_terms(request: Request, body: dict = Body(...)):  # noqa: B008
    with db.connect() as conn:
        member = members.need_member(
            conn, request, old_terms_ok=True, stopped_ok=True, rename_ok=True
        )
        result, now = terms.check_versions(conn, body)
        if result != "ok":
            raise HTTPException(409, "terms_old")
        terms.agree(conn, member["id"], now)
        counts.add(conn, "terms_reagree")
        return me_body(conn, member)


@router.post("/api/me/leave")
def leave(request: Request):
    with db.connect() as conn:
        member = members.need_member(
            conn, request, old_terms_ok=True, stopped_ok=True, rename_ok=True
        )
        row = db.one(
            conn,
            "UPDATE members SET leave_at = now() WHERE id = %s RETURNING leave_at",
            (member["id"],),
        )
        members.delete_all_sessions(conn, member["id"])
        # 온 날은 탈퇴를 요청하면 바로 지운다
        conn.execute("DELETE FROM visits WHERE member_id = %s", (member["id"],))
        counts.add(conn, "leave")
    response = JSONResponse(
        {"leaving": show.day(row["leave_at"] + timedelta(days=settings.LEAVE_DAYS))}
    )
    members.clear_session_cookie(response)
    return response


@router.delete("/api/me/leave")
def cancel_leave(request: Request):
    with db.connect() as conn:
        member = members.need_member(
            conn, request, leaving_ok=True, old_terms_ok=True, stopped_ok=True, rename_ok=True
        )
        if member["leave_at"] is None:
            raise HTTPException(409, "not_leaving")
        conn.execute("UPDATE members SET leave_at = NULL WHERE id = %s", (member["id"],))
        counts.add(conn, "leave_cancel")
        return me_body(conn, reload(conn, member["id"]))
