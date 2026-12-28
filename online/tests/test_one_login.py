"""한 회원에 로그인 하나와 로그인 로그."""

import re
import threading
import urllib.parse

import pytest

from conftest import ORIGIN, USERS, VERIFIERS, admin, log_in, moderate, sign_up


@pytest.fixture
def other(app):
    """같은 회원이 다른 브라우저에서 쓰는 클라이언트."""
    from fastapi.testclient import TestClient

    with TestClient(app, base_url=ORIGIN, headers={"Origin": ORIGIN}) as second:
        yield second


def log_in_as(client, tag, user="1001"):
    """가짜 GitHub로 같은 사용자가 로그인한다. 동시에 해도 섞이지 않게 code를 따로 쓴다."""
    start = client.get("/api/auth/github", follow_redirects=False)
    query = urllib.parse.parse_qs(urllib.parse.urlparse(start.headers["location"]).query)
    code = f"code-{tag}"
    USERS[code] = user
    VERIFIERS[code] = query["code_challenge"][0]
    back = client.get(
        "/api/auth/github/callback",
        params={"code": code, "state": query["state"][0]},
        follow_redirects=False,
    )
    return back.headers["location"]


def test_second_login_logs_both_out(client, other):
    sign_up(client)
    assert client.get("/api/me").status_code == 200
    assert log_in(other) == "/login.html?error=both"
    assert client.get("/api/me").status_code == 401
    assert other.get("/api/me").status_code == 401
    assert log_in(other) == "/board.html"
    assert other.get("/api/me").status_code == 200
    assert client.get("/api/me").status_code == 401


def test_expired_session_is_no_login(client, other, database):
    sign_up(client)
    admin(database, "UPDATE sessions SET expires_at = now() - interval '1 minute';")
    assert log_in(other) == "/board.html"
    assert other.get("/api/me").status_code == 200


def test_logins_at_the_same_time(client, other, app):
    from fastapi.testclient import TestClient

    sign_up(client)
    client.post("/api/logout")
    places = []
    with TestClient(app, base_url=ORIGIN, headers={"Origin": ORIGIN}) as third:
        runs = [
            threading.Thread(target=lambda c=c, t=t: places.append(log_in_as(c, t)))
            for c, t in ((other, "a"), (third, "b"))
        ]
        for run in runs:
            run.start()
        for run in runs:
            run.join()
        assert sorted(places) == ["/board.html", "/login.html?error=both"]
        assert other.get("/api/me").status_code == 401
        assert third.get("/api/me").status_code == 401


def test_login_log_lines(client, other, caplog):
    sign_up(client, user="987654321")
    log_in(other, user="987654321")
    other.get("/api/auth/github/callback", params={"code": "x", "state": "y"})
    lines = [item.getMessage() for item in caplog.records if item.name == "api.login"]
    assert len(lines) == 3
    member = re.search(r"member=([0-9]+)", lines[0]).group(1)
    assert lines[0].endswith(f" KST company=github member={member} result=성공")
    assert lines[1].endswith(
        f" KST company=github member={member} result=이미 로그인되어 모두 로그아웃"
    )
    assert lines[2].endswith(" KST company=github member=- result=실패")
    text = "\n".join(lines)
    for secret in ("987654321", "testclient", "session", "code"):
        assert secret not in text


def test_moderate_logs_one_member_out(client, other, database):
    sign_up(client, nickname="첫째회원")
    sign_up(other, nickname="둘째회원", user="2002")
    code, text = moderate(database, "logout", "첫째회원", answer="n")
    assert code == 0 and "로그아웃시킨다" in text
    assert client.get("/api/me").status_code == 200
    code, text = moderate(database, "logout", "첫째회원")
    assert code == 0 and "로그아웃시켰어요" in text
    assert client.get("/api/me").status_code == 401
    assert other.get("/api/me").status_code == 200
    assert log_in(client) == "/board.html"


def test_moderate_logs_everyone_out(client, other, database):
    sign_up(client, nickname="첫째회원")
    sign_up(other, nickname="둘째회원", user="2002")
    code, text = moderate(database, "logout-all", answer="n")
    assert code == 0 and "로그인한 사람 2명" in text
    assert other.get("/api/me").status_code == 200
    code, text = moderate(database, "logout-all")
    assert code == 0 and "모두 로그아웃시켰어요" in text
    assert client.get("/api/me").status_code == 401
    assert other.get("/api/me").status_code == 401
