"""기록 제출과 서버 재검사."""

from fastapi import APIRouter, Body, HTTPException, Request
from psycopg.types.json import Jsonb

from aipygame import rules
from api import counts, db, members, ratelimit, recheck, settings

router = APIRouter()


def check_body(body):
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
    """클리어한 로직을 받아 서버가 다시 돌려 보고, 맞으면 기록으로 남긴다."""
    with db.connect() as conn:
        # 1. 로그인한 회원인지, 너무 잦지 않은지
        member = members.need_member(conn, request)
        if not ratelimit.allow("records", member["id"], settings.RECORDS_PER_MINUTE, 60):
            raise HTTPException(429, "slow")

        # 2. 내용: 있는 메모리 버전인지, 쓰는 중인지, 로직 길이, 질문 수
        memory_id, logic, questions = check_body(body)
        version = body.get("memory_version")
        latest, sent = memory_rows(conn, memory_id, version)
        here = official_memory(request, memory_id, logic)

        # 3. 게임 판, 지금 버전, 메모리 해시, 차례
        check_versions(request, body, latest, sent, here)
        check_turn(conn, request, member["id"], memory_id)

        # 4~7. 서버가 고른 시작값으로 다시 돌린다
        steps = recheck.recheck(here["memory"], here["raw"], logic)
        if steps is None:
            counts.add(conn, "check_fail", memory_id)
            return {"cleared": False}
        counts.add(conn, "check_pass", memory_id)

        # 8. 더 나을 때만 기록을 바꾼다
        game = request.app.state.game_version
        return keep_record(conn, member, (memory_id, version, game), logic, steps, questions)


def memory_rows(conn, memory_id, version):
    """DB에 있는 그 메모리의 마지막 버전 줄과 보낸 버전의 줄. 없는 버전이거나 그만 쓰는 메모리면
    거절한다."""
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
    return rows[-1], sent[0]


def official_memory(request, memory_id, logic):
    """서버가 켜질 때 읽은 공식 메모리. 로직이 너무 길면 거절한다.

    로직은 얻은 명령을 펼친 것이라 게임의 줄 수 상한보다 길 수 있다. 줄 수 상한과 스텝
    상한을 더한 만큼까지 받는다.
    """
    official_memories = request.app.state.memories
    if memory_id not in official_memories:
        raise HTTPException(503, "server_memory")  # 서버의 파일과 DB가 어긋났다
    here = official_memories[memory_id]
    if len(logic) > here["memory"]["limits"]["lines"] + rules.MOST_STEPS:
        raise HTTPException(400, "logic")
    return here


def check_turn(conn, request, member_id, memory_id):
    """기록은 1-1부터 빈칸 없이 차례대로 쌓인다. 이미 기록한 메모리는 언제든 받고, 새 메모리는
    보드에서 그 앞에 있는 공식 메모리를 모두 기록했을 때만 받는다."""
    query = "SELECT DISTINCT memory_id FROM records WHERE member_id = %s"
    rows = db.rows(conn, query, (member_id,))
    recorded = {row["memory_id"] for row in rows}
    if memory_id in recorded:
        return
    official_memories = request.app.state.memories
    number = official_memories[memory_id]["number"]
    for other_id, other in official_memories.items():
        if other["number"] < number and other_id not in recorded:
            raise HTTPException(409, "not_next")


def check_versions(request, body, latest, sent, here):
    """보낸 게임 판과 메모리 버전이 지금 것인지, 메모리 해시가 DB와 서버의 파일과 같은지 본다."""
    if body.get("game_version") != request.app.state.game_version:
        raise HTTPException(409, "old_version")
    if sent["version"] != latest["version"]:
        raise HTTPException(409, "old_memory")
    if body.get("memory_hash") != sent["hash"]:
        raise HTTPException(409, "memory_changed")
    if here["hash"] != sent["hash"] or here["memory"]["version"] != sent["version"]:
        raise HTTPException(503, "server_memory")  # 서버의 파일과 DB가 어긋났다


def keep_record(conn, member, memory, logic, steps, questions):
    """클리어를 기록으로 남기고 페이지에 돌려줄 결과를 만든다. 회원 줄을 잠가 같은 회원의 제출을
    차례로 처리한다. memory는 (메모리 id, 메모리 버전, 게임 판)이다."""
    conn.execute("SELECT 1 FROM members WHERE id = %s FOR UPDATE", (member["id"],))
    if first_record(conn, member["id"]):
        joined = member["joined_at"].astimezone(settings.KST).date()
        counts.add(conn, "first_clear_days", (counts.now_hour()[0] - joined).days)
    best = save_record(conn, member["id"], memory, logic, steps, questions)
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
