"""API 시험. 가짜 로그인 회사와 임시 DB로 ONLINE.md의 API 목록을 차례로 확인한다."""

import json
import subprocess
from pathlib import Path

import pytest

from conftest import admin, as_game, log_in, moderate, sign_up

ROOT = Path(__file__).resolve().parents[2]
VERSION = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
CLEANUP = (ROOT / "online" / "cleanup.sql").read_text(encoding="utf-8")


def memory_file(name):
    import hashlib

    path = ROOT / "memories" / name
    raw = json.loads(path.read_text(encoding="utf-8"))
    raw["hash"] = "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()
    return raw


def record(source, logic, questions=2, **changes):
    body = {
        "memory": source["id"],
        "memory_version": source["version"],
        "memory_hash": source["hash"],
        "game_version": VERSION,
        "logic": logic,
        "questions": questions,
    }
    body.update(changes)
    return body


# ---- 로그인과 가입 ----


def test_login_start_sends_to_company_with_pkce(client):
    response = client.get("/api/auth/discord", follow_redirects=False)
    assert response.status_code == 302
    where = response.headers["location"]
    assert where.startswith("https://discord.com/oauth2/authorize?")
    assert "code_challenge_method=S256" in where
    assert (
        "redirect_uri=https%3A%2F%2Fexplain.unqbit.com%2Fapi%2Fauth%2Fdiscord%2Fcallback" in where
    )
    cookie = response.headers["set-cookie"]
    assert "login=" in cookie and "Path=/api/auth/" in cookie and "HttpOnly" in cookie
    assert "Secure" in cookie and "samesite=lax" in cookie.lower()


def test_unknown_company(client):
    assert client.get("/api/auth/naver").json() == {"error": "company"}


def test_callback_with_wrong_state_fails(client):
    client.get("/api/auth/github", follow_redirects=False)
    back = client.get(
        "/api/auth/github/callback", params={"code": "x", "state": "nope"}, follow_redirects=False
    )
    assert back.headers["location"] == "/login.html?error=login"


def test_callback_without_login_cookie_fails(client):
    back = client.get(
        "/api/auth/google/callback", params={"code": "x", "state": "y"}, follow_redirects=False
    )
    assert back.headers["location"] == "/login.html?error=login"


def test_new_person_goes_to_welcome_then_signs_up(client):
    for company in ("google", "github", "discord"):
        client.cookies.clear()
        me = sign_up(client, nickname=f"새{company}", company=company, user="77")
        assert me["company"] == company
        assert me["terms_ok"] is True
        assert me["leaving"] is None
        assert me["nickname_change"]["tries_left"] == 3
        assert set(me["agreed"]) == {"terms", "privacy"}
        assert "77" not in json.dumps(me)  # 회사의 사용자 번호는 보내지 않는다


def test_member_logs_in_again_to_board(client):
    sign_up(client)
    client.cookies.clear()
    assert log_in(client) == "/board.html"
    assert client.get("/api/me").json()["nickname"] == "메모리왕"


def test_signup_needs_signup_cookie(client):
    body = {"nickname": "누구", "agree": {"age": True, "terms": 1, "privacy": 1}}
    assert client.post("/api/signup", json=body).json() == {"error": "signup"}


def test_signup_checks_agree_and_terms(client):
    log_in(client)
    no_age = {"nickname": "누구", "agree": {"age": False, "terms": 1, "privacy": 1}}
    assert client.post("/api/signup", json=no_age).json() == {"error": "agree"}
    missing = {"nickname": "누구", "agree": {"age": True, "terms": 1}}
    assert client.post("/api/signup", json=missing).json() == {"error": "agree"}
    old = {"nickname": "누구", "agree": {"age": True, "terms": 0, "privacy": 1}}
    assert client.post("/api/signup", json=old).json() == {"error": "terms_old"}


def test_signup_nickname_rules(client):
    log_in(client)
    agree = {"age": True, "terms": 1, "privacy": 1}
    for bad in ["a", "열세글자가넘는아주긴닉네임이야", "공 백", "이모지😀", "기호!", "ㅤㅤx"]:
        response = client.post("/api/signup", json={"nickname": bad, "agree": agree})
        assert response.json() == {"error": "nickname"}, bad
    response = client.post("/api/signup", json={"nickname": "ADMIN", "agree": agree})
    assert response.json() == {"error": "nickname_reserved"}
    response = client.post(
        "/api/signup", json={"nickname": "열두글자까지되는닉네임_", "agree": agree}
    )
    assert response.status_code == 201


