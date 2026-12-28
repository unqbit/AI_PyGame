"""로그인 없이 보는 공지와 점검 안내."""

from fastapi import APIRouter

from api import dates, db

router = APIRouter()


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
                "starts": dates.when(row["starts_at"]),
                "ends": dates.when(row["ends_at"]),
            }
            for row in found
        ]
    }
