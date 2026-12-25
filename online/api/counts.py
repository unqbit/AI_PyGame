"""통계를 센다. 숫자 표(stat_counts)에는 회원 번호를 넣지 않는다.

로그인한 회원의 일만 센다. 동시 접속은 이 프로세스의 메모리에만 두고, 시간마다 가장 큰 수만
숫자 표에 적는다. 요청 수와 응답 시간도 메모리에 모았다가 1분마다 한 번 적는다.
"""

import threading
import time
from datetime import datetime

from api import db, settings

ONLINE_SECONDS = 120  # 이만큼 안에 신호를 보낸 회원을 지금 접속으로 센다
FLUSH_SECONDS = 60  # 요청 수와 응답 시간을 숫자 표에 적는 사이

INSERT = (
    "INSERT INTO stat_counts (day, hour, what, detail, count) VALUES (%s, %s, %s, %s, %s)"
    " ON CONFLICT (day, hour, what, detail) DO UPDATE SET "
)
ADD = INSERT + "count = stat_counts.count + excluded.count"
MOST = INSERT + "count = GREATEST(stat_counts.count, excluded.count)"

_lock = threading.Lock()
_seen = {}  # 회원 번호 → 마지막 신호 때(monotonic)
_waiting = {}  # (날짜, 시, 무엇, 세부) → [값, 가장 큰 값인가]
_flushed = time.monotonic()


def now_hour():
    """한국 시간의 (날짜, 시)."""
    now = datetime.now(settings.KST)
    return now.date(), now.hour


def write(conn, what, detail, value, most, at=None):
    day, hour = at or now_hour()
    conn.execute(MOST if most else ADD, (day, hour, what, detail, value))


def add(conn, what, detail="", count=1):
    """지금 시간의 횟수에 더한다."""
    write(conn, what, str(detail), count, most=False)


def peak(conn, what, value, detail=""):
    """지금 시간의 가장 큰 값을 적는다. 이미 적은 값이 더 크면 그대로다."""
    write(conn, what, str(detail), value, most=True)


# ---- 방문 ----

RETURN_DAYS = (1, 7, 30)  # 가입하고 이만큼 지난 날에 다시 오면 센다


def visit(conn, member):
    """회원이 오늘 왔다고 적는다. 오늘 처음이면 시간대별 방문과 다시 온 날을 센다."""
    if member["leave_at"] is not None:
        return
    today = datetime.now(settings.KST).date()
    first = db.one(
        conn,
        "INSERT INTO visits (member_id, day) VALUES (%s, %s) ON CONFLICT DO NOTHING RETURNING day",
        (member["id"], today),
    )
    if first is None:
        return
    add(conn, "visit")
    days = (today - member["joined_at"].astimezone(settings.KST).date()).days
    if days in RETURN_DAYS:
        add(conn, "return", days)


# ---- 동시 접속 ----


def seen(member_id):
    """회원의 신호를 받았다. 지금 접속한 회원 수를 돌려준다."""
    now = time.monotonic()
    with _lock:
        _seen[member_id] = now
        for key, at in list(_seen.items()):
            if now - at > ONLINE_SECONDS:
                del _seen[key]
        return len(_seen)


def online_now():
    now = time.monotonic()
    with _lock:
        return sum(1 for at in _seen.values() if now - at <= ONLINE_SECONDS)


# ---- 요청과 응답 ----

REFUSED = {403, 413, 429}  # 막은 요청으로 세는 상태


def _keep(what, detail, value, most):
    key = (*now_hour(), what, detail)
    old = _waiting.get(key, [0, most])[0]
    _waiting[key] = [max(old, value) if most else old + value, most]


def note_request(status, ms):
    """요청 하나의 상태와 응답 시간(ms)을 메모리에 모은다."""
    with _lock:
        _keep("requests", f"{status // 100}xx", 1, most=False)
        if status in REFUSED:
            _keep("refused", str(status), 1, most=False)
        _keep("response_ms", "", ms, most=False)
        _keep("response_ms_max", "", ms, most=True)


def flush_due():
    return time.monotonic() - _flushed >= FLUSH_SECONDS


def flush():
    """모은 요청 수와 응답 시간을 숫자 표에 적고 비운다."""
    global _flushed  # noqa: PLW0603 - 마지막으로 적은 때 하나만 둔다
    with _lock:
        waiting = dict(_waiting)
        _waiting.clear()
        _flushed = time.monotonic()
    if not waiting:
        return
    with db.connect() as conn:
        for (day, hour, what, detail), (value, most) in waiting.items():
            write(conn, what, detail, value, most, at=(day, hour))


def forget_all():
    """메모리에 둔 것을 모두 지운다. 시험이 쓴다."""
    with _lock:
        _seen.clear()
        _waiting.clear()
