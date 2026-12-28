"""운영자가 하는 일: 기록 숨기기, 저장된 기록 다시 검사, 이의 처리, 영구 정지와 다시 가입 막기,
닉네임 바꾸기 요구, 14세 미만 계정 지우기, 로그아웃시키기.

표의 주인인 postgres 계정으로 돌린다. 웹 화면도 API도 없다. 무엇을 바꿀지 먼저 보이고
y를 받아야 바꾼다. 회원은 닉네임이나 #번호로 고른다. 문의 번호는 숨긴 기록과 영구 정지에
붙는 번호이고, 본인이 문의할 때 닉네임 대신 적는다.

    sudo -u postgres /opt/aipygame/venv/bin/python \
        /opt/aipygame/online/admin/moderate.py show 메모리왕
    ... moderate.py find 7                   # 문의 번호 7이 무엇인지 본다
    ... moderate.py hide 12 "다른 사람의 로직을 그대로 냈다"   # 12는 기록 번호
    ... moderate.py recheck                  # 지금 판의 기록을 모두 다시 돌린다
    ... moderate.py recheck 5                # 메모리 id 5의 기록만
    ... moderate.py appeal 7                 # 숨긴 기록(문의 번호 7)의 이의를 받았다고 적는다
    ... moderate.py accept 7                 # 이의를 받아들여 되돌린다
    ... moderate.py reject 7                 # 이의를 받아들이지 않아 기록을 지운다
    ... moderate.py ban 메모리왕 "까닭"      # 그 소셜 계정의 다시 가입도 막는다
    ... moderate.py bans                     # 영구 정지와 막은 소셜 계정 목록
    ... moderate.py unban 8                  # 문의 번호 8의 영구 정지와 다시 가입 막기를 푼다
    ... moderate.py rename 메모리왕 "까닭"
    ... moderate.py child 메모리왕
    ... moderate.py logout 메모리왕          # 한 사람을 로그아웃시킨다
    ... moderate.py logout-all               # 모두 로그아웃시킨다

숨긴 기록의 이의 기한은 숨긴 날부터 30일이고, 기한이 지난 숨긴 기록은 하루 한 번 정리가 지운다.
영구 정지에는 기한이 없다. 문의가 오면 다시 보고 풀거나 그대로 둔다.

다시 검사는 지금 게임 판으로 낸 기록 가운데, 서버의 메모리 파일이 DB의 지금 버전과 같은 것만
다시 돌린다. 통과하지 못하면 조작으로 보고, 그 목록을 보인 뒤 y를 받으면 숨긴다. 규칙이나
메모리를 바꾸면 판이나 버전이 달라져 그 기록은 검사하지 않는다.
"""

import argparse
import sys
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

# 기록 다시 검사에 API와 같은 코드(online/api)를 쓰므로 online/ 폴더를 import 길에 더한다
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from api import recheck, settings  # noqa: E402

APPEAL_DAYS = settings.APPEAL_DAYS  # 숨긴 날부터 이의를 받는 날

DATABASE = "dbname=aipygame"


def ask(text):
    """바꿀 것을 보이고 y를 받으면 True다."""
    print(text)
    answer = input("바꿀까요? y를 적으면 바꿔요: ").strip()
    return answer == "y"


def stop(text):
    sys.exit(text)


def count(conn, what):
    """운영자의 일을 숫자 표에 하나 센다. 세션의 시간대가 한국 시간이다."""
    conn.execute(
        "INSERT INTO stat_counts (day, hour, what, count)"
        " VALUES (now()::date, extract(hour FROM now()), %s, 1)"
        " ON CONFLICT (day, hour, what, detail) DO UPDATE SET count = stat_counts.count + 1",
        (what,),
    )


def find_member(conn, target):
    """닉네임이나 #번호로 회원 줄을 찾는다. 없으면 멈춘다."""
    if target.startswith("#") and target[1:].isdigit():
        found = conn.execute("SELECT * FROM members WHERE id = %s", (int(target[1:]),)).fetchone()
    else:
        found = conn.execute(
            "SELECT * FROM members"
            " WHERE lower(normalize(nickname, NFC)) = lower(normalize(%s, NFC))",
            (target,),
        ).fetchone()
    if found is None:
        stop(f"회원이 없어요: {target}")
    return found