def test_signup_nickname_taken_ignores_case(client):
    sign_up(client, nickname="Player")
    client.cookies.clear()
    log_in(client, user="2002")
    agree = {"age": True, "terms": 1, "privacy": 1}
    response = client.post("/api/signup", json={"nickname": "player", "agree": agree})
    assert response.json() == {"error": "nickname_taken"}


def test_writes_need_our_origin(client):
    sign_up(client)
    response = client.post("/api/logout", headers={"Origin": "https://evil.example"})
    assert response.status_code == 403
    assert response.json() == {"error": "bad_origin"}


def test_big_body_is_refused(client):
    sign_up(client)
    response = client.post("/api/records", content=b"x" * 20000)
    assert response.status_code == 413


def test_logout(client):
    sign_up(client)
    assert client.post("/api/logout").status_code == 204
    assert client.get("/api/me").json() == {"error": "login"}


# ---- 내 정보와 닉네임 ----


def test_nickname_locked_after_signup(client):
    sign_up(client)
    response = client.patch("/api/me", json={"nickname": "새이름"})
    assert response.json() == {"error": "nickname_locked"}


def unlock(database, nickname="메모리왕"):
    admin(
        database,
        "UPDATE members SET nickname_set_at = now() - interval '25 hours'"
        f" WHERE nickname = '{nickname}';",
    )


def test_nickname_change_holds_old_name(client, database):
    sign_up(client)
    unlock(database)
    me = client.patch("/api/me", json={"nickname": "새이름"}).json()
    assert me["nickname"] == "새이름"
    assert me["nickname_change"]["tries_left"] == 2
    client.cookies.clear()
    log_in(client, user="2002")
    agree = {"age": True, "terms": 1, "privacy": 1}
    response = client.post("/api/signup", json={"nickname": "메모리왕", "agree": agree})
    assert response.json() == {"error": "nickname_taken"}


def test_nickname_three_tries(client, database):
    sign_up(client)
    for _ in range(3):
        unlock(database)
        response = client.patch("/api/me", json={"nickname": "!"})
        assert response.json() == {"error": "nickname"}
    unlock(database)
    assert client.patch("/api/me", json={"nickname": "새이름"}).json() == {
        "error": "nickname_tries"
    }
    me = client.get("/api/me").json()
    assert me["nickname_change"]["tries_left"] == 0


# ---- 약관 ----


def test_terms_list_and_text(client):
    listed = client.get("/api/terms").json()["terms"]
    assert {row["kind"] for row in listed} == {"terms", "privacy"}
    assert all(row["changes"] == [] for row in listed)
    text = client.get("/api/terms/privacy").json()
    assert text["version"] == 1 and text["content"][0]["title"] == "모으는 정보"
    assert client.get("/api/terms/nope").json() == {"error": "terms"}


def test_switched_off_clauses_stay_out_of_the_server(client):
    draft = json.loads((ROOT / "online" / "terms" / "terms.json").read_text(encoding="utf-8"))
    served = client.get("/api/terms/terms").json()["content"]
    assert served == draft["content"]
    off = {clause["title"] for clause in draft["off"]["content"]}
    assert off and not off & {clause["title"] for clause in served}
    assert "캐쉬" not in json.dumps(served, ensure_ascii=False)


def test_new_terms_need_agree(client, database):
    sign_up(client)
    admin(
        database,
        "INSERT INTO terms (kind, version, effective_on, content)"
        " VALUES ('terms', 2, '2000-01-02', '[]');",
    )
    try:
        assert client.get("/api/me").json()["terms_ok"] is False
        assert client.get("/api/records/me").json() == {"error": "terms_old"}
        client.cookies.clear()
        assert log_in(client) == "/login.html"
        assert client.post("/api/me/agree", json={"terms": 1, "privacy": 1}).json() == {
            "error": "terms_old"
        }
        me = client.post("/api/me/agree", json={"terms": 2, "privacy": 1}).json()
        assert me["terms_ok"] is True
        assert me["agreed"]["terms"]["version"] == 2
    finally:
        admin(database, "DELETE FROM agreements; DELETE FROM terms WHERE version = 2;")


