"""기록 제출과 서버 재검사, 내 기록."""

from fastapi import APIRouter, Body, HTTPException, Request
from psycopg.types.json import Jsonb

from api import counts, db, members, official, ratelimit, settings, show

router = APIRouter()


def check_body(body, official_memories):
    """보낸 내용의 꼴을 본다. 메모리 정보와 로직, 질문 수를 돌려준다."""
    memory_id = body.get("memory")
    if not isinstance(memory_id, int) or isinstance(memory_id, bool):
        raise HTTPException(404, "memory")
    logic = body.get("logic")
    if not isinstance(logic, list) or not all(isinstance(line, str) for line in logic):
        raise HTTPException(400, "logic")
    questions = body.get("questions")
    if not isinstance(questions, int) or isinstance(questions, bool) or questions < 0:
        raise HTTPException(400, "questions")
    return memory_id, logic, questions


@router.post("/api/records")
def submit(request: Request, body: dict = Body(...)):  # noqa: B008
    official_memories = request.app.state.memories
    with db.connect() as conn:
        # 1. 로그인한 회원인지, 너무 잦지 않은지
        member = members.need_member(conn, request)
        if not ratelimit.allow("records", member["id"], settings.RECORDS_PER_MINUTE, 60):
            raise HTTPException(429, "slow")

        # 2. 내용: 있는 메모리 버전인지, 쓰는 중인지, 로직 길이, 질문 수
        memory_id, logic, questions = check_body(body, official_memories)
        version = body.get("memory_version")
        rows = db.rows(
            conn,
            "SELECT version, hash, retired_at FROM memories WHERE id = %s ORDER BY version",
            (memory_id,),
        )
        sent = [row for row in rows if row["version"] == version]
        if not sent:
            raise HTTPException(404, "memory")
        if rows[-1]["retired_at"] is not None:
            raise HTTPException(409, "retired_memory")
        if memory_id not in official_memories:
            raise HTTPException(503, "server_memory")  # 서버의 파일과 DB가 어긋났다
        here = official_memories[memory_id]
        memory = here["memory"]
        limits = memory["limits"]
        if limits is not None and len(logic) > limits["lines"]:
            raise HTTPException(400, "logic")

        # 3. 게임 판, 지금 버전, 메모리 해시
        if body.get("game_version") != request.app.state.game_version:
            raise HTTPException(409, "old_version")
        if version != rows[-1]["version"]:
            raise HTTPException(409, "old_memory")
        if body.get("memory_hash") != sent[0]["hash"]:
            raise HTTPException(409, "memory_changed")
        if here["hash"] != sent[0]["hash"] or memory["version"] != version:
            raise HTTPException(503, "server_memory")  # 서버의 파일과 DB가 어긋났다

        # 4~7. 서버가 고른 시작값으로 다시 돌린다
        steps = official.recheck(memory, here["raw"], logic)
        if steps is None:
            counts.add(conn, "check_fail", memory_id)
            return {"cleared": False}
        counts.add(conn, "check_pass", memory_id)

        # 8. 더 나을 때만 기록을 바꾼다. 회원 줄을 잠가 같은 회원의 제출을 차례로 처리한다
        conn.execute("SELECT 1 FROM members WHERE id = %s FOR UPDATE", (member["id"],))
        game = request.app.state.game_version
        if first_record(conn, member["id"]):
            joined = member["joined_at"].astimezone(settings.KST).date()
            counts.add(conn, "first_clear_days", (counts.now_hour()[0] - joined).days)
        best = save_record(conn, member["id"], (memory_id, version, game), logic, steps, questions)
        return {
            "cleared": True,
            "steps": steps,
            "best": best["steps"],
            "new_best": best["new_best"],
            "fewest_questions": best["fewest_questions"],
        }


def first_record(conn, member_id):
    """이 회원이 처음으로 기록을 내는가."""
    return db.one(conn, "SELECT 1 FROM records WHERE member_id = %s LIMIT 1", (member_id,)) is None


def save_record(conn, member_id, memory, logic, steps, questions):
    """기록을 넣거나, 이번 것이 더 나으면 바꾼다. 이 제출 뒤의 최고 기록을 돌려준다.

    memory는 (메모리 id, 메모리 버전, 게임 판)이다. 게임 판은 남긴 로직을 낸 판이다.
    """
    memory_id, version, game = memory
    where = (member_id, memory_id, version)
    old = db.one(
        conn,
        "SELECT steps, fewest_questions FROM records"
        " WHERE member_id = %s AND memory_id = %s AND memory_version = %s",
        where,
    )
    if old is None:
        conn.execute(
            "INSERT INTO records (member_id, memory_id, memory_version, logic, steps,"
            " first_cleared_at, best_at, fewest_questions, fewest_questions_at,"
            " game_version, last_cleared_at)"
            " VALUES (%s, %s, %s, %s, %s, now(), now(), %s, now(), %s, now())",
            (*where, Jsonb(logic), steps, questions, game),
        )
        return {"steps": steps, "new_best": True, "fewest_questions": questions}
    conn.execute(
        "UPDATE records SET last_cleared_at = now()"
        " WHERE member_id = %s AND memory_id = %s AND memory_version = %s",
        where,
    )
    new_best = steps < old["steps"]
    if new_best:
        counts.add(conn, "new_best", memory_id)
        conn.execute(
            "UPDATE records SET logic = %s, steps = %s, best_at = now(), game_version = %s"
            " WHERE member_id = %s AND memory_id = %s AND memory_version = %s",
            (Jsonb(logic), steps, game, *where),
        )
    fewest = old["fewest_questions"]
    if questions < fewest:
        fewest = questions
        conn.execute(
            "UPDATE records SET fewest_questions = %s, fewest_questions_at = now()"
            " WHERE member_id = %s AND memory_id = %s AND memory_version = %s",
            (questions, *where),
        )
    best = steps if new_best else old["steps"]
    return {"steps": best, "new_best": new_best, "fewest_questions": fewest}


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
                "at": show.day(row["hidden_at"]),
                "reason": row["hidden_reason"],
                "inquiry": row["inquiry"],
                "appeal_by": show.day(row["appeal_by"]),
                "appeal": "pending" if row["appeal_at"] is not None else None,
            }
        result.append(
            {
                "memory": row["memory_id"],
                "memory_version": row["memory_version"],
                "current": row["current"],
                "steps": row["steps"],
                "logic": row["logic"],
                "first_cleared": show.day(row["first_cleared_at"]),
                "best_at": show.day(row["best_at"]),
                "fewest_questions": row["fewest_questions"],
                "fewest_questions_at": show.day(row["fewest_questions_at"]),
                "hidden": hidden,
            }
        )
    return {"records": result}