def member_line(member):
    return f"회원 #{member['id']} {member['nickname']} (가입 {member['joined_at']:%Y-%m-%d})"


RECORD = (
    "SELECT r.*, m.nickname, r.hidden_at + make_interval(days => %s) AS appeal_by"
    " FROM records r LEFT JOIN members m ON m.id = r.member_id"
)


def find_record(conn, record_id):
    found = conn.execute(RECORD + " WHERE r.id = %s", (APPEAL_DAYS, record_id)).fetchone()
    if found is None:
        stop(f"기록이 없어요: {record_id}")
    return found


def hidden_record(conn, inquiry):
    """문의 번호로 숨긴 기록을 찾는다. 없으면 멈춘다."""
    found = conn.execute(RECORD + " WHERE r.inquiry = %s", (APPEAL_DAYS, inquiry)).fetchone()
    if found is None:
        stop(f"문의 번호 {inquiry}의 숨긴 기록이 없어요.")
    return found


def record_line(record):
    who = record["nickname"] or f"탈퇴한 회원 #{record['member_id']}"
    text = (
        f"기록 {record['id']}: {who}, 메모리 {record['memory_id']}"
        f" 버전 {record['memory_version']}, 스텝 {record['steps']}"
    )
    if record["hidden_at"] is not None:
        text += f", 문의 번호 {record['inquiry']}"
        text += f", 숨김 {record['hidden_at']:%Y-%m-%d} ({record['hidden_reason']})"
        text += f", 이의 기한 {record['appeal_by']:%Y-%m-%d}"
        if record["appeal_at"] is not None:
            text += f", 이의 받음 {record['appeal_at']:%Y-%m-%d}"
    return text


def ban_line(ban):
    who = ban["nickname"] or "탈퇴한 사람"
    text = f"문의 번호 {ban['inquiry']}: {who}, 영구 정지 {ban['at']:%Y-%m-%d}, {ban['reason']}"
    return text + f", 막은 소셜 계정 {ban['blocks']}개"


# 영구 정지와 막은 소셜 계정을 문의 번호마다 하나로 모은다. 탈퇴한 사람은 막은 계정만 남는다
BANS = (
    "SELECT n.inquiry, m.nickname, b.member_id,"
    " coalesce(b.reason, min(x.reason)) AS reason, coalesce(b.banned_at, min(x.blocked_at)) AS at,"
    " count(x.account_hash) AS blocks"
    " FROM (SELECT inquiry FROM bans UNION SELECT inquiry FROM blocked_accounts) n"
    " LEFT JOIN bans b ON b.inquiry = n.inquiry LEFT JOIN members m ON m.id = b.member_id"
    " LEFT JOIN blocked_accounts x ON x.inquiry = n.inquiry"
)
BANS_GROUP = " GROUP BY n.inquiry, m.nickname, b.member_id, b.reason, b.banned_at"


def find_ban(conn, inquiry):
    return conn.execute(BANS + " WHERE n.inquiry = %s" + BANS_GROUP, (inquiry,)).fetchone()


# ---- 보기 ----


def show(conn, target):
    member = find_member(conn, target)
    print(member_line(member))
    if member["leave_at"] is not None:
        print(f"  탈퇴 요청 {member['leave_at']:%Y-%m-%d}")
    if member["rename_at"] is not None:
        print(f"  닉네임 바꾸기 요구 {member['rename_at']:%Y-%m-%d} ({member['rename_reason']})")
    ban = conn.execute("SELECT inquiry FROM bans WHERE member_id = %s", (member["id"],)).fetchone()
    if ban is not None:
        print("  " + ban_line(find_ban(conn, ban["inquiry"])))
    for item in conn.execute(
        "SELECT id FROM records WHERE member_id = %s ORDER BY memory_id, memory_version",
        (member["id"],),
    ).fetchall():
        print("  " + record_line(find_record(conn, item["id"])))


