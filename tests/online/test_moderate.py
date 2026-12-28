"""운영자가 하는 일: 기록 숨기기, 이의, 경고와 정지, 닉네임 바꾸기 요구, 막은 계정."""

import datetime
import subprocess

import pytest

from conftest import (
    CLEANUP,
    ONE_CELL,
    admin,
    admin_value,
    as_game,
    leave_for_good,
    log_in,
    memory_file,
    moderate,
    my_steps,
    record,
    record_id,
    sign_up,
)


def test_moderate_changes_nothing_without_y(client, database):
    sign_up(client)
    number = record_id(database, client)
    code, out = moderate(database, "hide", number, "시험", answer="n")
    assert code == 0 and "숨긴다" in out
    assert client.get("/api/records/me").json()["records"][0]["hidden"] is None
    assert moderate(database, "show", "없는이름")[0] != 0


def hidden_of(client):
    return client.get("/api/records/me").json()["records"][0]["hidden"]


def test_hidden_record_leaves_stats_and_is_deleted_after_30_days(client, database):
    sign_up(client)
    number = record_id(database, client)
    memory = memory_file(ONE_CELL)
    assert moderate(database, "hide", number, "남의 로직")[0] == 0
    hidden = hidden_of(client)
    assert hidden["reason"] == "남의 로직" and hidden["appeal"] is None
    assert isinstance(hidden["inquiry"], int)
    at = datetime.date.fromisoformat(hidden["at"])
    assert datetime.date.fromisoformat(hidden["appeal_by"]) - at == datetime.timedelta(days=30)
    assert memory_stats(client, memory)["clearers"] == 0
    assert my_steps(client, memory) is None

    # 운영자는 문의 번호로 그 기록을 찾는다
    code, out = moderate(database, "find", hidden["inquiry"])
    assert code == 0 and f"기록 {number}:" in out and "메모리왕" in out

    # 이의를 다루는 동안에는 기한이 지나도 지우지 않는다
    assert moderate(database, "appeal", hidden["inquiry"])[0] == 0
    assert hidden_of(client)["appeal"] == "pending"
    admin(database, "UPDATE records SET hidden_at = now() - interval '31 days';")
    as_game(database, CLEANUP)
    assert len(client.get("/api/records/me").json()["records"]) == 1

    # 받아들이면 되돌린다
    assert moderate(database, "accept", hidden["inquiry"])[0] == 0
    assert hidden_of(client) is None
    assert memory_stats(client, memory)["clearers"] == 1
    assert my_steps(client, memory) == 4

    # 다시 숨기면 새 문의 번호다. 이의가 없이 30일이 지나면 정리가 지운다
    moderate(database, "hide", number, "남의 로직")
    again = hidden_of(client)["inquiry"]
    assert again != hidden["inquiry"]
    admin(database, "UPDATE records SET hidden_at = now() - interval '29 days';")
    as_game(database, CLEANUP)
    assert len(client.get("/api/records/me").json()["records"]) == 1
    admin(database, "UPDATE records SET hidden_at = now() - interval '31 days';")
    assert moderate(database, "appeal", again)[1].strip().endswith("기한이 지났어요.")
    as_game(database, CLEANUP)
    assert client.get("/api/records/me").json()["records"] == []


def test_rejected_appeal_deletes_record(client, database):
    sign_up(client)
    number = record_id(database, client)
    moderate(database, "hide", number, "남의 로직")
    inquiry = hidden_of(client)["inquiry"]
    assert "먼저 appeal" in moderate(database, "reject", inquiry)[1]
    moderate(database, "appeal", inquiry)
    assert moderate(database, "reject", inquiry)[0] == 0
    assert client.get("/api/records/me").json()["records"] == []
    assert moderate(database, "find", inquiry)[0] != 0


def test_game_role_cannot_delete_records(client, database):
    sign_up(client)
    record_id(database, client)
    with pytest.raises(subprocess.CalledProcessError):
        as_game(database, "DELETE FROM records;")
    with pytest.raises(subprocess.CalledProcessError):
        as_game(database, "UPDATE records SET hidden_at = NULL;")


def test_ban_allows_only_reason_terms_and_leaving(client, database):
    sign_up(client)
    memory = memory_file(ONE_CELL)
    assert moderate(database, "ban", "#0", "까닭")[0] != 0  # 없는 회원
    assert moderate(database, "ban", "메모리왕", "부정한 기록")[0] == 0
    me = client.get("/api/me").json()
    assert me["stopped"] is True and me["ban"]["reason"] == "부정한 기록"
    stopped = {"error": "stopped"}
    assert client.post("/api/records", json=record(memory, memory["solution"])).json() == stopped
    assert client.get("/api/records/me").json() == stopped
    assert client.patch("/api/me", json={"nickname": "새이름"}).json() == stopped
    assert client.get("/api/terms/terms").status_code == 200

    # 운영자는 문의 번호로 찾고, 다시 판단해 풀 수 있다
    inquiry = me["ban"]["inquiry"]
    code, out = moderate(database, "find", inquiry)
    assert code == 0 and "메모리왕" in out and "영구 정지" in out
    assert moderate(database, "unban", inquiry)[0] == 0
    me = client.get("/api/me").json()
    assert me["stopped"] is False and me["ban"] is None
    assert client.get("/api/records/me").status_code == 200

    moderate(database, "ban", "메모리왕", "부정한 기록")
    assert client.post("/api/me/leave").status_code == 200


