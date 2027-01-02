"""기록 내기, 기록 확인, 최고 기록, 다시 확인하기."""

import json
import subprocess  # noqa: S404 - 운영자 명령만 돌린다
import sys

from conftest import (
    ONE_CELL,
    ONLINE,
    ROOT,
    admin,
    admin_value,
    memory_file,
    moderate,
    my_steps,
    record,
    record_id,
    sign_up,
)

# 저장소의 메모리 파일. 보드의 차례(번호)와 같은 순서다.
MEMORY_FILES = [
    str(path.relative_to(ROOT / "memories"))
    for path in sorted((ROOT / "memories").glob("*/*.json"))
]


def test_record_clear_and_best(client):
    sign_up(client)
    memory = memory_file(ONE_CELL)
    slow = ["move 00", "read", "move 01", "move 01", "write"]
    first = client.post("/api/records", json=record(memory, slow, questions=3)).json()
    assert first == {
        "cleared": True,
        "steps": 5,
        "best": 5,
        "new_best": True,
        "fewest_questions": 3,
    }
    fast = client.post("/api/records", json=record(memory, memory["solution"], questions=5))
    assert fast.json()["best"] == 4 and fast.json()["new_best"] is True
    assert fast.json()["fewest_questions"] == 3
    again = client.post("/api/records", json=record(memory, slow, questions=1)).json()
    assert again["best"] == 4 and again["new_best"] is False and again["fewest_questions"] == 1
    mine = client.get("/api/records/me").json()["records"]
    assert mine[0]["steps"] == 4 and mine[0]["logic"] == memory["solution"]
    assert mine[0]["current"] is True and mine[0]["hidden"] is None


def test_a_loop_is_rechecked_only_up_to_the_step_limit(client):
    from api import recheck

    sign_up(client)
    memory = memory_file(ONE_CELL)
    # 끝없는 로직은 메모리 파일의 스텝 상한에서 멈추고, 깬 것이 아니다.
    loop = ["move 00", "back 1"]
    assert client.post("/api/records", json=record(memory, loop)).json() == {"cleared": False}
    here = recheck.load()[memory["id"]]
    wide = here["memory"]
    raw = {key: value for key, value in here["raw"].items() if key != "solution"}
    assert recheck.recheck(wide, raw, loop) is None
    assert recheck.recheck(wide, raw, memory["solution"]) == 4


def test_records_come_in_board_order(client):
    """새 메모리는 앞의 메모리를 모두 기록했을 때만 받고, 기록한 메모리의 기록은 언제든 받는다."""
    sign_up(client)
    first = memory_file(ONE_CELL)
    second = memory_file("01-memory/02-overwrite.json")
    early = client.post("/api/records", json=record(second, second["solution"]))
    assert (early.status_code, early.json()) == (409, {"error": "not_next"})
    slow = ["move 00", "read", "move 01", "move 01", "write"]
    assert client.post("/api/records", json=record(first, slow)).json()["cleared"] is True
    assert client.post("/api/records", json=record(second, second["solution"])).json()["cleared"]
    better = client.post("/api/records", json=record(first, first["solution"])).json()
    assert better["new_best"] is True and better["best"] == 4


def test_expanded_logic_is_rechecked():
    """게임이 얻은 명령을 펼친 로직에는 0이나 99보다 큰 건너뛰기가 있을 수 있다."""
    from api import recheck

    here = recheck.load()[memory_file(ONE_CELL)["id"]]
    wide = here["memory"]
    raw = {key: value for key, value in here["raw"].items() if key != "solution"}
    assert recheck.recheck(wide, raw, ["move 00", "read", "skip 0", "move 01", "write"]) == 5
    assert recheck.recheck(wide, raw, ["move 00", "read", "move 01", "write", "skip 120"]) == 5
    assert recheck.recheck(wide, raw, ["move 00", "read", "move 01", "write", "skip 10000"]) is None


def test_record_wrong_logic_is_not_clear(client):
    sign_up(client)
    memory = memory_file(ONE_CELL)
    assert client.post("/api/records", json=record(memory, ["move 00"])).json() == {
        "cleared": False
    }
    assert client.post("/api/records", json=record(memory, ["날기 00"])).json() == {
        "cleared": False
    }
    assert client.get("/api/records/me").json() == {"records": []}


def test_record_checks(client, database):
    sign_up(client)
    memory = memory_file(ONE_CELL)
    logic = memory["solution"]
    cases = [
        (record(memory, logic, memory=9999), 404, "memory"),
        (record(memory, logic, memory_version=99), 404, "memory"),
        (record(memory, "move 00"), 400, "logic"),
        (record(memory, logic * 300), 400, "logic"),  # 줄 상한과 스텝 상한을 더한 것보다 길다
        (record(memory, logic, questions=-1), 400, "questions"),
        (record(memory, logic, questions="3"), 400, "questions"),
        (record(memory, logic, game_version="0.0.1"), 409, "old_version"),
        (record(memory, logic, memory_hash="sha256:00"), 409, "memory_changed"),
    ]
    for body, status, code in cases:
        response = client.post("/api/records", json=body)
        assert (response.status_code, response.json()) == (status, {"error": code}), code


