"""닉네임 바꾸기, 탈퇴와 탈퇴 취소, 15일 뒤의 정리."""

from conftest import CLEANUP, admin, as_game, log_in, sign_up, unlock


def test_nickname_locked_after_signup(client):
    sign_up(client)
    response = client.patch("/api/me", json={"nickname": "새이름"})
    assert response.json() == {"error": "nickname_locked"}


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
