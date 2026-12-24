"""DB 연결. SQL에는 값을 직접 넣지 않고 늘 `%s` 자리에 따로 넘긴다."""

import psycopg
from psycopg.rows import dict_row

from api import settings


def connect():
    """요청 하나가 쓸 연결. 줄은 사전({"칸": 값})으로 읽힌다.

    `with connect() as conn:` 블록이 오류 없이 끝나면 커밋하고, 오류가 나면 되돌린다.
    """
    return psycopg.connect(settings.DATABASE, row_factory=dict_row)


def one(conn, sql, values=()):
    """줄 하나를 읽는다. 없으면 None이다."""
    return conn.execute(sql, values).fetchone()


def rows(conn, sql, values=()):
    """줄을 모두 읽는다."""
    return conn.execute(sql, values).fetchall()
