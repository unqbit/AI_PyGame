"""배포 명령(deploy/aipygame-publish)이 꼭 있어야 한다고 보는 파일이 빌드한 폴더에 모두 있는지 본다.

배포 명령의 `for f in ...; do` 목록을 그대로 읽어 쓴다. 목록을 여기에 따로 적지 않아, 페이지가
바뀌어 목록이 낡으면 배포하기 전에 이 검사가 먼저 멈춘다.

    python checks/check_publish.py [dist]
"""

import shlex
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PUBLISH = ROOT / "deploy" / "aipygame-publish"


def needed_files(script: str) -> list[str]:
    """배포 명령에서 `for f in`부터 `; do`까지의 이름들. 줄 끝의 `\\`로 이은 줄도 읽는다."""
    text = script.replace("\\\n", " ")
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("for f in ") and "; do" in line:
            words = line[len("for f in ") : line.index("; do")]
            return shlex.split(words)
    raise SystemExit("FAIL 배포 명령에서 꼭 있어야 할 파일 목록을 찾지 못했어요.")


def runtime_folder(folder: Path) -> str:
    """Python 런타임 폴더 이름(`cdn/pyodide-<판>/`). 배포 명령처럼 하나뿐이어야 한다."""
    found = sorted(folder.glob("cdn/pyodide-*/"))
    if len(found) != 1:
        raise SystemExit(f"FAIL 런타임 폴더(cdn/pyodide-*)가 하나가 아니에요: {len(found)}개")
    return found[0].relative_to(folder).as_posix() + "/"


def is_empty(path: Path) -> bool:
    """없거나 비어 있으면 참. 배포 명령도 둘 다 멈춘다."""
    return not path.is_file() or path.stat().st_size == 0


def main() -> None:
    folder = ROOT / (sys.argv[1] if len(sys.argv) > 1 else "dist")
    runtime = runtime_folder(folder)
    names = [name.replace("${runtime}", runtime) for name in needed_files(PUBLISH.read_text())]
    missing = [name for name in names if is_empty(folder / name)]
    if missing:
        listed = ", ".join(missing)
        raise SystemExit(f"FAIL 배포 명령이 찾는 파일이 {folder.name}/에 없어요: {listed}")
    print(f"ok 배포 명령이 찾는 파일 {len(names)}개가 {folder.name}/에 모두 있어요")


if __name__ == "__main__":
    main()
