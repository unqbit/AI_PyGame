"""로그인 시작, 회사에서 돌아오기, 가입, 쓰기 요청의 출처와 크기, 로그아웃."""

import json

from conftest import log_in, sign_up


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


def test_member_logs_in_again_to_start(client):
    sign_up(client)
    client.post("/api/logout")
    assert log_in(client) == "/"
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
    for reserved in ["ADMIN", "Guest", "게스트"]:
        response = client.post("/api/signup", json={"nickname": reserved, "agree": agree})
        assert response.json() == {"error": "nickname_reserved"}, reserved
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
