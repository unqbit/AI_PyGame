"""약관 목록과 본문, 바뀐 약관의 동의, 공지."""

import json
import subprocess

import pytest

from conftest import ROOT, admin, log_in, sign_up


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
        client.post("/api/logout")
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