def test_forced_rename(client, database):
    sign_up(client, nickname="나쁜이름")
    memory = memory_file(ONE_CELL)
    client.post("/api/records", json=record(memory, memory["solution"]))
    assert moderate(database, "rename", "나쁜이름", "욕설")[0] == 0
    assert client.get("/api/me").json()["rename"]["reason"] == "욕설"
    assert client.get("/api/records/me").json() == {"error": "rename"}
    # 같은 이름으로는 못 바꾸고, 가입한 지 24시간이 안 되었어도 바꾼다
    same = client.patch("/api/me", json={"nickname": "나쁜이름"})
    assert same.json() == {"error": "nickname_reserved"}
    me = client.patch("/api/me", json={"nickname": "좋은이름"}).json()
    assert me["nickname"] == "좋은이름" and me["rename"] is None


def test_child_account_is_deleted_at_once(client, database):
    sign_up(client, nickname="어른", user="1")
    record_id(database, client)
    client.cookies.clear()
    sign_up(client)
    record_id(database, client)
    member = admin_value(database, "SELECT id FROM members WHERE nickname = '메모리왕'")
    code, out = moderate(database, "child", "메모리왕")
    assert code == 0 and "github" in out and "게임 기록 1개" in out
    assert client.get("/api/me").json() == {"error": "login"}
    # 그 회원의 기록만 지우고, 약관 동의는 옛 번호로 남는다
    assert admin_value(database, f"SELECT count(*) FROM records WHERE member_id = {member}") == "0"
    assert admin_value(database, "SELECT count(*) FROM records") == "1"
    assert (
        admin_value(database, f"SELECT count(*) FROM agreements WHERE member_id = {member}") == "2"
    )
    assert log_in(client) == "/welcome.html"


def test_child_delete_needs_y(client, database):
    sign_up(client)
    record_id(database, client)
    assert moderate(database, "child", "메모리왕", answer="n")[0] == 0
    assert admin_value(database, "SELECT count(*) FROM records") == "1"
    assert client.get("/api/me").status_code == 200


def test_ban_blocks_signing_up_again(client, database):
    sign_up(client)
    assert moderate(database, "ban", "메모리왕", "반복된 부정")[0] == 0
    number = client.get("/api/me").json()["ban"]["inquiry"]
    leave_for_good(client, database)
    # 막힌 사람은 정지 때와 같은 문의 번호를 본다
    assert log_in(client) == f"/login.html?blocked={number}"
    assert "signup" not in client.cookies
    # 다른 회사의 계정이나 다른 사람은 막지 않는다
    assert log_in(client, company="google") == "/welcome.html"
    code, out = moderate(database, "bans")
    assert code == 0 and f"문의 번호 {number}" in out and "탈퇴한 사람" in out
    # 탈퇴한 뒤에도 같은 명령으로 푼다
    assert moderate(database, "unban", number, answer="n")[0] == 0
    assert log_in(client) == f"/login.html?blocked={number}"
    assert moderate(database, "unban", number)[0] == 0
    assert log_in(client) == "/welcome.html"
    assert moderate(database, "unban", number)[0] != 0


def test_signup_checks_block_again(client, database):
    assert log_in(client) == "/welcome.html"
    admin(
        database,
        "INSERT INTO blocked_accounts (account_hash, inquiry, reason)"
        " VALUES (account_hash('github', '1001'), nextval('inquiry_numbers'), '시험');",
    )
    body = {"nickname": "메모리왕", "agree": {"age": True, "terms": 1, "privacy": 1}}
    assert client.post("/api/signup", json=body).json() == {"error": "blocked"}


def test_game_role_only_asks_one_account(client, database):
    with pytest.raises(subprocess.CalledProcessError):
        as_game(database, "SELECT * FROM blocked_accounts;")
    with pytest.raises(subprocess.CalledProcessError):
        as_game(database, "SELECT * FROM block_key;")
    with pytest.raises(subprocess.CalledProcessError):
        as_game(database, "SELECT account_hash('github', '1');")
    as_game(database, "SELECT blocked_number('github', '1');")


def memory_stats(client, memory):
    """전체 통계에서 이 메모리의 줄."""
    found = client.get("/api/stats").json()["memories"]
    return next(item for item in found if item["memory"] == memory["id"])