def find(conn, inquiry):
    """문의 번호가 숨긴 기록인지 영구 정지인지 보인다."""
    record = conn.execute(RECORD + " WHERE r.inquiry = %s", (APPEAL_DAYS, inquiry)).fetchone()
    if record is not None:
        print(record_line(record))
        return
    ban = find_ban(conn, inquiry)
    if ban is not None:
        print(ban_line(ban))
        return
    stop(f"문의 번호가 없어요: {inquiry}")


# ---- 기록 ----


def hide(conn, record_id, reason):
    record = find_record(conn, record_id)
    if record["hidden_at"] is not None:
        stop("이미 숨긴 기록이에요.")
    text = (
        f"{record_line(record)}\n→ 숨긴다. 까닭: {reason}. "
        f"{APPEAL_DAYS}일 안에 이의가 없으면 지워진다."
    )
    if ask(text):
        conn.execute(HIDE, (reason, record_id))
        count(conn, "hide")
        print("숨겼어요.")


# 기록을 숨긴다. 문의 번호를 새로 붙이고 이의는 비운다
HIDE = (
    "UPDATE records SET hidden_at = now(), hidden_reason = %s, appeal_at = NULL,"
    " inquiry = nextval('inquiry_numbers') WHERE id = %s"
)
RECHECK_REASON = "다시 검사에서 통과하지 못했다"


def recheck_rows(conn, memory_id):
    """다시 검사할 기록: 숨기지 않았고, 지금 게임 판으로 낸, 메모리의 지금 버전 기록."""
    return conn.execute(
        "SELECT r.*, m.nickname, x.hash, NULL::timestamptz AS appeal_by"
        " FROM records r JOIN memories x ON x.id = r.memory_id AND x.version = r.memory_version"
        " LEFT JOIN members m ON m.id = r.member_id"
        " WHERE r.hidden_at IS NULL AND r.game_version = %s"
        "   AND r.memory_version = (SELECT max(version) FROM memories WHERE id = r.memory_id)"
        "   AND (%s::int IS NULL OR r.memory_id = %s)"
        " ORDER BY r.memory_id, r.id",
        (recheck.game_version(), memory_id, memory_id),
    ).fetchall()


def recheck_records(conn, memory_id=None):
    """저장된 기록을 지금 판의 코드로 다시 돌린다. 통과하지 못한 것을 보이고 y를 받으면 숨긴다."""
    here = recheck.load()
    failed = []
    skipped = 0
    rows = recheck_rows(conn, memory_id)
    for record in rows:
        item = here.get(record["memory_id"])
        # 서버의 메모리 파일이 DB의 버전과 다르면 우리가 바꾼 것이라 검사하지 않는다
        if item is None or item["hash"] != record["hash"]:
            skipped += 1
            continue
        if item["memory"]["version"] != record["memory_version"]:
            skipped += 1
            continue
        steps = recheck.recheck(item["memory"], item["raw"], record["logic"])
        if steps != record["steps"]:
            failed.append((record, steps))
    checked = len(rows) - skipped
    print(f"다시 검사: {checked}개 돌림, 통과 못 함 {len(failed)}개, 건너뜀 {skipped}개")
    if not failed:
        return
    lines = []
    for record, steps in failed:
        why = "클리어하지 못함" if steps is None else f"스텝이 {steps}로 다름"
        lines.append(f"{record_line(record)} → {why}")
    text = "\n".join(lines) + f"\n→ 위 {len(failed)}개를 숨긴다. 까닭: {RECHECK_REASON}."
    if ask(text):
        for record, _ in failed:
            conn.execute(HIDE, (RECHECK_REASON, record["id"]))
            count(conn, "hide")
        print("숨겼어요.")


def appeal_record(conn, inquiry):
    record = hidden_record(conn, inquiry)
    if record["appeal_at"] is not None:
        stop("이미 이의를 받았어요.")
    late = conn.execute("SELECT %s < now() AS late", (record["appeal_by"],)).fetchone()["late"]
    if late:
        stop("이의 기한이 지났어요.")
    if ask(f"{record_line(record)}\n→ 이의를 받았다고 적는다. 다루는 동안 지우지 않는다."):
        conn.execute("UPDATE records SET appeal_at = now() WHERE id = %s", (record["id"],))
        print("이의를 적었어요.")


