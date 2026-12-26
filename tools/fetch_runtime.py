"""web/runtime.lock에 적힌 Pyodide 브라우저 런타임을 내려받아 확인하고, 페이지가 쓰는 파일만 꺼낸다.

게임 페이지는 다른 사이트의 스크립트를 불러오면 안 되므로, 런타임을 우리 서버에서 내준다.
Pyodide가 GitHub에 올린 core 묶음 하나를 SHA-256으로 고정하고, 값이 다르면 빌드를 멈춘다.

    python tools/fetch_runtime.py     .cache/runtime/pyodide-<판>/에 꺼낸다
"""

import hashlib
import sys
import tarfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOCK = ROOT / "web" / "runtime.lock"
CACHE = ROOT / ".cache"
RELEASES = "https://github.com/pyodide/pyodide/releases/download/"
# 패키지를 더 받지 않는 페이지가 쓰는 파일. 나머지(타입 설명 등)는 내주지 않는다.
FILES = [
    "pyodide.js",
    "pyodide.asm.js",
    "pyodide.asm.wasm",
    "python_stdlib.zip",
    "pyodide-lock.json",
]


def read_lock() -> tuple[str, str, str]:
    """lock의 판, SHA-256, 묶음 이름."""
    for line in LOCK.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            version, digest, name = line.split()
            return version, digest, name
    raise ValueError("web/runtime.lock has no runtime line")


def runtime_dir() -> Path:
    """꺼낸 런타임이 있는 폴더. 빌드가 이 폴더를 cdn/ 아래에 같은 이름으로 넣는다."""
    version = read_lock()[0]
    return CACHE / "runtime" / f"pyodide-{version}"


def download(url: str, target: Path) -> None:
    if not url.startswith("https://"):
        raise ValueError(url)
    target.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(url, timeout=120) as r:  # noqa: S310 - 위에서 https만 허락함
        target.write_bytes(r.read())


def main() -> int:
    version, digest, name = read_lock()
    archive = CACHE / name
    if not archive.exists():
        download(f"{RELEASES}{version}/{name}", archive)
    actual = hashlib.sha256(archive.read_bytes()).hexdigest()
    if actual != digest:
        print(f"MISMATCH {name}: {actual}")
        return 1
    out = runtime_dir()
    out.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive, "r:bz2") as tar:
        for file in FILES:
            member = tar.getmember(f"pyodide/{file}")
            (out / file).write_bytes(tar.extractfile(member).read())
    print(f"ok {name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
