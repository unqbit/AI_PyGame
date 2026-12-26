"""공식 메모리와 기록의 재검사. 게임과 같은 python/aipygame 코드로 다시 돌린다."""

import hashlib
import secrets

from aipygame import cpu, starts
from aipygame.memories import load_memories, memory_files, read_json
from api import settings


def file_hash(path):
    """메모리 파일 내용의 SHA-256. 빌드가 페이지에 적는 값, DB의 memories.hash와 같은 꼴이다."""
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def load():
    """저장소의 공식 메모리를 번호({id: 정보})로 읽는다. 서버가 켜질 때 한 번 읽는다."""
    found = {}
    for memory, path in zip(load_memories(), memory_files(), strict=True):
        found[memory["id"]] = {
            "memory": memory,
            "raw": read_json(path),
            "hash": file_hash(path),
            "number": memory["number"],  # 보드의 차례
        }
    return found


def game_version():
    return (settings.ROOT / "VERSION").read_text(encoding="utf-8").strip()


def pick_tests(memory, raw):
    """판정에 쓸 시작값: 기준 시작값(파일의 첫 테스트)과 제출마다 새로 뽑는 벌들.

    새 벌의 기대값은 메모리의 답으로 셈한다. 답이 없는 메모리는 파일의 테스트만 쓴다.
    """
    base = memory["tests"][0]
    if "solution" not in raw:
        return list(memory["tests"])
    seed = secrets.randbits(64)
    pool = starts.make_tests(memory, raw["solution"], raw.get("ranges", {}), seed)
    fresh = pool[len(memory["tests"]) :]
    return [base] + fresh[: settings.RANDOM_STARTS]


def recheck(memory, raw, lines):
    """로직을 다시 돌려 클리어면 스텝 수를, 아니면 None을 돌려준다.

    스텝은 기준 시작값으로 돌릴 때 실행한 명령 수다.
    """
    try:
        logic = cpu.parse_logic(memory, lines)
    except ValueError:
        return None
    tests = pick_tests(memory, raw)
    steps = None
    for test in tests:
        result = cpu.judge(memory, logic, test)
        if not result["matched"]:
            return None
        if steps is None:
            steps = len(result["frames"]) - 1  # 첫 프레임은 시작 상태다
    return steps
