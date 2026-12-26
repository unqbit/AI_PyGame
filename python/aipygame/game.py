"""메모리 페이지의 게임: 고른 메모리 하나를 받아 열고, 부를 때마다 디버거와 AI 대화를 한 번 돌린다.

AI가 대화로 로직을 적고(chat.py), 페이지가 메모리와 로직, 실행 재생을 그린다(debugger.py).
이 파일은 화면도 브라우저도 모른다. 페이지와는 Page가 받은 page 객체의 함수로만 이야기한다.
페이지는 1초에 30번쯤 Game.update를 부른다. 재생 속도는 이 횟수로 센다.

화면은 셋이다.

    loading  페이지가 메모리를 보내기를 기다린다. 디버거도 대화도 없다
    state    메모리를 하는 중이다. 디버거와 대화가 돈다
    done     메모리를 나갔거나 열지 못했다. 아무것도 하지 않는다
"""

import json

from aipygame import cpu
from aipygame.chat import Chat
from aipygame.debugger import Debugger
from aipygame.memories import COMMANDS, memory_from_page

UPDATES_PER_SECOND = 30  # 페이지가 1초에 Game.update를 부르는 횟수


def to_page(value) -> str:
    """값을 ASCII 글자만 쓴 JSON으로 바꿔 페이지에 넘긴다. 한글 같은 글자는 \\uXXXX가 된다."""
    return json.dumps(value, ensure_ascii=True)


def from_page(raw):
    """페이지가 준 JSON 글을 값으로 바꾼다. 페이지가 준 것이 없으면 None이다."""
    return json.loads(raw) if raw else None


class Page:
    """웹 페이지와 주고받는 창구. 값은 늘 ASCII JSON 글로 오간다.

    page는 아래에서 부르는 함수(ready, takeMemory, show 등)를 가진 객체다. 시험에서는
    같은 이름의 함수를 가진 가짜 객체를 넣는다.
    """

    def __init__(self, page):
        self.page = page

    # ---- 화면 ----

    def ready(self) -> None:
        """게임이 돌기 시작했다고 알린다."""
        self.page.ready()

    def take_memory(self) -> dict | None:
        """페이지가 받아 온 메모리: {"ok": True, "memory": ...} 또는 {"ok": False, "error": ...}."""
        return from_page(self.page.takeMemory())

    def show_error(self, text: str) -> None:
        """메모리를 열 수 없는 까닭을 보인다."""
        self.page.showError(to_page(text))

    def leave(self) -> None:
        """메모리를 다 정리했으니 페이지가 보드로 가도 된다고 알린다."""
        self.page.leave()

    # ---- 대화창 ----

    def settings(self) -> dict | None:
        """키 고르기 창에서 고른 제공사와 모델. 키를 고르기 전에는 None이다."""
        return from_page(self.page.settings())

    def switch_ai(self) -> dict | None:
        """AI 바꾸기로 새로 고른 키를 쓰기 시작하게 하고, 그 제공사와 모델을 받는다."""
        return from_page(self.page.switchAI())

    def offer(self, choices: list[str]) -> None:
        """AI에게 닿지 못했을 때 고칠 길을 보인다: "resend", "change". 빈 목록이면 숨긴다."""
        self.page.offer(to_page(choices))

    def take_player_message(self) -> str | None:
        return from_page(self.page.takePlayerMessage()) or None

    def say(self, speaker: str, text: str) -> None:
        self.page.say(to_page({"speaker": speaker, "text": text}))

    def clear(self) -> None:
        self.page.clearLog()

    def give_back(self, text: str) -> None:
        """거절된 메시지를 입력 칸에 돌려놓아 플레이어가 줄여 보낼 수 있게 한다."""
        self.page.giveBack(to_page(text))

    def set_busy(self, busy: bool) -> None:
        self.page.setBusy(to_page(busy))

    def send(self, body: dict) -> None:
        """AI에게 보낼 요청을 페이지에 넘긴다. 실제로 보내는 것은 페이지다."""
        self.page.request(to_page(body))

    def take_response(self) -> dict | None:
        return from_page(self.page.takeResponse())

    # ---- 메모리 화면 ----

    def take_action(self) -> dict | None:
        """화면에서 누른 버튼 하나의 동작(재생, 일시정지, 나가기 등)."""
        return from_page(self.page.takeAction())

    def show(self, state: dict) -> None:
        self.page.show(to_page(state))


class Game:
    """메모리 페이지의 화면을 정하고, 그 화면이 할 일을 부를 때마다 한 번 한다."""

    def __init__(self, page):
        self.page = Page(page)
        self.screen = "loading"
        self.debugger = None
        self.chat = None
        self.page.ready()

    def update(self) -> None:
        if self.screen == "loading":
            self.load()
        elif self.screen == "state":
            self.update_state()

    def load(self) -> None:
        """페이지가 메모리를 보냈으면 연다. 열 수 없으면 그 까닭을 보인다."""
        sent = self.page.take_memory()
        if sent is None:
            return
        try:
            if not sent["ok"]:
                raise ValueError(sent["error"])
            memory = memory_from_page(sent["memory"])
            if not cpu.is_ready(memory):
                raise ValueError("아직 열리지 않은 메모리예요.")
        except (ValueError, KeyError, TypeError) as err:
            self.page.show_error(str(err))
            self.screen = "done"
            return
        self.debugger = Debugger(self.page, memory)
        self.chat = Chat(self.page, self.debugger)
        self.screen = "state"

    def update_state(self) -> None:
        action = self.page.take_action()
        while action is not None:
            do = action.get("do")
            if do == "leave":
                self.leave()
                return
            if do == "change_ai":
                self.chat.change_ai()
            elif do == "resend":
                self.chat.resend()
            elif do == "without_key":
                # 키 없이 보면 메모리의 예시 로직이 있을 때 넣어 둔다.
                self.debugger.handle({"do": "example"})
            else:
                self.debugger.handle(action)
            action = self.page.take_action()
        self.chat.update()
        self.debugger.step()

    def leave(self) -> None:
        """메모리를 나간다. 재생과 대화를 멈춰서, 나간 뒤에는 AI에게 아무것도 가지 않는다."""
        self.debugger.stop()
        self.chat.end()
        self.screen = "done"
        self.page.leave()


def self_check() -> bool:
    """이 기기에서 Python이 규칙대로 도는지 아주 작은 로직 하나로 본다.

    00 칸의 3을 읽어 01 칸에 쓰고, 01 칸의 값을 더해 02 칸에 쓴다. 결과가 맞으면 True다.
    """
    memory = {
        "size": 4,
        "readonly": [],
        "commands": [command["name"] for command in COMMANDS],
        "limits": None,
    }
    lines = ["이동 00", "읽기", "이동 01", "쓰기", "더하기", "이동 02", "쓰기"]
    test = {"start": {0: 3}, "expected": {1: 3, 2: 6}}
    return cpu.judge(memory, cpu.parse_logic(memory, lines), test)["matched"]
