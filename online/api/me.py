"""내 정보와 바뀐 약관에 동의."""

from datetime import datetime, timedelta

from fastapi import APIRouter, Body, HTTPException, Request

from api import counts, dates, db, members, settings, terms

router = APIRouter()


def nickname_change(member):
    """닉네임을 다시 바꿀 수 있는 때와 남은 시도 수."""
    now = datetime.now(settings.KST)
    after = member["nickname_set_at"] + timedelta(hours=settings.NICKNAME_LOCK_HOURS)
    since = member["nickname_tries_since"]
    counting = since is not None and since + timedelta(hours=settings.NICKNAME_TRIES_HOURS) > now
    tries_left = (
        settings.NICKNAME_TRIES - member["nickname_tries"] if counting else settings.NICKNAME_TRIES
    )
    if counting and tries_left <= 0:
        after = max(after, since + timedelta(hours=settings.NICKNAME_TRIES_HOURS))
    return {"after": dates.when(after), "tries_left": max(tries_left, 0)}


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
            "effective": dates.day(row["effective_on"]),
            "at": dates.when(row["agreed_at"]),
        }
    rename = None
    if member["rename_at"] is not None:
        rename = {"at": dates.day(member["rename_at"]), "reason": member["rename_reason"]}
    leaving = None
    if member["leave_at"] is not None:
        leaving = dates.day(member["leave_at"] + timedelta(days=settings.LEAVE_DAYS))
    ban = ban_of(conn, member["id"])
    return {
        "id": member["id"],
        "nickname": member["nickname"],
        "company": link["company"] if link else None,
        "joined": dates.day(member["joined_at"]),
        "nickname_change": nickname_change(member),
        "agreed": agreed,
        "terms_ok": terms.terms_ok(conn, member["id"]),
        "leaving": leaving,
        "stopped": ban is not None,
        "ban": ban,
        "rename": rename,
    }


def ban_of(conn, member_id):
    """영구 정지되었으면 문의 번호, 까닭, 날짜. 아니면 None이다."""
    row = db.one(conn, "SELECT * FROM bans WHERE member_id = %s", (member_id,))
    if row is None:
        return None
    return {"inquiry": row["inquiry"], "reason": row["reason"], "at": dates.day(row["banned_at"])}


def reload(conn, member_id):
    return db.one(conn, "SELECT * FROM members WHERE id = %s", (member_id,))


@router.get("/api/me")
def read_me(request: Request):
    with db.connect() as conn:
        member = members.need_member(
            conn, request, leaving_ok=True, old_terms_ok=True, stopped_ok=True, rename_ok=True
        )
        return me_body(conn, member)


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
