"""API 시험의 준비: 임시 PostgreSQL, 가짜 비밀값, 가짜 로그인 회사.

운영 DB와 /etc/aipygame은 건드리지 않는다. 시험마다 쓰는 PostgreSQL은 임시 폴더에
새로 만들고 유닉스 소켓으로만 받으며, 시험이 끝나면 지운다.
"""

import base64
import hashlib
import json
import os
import shutil
import subprocess  # noqa: S404 - PostgreSQL 도구만 돌린다
import sys
import tempfile
import urllib.parse
from pathlib import Path

import httpx2 as httpx
import pytest

ROOT = Path(__file__).resolve().parents[2]
ONLINE = ROOT / "online"
VERSION = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
CLEANUP = (ONLINE / "cleanup.sql").read_text(encoding="utf-8")
ONE_CELL = "01-copy/01-one-cell.json"
PG_BIN = Path(os.environ.get("AIPYGAME_PG_BIN", "/usr/lib/postgresql/16/bin"))
PORT = "5439"
ORIGIN = "https://explain.unqbit.com"

sys.path.insert(0, str(ONLINE))


def run(command, **kwargs):
    subprocess.run(command, check=True, capture_output=True, **kwargs)  # noqa: S603


@pytest.fixture(scope="session")
def database():
    """임시 PostgreSQL에 마이그레이션까지 적용한 DB. 역할은 실제와 같이 postgres와 aipygame이다."""
    if not (PG_BIN / "initdb").exists():
        pytest.skip("PostgreSQL 16 is not installed")
    folder = Path(tempfile.mkdtemp(prefix="aipg"))  # 소켓 경로가 길면 안 된다
    data = folder / "data"
    run([PG_BIN / "initdb", "-D", data, "-U", "postgres", "--auth=trust", "--locale=C.UTF-8"])
    options = f"-k {folder} -c listen_addresses='' -p {PORT}"
    # 로그 파일을 주지 않으면 PostgreSQL이 출력 파이프를 쥐고 있어 run이 끝나지 않는다
    log = folder / "log"
    run([PG_BIN / "pg_ctl", "-D", data, "-o", options, "-l", log, "-w", "start"])
    env = {**os.environ, "PGHOST": str(folder), "PGPORT": PORT, "PGUSER": "postgres"}
    try:
        run(["psql", "-X", "-q", "-d", "postgres", "-c", "CREATE ROLE aipygame LOGIN"], env=env)
        run(["createdb", "--template=template0", "--locale=C.UTF-8", "aipygame"], env=env)
        run([sys.executable, ONLINE / "admin" / "migrate.py"], env=env)
        yield {"host": str(folder), "env": env}
    finally:
        subprocess.run([PG_BIN / "pg_ctl", "-D", data, "-m", "immediate", "stop"])  # noqa: S603
        shutil.rmtree(folder, ignore_errors=True)


def admin(database, sql):
    """운영자처럼 postgres로 SQL을 돌린다(메모리, 약관, 예약어를 넣는 일)."""
    run(
        ["psql", "-X", "-q", "-v", "ON_ERROR_STOP=1", "-d", "aipygame"],
        env=database["env"],
        input=sql.encode("utf-8"),
    )


def as_game(database, sql):
    """게임의 DB 역할 aipygame으로 SQL을 돌린다(하루 한 번 정리처럼)."""
    run(
        ["psql", "-X", "-q", "-v", "ON_ERROR_STOP=1", "--single-transaction", "-d", "aipygame"],
        env={**database["env"], "PGUSER": "aipygame"},
        input=sql.encode("utf-8"),
    )


def moderate(database, *args, answer="y"):
    """운영자처럼 postgres로 moderate.py를 돌리고 (끝난 코드, 출력)을 돌려준다."""
    done = subprocess.run(  # noqa: S603
        [sys.executable, ONLINE / "admin" / "moderate.py", *map(str, args)],
        env=database["env"],
        input=answer + "\n",
        text=True,
        capture_output=True,
    )
    return done.returncode, done.stdout + done.stderr


# ---- 가짜 로그인 회사 ----

USERS = {}  # 가짜 회사가 내준 code → 사용자 번호
VERIFIERS = {}  # code → 로그인 시작 때의 code_challenge


