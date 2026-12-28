"""운영자가 DB에 넣는 첫 데이터: 공식 메모리의 번호·버전·해시, 약관의 판.

표의 주인인 postgres 계정으로 돌린다. API의 DB 역할은 이 표들을 읽기만 한다.

    sudo -u postgres /opt/aipygame/venv/bin/python /opt/aipygame/online/admin/seed.py memories
    sudo -u postgres /opt/aipygame/venv/bin/python /opt/aipygame/online/admin/seed.py terms \\
        /opt/aipygame/online/terms/privacy.json 2027-01-01

memories: 저장소의 메모리 파일마다 아직 없는 (번호, 버전)만 더한다. 이미 있는 줄의 해시가
파일과 다르면(버전을 올리지 않고 고쳤으면) 아무것도 넣지 않고 멈춘다.
terms: 약관 파일 하나를 다음 판으로 더한다. 초안(draft)은 --draft를 붙여야 넣는다.
파일의 changes(바뀐 점 요약, 글 목록)도 그 판에 함께 넣는다. 첫 판은 빈 목록이다.
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path

import psycopg
from psycopg.types.json import Jsonb

ROOT = Path(__file__).resolve().parents[2]
DATABASE = "dbname=aipygame"


def memory_rows():
    """저장소의 메모리 파일마다 (번호, 버전, 해시, 파일 이름)."""
    found = []
    for path in sorted((ROOT / "memories").glob("*/*.json")):
        raw = json.loads(path.read_text(encoding="utf-8"))
        digest = "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()
        found.append((raw["id"], raw["version"], digest, path.name))
    return found


def seed_memories(conn):
    added = 0
    rows = memory_rows()
    for memory_id, version, digest, name in rows:
        row = conn.execute(
            "SELECT hash FROM memories WHERE id = %s AND version = %s", (memory_id, version)
        ).fetchone()
        if row is None:
            conn.execute(
                "INSERT INTO memories (id, version, hash) VALUES (%s, %s, %s)",
                (memory_id, version, digest),
            )
            print(f"added memory {memory_id} version {version} ({name})")
            added += 1
        elif row[0] != digest:
            sys.exit(f"memory {memory_id} version {version} ({name}) changed: raise its version")
    in_files = {row[0] for row in rows}
    for (memory_id,) in conn.execute("SELECT DISTINCT id FROM memories WHERE retired_at IS NULL"):
        if memory_id not in in_files:
            print(f"memory {memory_id} is no longer in the repository: retire it by hand")
    print(f"{added} memory rows added")


def seed_terms(conn, path, effective, draft):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if data.get("draft") and not draft:
        sys.exit(f"{path} is a draft: add --draft only for a test server")
    kind = data["kind"]
    row = conn.execute(
        "SELECT coalesce(max(version), 0), max(effective_on) > %s::date FROM terms WHERE kind = %s",
        (effective, kind),
    ).fetchone()
    if row[1]:
        sys.exit("the new version must take effect on or after the newest one")
    version = row[0] + 1
    # 바뀐 약관 창이 글로 보이는 목록이다. 글이 아닌 것이 섞이면 창이 깨진다.
    changes = data["changes"]
    if not isinstance(changes, list) or not all(isinstance(t, str) and t for t in changes):
        sys.exit(f"{path}: changes must be a list of texts")
    if version > 1 and not changes:
        print(f"note: {kind} version {version} has no changes to show")
    conn.execute(
        "INSERT INTO terms (kind, version, effective_on, content, changes)"
        " VALUES (%s, %s, %s, %s, %s)",
        (kind, version, effective, Jsonb(data["content"]), Jsonb(changes)),
    )
    print(f"added {kind} version {version}, effective {effective}")


def main():
    parser = argparse.ArgumentParser(description="Put the first data into the aipygame DB.")
    parts = parser.add_subparsers(dest="what", required=True)
    parts.add_parser("memories")
    terms = parts.add_parser("terms")
    terms.add_argument("file")
    terms.add_argument("effective", help="YYYY-MM-DD (KST)")
    terms.add_argument("--draft", action="store_true")
    args = parser.parse_args()
    with psycopg.connect(DATABASE) as conn:
        if args.what == "memories":
            seed_memories(conn)
        else:
            seed_terms(conn, args.file, args.effective, args.draft)


if __name__ == "__main__":
    main()
