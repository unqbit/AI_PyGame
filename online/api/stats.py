"""통계: 누구나 보는 전체 통계, 로그인한 회원의 내 스텝.

운영 숫자(요청, 오류, 응답 시간, 막은 요청, 운영자의 일), 로그인 실패, 가입과 탈퇴는
여기서 내보내지 않는다. 운영자가 서버에서 online/admin/report.py로 본다.
"""

from datetime import datetime, timedelta

from fastapi import APIRouter, Request

from aipygame.memlang.parse import hex_address
from aipygame.rules import is_ready
from api import counts, dates, db, members, settings

router = APIRouter()


PERIODS = {"today": 1, "days7": 7, "days30": 30}


def since(days):
    """오늘을 넣어 days일 동안의 첫날(한국 시간)."""
    return datetime.now(settings.KST).date() - timedelta(days=days - 1)


def summed(conn, what, days):
    """days일 동안 세부마다 더한 횟수 {세부: 횟수}."""
    found = db.rows(
        conn,
        "SELECT detail, sum(count)::bigint AS n FROM stat_counts"
        " WHERE what = %s AND day >= %s GROUP BY detail ORDER BY detail",
        (what, since(days)),
    )
    return {row["detail"]: row["n"] for row in found}


def all_time(conn, what):
    found = db.rows(
        conn,
        "SELECT detail, sum(count)::bigint AS n FROM stat_counts WHERE what = %s GROUP BY detail",
        (what,),
    )
    return {row["detail"]: row["n"] for row in found}


def open_memories(request):
    """플레이할 수 있는 공식 메모리를 보드 차례로: [(id, 정보)]."""
    found = request.app.state.memories.items()
    ready = [(memory_id, here) for memory_id, here in found if is_ready(here["memory"])]
    return sorted(ready, key=lambda item: item[1]["number"])


def memory_numbers(conn, memory_id, version, today):
    """한 메모리의 통계. 숨기지 않은, 서버가 가진 지금 메모리 버전의 기록만 센다."""
    row = db.one(
        conn,
        "SELECT count(*) AS clearers, count(*) FILTER (WHERE first_cleared_at >= %s) AS today,"
        " min(steps) AS fewest, round(avg(steps), 1)::float AS average FROM records"
        " WHERE hidden_at IS NULL AND memory_id = %s AND memory_version = %s",
        (today, memory_id, version),
    )
    steps = db.rows(
        conn,
        "SELECT steps, count(*) AS n FROM records"
        " WHERE hidden_at IS NULL AND memory_id = %s AND memory_version = %s"
        " GROUP BY steps ORDER BY steps",
        (memory_id, version),
    )
    row["steps"] = {str(item["steps"]): item["n"] for item in steps}
    return row


def start_of_today():
    now = datetime.now(settings.KST)
    return now.replace(hour=0, minute=0, second=0, microsecond=0)


def game_numbers(conn, request):
    """메모리마다와 합계: 깬 사람, 오늘 처음 깬 수, 서버 검사, 스텝, 최고 기록 갱신."""
    today = start_of_today()
    passed, failed = all_time(conn, "check_pass"), all_time(conn, "check_fail")
    bests = all_time(conn, "new_best")
    result = []
    pairs = []
    for memory_id, here in open_memories(request):
        version = here["memory"]["version"]
        pairs.append((memory_id, version))
        numbers = memory_numbers(conn, memory_id, version, today)
        key = str(memory_id)
        numbers |= {
            "memory": memory_id,
            "number": hex_address(here["number"]),
            "title": here["memory"]["title"],
            "checks": {"passed": passed.get(key, 0), "failed": failed.get(key, 0)},
            "new_best": bests.get(key, 0),
        }
        result.append(numbers)
    return result, total_numbers(conn, result, pairs)