def test_new_terms_show_what_changed(client, database):
    admin(
        database,
        "INSERT INTO terms (kind, version, effective_on, content, changes)"
        " VALUES ('terms', 2, '2000-01-02', '[]',"
        ' \'["제3조를 고쳤어요.", "제9조를 더했어요."]\');',
    )
    try:
        listed = {row["kind"]: row for row in client.get("/api/terms").json()["terms"]}
        assert listed["terms"]["version"] == 2
        assert listed["terms"]["changes"] == ["제3조를 고쳤어요.", "제9조를 더했어요."]
        assert listed["privacy"]["changes"] == []
    finally:
        admin(database, "DELETE FROM terms WHERE version = 2;")


def test_changes_must_be_a_list(database):
    with pytest.raises(subprocess.CalledProcessError):
        admin(
            database,
            "INSERT INTO terms (kind, version, effective_on, content, changes)"
            " VALUES ('terms', 3, '2000-01-03', '[]', '\"글\"');",
        )


def test_notices(client, database):
    admin(
        database,
        "INSERT INTO notices (kind, title, body, starts_at, ends_at) VALUES"
        " ('notice', '보임', '본문', now() - interval '1 hour', NULL),"
        " ('maintenance', '끝남', '본문', now() - interval '2 day', now() - interval '1 day'),"
        " ('notice', '아직', '본문', now() + interval '1 day', NULL);",
    )
    try:
        shown = client.get("/api/notices").json()["notices"]
        assert [row["title"] for row in shown] == ["보임"]
        assert shown[0]["starts"].endswith("+09:00")
    finally:
        admin(database, "DELETE FROM notices;")


# ---- 탈퇴 ----


def test_leave_and_cancel(client):
    sign_up(client)
    left = client.post("/api/me/leave")
    assert left.status_code == 200 and "leaving" in left.json()
    assert client.get("/api/me").json() == {"error": "login"}  # 모든 세션을 지웠다
    assert log_in(client) == "/login.html"
    me = client.get("/api/me").json()
    assert me["leaving"] is not None
    assert client.get("/api/records/me").json() == {"error": "leaving"}
    assert client.patch("/api/me", json={"nickname": "새이름"}).json() == {"error": "leaving"}
    assert client.delete("/api/me/leave").json()["leaving"] is None
    assert client.delete("/api/me/leave").json() == {"error": "not_leaving"}


def test_cleanup_deletes_member_after_15_days(client, database):
    sign_up(client)
    client.post("/api/me/leave")
    admin(database, "UPDATE members SET leave_at = now() - interval '16 days';")
    as_game(database, CLEANUP)
    # 같은 회사 계정이 다시 오면 새 사람이다
    assert log_in(client) == "/welcome.html"


# ---- 기록 ----


def test_record_clear_and_best(client):
    sign_up(client)
    memory = memory_file("01-copy/01-one-cell.json")
    slow = ["커서 00", "읽기", "이동 01", "이동 01", "쓰기"]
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


def test_record_wrong_logic_is_not_clear(client):
    sign_up(client)
    memory = memory_file("01-copy/01-one-cell.json")
    assert client.post("/api/records", json=record(memory, ["커서 00"])).json() == {
        "cleared": False
    }
    assert client.post("/api/records", json=record(memory, ["날기 00"])).json() == {
        "cleared": False
    }
    assert client.get("/api/records/me").json() == {"records": []}


