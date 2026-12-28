"""약관의 지금 판과 회원의 동의, 로그인 없이 보는 지금 약관 목록(바뀐 점 요약과 함께)과 본문.

지금 판은 종류마다 시행일이 오늘(한국 시간)이거나 지난 판 가운데 가장 높은 판이다.
종류 목록은 코드에 적지 않고 DB의 terms_kinds에서 읽는다.
"""

from fastapi import APIRouter, HTTPException

from api import dates, db

router = APIRouter()

CURRENT_TERMS = """
SELECT DISTINCT ON (t.kind) t.id, t.kind, k.name, t.version, t.effective_on, t.content, t.changes
FROM terms t JOIN terms_kinds k ON k.kind = t.kind
WHERE t.effective_on <= (now() AT TIME ZONE 'Asia/Seoul')::date
ORDER BY t.kind, t.version DESC
"""


def current_terms(conn):
    """지금 판이 있는 종류마다 그 판 한 줄."""
    return db.rows(conn, CURRENT_TERMS)


def terms_ok(conn, member_id):
    """지금 판이 있는 종류 모두에 동의했는가."""
    missing = db.one(
        conn,
        "SELECT count(*) AS n FROM (" + CURRENT_TERMS + ") now_terms"  # noqa: S608
        " WHERE NOT EXISTS (SELECT 1 FROM agreements a"
        " WHERE a.member_id = %s AND a.terms_id = now_terms.id)",
        (member_id,),
    )
    return missing["n"] == 0


def last_agreed(conn, member_id):
    """종류마다 마지막으로 동의한 판과 그 시행일, 동의한 때."""
    return db.rows(
        conn,
        "SELECT DISTINCT ON (t.kind) t.kind, t.version, t.effective_on, a.agreed_at"
        " FROM agreements a JOIN terms t ON t.id = a.terms_id"
        " WHERE a.member_id = %s ORDER BY t.kind, t.version DESC",
        (member_id,),
    )


def check_versions(conn, sent):
    """sent({종류: 판})가 지금 판 모두를 빠짐없이 가리키는지 본다.

    돌려주는 것: ("ok", 지금 판 목록), ("missing", None), ("old", None).
    빠진 종류가 있으면 missing, 판이 지금 것이 아니면 old다.
    """
    now = current_terms(conn)
    for row in now:
        if row["kind"] not in sent:
            return "missing", None
    for row in now:
        if sent[row["kind"]] != row["version"]:
            return "old", None
    return "ok", now


def agree(conn, member_id, terms_rows):
    """아직 동의하지 않은 판만 동의 이력에 한 줄씩 더한다."""
    for row in terms_rows:
        conn.execute(
            "INSERT INTO agreements (member_id, terms_id) VALUES (%s, %s)"
            " ON CONFLICT (member_id, terms_id) DO NOTHING",
            (member_id, row["id"]),
        )


@router.get("/api/terms")
def terms_list():
    with db.connect() as conn:
        now = current_terms(conn)
    return {
        "terms": [
            {
                "kind": row["kind"],
                "name": row["name"],
                "version": row["version"],
                "effective": dates.day(row["effective_on"]),
                "changes": row["changes"],
            }
            for row in now
        ]
    }


@router.get("/api/terms/{kind}")
def terms_text(kind: str):
    with db.connect() as conn:
        now = current_terms(conn)
        found = [row for row in now if row["kind"] == kind]
    if not found:
        raise HTTPException(404, "terms")
    row = found[0]
    return {
        "kind": row["kind"],
        "version": row["version"],
        "effective": dates.day(row["effective_on"]),
        "content": row["content"],
    }
