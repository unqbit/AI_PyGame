"""열린 페이지의 접속 신호. 지금 접속한 사람과 오늘 온 사람을 센다."""

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response

from api import counts, db, members, ratelimit, settings

router = APIRouter()


@router.post("/api/stats/ping", status_code=204)
def ping(request: Request):
    """로그인한 회원의 열린 페이지가 1분마다 보낸다. 보낸 글은 읽지 않는다."""
    with db.connect() as conn:
        member = members.find_member(conn, request)
        if member is None or member["leave_at"] is not None:
            raise HTTPException(401, "login")
        if not ratelimit.allow("ping", member["id"], settings.PINGS_PER_MINUTE, 60):
            raise HTTPException(429, "slow")
        counts.visit(conn, member)
        counts.peak(conn, "online", counts.seen(member["id"]))
    return Response(status_code=204)
