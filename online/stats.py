"""운영자가 서버에서 보는 통계. API로 내보내지 않는 숫자도 모두 보인다.

표의 주인인 postgres 계정으로 돌린다. 숫자 표(stat_counts)를 날 수만큼 더해 보이고,
바꾸는 것은 없다.

    sudo -u postgres /opt/aipygame/venv/bin/python /opt/aipygame/online/stats.py      # 오늘
    ... stats.py 7                                                                    # 7일
"""

import argparse

import psycopg
from psycopg.rows import dict_row

DATABASE = "dbname=aipygame"

# 무엇마다 보일 이름. 여기 없는 것은 영어 이름 그대로 보인다
NAMES = {
    "login": "로그인(회사별)",
    "login_failed": "로그인 실패(회사별)",
    "visit": "처음 온 회원(시간대 합)",
    "return": "다시 온 회원(가입 뒤 날 수별)",
    "signup_start": "가입 시작(회사별)",
    "signup": "가입(회사별)",
    "signup_blocked": "막은 재가입",
    "leave": "탈퇴 요청",
    "leave_cancel": "탈퇴 취소",
    "leave_done": "탈퇴 완료",
    "terms_reagree": "바뀐 약관 동의",
    "check_pass": "서버 검사 통과(메모리 id별)",
    "check_fail": "서버 검사 실패(메모리 id별)",
    "new_best": "최고 기록 갱신(메모리 id별)",
    "first_clear_days": "가입 뒤 처음 깨기까지(날 수별)",
    "action": "누른 동작",
    "hide": "숨긴 기록",
    "warning": "경고",
    "suspension": "기간 정지",
    "ban": "영구 정지",
    "requests": "요청(상태별)",
    "refused": "막은 요청(상태별)",
}
# 더하지 않고 가장 큰 값을 보이는 것
MOST = {"online": "동시 접속 최고", "response_ms_max": "응답 최대(ms)", "db_bytes": "DB 크기(byte)"}


def show(conn, days):
    rows = conn.execute(
        "SELECT what, detail, sum(count)::bigint AS n, max(count) AS most FROM stat_counts"
        " WHERE day > (now() AT TIME ZONE 'Asia/Seoul')::date - %s"
        " GROUP BY what, detail ORDER BY what, detail",
        (days,),
    ).fetchall()
    found = {}
    for row in rows:
        found.setdefault(row["what"], []).append(row)
    print(f"최근 {days}일 (한국 시간)")
    for what, items in found.items():
        if what in MOST:
            print(f"{MOST[what]}: {max(item['most'] for item in items)}")
            continue
        if what == "response_ms":
            continue
        parts = ", ".join(f"{item['detail']} {item['n']}" if item["detail"] else str(item["n"])
                          for item in items)  # fmt: skip
        print(f"{NAMES.get(what, what)}: {parts}")
    requests = sum(item["n"] for item in found.get("requests", []))
    waited = sum(item["n"] for item in found.get("response_ms", []))
    if requests:
        print(f"응답 평균(ms): {waited / requests:.1f}")
    started = sum(item["n"] for item in found.get("signup_start", []))
    joined = sum(item["n"] for item in found.get("signup", []))
    if started:
        print(f"가입하다 그만둔 수: {max(started - joined, 0)}")
    members = conn.execute("SELECT count(*) AS n FROM members WHERE leave_at IS NULL").fetchone()
    print(f"전체 회원(탈퇴 요청 빼고): {members['n']}")


def main():
    found = argparse.ArgumentParser(description="Show the aipygame counts.")
    found.add_argument("days", type=int, nargs="?", default=1)
    args = found.parse_args()
    with psycopg.connect(DATABASE, row_factory=dict_row) as conn:
        show(conn, max(args.days, 1))


if __name__ == "__main__":
    main()
