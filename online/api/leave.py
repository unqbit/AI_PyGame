"""탈퇴 요청과 취소."""

from datetime import timedelta

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse

from api import counts, dates, db, members, settings
from api.me import me_body, reload

router = APIRouter()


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
        {"leaving": dates.day(row["leave_at"] + timedelta(days=settings.LEAVE_DAYS))}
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
