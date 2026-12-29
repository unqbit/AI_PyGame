"""메모리와 명령 목록을 JSON 파일에서 읽는다.

    memories/01-copy/01-one-cell.json   저장소 맨 위의 memories/. 파일 하나가 메모리 하나,
                                        폴더 하나가 주제 하나

폴더와 파일 이름 앞의 숫자가 학습 순서다. 메모리 목록은 다른 곳에 없다.
첫 메모리가 메모리 0, 다음이 메모리 1이다.

게임 꾸러미에는 memories/가 들어가지 않는다. 웹 빌드(tools/build_web.py)가 메모리마다
페이지용 파일을 따로 만들고, 메모리 페이지는 고른 메모리 하나만 받아 web.py가
memory_from_raw로 읽는다.

메모리 파일의 키:

    id           메모리 번호. 파일마다 적는 바뀌지 않는 수이고, 한 번 준 수는 다시 쓰지 않는다.
                 기록과 순위가 이 번호에 붙는다. 화면의 메모리 00(학습 순서)과 다를 수 있다
    version      메모리 버전. 1부터 세고, 무엇을 고치든 하나 올린다
    memo         메모리를 쓰는 사람을 위한 메모. 게임은 보여 주지 않는다
    new         이 메모리에서 처음 나오는 명령의 id. 이 메모리와 뒤 메모리들이 쓸 수 있다.
                 없으면 뺀다
    needs        이것 없이는 풀 수 없는 명령. 기본 명령으로 되면 뺀다.
                 commands.json에 모두 있어야 메모리가 열린다
    size         메모리 칸 수 (한 줄에 16칸)
    readonly     읽기 전용 칸의 목록 ["03", "06~07"]. 주소 하나나 "처음~끝" 범위를 적는다.
                 정말 필요한 메모리만 쓰고, 없으면 뺀다
    limits       제한. 모든 메모리에 꼭 있다
                   messages       권장 메시지 수
                   steps          한 번 돌릴 때 실행하는 스텝의 상한. 넘으면 멈춘다.
                                  이 값만이 스텝 상한이라, 없으면 끝없이 도는 로직이 멈추지 않는다
                   lines          로직 줄 수의 상한
                   message_bytes  플레이어 메시지 하나의 UTF-8 바이트 상한. 넘으면 보내지 않는다
                   reply_bytes    AI 답 하나(보이는 말)의 UTF-8 바이트 상한. 넘으면 잘라 보인다
    tests        [{"start": {주소: 시작값}, "expected": {주소: 기대값}}, ...]
                 "start"에 없는 칸은 0이다. "expected"의 칸만 맞춰 본다
    solution     메모리를 푸는 로직. 메모리 테스트와, 빌드가 검증용 시작값의 기대값을 셈하는 데
                 쓴다(starts.py). 메모리가 잠겨 있는 동안은 뺀다
    values       {주소: [값이나 "작은 값~큰 값", ...]}. 검증용 시작값을 고르는 값들이다.
                 {"00": ["0~31"], "02": [255], "04": [0, 5, 9]}처럼 값과 범위를 섞어 쓴다.
                 적지 않은 시작값 칸은 0~255에서 고른다. 없으면 뺀다

주소는 파일에서는 16진수 두 자리 글("0F"), 코드에서는 정수다.
값은 0~255의 정수(1바이트)다. 명령은 파일에서도 코드에서도 바뀌지 않는 영어 id("move")로
쓴다. 명령 목록은 memlang/commands.json에 있다. needs에 commands.json에 없는 id가 있으면
그 명령이 생길 때까지 메모리가 잠긴다.

화면에 보이는 메모리 이름(title), 플레이어에게 하는 메모(intro), 할 일 문장(task)은 메모리
파일에 없고, 언어 파일의 memories 갈래에 id마다 있다. 읽을 때 그 글을 붙인다.
할 일 문장은 설명서에만 보이고 AI에게는 보내지 않는다.

어느 메모리가 어느 보드의 몇째 자리인지와 보드 이름은 memories/boards.json 한 곳에만 적는다.

    [{"title": "값 옮기고 더하기", "memories": ["00", "01", "02", "03"]}, ...]

보드 하나가 큰 주제 하나다. 보드는 적힌 차례로 보드 1, 보드 2이고, memories의 차례가 자리 1,
자리 2다. 화면에 보이는 번호는 10진수로 "보드 번호-자리 번호"("1-1")다. 판 한 장에는 자리가
BOARD_PLACES개 있고, 메모리가 더 많으면 같은 이름의 판이 더 붙어 번호가 이어진다("1-17").
"""

import json
from pathlib import Path

from aipygame import lang

