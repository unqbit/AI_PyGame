"""DB에 아직 적용하지 않은 마이그레이션 파일을 차례로 적용한다.

`migrations/`의 `0001_이름.sql` 꼴 파일을 번호 차례로 본다. 적용한 파일은
`schema_versions`에 번호, 이름, 파일의 SHA-256을 적는다. 적용한 파일의 내용이
바뀌었으면 아무것도 적용하지 않고 멈춘다.

표의 주인인 postgres 계정으로 돌린다. psql을 부르고, 다른 패키지는 쓰지 않는다.

    sudo -u postgres python3 admin/migrate.py            # 적용
    sudo -u postgres python3 admin/migrate.py --check    # 무엇을 적용할지 보기만
"""

import hashlib
import re
import subprocess  # noqa: S404 - psql만 돌린다
import sys
from pathlib import Path

DB_NAME = "aipygame"
MIGRATIONS = Path(__file__).resolve().parents[1] / "migrations"
FILE_NAME = re.compile(r"^(\d{4})_([a-z0-9_]+)\.sql$")


def psql(sql):
    """psql로 SQL을 한 트랜잭션으로 돌리고 출력을 돌려준다. 오류가 나면 멈춘다."""
    command = ["psql", "-X", "-q", "-A", "-t", "-v", "ON_ERROR_STOP=1"]
    command += ["--single-transaction", "-d", DB_NAME]
    # 시스템의 psql을 정해진 인자로만 부르고, SQL은 표준 입력으로 넘긴다
    result = subprocess.run(command, input=sql, text=True, capture_output=True)  # noqa: S603
    if result.returncode != 0:
        sys.exit(f"psql 오류:\n{result.stderr}")
    return result.stdout


def read_files():
    """마이그레이션 파일을 번호 차례로 (번호, 이름, 내용, 해시) 목록으로 읽는다."""
    files = []
    for path in sorted(MIGRATIONS.iterdir()):
        match = FILE_NAME.match(path.name)
        if not match:
            sys.exit(f"이름이 맞지 않는 파일: {path.name}")
        data = path.read_bytes()
        files.append(
            {
                "version": int(match.group(1)),
                "name": path.name,
                "sql": data.decode("utf-8"),
                "sha256": hashlib.sha256(data).hexdigest(),
            }
        )
    numbers = [f["version"] for f in files]
    if numbers != list(range(1, len(files) + 1)):
        sys.exit("파일 번호는 0001부터 빠짐없이 이어져야 해요.")
    return files


def read_applied():
    """적용한 파일의 {번호: 해시}를 읽는다. 아직 아무것도 적용하지 않았으면 빈 사전이다."""
    exists = psql("SELECT to_regclass('public.schema_versions') IS NOT NULL;").strip()
    if exists != "t":
        return {}
    applied = {}
    for line in psql("SELECT version, file_sha256 FROM schema_versions;").splitlines():
        version, sha256 = line.split("|")
        applied[int(version)] = sha256
    return applied


def main():
    check_only = "--check" in sys.argv[1:]
    files = read_files()
    applied = read_applied()

    for version, sha256 in applied.items():
        same = [f for f in files if f["version"] == version]
        if not same:
            sys.exit(f"DB에는 {version}번이 있는데 파일이 없어요.")
        if same[0]["sha256"] != sha256:
            name = same[0]["name"]
            sys.exit(f"적용한 뒤에 바뀐 파일: {name}. 고치지 말고 새 파일을 더해 주세요.")

    pending = [f for f in files if f["version"] not in applied]
    if not pending:
        print("적용할 파일이 없어요.")
        return
    for f in pending:
        if check_only:
            print(f"적용할 파일: {f['name']}")
            continue
        # 파일과 그 기록을 한 트랜잭션에 넣어, 하나라도 실패하면 둘 다 남지 않는다.
        # 이름과 해시는 위에서 글자 모양을 확인한 값이라 따옴표가 들어갈 수 없다
        record = "INSERT INTO schema_versions (version, name, file_sha256) "
        record += f"VALUES ({f['version']}, '{f['name']}', '{f['sha256']}');"  # noqa: S608
        psql(f["sql"] + "\n" + record + "\n")
        print(f"적용함: {f['name']}")


if __name__ == "__main__":
    main()
