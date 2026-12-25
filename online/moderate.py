"""운영자가 하는 일: 기록 숨기기, 저장된 기록 다시 검사, 이의 처리, 이용제한, 다시 가입 막기,
닉네임 바꾸기 요구, 14세 미만 계정 지우기.

표의 주인인 postgres 계정으로 돌린다. 웹 화면도 API도 없다. 무엇을 바꿀지 먼저 보이고
y를 받아야 바꾼다. 회원은 닉네임이나 #번호로 고른다.

    sudo -u postgres /opt/aipygame/venv/bin/python /opt/aipygame/online/moderate.py show 메모리왕
    ... moderate.py hide 12 "다른 사람의 로직을 그대로 냈다"
    ... moderate.py recheck                  # 지금 판의 기록을 모두 다시 돌린다
    ... moderate.py recheck 5                # 메모리 id 5의 기록만
    ... moderate.py appeal record 12
    ... moderate.py accept record 12        # 이의를 받아들여 되돌린다
    ... moderate.py reject record 12        # 이의를 받아들이지 않아 기록을 지운다
    ... moderate.py warn 메모리왕 "까닭"
    ... moderate.py suspend 메모리왕 7 "까닭"
    ... moderate.py ban 메모리왕 "까닭"      # 그 소셜 계정의 다시 가입도 막는다
    ... moderate.py blocks                   # 막은 소셜 계정 목록
    ... moderate.py unblock 4                # 막은 번호 4를 푼다
    ... moderate.py appeal restriction 3     # accept, reject도 같다
    ... moderate.py rename 메모리왕 "까닭"
    ... moderate.py child 메모리왕

이의 기한은 숨기거나 제한한 날부터 15일이다. 기한이 지난 숨긴 기록은 하루 한 번 정리가 지운다.

다시 검사는 지금 게임 판으로 낸 기록 가운데, 서버의 메모리 파일이 DB의 지금 버전과 같은 것만
다시 돌린다. 통과하지 못하면 조작으로 보고, 그 목록을 보인 뒤 y를 받으면 숨긴다. 규칙이나
메모리를 바꾸면 판이나 버전이 달라져 그 기록은 검사하지 않는다.
"""

import argparse
import sys

import psycopg
from psycopg.rows import dict_row

from api import official

DATABASE = "dbname=aipygame"
APPEAL_DAYS = 15
KINDS = {"warning": "경고", "suspension": "기간 정지", "ban": "영구 정지"}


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


def find_record(conn, record_id):
    found = conn.execute(
        "SELECT r.*, m.nickname,"
        " r.hidden_at + make_interval(days => %s) AS appeal_by"
        " FROM records r LEFT JOIN members m ON m.id = r.member_id WHERE r.id = %s",
        (APPEAL_DAYS, record_id),
    ).fetchone()
    if found is None:
        stop(f"기록이 없어요: {record_id}")
    return found


def record_line(record):
    who = record["nickname"] or f"탈퇴한 회원 #{record['member_id']}"
    text = (
        f"기록 {record['id']}: {who}, 메모리 {record['memory_id']}"
        f" 버전 {record['memory_version']}, 스텝 {record['steps']}"
    )
    if record["hidden_at"] is not None:
        text += f", 숨김 {record['hidden_at']:%Y-%m-%d} ({record['hidden_reason']})"
        text += f", 이의 기한 {record['appeal_by']:%Y-%m-%d}"
        if record["appeal_at"] is not None:
            text += f", 이의 받음 {record['appeal_at']:%Y-%m-%d}"
    return text


def find_restriction(conn, restriction_id):
    found = conn.execute(
        "SELECT x.*, m.nickname, x.starts_at + make_interval(days => %s) AS appeal_by"
        " FROM restrictions x JOIN members m ON m.id = x.member_id WHERE x.id = %s",
        (APPEAL_DAYS, restriction_id),
    ).fetchone()
    if found is None:
        stop(f"이용제한이 없어요: {restriction_id}")
    return found


