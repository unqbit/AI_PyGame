"""기록 내기, 기록 확인, 최고 기록, 다시 확인하기."""

import json

from conftest import ONE_CELL, admin, memory_file, moderate, my_steps, record, record_id, sign_up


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
    from aipygame.memlang.language import COMMANDS
    from api import recheck

    sign_up(client)
    memory = memory_file(ONE_CELL)
    # 메모리 1-1에서는 돌아가기를 쓸 수 없다.
    loop = ["move 00", "back 1"]
    assert client.post("/api/records", json=record(memory, loop)).json() == {"cleared": False}
    # 모든 명령을 쓰는 메모리에서도 끝없는 로직은 메모리 파일의 스텝 상한에서 멈춘다.
    here = recheck.load()[memory["id"]]
    wide = {**here["memory"], "commands": [one["id"] for one in COMMANDS]}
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
    from aipygame.memlang.language import COMMANDS
    from api import recheck

    here = recheck.load()[memory_file(ONE_CELL)["id"]]
    wide = {**here["memory"], "commands": [one["id"] for one in COMMANDS]}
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
        (record(memory, logic * 50), 400, "logic"),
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