def fake_company(request):
    """세 회사 흉내. 토큰을 주고 사용자 번호를 알려 준다. PKCE를 실제처럼 확인한다."""
    url = str(request.url)
    if request.method == "POST" and "token" in url:
        form = urllib.parse.parse_qs(request.content.decode())
        code = form["code"][0]
        verifier = form["code_verifier"][0]
        digest = hashlib.sha256(verifier.encode()).digest()
        challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
        if code not in USERS or VERIFIERS.get(code) != challenge:
            return httpx.Response(400, json={"error": "invalid_grant"})
        return httpx.Response(200, json={"access_token": "t-" + code, "token_type": "bearer"})
    if request.method == "GET":
        token = request.headers.get("authorization", "").removeprefix("Bearer t-")
        if token not in USERS:
            return httpx.Response(401)
        user = USERS[token]
        field = "sub" if "google" in url else "id"
        return httpx.Response(200, json={field: user})
    return httpx.Response(404)


@pytest.fixture(scope="session")
def app(database):
    folder = Path(tempfile.mkdtemp(prefix="aicred"))
    for name in ("google", "github", "discord", "cookie-key"):
        (folder / name).write_text("fake-" + name)
    os.environ["CREDENTIALS_DIRECTORY"] = str(folder)
    for name in ("GOOGLE", "GITHUB", "DISCORD"):
        os.environ[f"AIPYGAME_{name}_CLIENT_ID"] = "fake-id-" + name.lower()
    os.environ["AIPYGAME_DB"] = f"dbname=aipygame user=aipygame host={database['host']} port={PORT}"
    from api import companies, main

    companies.TRANSPORT = httpx.MockTransport(fake_company)
    seed = [sys.executable, ONLINE / "admin" / "seed.py"]
    env = database["env"]
    run([*seed, "memories"], env=env)
    run([*seed, "terms", ONLINE / "terms" / "terms.json", "2000-01-01", "--draft"], env=env)
    run([*seed, "terms", ONLINE / "terms" / "privacy.json", "2000-01-01"], env=env)
    admin(database, "INSERT INTO reserved_names (name_key) VALUES ('admin'), ('운영자');")
    yield main.app
    shutil.rmtree(folder, ignore_errors=True)


@pytest.fixture
def client(app, database):
    """시험 하나마다 표를 비운 DB와 새 클라이언트(쿠키 없음)."""
    from fastapi.testclient import TestClient

    from api import counts, ratelimit

    admin(
        database,
        "DELETE FROM records; DELETE FROM agreements; DELETE FROM members;"
        " DELETE FROM blocked_accounts; DELETE FROM stat_counts;"
        " DELETE FROM reserved_names WHERE name_key NOT IN ('admin', '운영자', 'guest', '게스트');",
    )
    ratelimit.forget_all()
    counts.forget_all()
    with TestClient(app, base_url=ORIGIN, headers={"Origin": ORIGIN}) as test_client:
        yield test_client


def log_in(client, company="github", user="1001"):
    """가짜 회사로 로그인하고 돌아온 곳(302의 Location)을 돌려준다."""
    start = client.get(f"/api/auth/{company}", follow_redirects=False)
    assert start.status_code == 302
    query = urllib.parse.parse_qs(urllib.parse.urlparse(start.headers["location"]).query)
    code = f"code-{company}-{user}"
    USERS[code] = user
    VERIFIERS[code] = query["code_challenge"][0]
    back = client.get(
        f"/api/auth/{company}/callback",
        params={"code": code, "state": query["state"][0]},
        follow_redirects=False,
    )
    assert back.status_code == 302
    return back.headers["location"]


def sign_up(client, nickname="메모리왕", company="github", user="1001"):
    """처음 온 사람으로 로그인하고 가입까지 한다."""
    assert log_in(client, company, user) == "/welcome.html"
    body = {"nickname": nickname, "agree": {"age": True, "terms": 1, "privacy": 1}}
    response = client.post("/api/signup", json=body)
    assert response.status_code == 201, response.text
    return response.json()


def memory_file(name):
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


def unlock(database, nickname="메모리왕"):
    admin(
        database,
        "UPDATE members SET nickname_set_at = now() - interval '25 hours'"
        f" WHERE nickname = '{nickname}';",
    )


def record_id(database, client):
    """지금 로그인한 회원이 메모리 01을 깬 기록의 번호."""
    memory = memory_file(ONE_CELL)
    client.post("/api/records", json=record(memory, memory["solution"]))
    return admin_value(database, "SELECT max(id) FROM records")


def leave_for_good(client, database):
    """탈퇴하고 15일이 지나 정리가 회원 줄을 지운 것처럼 한다."""
    client.post("/api/me/leave")
    admin(database, "UPDATE members SET leave_at = now() - interval '16 days';")
    as_game(database, CLEANUP)
    client.cookies.clear()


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


def my_steps(client, memory):
    found = client.get("/api/stats/me").json()["memories"]
    return next(item for item in found if item["memory"] == memory["id"])["steps"]