def restriction_line(item):
    text = f"이용제한 {item['id']}: {item['nickname']}, {KINDS[item['kind']]}, {item['reason']}"
    text += f", {item['starts_at']:%Y-%m-%d %H:%M}부터"
    if item["ends_at"] is not None:
        text += f" {item['ends_at']:%Y-%m-%d %H:%M}까지"
    text += f", 이의 기한 {item['appeal_by']:%Y-%m-%d}"
    if item["appeal_at"] is not None:
        text += f", 이의 받음 {item['appeal_at']:%Y-%m-%d}"
    if item["appeal_result"] is not None:
        text += ", 받아들임" if item["appeal_result"] == "accepted" else ", 받아들이지 않음"
    if item["lifted_at"] is not None:
        text += f", 풀림 {item['lifted_at']:%Y-%m-%d}"
    return text


# ---- 보기 ----


def show(conn, target):
    member = find_member(conn, target)
    print(member_line(member))
    if member["leave_at"] is not None:
        print(f"  탈퇴 요청 {member['leave_at']:%Y-%m-%d}")
    if member["rename_at"] is not None:
        print(f"  닉네임 바꾸기 요구 {member['rename_at']:%Y-%m-%d} ({member['rename_reason']})")
    for item in conn.execute(
        "SELECT id FROM restrictions WHERE member_id = %s ORDER BY id", (member["id"],)
    ).fetchall():
        print("  " + restriction_line(find_restriction(conn, item["id"])))
    for block in conn.execute(
        "SELECT b.* FROM blocked_accounts b JOIN links l"
        " ON b.account_hash = account_hash(l.company, l.company_user_id)"
        " WHERE l.member_id = %s ORDER BY b.id",
        (member["id"],),
    ).fetchall():
        print("  " + block_line(block))
    for item in conn.execute(
        "SELECT id FROM records WHERE member_id = %s ORDER BY memory_id, memory_version",
        (member["id"],),
    ).fetchall():
        print("  " + record_line(find_record(conn, item["id"])))


# ---- 기록 ----


def hide(conn, record_id, reason):
    record = find_record(conn, record_id)
    if record["hidden_at"] is not None:
        stop("이미 숨긴 기록이에요.")
    if ask(f"{record_line(record)}\n→ 숨긴다. 까닭: {reason}. 15일 안에 이의가 없으면 지워진다."):
        conn.execute(
            "UPDATE records SET hidden_at = now(), hidden_reason = %s, appeal_at = NULL"
            " WHERE id = %s",
            (reason, record_id),
        )
        count(conn, "hide")
        print("숨겼어요.")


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
        (official.game_version(), memory_id, memory_id),
    ).fetchall()


def recheck(conn, memory_id=None):
    """저장된 기록을 지금 판의 코드로 다시 돌린다. 통과하지 못한 것을 보이고 y를 받으면 숨긴다."""
    here = official.load()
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
        steps = official.recheck(item["memory"], item["raw"], record["logic"])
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
            conn.execute(
                "UPDATE records SET hidden_at = now(), hidden_reason = %s, appeal_at = NULL"
                " WHERE id = %s",
                (RECHECK_REASON, record["id"]),
            )
            count(conn, "hide")
        print("숨겼어요.")


def appeal_record(conn, record_id):
    record = find_record(conn, record_id)
    if record["hidden_at"] is None:
        stop("숨기지 않은 기록이에요.")
    if record["appeal_at"] is not None:
        stop("이미 이의를 받았어요.")
    late = conn.execute("SELECT %s < now() AS late", (record["appeal_by"],)).fetchone()["late"]
    if late:
        stop("이의 기한이 지났어요.")
    if ask(f"{record_line(record)}\n→ 이의를 받았다고 적는다. 다루는 동안 지우지 않는다."):
        conn.execute("UPDATE records SET appeal_at = now() WHERE id = %s", (record_id,))
        print("이의를 적었어요.")