HERE = Path(__file__).parent  # 이 파일이 있는 폴더
MEMORIES_DIR = HERE.parent.parent / "memories"  # 저장소의 memories/. 검사, 빌드, 서버가 읽는다
BIGGEST_VALUE = 255  # 한 칸에 들어가는 가장 큰 값
BOARD_PLACES = 16  # 판 한 장의 자리 수(가로 4, 세로 4)
RANGE_MARK = "~"  # 파일에서 범위의 두 끝을 잇는 표("06~07", "0~31")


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


def two_ends(text: str, where: str) -> tuple[str, str]:
    """범위 글 하나를 두 끝으로 나눈다. "06~07"은 ("06", "07"), "03"은 ("03", "03")이다."""
    parts = text.split(RANGE_MARK)
    if len(parts) > 2:
        raise ValueError(f"{where}: {text} has more than one {RANGE_MARK}")
    return parts[0], parts[-1]


def readonly_cells(entries, size: int, where: str) -> list[int]:
    """읽기 전용 칸 목록(["03", "06~07"])을 칸 주소 목록으로 펼친다. 없으면 빈 목록이다.
    "06~07"은 06부터 07까지다."""
    cells = set()
    for text in entries or []:
        first, last = two_ends(text, where)
        low = address_in(first, size, where)
        high = address_in(last, size, where)
        if low > high:
            raise ValueError(f"{where}: read-only cells {text} run backwards")
        cells.update(range(low, high + 1))
    return sorted(cells)


def value_choices(entries: list, where: str) -> list[int]:
    """한 칸의 시작값 목록([0, 5, "10~20"])을 고를 수 있는 값 목록으로 펼친다.
    수는 그 값 하나, "10~20"은 10부터 20까지다."""
    values = set()
    for entry in entries:
        if isinstance(entry, int):
            low, high = entry, entry
        else:
            first, last = two_ends(entry, where)
            low, high = int(first), int(last)
        if not 0 <= low <= high <= BIGGEST_VALUE:
            raise ValueError(f"{where}: start value {entry} is not inside 0-{BIGGEST_VALUE}")
        values.update(range(low, high + 1))
    if not values:
        raise ValueError(f"{where}: a start cell needs at least one value")
    return sorted(values)


def read_memory(path: Path) -> dict:
    """메모리 파일 하나를 읽는다.

    메모(memo), 답(solution), 시작값(values)은 빼서 AI가 보지 못하게 한다.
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
        "title": lang.text(f"memories.{raw['id']}.title"),
        "intro": lang.text(f"memories.{raw['id']}.intro"),
        "task": lang.text(f"memories.{raw['id']}.task"),
        "new": raw.get("new", []),
        "needs": raw.get("needs", []),
        "size": size,
        "readonly": readonly,
        "limits": raw["limits"],
        "tests": tests,
    }


def memory_files() -> list[Path]:
    """모든 메모리 파일을 학습 순서로: 폴더 이름, 그다음 파일 이름 순."""
    return sorted(MEMORIES_DIR.glob("*/*.json"))


def load_boards() -> list[dict]:
    """보드 목록(memories/boards.json). 보드마다 이름(title)과 자리에 놓는 메모리 번호("00")가
    있다. 이름이 비었거나 메모리가 하나도 없는 보드는 거절한다."""
    boards = read_json(MEMORIES_DIR / "boards.json")
    for number, board in enumerate(boards, start=1):
        if not board["title"] or not board["memories"]:
            raise ValueError(f"boards.json: board {number} needs a title and memories")
    return boards


def board_title(board: dict) -> str:
    """보드 이름."""
    return board["title"]


def places() -> dict[int, str]:
    """메모리 번호 → 화면에 보이는 번호("1-1"). 보드에 없는 메모리는 빠진다."""
    found = {}
    for board_number, board in enumerate(load_boards(), start=1):
        for place_number, text in enumerate(board["memories"], start=1):
            found[int(text, 16)] = f"{board_number}-{place_number}"
    return found


def load_memories() -> list[dict]:
    """모든 메모리를 읽고 메모리 번호, 화면에 보이는 번호, 그때까지 나온 명령을 붙인다.
    보드에 놓이지 않은 메모리가 있으면 거절한다."""
    memories = []
    introduced = []
    shown = places()
    for number, path in enumerate(memory_files()):
        memory = read_memory(path)
        if number not in shown:
            raise ValueError(f"boards.json: memory {number:02X} is on no board")
        introduced = introduced + memory["new"]
        memory["number"] = number
        memory["place"] = shown[number]
        memory["commands"] = introduced  # 지금까지 나온 모든 명령의 id
        memories.append(memory)
    return memories