def decide_record(conn, inquiry, accepted):
    record = hidden_record(conn, inquiry)
    if record["appeal_at"] is None:
        stop("이의를 받지 않은 기록이에요. 먼저 appeal로 적어 주세요.")
    if accepted:
        if ask(f"{record_line(record)}\n→ 이의를 받아들여 숨김을 푼다."):
            conn.execute(
                "UPDATE records SET hidden_at = NULL, hidden_reason = NULL, appeal_at = NULL,"
                " inquiry = NULL WHERE id = %s",
                (record["id"],),
            )
            print("되돌렸어요.")
    elif ask(f"{record_line(record)}\n→ 이의를 받아들이지 않는다. 이 기록과 로직을 DB에서 지운다."):
        conn.execute("DELETE FROM records WHERE id = %s", (record["id"],))
        print("지웠어요.")


# ---- 영구 정지 ----


def ban(conn, target, reason):
    member = find_member(conn, target)
    if conn.execute("SELECT 1 FROM bans WHERE member_id = %s", (member["id"],)).fetchone():
        stop("이미 영구 정지한 회원이에요.")
    links = conn.execute(
        "SELECT company, company_user_id FROM links WHERE member_id = %s", (member["id"],)
    ).fetchall()
    text = (
        f"{member_line(member)}\n→ 영구 정지한다. 까닭: {reason}."
        f"\n  로그인 회사 {len(links)}곳의 계정은 탈퇴한 뒤에도 다시 가입하지 못한다."
    )
    if ask(text):
        number = conn.execute(
            "INSERT INTO bans (member_id, reason) VALUES (%s, %s) RETURNING inquiry",
            (member["id"], reason),
        ).fetchone()["inquiry"]
        for link in links:
            conn.execute(
                "INSERT INTO blocked_accounts (account_hash, inquiry, reason)"
                " VALUES (account_hash(%s, %s), %s, %s) ON CONFLICT DO NOTHING",
                (link["company"], link["company_user_id"], number, reason),
            )
        count(conn, "ban")
        print(f"영구 정지했어요. 문의 번호 {number}")


def list_bans(conn):
    found = conn.execute(BANS + BANS_GROUP + " ORDER BY n.inquiry").fetchall()
    for item in found:
        print(ban_line(item))
    if not found:
        print("영구 정지한 사람이 없어요.")


def unban(conn, inquiry):
    """영구 정지와 그 다시 가입 막기를 푼다. 탈퇴해 막은 계정만 남은 사람도 푼다."""
    item = find_ban(conn, inquiry)
    if item is None:
        stop(f"문의 번호 {inquiry}의 영구 정지가 없어요.")
    if ask(f"{ban_line(item)}\n→ 영구 정지와 다시 가입 막기를 푼다."):
        conn.execute("DELETE FROM bans WHERE inquiry = %s", (inquiry,))
        conn.execute("DELETE FROM blocked_accounts WHERE inquiry = %s", (inquiry,))
        print("풀었어요.")


# ---- 닉네임과 계정 ----


def rename(conn, target, reason):
    member = find_member(conn, target)
    if member["rename_at"] is not None:
        stop("이미 바꾸기를 요구했어요.")
    text = (
        f"{member_line(member)}\n→ 다음 접속 때 새 닉네임을 정하게 한다. 까닭: {reason}."
        f"\n  그동안 기록을 낼 수 없고, '{member['nickname']}'은 예약어로 막는다."
    )
    if ask(text):
        conn.execute(
            "UPDATE members SET rename_at = now(), rename_reason = %s WHERE id = %s",
            (reason, member["id"]),
        )
        conn.execute(
            "INSERT INTO reserved_names (name_key) VALUES (lower(normalize(%s, NFC)))"
            " ON CONFLICT DO NOTHING",
            (member["nickname"],),
        )
        print("요구했어요.")