def decide_record(conn, record_id, accepted):
    record = find_record(conn, record_id)
    if record["appeal_at"] is None:
        stop("이의를 받지 않은 기록이에요. 먼저 appeal record로 적어 주세요.")
    if accepted:
        if ask(f"{record_line(record)}\n→ 이의를 받아들여 숨김을 푼다."):
            conn.execute(
                "UPDATE records SET hidden_at = NULL, hidden_reason = NULL, appeal_at = NULL"
                " WHERE id = %s",
                (record_id,),
            )
            print("되돌렸어요.")
    elif ask(f"{record_line(record)}\n→ 이의를 받아들이지 않는다. 이 기록과 로직을 DB에서 지운다."):
        conn.execute("DELETE FROM records WHERE id = %s", (record_id,))
        print("지웠어요.")


# ---- 이용제한 ----


def restrict(conn, target, kind, reason, days=None):
    member = find_member(conn, target)
    period = f"{days}일" if days else ("영구" if kind == "ban" else "")
    text = f"{member_line(member)}\n→ {KINDS[kind]} {period}. 까닭: {reason}. 이의 기한 15일."
    links = conn.execute(
        "SELECT company, company_user_id FROM links WHERE member_id = %s", (member["id"],)
    ).fetchall()
    if kind == "ban":
        text += f"\n  로그인 회사 {len(links)}곳의 계정은 탈퇴한 뒤에도 다시 가입하지 못한다."
    if ask(text):
        restriction = conn.execute(
            "INSERT INTO restrictions (member_id, kind, reason, ends_at) VALUES (%s, %s, %s,"
            " CASE WHEN %s::int IS NULL THEN NULL ELSE now() + make_interval(days => %s) END)"
            " RETURNING id",
            (member["id"], kind, reason, days, days),
        ).fetchone()
        if kind == "ban":
            for link in links:
                conn.execute(
                    "INSERT INTO blocked_accounts (account_hash, reason, restriction_id)"
                    " VALUES (account_hash(%s, %s), %s, %s) ON CONFLICT DO NOTHING",
                    (link["company"], link["company_user_id"], reason, restriction["id"]),
                )
        count(conn, kind)
        print("적었어요.")


def appeal_restriction(conn, restriction_id):
    item = find_restriction(conn, restriction_id)
    if item["appeal_at"] is not None:
        stop("이미 이의를 받았어요.")
    late = conn.execute("SELECT %s < now() AS late", (item["appeal_by"],)).fetchone()["late"]
    if late:
        stop("이의 기한이 지났어요.")
    if ask(f"{restriction_line(item)}\n→ 이의를 받았다고 적는다."):
        conn.execute("UPDATE restrictions SET appeal_at = now() WHERE id = %s", (restriction_id,))
        print("이의를 적었어요.")


def decide_restriction(conn, restriction_id, accepted):
    item = find_restriction(conn, restriction_id)
    if item["appeal_at"] is None:
        stop("이의를 받지 않은 이용제한이에요. 먼저 appeal restriction으로 적어 주세요.")
    if item["appeal_result"] is not None:
        stop("이미 정했어요.")
    if accepted:
        blocks = conn.execute(
            "SELECT count(*) AS n FROM blocked_accounts WHERE restriction_id = %s",
            (restriction_id,),
        ).fetchone()["n"]
        text = f"{restriction_line(item)}\n→ 이의를 받아들여 이용제한을 푼다."
        if blocks:
            text += f" 다시 가입 막기 {blocks}개도 함께 푼다."
        if ask(text):
            conn.execute(
                "UPDATE restrictions SET appeal_result = 'accepted', lifted_at = now()"
                " WHERE id = %s",
                (restriction_id,),
            )
            conn.execute(
                "DELETE FROM blocked_accounts WHERE restriction_id = %s", (restriction_id,)
            )
            print("풀었어요.")
    elif ask(f"{restriction_line(item)}\n→ 이의를 받아들이지 않는다. 이용제한은 그대로다."):
        conn.execute(
            "UPDATE restrictions SET appeal_result = 'rejected' WHERE id = %s", (restriction_id,)
        )
        print("적었어요.")


# ---- 다시 가입 막기 ----


