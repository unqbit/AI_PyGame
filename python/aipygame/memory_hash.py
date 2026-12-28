"""메모리 파일의 해시. 웹 빌드가 페이지용 메모리 파일에 적고, 서버가 기록을 받을 때 DB의 해시와
맞춰 본다. 둘이 같은 함수를 써야 같은 파일을 같은 값으로 본다.

게임은 이 파일을 쓰지 않는다. 빌드(tools/)와 서버(online/)가 함께 닿는 곳이 이 패키지라
여기에 둔다.
"""

import hashlib
from pathlib import Path


def file_hash(path: Path) -> str:
    """파일 내용 그대로의 SHA-256. 꼴은 "sha256:" 뒤의 16진수 64자다."""
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()
