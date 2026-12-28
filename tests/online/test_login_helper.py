"""비밀값을 따로 보관하는 도우미로 하는 로그인. 가짜 도우미 소켓으로 시험한다."""

import json
import socket
import tempfile
import threading
import urllib.parse
from pathlib import Path

import pytest


class FakeHelper:
    """유닉스 소켓에서 질문 한 줄을 받고 정한 대로 답하는 가짜 도우미."""

    def __init__(self, path, way):
        self.way = way
        self.questions = []
        self.server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.server.bind(str(path))
        self.server.listen()
        self.thread = threading.Thread(target=self.serve, daemon=True)
        self.thread.start()

    def serve(self):
        conn, _ = self.server.accept()
        with conn:
            line = b""
            while not line.endswith(b"\n"):
                line += conn.recv(4096)
            self.questions.append(json.loads(line))
            if self.way == "ok":
                conn.sendall(b'{"ok": true, "id": "777"}\n')
            elif self.way == "no":
                conn.sendall(b'{"ok": false}\n')
            elif self.way == "number":
                conn.sendall(b'{"ok": true, "id": 777}\n')
            elif self.way == "odd":
                conn.sendall(b"hello\n")
            elif self.way == "silent":
                conn.recv(1)  # 저쪽이 끊을 때까지 답하지 않는다
            # "close"는 답 없이 끊는다

    def close(self):
        self.thread.join(timeout=5)
        self.server.close()


@pytest.fixture
def helper(monkeypatch):
    """도우미를 켜는 함수. 경로는 짧은 임시 폴더에 둔다."""
    from api import settings

    folder = Path(tempfile.mkdtemp(prefix="aih"))
    made = []

    def start(way):
        path = folder / f"h{len(made)}.sock"
        fake = FakeHelper(path, way)
        made.append(fake)
        monkeypatch.setattr(settings, "LOGIN_HELPER", str(path))
        monkeypatch.setattr(settings, "HELPER_SECONDS", 1)
        return fake

    yield start
    for fake in made:
        fake.close()
    for item in folder.iterdir():
        item.unlink()
    folder.rmdir()


def come_back(client, company="google"):
    """로그인을 시작하고 회사에서 돌아온 것처럼 callback을 부른다."""
    start = client.get(f"/api/auth/{company}", follow_redirects=False)
    assert start.status_code == 302
    url = start.headers["location"]
    assert "client_secret" not in url
    query = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
    back = client.get(
        f"/api/auth/{company}/callback",
        params={"code": "the-code", "state": query["state"][0]},
        follow_redirects=False,
    )
    assert back.status_code == 302
    return back.headers["location"]


def test_helper_answers_with_the_user_id(client, helper):
    fake = helper("ok")
    assert come_back(client) == "/welcome.html"
    question = fake.questions[0]
    assert set(question) == {"company", "code", "verifier"}
    assert question["company"] == "google"
    assert question["code"] == "the-code"
    assert len(question["verifier"]) >= 43
    body = {"nickname": "도우미", "agree": {"age": True, "terms": 1, "privacy": 1}}
    assert client.post("/api/signup", json=body).status_code == 201
    client.post("/api/logout")
    helper("ok")
    assert come_back(client) == "/board.html"


@pytest.mark.parametrize("way", ["no", "close", "silent", "odd", "number"])
def test_helper_trouble_is_a_failed_login(client, helper, way):
    helper(way)
    assert come_back(client) == "/login.html?error=login"


def test_no_helper_socket_is_a_failed_login(client, monkeypatch):
    from api import settings

    monkeypatch.setattr(settings, "LOGIN_HELPER", "/nonexistent/h.sock")
    assert come_back(client) == "/login.html?error=login"


def test_secrets_needed_with_and_without_helper(app, monkeypatch, tmp_path):
    from api import main, settings

    (tmp_path / "cookie-key").write_text("fake-cookie-key")
    monkeypatch.setenv("CREDENTIALS_DIRECTORY", str(tmp_path))
    monkeypatch.setattr(settings, "LOGIN_HELPER", "")
    with pytest.raises(RuntimeError) as err:
        main.check_secrets()
    assert "google" in str(err.value)
    monkeypatch.setattr(settings, "LOGIN_HELPER", "/some/h.sock")
    main.check_secrets()
    monkeypatch.delenv("AIPYGAME_GITHUB_CLIENT_ID")
    with pytest.raises(RuntimeError) as err:
        main.check_secrets()
    assert "AIPYGAME_GITHUB_CLIENT_ID" in str(err.value)
    (tmp_path / "cookie-key").unlink()
    monkeypatch.setenv("AIPYGAME_GITHUB_CLIENT_ID", "fake-id-github")
    with pytest.raises(RuntimeError) as err:
        main.check_secrets()
    assert "cookie-key" in str(err.value)