def block_line(block):
    text = f"막은 번호 {block['id']}: {block['blocked_at']:%Y-%m-%d}, {block['reason']}"
    if block["restriction_id"] is not None:
        text += f", 이용제한 {block['restriction_id']}"
    else:
        text += ", 탈퇴한 회원"
    return text


def list_blocks(conn):
    found = conn.execute("SELECT * FROM blocked_accounts ORDER BY id").fetchall()
    for block in found:
        print(block_line(block))
    if not found:
        print("막은 소셜 계정이 없어요.")


def unblock(conn, block_id):
    block = conn.execute("SELECT * FROM blocked_accounts WHERE id = %s", (block_id,)).fetchone()
    if block is None:
        stop(f"막은 번호가 없어요: {block_id}")
    text = f"{block_line(block)}\n→ 이 소셜 계정이 다시 가입할 수 있게 푼다."
    if block["restriction_id"] is not None:
        text += " 영구 정지는 그대로다."
    if ask(text):
        conn.execute("DELETE FROM blocked_accounts WHERE id = %s", (block_id,))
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
        "\n  닉네임, 연결, 세션, 이용제한, 게임 기록(로직 포함)이 지워지고"
        " 약관 동의는 옛 번호로 남는다."
    )
    if ask(text):
        # 회원 줄을 지우면 번호를 알 수 없으니 기록을 먼저 지운다
        conn.execute("DELETE FROM records WHERE member_id = %s", (member["id"],))
        conn.execute("DELETE FROM members WHERE id = %s", (member["id"],))
        print("지웠어요.")


def parser():
    found = argparse.ArgumentParser(description="Moderate members and records of the aipygame DB.")
    parts = found.add_subparsers(dest="what", required=True)
    parts.add_parser("show").add_argument("member")
    hide_part = parts.add_parser("hide")
    hide_part.add_argument("record", type=int)
    hide_part.add_argument("reason")
    for name in ("appeal", "accept", "reject"):
        part = parts.add_parser(name)
        part.add_argument("kind", choices=["record", "restriction"])
        part.add_argument("id", type=int)
    for name in ("warn", "ban", "rename"):
        part = parts.add_parser(name)
        part.add_argument("member")
        part.add_argument("reason")
    suspend_part = parts.add_parser("suspend")
    suspend_part.add_argument("member")
    suspend_part.add_argument("days", type=int)
    suspend_part.add_argument("reason")
    parts.add_parser("recheck").add_argument("memory", type=int, nargs="?")
    parts.add_parser("child").add_argument("member")
    parts.add_parser("blocks")
    parts.add_parser("unblock").add_argument("id", type=int)
    return found


def run(conn, args):
    if args.what == "show":
        show(conn, args.member)
    elif args.what == "hide":
        hide(conn, args.record, args.reason)
    elif args.what == "recheck":
        recheck(conn, args.memory)
    elif args.what == "appeal":
        if args.kind == "record":
            appeal_record(conn, args.id)
        else:
            appeal_restriction(conn, args.id)
    elif args.what in ("accept", "reject"):
        accepted = args.what == "accept"
        if args.kind == "record":
            decide_record(conn, args.id, accepted)
        else:
            decide_restriction(conn, args.id, accepted)
    elif args.what == "warn":
        restrict(conn, args.member, "warning", args.reason)
    elif args.what == "suspend":
        if args.days < 1:
            stop("정지 기간은 1일 이상이에요.")
        restrict(conn, args.member, "suspension", args.reason, args.days)
    elif args.what == "ban":
        restrict(conn, args.member, "ban", args.reason)
    elif args.what == "rename":
        rename(conn, args.member, args.reason)
    elif args.what == "child":
        delete_child(conn, args.member)
    elif args.what == "blocks":
        list_blocks(conn)
    elif args.what == "unblock":
        unblock(conn, args.id)


def main():
    args = parser().parse_args()
    if getattr(args, "reason", "x").strip() == "":
        stop("까닭을 적어 주세요.")
    with psycopg.connect(DATABASE, row_factory=dict_row) as conn:
        conn.execute("SET TIME ZONE 'Asia/Seoul'")
        run(conn, args)


if __name__ == "__main__":
    main()
