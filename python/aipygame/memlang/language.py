"""메모리 언어의 명령 목록(commands.json)을 읽는다.

명령 하나는 딕셔너리다.

    id      바뀌지 않는 영어 이름. 로직은 이것으로만 쓴다: move, read, write, add, skip
    args    이름 뒤에 쓰는 값: "address"(16진수 두 자리 주소)나 "count"(10진수)
    cycles  재생할 때 차지하는 사이클 수
    needs   실행하기 전에 있어야 하는 것: "cursor"(커서), "register"(레지스터의 값)
    flow    값이 옮겨 가는 쪽. 칸에서 레지스터로는 "read", 레지스터에서 칸으로는 "write"다
    python  이 명령이 하는 일을 적은 파이썬 한 줄. run.py가 이 줄을 실행한다
    block   python이 조건이고, 조건이 거짓이면 뒤 줄을 건너뛰는가(skip)
    tip     AI가 읽는 설명
    ko      화면에 보이는 한국어: 이름(name), 꼴(line), 설명(tip)
"""

import json
from pathlib import Path

COMMANDS = json.loads((Path(__file__).parent / "commands.json").read_text(encoding="utf-8"))


def command_of(command_id: str) -> dict:
    """id의 명령."""
    for command in COMMANDS:
        if command["id"] == command_id:
            return command
    raise ValueError(f"모르는 명령이에요: {command_id}")


def form_of(command: dict) -> str:
    """로직에 쓰는 꼴: "move address", "read", "skip count"."""
    return " ".join([command["id"], *command["args"]])
