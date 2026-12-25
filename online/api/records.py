"""기록 제출과 서버 재검사, 내 기록, 순위."""

from fastapi import APIRouter, Body, HTTPException, Request
from psycopg.types.json import Jsonb

from api import db, members, official, ratelimit, settings, show

router = APIRouter()

# 순위 표에 드는 기록: 숨기지 않았고 탈퇴를 요청하지 않은 회원의 것. 스텝이 적고 먼저 낸 것이 위다.
# 운영자가 닉네임을 바꾸라고 한 회원은 새 이름을 정할 때까지 이름 없이 보인다
RANKED = """
WITH ranked AS (
    SELECT r.member_id, CASE WHEN m.rename_at IS NULL THEN m.nickname END AS nickname,
           r.steps, r.best_at,
           row_number() OVER (ORDER BY r.steps, r.best_at, r.id) AS rank
    FROM records r JOIN members m ON m.id = r.member_id
    WHERE r.memory_id = %s AND r.memory_version = %s
      AND r.hidden_at IS NULL AND m.leave_at IS NULL
)
"""


def my_rank(conn, member_id, memory_id, version):
    row = db.one(
        conn,
        # 고정한 SQL 조각만 잇고 값은 모두 %s로 넘긴다
        RANKED + "SELECT rank, steps FROM ranked WHERE member_id = %s",  # noqa: S608
        (memory_id, version, member_id),
    )
    return row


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
            return {"cleared": False}

        # 8. 더 나을 때만 기록을 바꾼다. 회원 줄을 잠가 같은 회원의 제출을 차례로 처리한다
        conn.execute("SELECT 1 FROM members WHERE id = %s FOR UPDATE", (member["id"],))
        best = save_record(conn, member["id"], memory_id, version, logic, steps, questions)
        rank = my_rank(conn, member["id"], memory_id, version)
        return {
            "cleared": True,
            "steps": steps,
            "best": best["steps"],
            "new_best": best["new_best"],
            "rank": rank["rank"] if rank else None,
            "fewest_questions": best["fewest_questions"],
        }


def save_record(conn, member_id, memory_id, version, logic, steps, questions):
    """기록을 넣거나, 이번 것이 더 나으면 바꾼다. 이 제출 뒤의 최고 기록을 돌려준다."""
    old = db.one(
        conn,
        "SELECT steps, fewest_questions FROM records"
        " WHERE member_id = %s AND memory_id = %s AND memory_version = %s",
        (member_id, memory_id, version),
    )
    if old is None:
        conn.execute(
            "INSERT INTO records (member_id, memory_id, memory_version, logic, steps,"
            " first_cleared_at, best_at, fewest_questions, fewest_questions_at)"
            " VALUES (%s, %s, %s, %s, %s, now(), now(), %s, now())",
            (member_id, memory_id, version, Jsonb(logic), steps, questions),
        )
        return {"steps": steps, "new_best": True, "fewest_questions": questions}
    where = (member_id, memory_id, version)
    new_best = steps < old["steps"]
    if new_best:
        conn.execute(
            "UPDATE records SET logic = %s, steps = %s, best_at = now()"
            " WHERE member_id = %s AND memory_id = %s AND memory_version = %s",
            (Jsonb(logic), steps, *where),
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


@router.get("/api/rankings/{memory_id}")
def rankings(memory_id: int, request: Request, version: int | None = None):
    with db.connect() as conn:
        versions = [
            row["version"]
            for row in db.rows(
                conn, "SELECT version FROM memories WHERE id = %s ORDER BY version", (memory_id,)
            )
        ]
        if not versions:
            raise HTTPException(404, "memory")
        if version is None:
            version = versions[-1]
        if version not in versions:
            raise HTTPException(404, "memory")
        top = db.rows(
            conn,
            RANKED + "SELECT rank, nickname, steps, best_at FROM ranked"  # noqa: S608
            " WHERE rank <= %s ORDER BY rank",
            (memory_id, version, settings.RANKING_ROWS),
        )
        me = None
        member = members.find_member(conn, request)
        if member is not None:
            mine = my_rank(conn, member["id"], memory_id, version)
            if mine is not None:
                me = {"rank": mine["rank"], "steps": mine["steps"]}
    return {
        "memory": memory_id,
        "memory_version": version,
        "current": version == versions[-1],
        "versions": versions,
        "rows": [
            {
                "rank": row["rank"],
                "nickname": row["nickname"],
                "steps": row["steps"],
                "at": show.day(row["best_at"]),
            }
            for row in top
        ],
        "me": me,
    }
