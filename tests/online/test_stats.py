"""통계: 로그인, 가입, 방문, 접속 신호, 메모리 통계, 요청 수, 정리."""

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
    record,
    record_id,
    sign_up,
    unlock,
)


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
    client.post("/api/logout")
    assert log_in(client) == "/"
    stats = client.get("/api/stats").json()
    assert stats["logins"]["today"] == {"github": 1} == stats["logins"]["days30"]
    assert stats["visitors"]["days7"] == 1  # 같은 날 다시 와도 한 번이다
    assert stat(database, "signup_start", None) == 2 and stat(database, "signup", "github") == 1
    # 운영 숫자와 로그인 실패, 가입과 탈퇴는 API로 내보내지 않는다
    assert set(stats) == {"online", "logins", "visitors", "members", "memories", "total"}
    client.get("/api/auth/github/callback", params={"code": "x", "state": "y"})
    assert stat(database, "login_failed", "github") == 1


def test_daily_visits_match_today(client, database):
    sign_up(client)
    today = "(now() AT TIME ZONE 'Asia/Seoul')::date"
    admin(
        database,
        f"INSERT INTO visits (member_id, day) SELECT id, {today} - 3 FROM members;"
        f" INSERT INTO visits (member_id, day) SELECT id, {today} - 9 FROM members;",
    )
    visitors = client.get("/api/stats").json()["visitors"]
    daily = visitors["daily"]
    # 최근 7일이 오래된 날부터 차례로 있고, 방문이 없는 날도 0으로 있다
    assert len(daily) == 7 and [day["count"] for day in daily] == [0, 0, 0, 1, 0, 0, 1]
    assert daily == sorted(daily, key=lambda day: day["day"])
    assert daily[-1]["count"] == visitors["today"]


def test_return_is_counted_on_day_1_7_30(client, database):
    sign_up(client)
    admin(database, "UPDATE members SET joined_at = now() - interval '7 days'; DELETE FROM visits;")
    client.post("/api/logout")
    log_in(client)
    assert stat(database, "return", "7") == 1


def test_ping_counts_online(client, database):
    assert client.post("/api/stats/ping", json={}).json() == {"error": "login"}
    sign_up(client)
    assert client.post("/api/stats/ping", json={}).status_code == 204
    # 예전 페이지가 보내던 동작 횟수는 읽지 않고 세지도 않는다
    old = {"actions": {"play": 2, "board_enter": 1}}
    assert client.post("/api/stats/ping", json=old).status_code == 204
    stats = client.get("/api/stats").json()
    assert stats["online"] == {"now": 1, "today_peak": 1}
    assert admin_value(database, "SELECT count(*) FROM stat_counts WHERE what = 'action'") == "0"
    codes = [client.post("/api/stats/ping", json={}).status_code for _ in range(5)]
    assert codes[-1] == 429
    # 탈퇴를 요청하면 세지 않고 온 날도 바로 지운다
    client.post("/api/me/leave")
    assert admin_value(database, "SELECT count(*) FROM visits") == "0"
    assert stat(database, "leave") == 1


def test_rename_logout_and_terms_are_not_counted(client, database):
    client.get("/api/terms/terms")
    sign_up(client)
    unlock(database)
    assert client.patch("/api/me", json={"nickname": "새이름"}).status_code == 200
    assert client.get("/api/terms/privacy").status_code == 200
    assert client.get("/api/terms/nothing").status_code == 404
    assert client.post("/api/logout").status_code == 204
    assert admin_value(database, "SELECT count(*) FROM stat_counts WHERE what = 'action'") == "0"


def test_game_stats(client, database):
    memory = memory_file(ONE_CELL)
    slow = ["move 00", "read", "move 01", "move 01", "write"]
    sign_up(client, nickname="느림", user="1")
    client.post("/api/records", json=record(memory, slow))
    client.post("/api/records", json=record(memory, ["move 00"]))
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
    moderate(database, "ban", "메모리왕", "도배")
    assert stat(database, "hide") == 1 and stat(database, "ban") == 1
