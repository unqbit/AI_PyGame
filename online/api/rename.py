"""닉네임 바꾸기."""

from datetime import datetime, timedelta

from fastapi import APIRouter, Body, HTTPException, Request

from api import db, members, nickname, settings
from api.me import me_body, reload

router = APIRouter()


def count_try(conn, member_id):
    """닉네임 바꾸기 시도를 하나 센다. 시도를 세는 시간 안에 이미 다 썼으면 False다."""
    hours = settings.NICKNAME_TRIES_HOURS
    counted = db.one(
        conn,
        "UPDATE members SET"
        " nickname_tries = CASE WHEN nickname_tries_since IS NULL"
        "   OR nickname_tries_since <= now() - make_interval(hours => %s)"
        "   THEN 1 ELSE nickname_tries + 1 END,"
        " nickname_tries_since = CASE WHEN nickname_tries_since IS NULL"
        "   OR nickname_tries_since <= now() - make_interval(hours => %s)"
        "   THEN now() ELSE nickname_tries_since END"
        " WHERE id = %s AND (nickname_tries_since IS NULL"
        "   OR nickname_tries_since <= now() - make_interval(hours => %s)"
        "   OR nickname_tries < %s)"
        " RETURNING nickname_tries",
        (hours, hours, member_id, hours, settings.NICKNAME_TRIES),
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
            return me_body(conn, reload(conn, member["id"]))
        # 규칙을 어긴 이름은 보류하지 않는다. 그 이름은 운영자가 예약어로 막아 두었다
        conn.execute(
            "UPDATE members SET nickname = %s, nickname_set_at = now(),"
            " rename_at = NULL, rename_reason = NULL WHERE id = %s",
            (name, member["id"]),
        )
        return me_body(conn, reload(conn, member["id"]))
