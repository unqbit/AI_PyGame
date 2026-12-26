"""메모리와 명령 목록을 JSON 파일에서 읽는다.

    memories/01-copy/01-one-cell.json   저장소 맨 위의 memories/. 파일 하나가 메모리 하나,
                                        폴더 하나가 주제 하나

폴더와 파일 이름 앞의 숫자가 학습 순서다. 메모리 목록은 다른 곳에 없다.
첫 메모리가 메모리 0, 다음이 메모리 1이다.

게임 꾸러미에는 memories/가 들어가지 않는다. 빌드가 메모리마다 페이지용 파일(page_memories)을
따로 만들고, 메모리 페이지는 고른 메모리 하나만 받아 memory_from_page로 읽는다.

메모리 파일의 키:

    id           메모리 번호. 파일마다 적는 바뀌지 않는 수이고, 한 번 준 수는 다시 쓰지 않는다.
                 기록과 순위가 이 번호에 붙는다. 화면의 메모리 00(학습 순서)과 다를 수 있다
    version      메모리 버전. 1부터 세고, 무엇을 고치든 하나 올린다
    title        화면에 보이는 메모리 이름
    memo         메모리를 쓰는 사람을 위한 메모. 게임은 보여 주지 않는다
    intro        플레이어에게 하는 메모. 해요체로 쓴다. 대화 맨 위 알림에 보인다
    new          이 메모리에서 처음 나오는 명령의 한글 이름. 이 메모리와 뒤 메모리들이 쓸 수 있다.
                 없으면 뺀다
    needs        이것 없이는 풀 수 없는 명령. 기본 명령으로 되면 뺀다.
                 commands.json에 모두 있어야 메모리가 열린다
    size         메모리 칸 수 (한 줄에 16칸)
    readonly     읽기 전용 칸의 주소 범위 {"from": "06", "to": "07"}. 주소 끝쪽의 한 덩어리라
                 to는 마지막 칸이어야 한다. 정말 필요한 메모리만 쓰고, 없으면 뺀다
    limits       제한. 없으면 null이다
                   messages       권장 메시지 수
                   steps          한 번 돌릴 때 실행하는 스텝의 상한. 넘으면 멈춘다
                   lines          로직 줄 수의 상한
                   message_bytes  플레이어 메시지 하나의 UTF-8 바이트 상한. 넘으면 보내지 않는다
                   reply_bytes    AI 답 하나(보이는 말)의 UTF-8 바이트 상한. 넘으면 잘라 보인다
    tests        [{"start": {주소: 시작값}, "expected": {주소: 기대값}}, ...]
                 "start"에 없는 칸은 0이다. "expected"의 칸만 맞춰 본다
    example      키 없이 볼 때 미리 넣어 두는 로직. 일치하지 않아도 된다. 없으면 뺀다
    solution     메모리를 푸는 로직. 메모리 테스트와, 빌드가 검증용 시작값의 기대값을 셈하는 데
                 쓴다(starts.py). 메모리가 잠겨 있는 동안은 뺀다
    ranges       {주소: [가장 작은 값, 가장 큰 값]}. 검증용 시작값을 고르는 범위. 없으면 뺀다

주소는 파일에서는 16진수 두 자리 글("0F"), 코드에서는 정수다.
값은 0~255의 정수(1바이트)다. 명령은 파일에서는 한글 이름("이동"), 코드에서는 바뀌지 않는
id("move")다. 명령 목록은 memlang/commands.json에 있다.
"""

import hashlib
import json
from pathlib import Path

from aipygame.memlang.language import command_named

HERE = Path(__file__).parent  # 이 파일이 있는 폴더
MEMORIES_DIR = HERE.parent.parent / "memories"  # 저장소의 memories/. 검사, 빌드, 서버가 읽는다
BIGGEST_VALUE = 255  # 한 칸에 들어가는 가장 큰 값


def read_json(path: Path):
    """JSON 파일 하나를 읽는다."""
    return json.loads(path.read_text(encoding="utf-8"))


def address_in(text: str, size: int, where: str) -> int:
    """파일에 쓴 주소("0F")를 정수로 읽는다. 메모리 밖이면 거절한다."""
    address = int(text, 16)
    if len(text) != 2 or address >= size:
        raise ValueError(f"{where}: address {text} is not inside the memory")
    return address


