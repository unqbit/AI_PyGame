"""내 기록. 깬 메모리 버전마다 한 줄을 보드의 차례로 준다."""

from fastapi import APIRouter, Request

from api import dates, db, members, settings

router = APIRouter()


@router.get("/api/records/me")
def my_records(request: Request):
    official_memories = request.app.state.memories
    with db.connect() as conn:
        member = members.need_member(conn, request)
        found = db.rows(
            conn,
            "SELECT r.*, r.memory_version = (SELECT max(version) FROM memories"
            " WHERE id = r.memory_id) AS current,"
            " r.hidden_at + make_interval(days => %s) AS appeal_by"
            " FROM records r WHERE r.member_id = %s",
            (settings.APPEAL_DAYS, member["id"]),
        )

    def board_order(row):
        here = official_memories.get(row["memory_id"])
        number = here["number"] if here else 10**9  # 저장소에서 뺀 메모리는 뒤로
        return (number, row["memory_id"], row["memory_version"])

    result = []
    for row in sorted(found, key=board_order):
        hidden = None
        if row["hidden_at"] is not None:
            hidden = {
                "at": dates.day(row["hidden_at"]),
                "reason": row["hidden_reason"],
                "inquiry": row["inquiry"],
                "appeal_by": dates.day(row["appeal_by"]),
                "appeal": "pending" if row["appeal_at"] is not None else None,
            }
        result.append(
            {
                "memory": row["memory_id"],
                "memory_version": row["memory_version"],
                "current": row["current"],
                "steps": row["steps"],
                "logic": row["logic"],
                "first_cleared": dates.day(row["first_cleared_at"]),
                "best_at": dates.day(row["best_at"]),
                "fewest_questions": row["fewest_questions"],
                "fewest_questions_at": dates.day(row["fewest_questions_at"]),
                "hidden": hidden,
            }
        )
    return {"records": result}
