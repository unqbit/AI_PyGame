"""메모리 언어의 명령 목록(commands.json)을 읽는다.

명령 하나는 딕셔너리다.

    id      바뀌지 않는 영어 이름. 로직은 이것으로만 쓴다:
            move, read, write, add, skip, back, follow
    args    이름 뒤에 쓰는 값: "address"(16진수 두 자리 주소)나 "count"(10진수)
    cycles  재생할 때 차지하는 사이클 수
    needs   실행하기 전에 있어야 하는 것: "cursor"(커서), "register"(레지스터의 값)
    flow    값이 옮겨 가는 쪽. 칸에서 레지스터로는 "read", 레지스터에서 칸으로는 "write"다
    tip     AI가 읽는 설명

명령을 실제로 실행하는 쪽(aipygame/mcu.py)과 화면에 보이는 한국어(aipygame/ko.json의
commands)는 이 패키지 밖에 있다.

메모리를 깨면 얻는 명령(earned.json)도 있다. 하나는 id, args(주소 여러 개), from(얻는
메모리의 id), tip이다. 할 일은 플레이어가 그 메모리를 깬 로직이 정한다(aipygame/earned.py).
"""

import json
from pathlib import Path

HERE = Path(__file__).parent
COMMANDS = json.loads((HERE / "commands.json").read_text(encoding="utf-8"))
EARNED = json.loads((HERE / "earned.json").read_text(encoding="utf-8"))
EARNED_IDS = [command["id"] for command in EARNED]


def earned_of(command_id: str) -> dict | None:
    """id가 command_id인 얻는 명령. 없으면 None이다."""
    for command in EARNED:
        if command["id"] == command_id:
            return command
    return None


def command_of(command_id: str) -> dict:
    """id의 명령."""
    for command in COMMANDS:
        if command["id"] == command_id:
            return command
    raise ValueError(f"모르는 명령이에요: {command_id}")


def form_of(command: dict) -> str:
    """로직에 쓰는 꼴: "move address", "read", "skip count", "copy address address"."""
    return " ".join([command["id"], *command["args"]])
