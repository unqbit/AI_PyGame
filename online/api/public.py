"""로그인 없이 보는 것: 지금 약관 목록(바뀐 점 요약과 함께)과 본문, 공지와 점검 안내."""

from fastapi import APIRouter, HTTPException, Request

from api import counts, db, members, show, terms

router = APIRouter()


@router.get("/api/terms")
def terms_list():
    with db.connect() as conn:
        now = terms.current_terms(conn)
    return {
        "terms": [
            {
                "kind": row["kind"],
                "name": row["name"],
                "version": row["version"],
                "effective": show.day(row["effective_on"]),
                "changes": row["changes"],
            }
            for row in now
        ]
    }


@router.get("/api/terms/{kind}")
def terms_text(kind: str, request: Request):
    with db.connect() as conn:
        now = terms.current_terms(conn)
        found = [row for row in now if row["kind"] == kind]
        if found and members.find_member(conn, request) is not None:
            counts.add(conn, "action", "terms_view")
    if not found:
        raise HTTPException(404, "terms")
    row = found[0]
    return {
        "kind": row["kind"],
        "version": row["version"],
        "effective": show.day(row["effective_on"]),
        "content": row["content"],
    }


@router.get("/api/notices")
def notices():
    with db.connect() as conn:
        found = db.rows(
            conn,
            "SELECT id, kind, title, body, starts_at, ends_at FROM notices"
            " WHERE starts_at <= now() AND (ends_at IS NULL OR ends_at > now())"
            " ORDER BY starts_at DESC, id DESC",
        )
    return {
        "notices": [
            {
                "id": row["id"],
                "kind": row["kind"],
                "title": row["title"],
                "body": row["body"],
                "starts": show.when(row["starts_at"]),
                "ends": show.when(row["ends_at"]),
            }
            for row in found
        ]
    }
