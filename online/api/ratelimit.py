"""회원마다 너무 잦은 요청을 막는다. 센 수는 이 프로세스의 메모리에만 잠깐 둔다."""

import threading
import time

_lock = threading.Lock()
_seen = {}  # (무엇, 회원 번호) → 최근 요청 때 목록


def allow(what, member_id, most, seconds):
    """지난 seconds초 안의 요청이 most번보다 적으면 이번 요청을 세고 True다."""
    now = time.monotonic()
    key = (what, member_id)
    with _lock:
        recent = [t for t in _seen.get(key, []) if now - t < seconds]
        if len(recent) >= most:
            _seen[key] = recent
            return False
        recent.append(now)
        _seen[key] = recent
        return True


def forget_all():
    """센 수를 모두 지운다. 시험이 쓴다."""
    with _lock:
        _seen.clear()