def test_record_old_and_retired_memory(client, database):
    sign_up(client)
    memory = memory_file(ONE_CELL)
    admin(
        database,
        f"INSERT INTO memories (id, version, hash) VALUES ({memory['id']}, 99, 'sha256:new');",
    )
    try:
        response = client.post("/api/records", json=record(memory, memory["solution"]))
        assert response.json() == {"error": "old_memory"}
        admin(database, f"UPDATE memories SET retired_at = now() WHERE id = {memory['id']};")
        response = client.post("/api/records", json=record(memory, memory["solution"]))
        assert response.json() == {"error": "retired_memory"}
    finally:
        admin(
            database,
            f"DELETE FROM memories WHERE version = 99;"
            f" UPDATE memories SET retired_at = NULL WHERE id = {memory['id']};",
        )


def seed_memories(database):
    """운영자처럼 메모리를 다시 넣고 그 출력을 돌려준다."""
    done = subprocess.run(  # noqa: S603
        [sys.executable, ONLINE / "admin" / "seed.py", "memories"],
        env=database["env"],
        text=True,
        capture_output=True,
        check=True,
    )
    return done.stdout


def test_a_memory_taken_out_of_the_repository(client, database):
    """운영을 시작한 뒤 저장소에서 뺀 메모리: DB에는 줄과 옛 기록이 남고 파일은 없다.
    seed가 알려 주고, 옛 기록은 남으며, 다음 메모리는 잠기지 않고, 새 기록은 받지 않는다."""
    sign_up(client)
    first = memory_file(ONE_CELL)
    assert client.post("/api/records", json=record(first, first["solution"])).json()["cleared"]
    gone = int(admin_value(database, "SELECT max(id) FROM memories")) + 1000
    admin(
        database,
        f"INSERT INTO memories (id, version, hash) VALUES ({gone}, 1, 'sha256:gone');"
        " INSERT INTO records (member_id, memory_id, memory_version, logic, steps,"
        " first_cleared_at, best_at, fewest_questions, fewest_questions_at, game_version,"
        f" last_cleared_at) SELECT id, {gone}, 1, '[]', 3, now(), now(), 1, now(), '0.0.0', now()"
        " FROM members;",
    )
    try:
        assert f"memory {gone} is no longer in the repository" in seed_memories(database)
        mine = client.get("/api/records/me").json()["records"]
        assert [row["memory"] for row in mine] == [first["id"], gone]  # 뺀 메모리는 뒤로
        stats = client.get("/api/stats/me").json()
        assert stats["cleared"] == 1 and stats["total"] == len(MEMORY_FILES)
        assert gone not in [item["memory"] for item in stats["memories"]]
        assert client.get("/api/stats").status_code == 200
        second = memory_file(MEMORY_FILES[1])
        sent = client.post("/api/records", json=record(second, second["solution"]))
        assert sent.json()["cleared"]
        old = {"id": gone, "version": 1, "hash": "sha256:gone"}
        late = client.post("/api/records", json=record(old, ["move 00"]))
        assert (late.status_code, late.json()) == (503, {"error": "server_memory"})
        admin(database, f"UPDATE memories SET retired_at = now() WHERE id = {gone};")
        late = client.post("/api/records", json=record(old, ["move 00"]))
        assert (late.status_code, late.json()) == (409, {"error": "retired_memory"})
        assert f"memory {gone} " not in seed_memories(database)
        kept = admin_value(database, f"SELECT count(*) FROM records WHERE memory_id = {gone}")
        assert kept == "1"
    finally:
        admin(
            database,
            f"DELETE FROM records WHERE memory_id = {gone};"
            f" DELETE FROM memories WHERE id = {gone};",
        )


def test_record_rate_limit(client):
    sign_up(client)
    memory = memory_file(ONE_CELL)
    codes = [
        client.post("/api/records", json=record(memory, ["move 00"])).status_code for _ in range(11)
    ]
    assert codes[:10] == [200] * 10 and codes[10] == 429


def test_record_needs_login(client):
    memory = memory_file(ONE_CELL)
    assert client.post("/api/records", json=record(memory, ["move 00"])).json() == {
        "error": "login"
    }


def test_recheck(client, database):
    sign_up(client)
    number = record_id(database, client)
    code, out = moderate(database, "recheck")
    assert code == 0 and "1개 돌림, 통과 못 함 0개" in out
    # 저장된 로직이 바뀌었으면 조작으로 본다. y를 받아야 숨긴다
    admin(database, f"""UPDATE records SET logic = '["move 00"]' WHERE id = {number};""")
    code, out = moderate(database, "recheck", answer="n")
    assert "통과 못 함 1개" in out and "클리어하지 못함" in out
    assert my_steps(client, memory_file(ONE_CELL)) == 4
    solution = json.dumps(memory_file(ONE_CELL)["solution"], ensure_ascii=False)
    admin(database, f"UPDATE records SET logic = '{solution}', steps = 3 WHERE id = {number};")
    code, out = moderate(database, "recheck", str(memory_file(ONE_CELL)["id"]))
    assert "스텝이 4로 다름" in out and "숨겼어요" in out
    hidden = client.get("/api/records/me").json()["records"][0]["hidden"]
    assert hidden["reason"] == "다시 검사에서 통과하지 못했다"
    # 다른 게임 판으로 낸 기록은 우리가 바꾼 것이라 검사하지 않는다
    admin(database, "UPDATE records SET hidden_at = NULL, game_version = '0.0.1';")
    assert "0개 돌림" in moderate(database, "recheck")[1]