def delete_child(conn, target):
    member = find_member(conn, target)
    links = conn.execute(
        "SELECT company FROM links WHERE member_id = %s ORDER BY company", (member["id"],)
    ).fetchall()
    companies = ", ".join(link["company"] for link in links) or "없음"
    records = conn.execute(
        "SELECT count(*) AS n FROM records WHERE member_id = %s", (member["id"],)
    ).fetchone()["n"]
    text = (
        f"{member_line(member)}, 로그인 회사: {companies}, 게임 기록 {records}개"
        "\n→ 만 14세 미만으로 확인한 계정을 기다리지 않고 지운다."
        "\n  닉네임, 연결, 세션, 영구 정지, 게임 기록(로직 포함)이 지워지고"
        " 약관 동의는 옛 번호로 남는다."
    )
    if ask(text):
        # 회원 줄을 지우면 번호를 알 수 없으니 기록을 먼저 지운다
        conn.execute("DELETE FROM records WHERE member_id = %s", (member["id"],))
        conn.execute("DELETE FROM members WHERE id = %s", (member["id"],))
        print("지웠어요.")


def logout(conn, target):
    """한 사람의 로그인을 끝낸다. 다음에 다시 로그인하면 된다."""
    member = find_member(conn, target)
    if ask(f"{member_line(member)}\n→ 로그아웃시킨다."):
        conn.execute("DELETE FROM sessions WHERE member_id = %s", (member["id"],))
        print("로그아웃시켰어요.")


def logout_all(conn):
    """모든 회원의 로그인을 끝낸다."""
    live = conn.execute("SELECT count(*) AS n FROM sessions WHERE expires_at > now()").fetchone()
    if ask(f"로그인한 사람 {live['n']}명\n→ 모두 로그아웃시킨다."):
        conn.execute("DELETE FROM sessions")
        print("모두 로그아웃시켰어요.")


def parser():
    found = argparse.ArgumentParser(description="Moderate members and records of the aipygame DB.")
    parts = found.add_subparsers(dest="what", required=True)
    for name in ("show", "child", "logout"):
        parts.add_parser(name).add_argument("member")
    for name in ("find", "appeal", "accept", "reject", "unban"):
        parts.add_parser(name).add_argument("inquiry", type=int)
    hide_part = parts.add_parser("hide")
    hide_part.add_argument("record", type=int)
    hide_part.add_argument("reason")
    for name in ("ban", "rename"):
        part = parts.add_parser(name)
        part.add_argument("member")
        part.add_argument("reason")
    parts.add_parser("recheck").add_argument("memory", type=int, nargs="?")
    parts.add_parser("bans")
    parts.add_parser("logout-all")
    return found


def run(conn, args):  # 명령 하나에 갈래 하나
    if args.what == "show":
        show(conn, args.member)
    elif args.what == "find":
        find(conn, args.inquiry)
    elif args.what == "hide":
        hide(conn, args.record, args.reason)
    elif args.what == "recheck":
        recheck_records(conn, args.memory)
    elif args.what == "appeal":
        appeal_record(conn, args.inquiry)
    elif args.what in ("accept", "reject"):
        decide_record(conn, args.inquiry, args.what == "accept")
    elif args.what == "ban":
        ban(conn, args.member, args.reason)
    elif args.what == "bans":
        list_bans(conn)
    elif args.what == "unban":
        unban(conn, args.inquiry)
    elif args.what == "rename":
        rename(conn, args.member, args.reason)
    elif args.what == "child":
        delete_child(conn, args.member)
    elif args.what == "logout":
        logout(conn, args.member)
    elif args.what == "logout-all":
        logout_all(conn)


def main():
    args = parser().parse_args()
    if getattr(args, "reason", "x").strip() == "":
        stop("까닭을 적어 주세요.")
    with psycopg.connect(DATABASE, row_factory=dict_row) as conn:
        conn.execute("SET TIME ZONE 'Asia/Seoul'")
        run(conn, args)


if __name__ == "__main__":
    main()