def test_record_checks(client, database):
    sign_up(client)
    memory = memory_file("01-copy/01-one-cell.json")
    logic = memory["solution"]
    cases = [
        (record(memory, logic, memory=9999), 404, "memory"),
        (record(memory, logic, memory_version=99), 404, "memory"),
        (record(memory, "커서 00"), 400, "logic"),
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
    memory = memory_file("01-copy/01-one-cell.json")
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
    memory = memory_file("01-copy/01-one-cell.json")
    codes = [
        client.post("/api/records", json=record(memory, ["커서 00"])).status_code for _ in range(11)
    ]
    assert codes[:10] == [200] * 10 and codes[10] == 429


def test_record_needs_login(client):
    memory = memory_file("01-copy/01-one-cell.json")
    assert client.post("/api/records", json=record(memory, ["커서 00"])).json() == {
        "error": "login"
    }


# ---- 운영자가 하는 일 ----

ONE_CELL = "01-copy/01-one-cell.json"


def record_id(database, client):
    """지금 로그인한 회원이 메모리 01을 깬 기록의 번호."""
    memory = memory_file(ONE_CELL)
    client.post("/api/records", json=record(memory, memory["solution"]))
    return admin_value(database, "SELECT max(id) FROM records")


def test_moderate_changes_nothing_without_y(client, database):
    sign_up(client)
    number = record_id(database, client)
    code, out = moderate(database, "hide", number, "시험", answer="n")
    assert code == 0 and "숨긴다" in out
    assert client.get("/api/records/me").json()["records"][0]["hidden"] is None
    assert moderate(database, "show", "없는이름")[0] != 0


def test_hidden_record_leaves_stats_and_is_deleted_after_15_days(client, database):
    sign_up(client)
    number = record_id(database, client)
    memory = memory_file(ONE_CELL)
    assert moderate(database, "hide", number, "남의 로직")[0] == 0
    hidden = client.get("/api/records/me").json()["records"][0]["hidden"]
    assert hidden["reason"] == "남의 로직" and hidden["appeal"] is None
    assert hidden["appeal_by"] > hidden["at"]
    assert memory_stats(client, memory)["clearers"] == 0
    assert my_steps(client, memory) is None

    # 이의를 다루는 동안에는 기한이 지나도 지우지 않는다
    assert moderate(database, "appeal", "record", number)[0] == 0
    assert client.get("/api/records/me").json()["records"][0]["hidden"]["appeal"] == "pending"
    admin(database, "UPDATE records SET hidden_at = now() - interval '16 days';")
    as_game(database, CLEANUP)
    assert len(client.get("/api/records/me").json()["records"]) == 1

    # 받아들이면 되돌린다
    assert moderate(database, "accept", "record", number)[0] == 0
    assert client.get("/api/records/me").json()["records"][0]["hidden"] is None
    assert memory_stats(client, memory)["clearers"] == 1
    assert my_steps(client, memory) == 4

    # 이의가 없이 기한이 지나면 정리가 지운다
    moderate(database, "hide", number, "남의 로직")
    admin(database, "UPDATE records SET hidden_at = now() - interval '16 days';")
    assert moderate(database, "appeal", "record", number)[1].strip().endswith("기한이 지났어요.")
    as_game(database, CLEANUP)
    assert client.get("/api/records/me").json()["records"] == []


def test_rejected_appeal_deletes_record(client, database):
    sign_up(client)
    number = record_id(database, client)
    moderate(database, "hide", number, "남의 로직")
    assert "먼저 appeal" in moderate(database, "reject", "record", number)[1]
    moderate(database, "appeal", "record", number)
    assert moderate(database, "reject", "record", number)[0] == 0
    assert client.get("/api/records/me").json()["records"] == []


def test_game_role_cannot_delete_records(client, database):
    sign_up(client)
    record_id(database, client)
    with pytest.raises(subprocess.CalledProcessError):
        as_game(database, "DELETE FROM records;")
    with pytest.raises(subprocess.CalledProcessError):
        as_game(database, "UPDATE records SET hidden_at = NULL;")


def test_warning_is_shown_but_does_not_stop(client, database):
    sign_up(client)
    assert moderate(database, "warn", "메모리왕", "도배")[0] == 0
    me = client.get("/api/me").json()
    assert me["stopped"] is False
    [warning] = me["restrictions"]
    assert warning["kind"] == "warning" and warning["reason"] == "도배"
    assert warning["until"] is None and warning["appeal"] is None
    assert warning["appeal_by"] > warning["from"][:10]
    assert client.get("/api/records/me").status_code == 200


def test_suspension_allows_only_reason_terms_and_leaving(client, database):
    sign_up(client)
    memory = memory_file(ONE_CELL)
    assert moderate(database, "suspend", "#0", "1", "까닭")[0] != 0  # 없는 회원
    assert moderate(database, "suspend", "메모리왕", "7", "부정한 기록")[0] == 0
    me = client.get("/api/me").json()
    assert me["stopped"] is True and me["restrictions"][0]["until"] is not None
    stopped = {"error": "stopped"}
    assert client.post("/api/records", json=record(memory, memory["solution"])).json() == stopped
    assert client.get("/api/records/me").json() == stopped
    assert client.patch("/api/me", json={"nickname": "새이름"}).json() == stopped
    assert client.get("/api/terms/terms").status_code == 200

    # 이의를 받아들이면 풀린다
    number = admin_value(database, "SELECT max(id) FROM restrictions")
    moderate(database, "appeal", "restriction", number)
    assert client.get("/api/me").json()["restrictions"][0]["appeal"] == "pending"
    assert moderate(database, "accept", "restriction", number)[0] == 0
    me = client.get("/api/me").json()
    assert me["stopped"] is False and me["restrictions"] == []

    # 끝난 기간 정지는 기록을 막지 않는다
    moderate(database, "suspend", "메모리왕", "1", "부정한 기록")
    admin(
        database,
        "UPDATE restrictions SET starts_at = now() - interval '2 days',"
        " ends_at = now() - interval '1 day' WHERE lifted_at IS NULL;",
    )
    assert client.get("/api/me").json()["stopped"] is False
    assert client.get("/api/records/me").status_code == 200


def test_ban_keeps_leaving_possible(client, database):
    sign_up(client)
    moderate(database, "ban", "메모리왕", "반복된 부정")
    number = admin_value(database, "SELECT max(id) FROM restrictions")
    moderate(database, "appeal", "restriction", number)
    assert moderate(database, "reject", "restriction", number)[0] == 0
    me = client.get("/api/me").json()
    assert me["stopped"] is True and me["restrictions"][0]["appeal"] == "rejected"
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


def leave_for_good(client, database):
    """탈퇴하고 15일이 지나 정리가 회원 줄을 지운 것처럼 한다."""
    client.post("/api/me/leave")
    admin(database, "UPDATE members SET leave_at = now() - interval '16 days';")
    as_game(database, CLEANUP)
    client.cookies.clear()


def test_ban_blocks_signing_up_again(client, database):
    sign_up(client)
    assert moderate(database, "ban", "메모리왕", "반복된 부정")[0] == 0
    number = admin_value(database, "SELECT max(id) FROM blocked_accounts")
    leave_for_good(client, database)
    assert log_in(client) == f"/login.html?blocked={number}"
    assert "signup" not in client.cookies
    # 다른 회사의 계정이나 다른 사람은 막지 않는다
    assert log_in(client, company="google") == "/welcome.html"
    code, out = moderate(database, "blocks")
    assert code == 0 and f"막은 번호 {number}" in out and "탈퇴한 회원" in out
    assert moderate(database, "unblock", number, answer="n")[0] == 0
    assert log_in(client) == f"/login.html?blocked={number}"
    assert moderate(database, "unblock", number)[0] == 0
    assert log_in(client) == "/welcome.html"


def test_signup_checks_block_again(client, database):
    assert log_in(client) == "/welcome.html"
    admin(
        database,
        "INSERT INTO blocked_accounts (account_hash, reason)"
        " VALUES (account_hash('github', '1001'), '시험');",
    )
    body = {"nickname": "메모리왕", "agree": {"age": True, "terms": 1, "privacy": 1}}
    assert client.post("/api/signup", json=body).json() == {"error": "blocked"}


def test_warning_and_suspension_do_not_block(client, database):
    sign_up(client)
    moderate(database, "warn", "메모리왕", "도배")
    moderate(database, "suspend", "메모리왕", "7", "부정한 기록")
    leave_for_good(client, database)
    assert log_in(client) == "/welcome.html"


def test_accepted_ban_appeal_lifts_block(client, database):
    sign_up(client)
    moderate(database, "ban", "메모리왕", "반복된 부정")
    number = admin_value(database, "SELECT max(id) FROM restrictions")
    moderate(database, "appeal", "restriction", number)
    code, out = moderate(database, "accept", "restriction", number)
    assert code == 0 and "다시 가입 막기 1개도 함께 푼다" in out
    assert admin_value(database, "SELECT count(*) FROM blocked_accounts") == "0"
    leave_for_good(client, database)
    assert log_in(client) == "/welcome.html"


def test_game_role_only_asks_one_account(client, database):
    with pytest.raises(subprocess.CalledProcessError):
        as_game(database, "SELECT * FROM blocked_accounts;")
    with pytest.raises(subprocess.CalledProcessError):
        as_game(database, "SELECT * FROM block_key;")
    with pytest.raises(subprocess.CalledProcessError):
        as_game(database, "SELECT account_hash('github', '1');")
    as_game(database, "SELECT blocked_number('github', '1');")


def admin_value(database, sql):
    """postgres로 값 하나를 읽는다."""
    found = subprocess.run(  # noqa: S603
        ["psql", "-X", "-A", "-t", "-d", "aipygame", "-c", sql],  # noqa: S607
        env=database["env"],
        text=True,
        capture_output=True,
        check=True,
    )
    return found.stdout.strip()


# ---- 통계 ----


def memory_stats(client, memory):
    """전체 통계에서 이 메모리의 줄."""
    found = client.get("/api/stats").json()["memories"]
    return next(item for item in found if item["memory"] == memory["id"])


def my_steps(client, memory):
    found = client.get("/api/stats/me").json()["memories"]
    return next(item for item in found if item["memory"] == memory["id"])["steps"]


def stat(database, what, detail=""):
    """숫자 표에서 무엇과 세부의 합."""
    sql = f"SELECT coalesce(sum(count), 0) FROM stat_counts WHERE what = '{what}'"
    if detail is not None:
        sql += f" AND detail = '{detail}'"
    return int(admin_value(database, sql))


def test_stats_count_logins_signups_and_visits(client, database):
    assert log_in(client, company="google", user="9") == "/welcome.html"
    client.cookies.clear()
    sign_up(client)
    stats = client.get("/api/stats").json()
    assert stats["members"] == 1 and stats["visitors"]["today"] == 1
    assert sum(stats["visitors"]["hours"]) == 1 and stats["logins"]["today"] == {}
    client.cookies.clear()
    assert log_in(client) == "/board.html"
    stats = client.get("/api/stats").json()
    assert stats["logins"]["today"] == {"github": 1} == stats["logins"]["days30"]
    assert stats["visitors"]["days7"] == 1  # 같은 날 다시 와도 한 번이다
    assert stat(database, "signup_start", None) == 2 and stat(database, "signup", "github") == 1
    # 운영 숫자와 로그인 실패, 가입과 탈퇴는 API로 내보내지 않는다
    assert set(stats) == {
        "online", "logins", "visitors", "members", "memories", "total", "actions"
    }  # fmt: skip
    client.get("/api/auth/github/callback", params={"code": "x", "state": "y"})
    assert stat(database, "login_failed", "github") == 1


def test_return_is_counted_on_day_1_7_30(client, database):
    sign_up(client)
    admin(database, "UPDATE members SET joined_at = now() - interval '7 days'; DELETE FROM visits;")
    client.cookies.clear()
    log_in(client)
    assert stat(database, "return", "7") == 1


def test_ping_counts_actions_and_online(client, database):
    body = {"actions": {"play": 2, "board_enter": 1}}
    assert client.post("/api/stats/ping", json=body).json() == {"error": "login"}
    sign_up(client)
    for bad in [{"actions": {"talk": 1}}, {"actions": {"play": 0}}, {"actions": {"play": "2"}},
                {"actions": {"play": 1001}}, {"actions": []}]:  # fmt: skip
        assert client.post("/api/stats/ping", json=bad).status_code == 400, bad
    assert client.post("/api/stats/ping", json=body).status_code == 204
    assert client.post("/api/stats/ping", json={}).status_code == 204
    stats = client.get("/api/stats").json()
    assert stats["actions"]["today"] == {"board_enter": 1, "play": 2}
    assert stats["online"] == {"now": 1, "today_peak": 1}
    codes = [client.post("/api/stats/ping", json={}).status_code for _ in range(5)]
    assert codes[-1] == 429
    # 탈퇴를 요청하면 세지 않고 온 날도 바로 지운다
    client.post("/api/me/leave")
    assert admin_value(database, "SELECT count(*) FROM visits") == "0"
    assert stat(database, "leave") == 1


def test_server_counts_rename_logout_and_terms(client, database):
    client.get("/api/terms/terms")
    sign_up(client)
    unlock(database)
    client.patch("/api/me", json={"nickname": "새이름"})
    client.get("/api/terms/privacy")
    client.get("/api/terms/nothing")
    client.post("/api/logout")
    actions = client.get("/api/stats").json()["actions"]["days7"]
    assert actions == {"logout": 1, "rename": 1, "terms_view": 1}


def test_game_stats(client, database):
    memory = memory_file(ONE_CELL)
    slow = ["커서 00", "읽기", "이동 01", "이동 01", "쓰기"]
    sign_up(client, nickname="느림", user="1")
    client.post("/api/records", json=record(memory, slow))
    client.post("/api/records", json=record(memory, ["커서 00"]))
    client.post("/api/records", json=record(memory, memory["solution"]))
    client.cookies.clear()
    sign_up(client, nickname="빠름", user="2")
    client.post("/api/records", json=record(memory, memory["solution"]))
    stats = client.get("/api/stats").json()
    one = next(item for item in stats["memories"] if item["memory"] == memory["id"])
    assert one["number"] == "00" and one["title"]
    assert (one["clearers"], one["today"], one["fewest"], one["average"]) == (2, 2, 4, 4.0)
    assert one["steps"] == {"4": 2}
    assert one["checks"] == {"passed": 3, "failed": 1} and one["new_best"] == 1
    total = stats["total"]
    assert total["clearers"] == 2 and total["today"] == 2 and total["reached"] == {"1": 2}
    assert total["days_to_first_clear"] == {"0": 2}
    assert total["all_cleared"] == 0  # 열린 메모리가 여럿이다

    mine = client.get("/api/stats/me").json()
    assert mine["cleared"] == 1 and mine["total"] == len(stats["memories"]) > 1
    assert mine["last_cleared"] == admin_value(
        database, "SELECT (now() AT TIME ZONE 'Asia/Seoul')::date"
    )
    first, second = mine["memories"][0], mine["memories"][1]
    assert (first["steps"], first["average"], first["fewest"]) == (4, 4.0, 4)
    assert second["steps"] is None
    client.cookies.clear()
    assert client.get("/api/stats/me").json() == {"error": "login"}


def test_request_counts(client, database):
    from api import counts

    client.get("/api/terms")
    client.post("/api/logout", headers={"Origin": "https://example.com"})
    counts.flush()
    assert stat(database, "requests", "2xx") == 1 and stat(database, "requests", "4xx") == 1
    assert stat(database, "refused", "403") == 1
    assert stat(database, "response_ms_max") >= 0


def test_cleanup_counts_leaves_and_forgets_old_visits(client, database):
    sign_up(client)
    admin(database, "INSERT INTO visits SELECT id, current_date - 40 FROM members;")
    leave_for_good(client, database)
    assert stat(database, "leave_done") == 1
    sign_up(client)
    admin(database, "INSERT INTO visits SELECT id, current_date - 40 FROM members;")
    as_game(database, CLEANUP)
    assert admin_value(database, "SELECT count(*) FROM visits") == "1"
    assert stat(database, "db_bytes") > 0


def test_moderation_is_counted(client, database):
    sign_up(client)
    moderate(database, "hide", record_id(database, client), "남의 로직")
    moderate(database, "warn", "메모리왕", "도배")
    assert stat(database, "hide") == 1 and stat(database, "warning") == 1


def test_recheck(client, database):
    sign_up(client)
    number = record_id(database, client)
    code, out = moderate(database, "recheck")
    assert code == 0 and "1개 돌림, 통과 못 함 0개" in out
    # 저장된 로직이 바뀌었으면 조작으로 본다. y를 받아야 숨긴다
    admin(database, f"""UPDATE records SET logic = '["커서 00"]' WHERE id = {number};""")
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
