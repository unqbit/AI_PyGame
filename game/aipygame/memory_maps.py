"""맵과 기능 목록을 JSON 파일에서 읽는다.

    maps/01-copy/01-one-cell.json   저장소 맨 위의 maps/. 파일 하나가 맵(단계) 하나,
                                    폴더 하나가 주제 하나
    features.json                   이 파일 옆. 로직 줄에 쓸 수 있는 모든 기능

폴더와 파일 이름 앞의 숫자가 학습 순서다. 맵 목록은 다른 곳에 없다.
첫 맵이 단계 0, 다음 맵이 단계 1이다.

게임 꾸러미에는 maps/가 들어가지 않는다. 빌드가 맵마다 페이지용 파일(page_maps)을
따로 만들고, 게임 페이지는 고른 맵 하나만 받아 map_from_page로 읽는다.

맵 파일의 열쇠:

    title     화면에 보이는 맵 이름
    설명      맵을 쓰는 사람을 위한 메모. 게임은 보여 주지 않는다
    text      문제. 쉬운 한국어로 쓴다
    new       이 맵에서 처음 나오는 기능. 이 맵과 뒤 맵들이 쓸 수 있다. 없으면 뺀다
    needs     이것 없이는 풀 수 없는 기능. 기본 기능으로 되면 뺀다.
              features.json에 모두 있어야 맵이 열린다
    size      메모리 칸 수 (한 줄에 16칸)
    readonly  쓸 수 없는 칸의 주소
    limits    {"messages": 메시지 수, "tokens": 메시지당 토큰}. 제한이 없으면 null
    tests     [{"start": {주소: 값}, "answer": {주소: 값}}, ...]
              "start"에 없는 칸은 0이다. "answer"의 칸만 맞춰 본다
    solution  맵을 푸는 로직 줄. tests/test_maps.py만 쓴다. 맵이 잠겨 있는 동안은 뺀다

주소는 파일에서는 16진수 두 자리 글("0F"), 코드에서는 정수다.
값은 0~255의 정수(1바이트)다.
"""

import json
from pathlib import Path

HERE = Path(__file__).parent  # 이 파일이 있는 폴더
MAPS_DIR = HERE.parent.parent / "maps"  # 저장소의 maps/. 검사와 빌드만 읽는다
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


def read_map(path: Path) -> dict:
    """맵 파일 하나를 읽는다. 메모(설명)와 답(solution)은 남겨 두어 AI가 보지 못하게 한다."""
    return map_from_raw(read_json(path), path.name)


def map_from_raw(raw: dict, where: str) -> dict:
    """맵 파일의 내용을 게임이 쓰는 모양으로 바꾼다. 틀린 값은 거절한다."""
    size = raw["size"]
    tests = []
    for test in raw["tests"]:
        tests.append(
            {
                "start": cells_in(test["start"], size, where),
                "answer": cells_in(test["answer"], size, where),
            }
        )
    readonly = []
    for text in raw["readonly"]:
        readonly.append(address_in(text, size, where))
    return {
        "title": raw["title"],
        "text": raw["text"],
        "new": raw.get("new", []),
        "needs": raw.get("needs", []),
        "size": size,
        "readonly": readonly,
        "limits": raw["limits"],
        "tests": tests,
    }


def map_files() -> list[Path]:
    """모든 맵 파일을 학습 순서로: 폴더 이름, 그다음 파일 이름 순."""
    return sorted(MAPS_DIR.glob("*/*.json"))


def load_maps() -> list[dict]:
    """모든 맵을 읽고 단계 번호와 그때까지 나온 기능을 붙인다."""
    maps = []
    introduced = []
    for stage, path in enumerate(map_files()):
        the_map = read_map(path)
        introduced = introduced + the_map["new"]
        the_map["stage"] = stage
        the_map["features"] = introduced  # 지금까지 나온 모든 기능 이름
        maps.append(the_map)
    return maps


def page_maps() -> list[dict]:
    """페이지가 받을 맵 파일들. 메모와 답은 빼고, 단계 번호와 그때까지 나온 기능을 더한다."""
    pages = []
    for the_map, path in zip(load_maps(), map_files(), strict=True):
        raw = read_json(path)
        raw.pop("설명", None)
        raw.pop("solution", None)
        raw["stage"] = the_map["stage"]
        raw["features"] = the_map["features"]
        pages.append(raw)
    return pages


def map_from_page(raw: dict) -> dict:
    """페이지가 보낸 맵 하나(page_maps의 한 항목)를 읽는다."""
    stage = raw["stage"]
    features = raw["features"]
    if not isinstance(stage, int) or not all(isinstance(name, str) for name in features):
        raise ValueError("map file: stage or features are wrong")
    the_map = map_from_raw(raw, f"stage {stage}")
    the_map["stage"] = stage
    the_map["features"] = features
    return the_map


FEATURES = read_json(HERE / "features.json")