def cells_in(values: dict, size: int, where: str) -> dict:
    """파일의 {"0F": 3}을 {15: 3}으로 바꾼다."""
    cells = {}
    for text, value in values.items():
        if not 0 <= value <= BIGGEST_VALUE:
            raise ValueError(f"{where}: value {value} is not 0-{BIGGEST_VALUE}")
        cells[address_in(text, size, where)] = value
    return cells


def readonly_cells(area, size: int, where: str) -> list[int]:
    """읽기 전용 범위({"from": "06", "to": "07"})를 칸 주소 목록으로 펼친다. 없으면 빈 목록이다.
    실제 ROM처럼 주소 끝쪽의 한 덩어리여야 한다."""
    if area is None:
        return []
    first = address_in(area["from"], size, where)
    last = address_in(area["to"], size, where)
    if first > last or last != size - 1:
        raise ValueError(f"{where}: read-only cells must run from {area['from']} to the last cell")
    return list(range(first, last + 1))


def command_ids(names: list[str]) -> list[str]:
    """파일의 한글 명령 이름을 id로 바꾼다. commands.json에 없는 이름은 그대로 두어,
    needs에 그런 이름이 있으면 메모리가 잠긴다."""
    ids = []
    for name in names:
        command = command_named(name)
        ids.append(name if command is None else command["id"])
    return ids


def file_hash(path: Path) -> str:
    """메모리 파일 내용 그대로의 SHA-256. 빌드가 페이지에 적고, 서버가 DB의 해시와 맞춰 본다."""
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def read_memory(path: Path) -> dict:
    """메모리 파일 하나를 읽는다.

    메모(memo), 답(solution), 시작값 범위(ranges)는 빼서 AI가 보지 못하게 한다.
    """
    return memory_from_raw(read_json(path), path.name)


def memory_from_raw(raw: dict, where: str) -> dict:
    """메모리 파일의 내용을 게임이 쓰는 모양으로 바꾼다. 틀린 값은 거절한다."""
    size = raw["size"]
    tests = []
    for test in raw["tests"]:
        tests.append(
            {
                "start": cells_in(test["start"], size, where),
                "expected": cells_in(test["expected"], size, where),
            }
        )
    readonly = readonly_cells(raw.get("readonly"), size, where)
    for test in tests:
        if set(test["expected"]) & set(readonly):
            raise ValueError(f"{where}: an expected cell is read-only")
    return {
        "id": raw["id"],
        "version": raw["version"],
        "title": raw["title"],
        "intro": raw["intro"],
        "new": command_ids(raw.get("new", [])),
        "needs": command_ids(raw.get("needs", [])),
        "example": raw.get("example", []),
        "size": size,
        "readonly": readonly,
        "limits": raw["limits"],
        "tests": tests,
    }


def memory_files() -> list[Path]:
    """모든 메모리 파일을 학습 순서로: 폴더 이름, 그다음 파일 이름 순."""
    return sorted(MEMORIES_DIR.glob("*/*.json"))


def load_memories() -> list[dict]:
    """모든 메모리를 읽고 메모리 번호와 그때까지 나온 명령을 붙인다."""
    memories = []
    introduced = []
    for number, path in enumerate(memory_files()):
        memory = read_memory(path)
        introduced = introduced + memory["new"]
        memory["number"] = number
        memory["commands"] = introduced  # 지금까지 나온 모든 명령의 id
        memories.append(memory)
    return memories


def page_memories() -> list[dict]:
    """페이지가 받을 메모리 파일들. 메모, 답, 범위는 빼고,
    메모리 번호와 그때까지 나온 명령을 더한다."""
    pages = []
    for memory, path in zip(load_memories(), memory_files(), strict=True):
        raw = read_json(path)
        raw.pop("memo", None)
        raw.pop("solution", None)
        raw.pop("ranges", None)
        raw["number"] = memory["number"]
        raw["commands"] = memory["commands"]
        pages.append(raw)
    return pages


def memory_from_page(raw: dict) -> dict:
    """페이지가 보낸 메모리 하나(page_memories의 한 항목)를 읽는다."""
    number = raw["number"]
    commands = raw["commands"]
    if not isinstance(number, int) or not all(isinstance(name, str) for name in commands):
        raise ValueError("memory file: number or commands are wrong")
    memory = memory_from_raw(raw, f"memory {number}")
    memory["number"] = number
    memory["commands"] = commands
    return memory
