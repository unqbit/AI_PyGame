"""화면에 보이는 글과 AI에게 보내는 한국어 알림을 언어 파일(ko.json)에서 꺼낸다.

글은 이름(키)으로 부른다. 키는 점으로 이은 영어다: "game.mcu.no_cursor".
글 안의 {most} 같은 자리는 이름을 붙인 값으로 채운다.
쓰는 곳은 늘 `from aipygame import lang`으로 들이고 이렇게 부른다.

    lang.text("game.mcu.no_cursor")               "커서가 없어요."
    lang.text("game.mcu.step_limit", most=16)     "스텝 상한 16에 닿아 멈췄어요"

언어 파일은 넷으로 나뉜다: commands(명령의 이름, 꼴, 팁), game(파이썬이 보이는 글),
page(웹 페이지의 글. 웹 빌드와 페이지 스크립트가 읽는다), memories(메모리마다 이름과 메모).
"""

import json
from pathlib import Path

TEXTS = json.loads((Path(__file__).parent / "ko.json").read_text(encoding="utf-8"))


def text(key: str, **values) -> str:
    """키의 글을 꺼내고 {이름} 자리를 values로 채운다. 없는 키면 KeyError다."""
    found = TEXTS
    for part in key.split("."):
        found = found[part]
    return found.format(**values)