def total_numbers(conn, memories, pairs):
    """모든 메모리를 합친 것. 몇 개까지 깼는지는 회원마다 깬 지금 메모리 수로 센다."""
    ids = [memory_id for memory_id, _ in pairs]
    versions = [version for _, version in pairs]
    per_member = db.rows(
        conn,
        "SELECT r.member_id, count(*) AS n FROM records r"
        " JOIN unnest(%s::bigint[], %s::int[]) AS now(id, version)"
        "   ON now.id = r.memory_id AND now.version = r.memory_version"
        " WHERE r.hidden_at IS NULL GROUP BY r.member_id",
        (ids, versions),
    )
    reached = {}
    for row in per_member:
        reached[str(row["n"])] = reached.get(str(row["n"]), 0) + 1
    days = all_time(conn, "first_clear_days")
    return {
        "clearers": len(per_member),
        "today": sum(item["today"] for item in memories),
        "checks": {
            "passed": sum(item["checks"]["passed"] for item in memories),
            "failed": sum(item["checks"]["failed"] for item in memories),
        },
        "new_best": sum(item["new_best"] for item in memories),
        "reached": dict(sorted(reached.items(), key=lambda item: int(item[0]))),
        "all_cleared": reached.get(str(len(pairs)), 0) if pairs else 0,
        "days_to_first_clear": dict(sorted(days.items(), key=lambda item: int(item[0]))),
    }


def visit_numbers(conn):
    visitors = {}
    for name, days in PERIODS.items():
        row = db.one(
            conn,
            "SELECT count(DISTINCT member_id) AS n FROM visits WHERE day >= %s",
            (since(days),),
        )
        visitors[name] = row["n"]
    hours = [0] * 24
    for row in db.rows(
        conn,
        "SELECT hour, count FROM stat_counts WHERE what = 'visit' AND day = %s",
        (since(1),),
    ):
        hours[row["hour"]] = row["count"]
    visitors["hours"] = hours
    visitors["daily"] = daily_visits(conn)
    return visitors


def daily_visits(conn):
    """최근 7일의 날마다 방문한 회원 수: [{day, count}]. 오늘 방문(today)과 같이 센다.
    방문이 없는 날도 0으로 넣고, 오래된 날부터 오늘까지 차례로 둔다."""
    first = since(7)
    found = db.rows(
        conn,
        "SELECT day, count(DISTINCT member_id) AS n FROM visits WHERE day >= %s GROUP BY day",
        (first,),
    )
    by_day = {row["day"]: row["n"] for row in found}
    days = []
    for offset in range(7):
        day = first + timedelta(days=offset)
        days.append({"day": day.isoformat(), "count": by_day.get(day, 0)})
    return days


@router.get("/api/stats")
def public_stats(request: Request):
    """누구나 보는 전체 통계. 회원 하나를 알아볼 수 있는 것은 넣지 않는다."""
    with db.connect() as conn:
        peak = db.one(
            conn,
            "SELECT coalesce(max(count), 0) AS n FROM stat_counts"
            " WHERE what = 'online' AND day = %s",
            (since(1),),
        )
        joined = db.one(conn, "SELECT count(*) AS n FROM members WHERE leave_at IS NULL")
        memories, total = game_numbers(conn, request)
        return {
            "online": {"now": counts.online_now(), "today_peak": peak["n"]},
            "logins": {name: summed(conn, "login", days) for name, days in PERIODS.items()},
            "visitors": visit_numbers(conn),
            "members": joined["n"],
            "memories": memories,
            "total": total,
        }


@router.get("/api/stats/me")
def my_stats(request: Request):
    """로그인한 회원의 깬 메모리 수, 마지막으로 깬 날, 메모리마다 내 스텝과 평균과 최소."""
    with db.connect() as conn:
        member = members.need_member(conn, request, stopped_ok=True)
        today = start_of_today()
        result = []
        last = None
        for memory_id, here in open_memories(request):
            version = here["memory"]["version"]
            numbers = memory_numbers(conn, memory_id, version, today)
            mine = db.one(
                conn,
                "SELECT steps, last_cleared_at FROM records WHERE member_id = %s"
                " AND hidden_at IS NULL AND memory_id = %s AND memory_version = %s",
                (member["id"], memory_id, version),
            )
            when = mine["last_cleared_at"] if mine else None
            if when is not None and (last is None or when > last):
                last = when
            result.append(
                {
                    "memory": memory_id,
                    "number": hex_address(here["number"]),
                    "title": here["memory"]["title"],
                    "steps": mine["steps"] if mine else None,
                    "average": numbers["average"],
                    "fewest": numbers["fewest"],
                }
            )
    return {
        "cleared": sum(1 for item in result if item["steps"] is not None),
        "total": len(result),
        "last_cleared": dates.day(last),
        "memories": result,
    }
