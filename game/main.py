"""메모리 페이지의 시작점: 고른 메모리 하나를 받아 열고, 매 프레임 디버거와 AI 대화를 돌린다.

게임은 브라우저(pygbag)에서 돈다. AI가 대화로 로직을 적고(chat.py), 페이지가
메모리와 로직, 실행 재생을 그린다(debugger.py). pygame 캔버스는 숨겨 둔다.
페이지는 window.aipg로 이 파일과 이야기한다.

화면은 셋이다.

    loading  페이지가 메모리를 보내기를 기다린다. 디버거도 대화도 없다
    state    메모리를 하는 중이다. 디버거와 대화가 돈다
    done     메모리를 나갔거나 열지 못했다. 아무것도 하지 않는다
"""

import asyncio
import json
import os
import sys

import pygame

from aipygame import cpu
from aipygame.memories import memory_from_page
from chat import Chat
from debugger import Debugger


def to_page(value) -> str:
    """값을 ASCII 글자만 쓴 JSON으로 바꿔 페이지에 넘긴다.

    한글 같은 글자는 \\uXXXX로 바뀐다. 한글을 그대로 넘기면 UTF-8 바이트가
    Latin-1로 읽혀 글자가 깨진다.
    """
    return json.dumps(value, ensure_ascii=True)


def from_page(raw):
    """페이지가 준 JSON 글을 값으로 바꾼다. 페이지가 준 것이 없으면 None이다."""
    return json.loads(raw) if raw else None


class Page:
    """웹 페이지(window.aipg)와 주고받는 창구. 값은 늘 ASCII JSON으로 오간다."""

    def __init__(self):
        import platform  # pygbag의 platform 모듈이 페이지를 platform.window로 보여 준다

        self.page = platform.window.aipg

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
    """메모리 페이지의 화면을 정하고, 그 화면이 할 일을 매 프레임 한다."""

    def __init__(self, page: Page):
        self.page = page
        self.screen = "loading"
        self.debugger = None
        self.chat = None
        page.ready()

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
                # 예시 로직이 있으면 넣어 두고, 대화창에 할 수 있는 것을 알린다.
                self.debugger.handle({"do": "example"})
                self.chat.without_key(bool(self.debugger.state["logic"]))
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


async def main() -> None:
    if sys.platform != "emscripten":
        print("The game runs in a web page. Build it with tools/build_web.py.")
        return
    # 이것이 없으면 SDL이 창 전체의 키를 가로채 대화창에 글자, 띄어쓰기, 지우기가 안 먹는다.
    # 게임은 키를 받지 않는다.
    os.environ["SDL_EMSCRIPTEN_KEYBOARD_ELEMENT"] = "#canvas"
    pygame.init()
    # 페이지가 캔버스를 숨기고 모두 그리므로 여기서는 그리지 않는다.
    # 브라우저 탭에 이 이름이 뜬다. 없으면 "pygame window"가 뜬다.
    pygame.display.set_caption("Explain It to Me")
    pygame.display.set_mode((1, 1))
    clock = pygame.time.Clock()
    game = Game(Page())

    while True:
        pygame.event.pump()
        game.update()
        clock.tick(30)
        await asyncio.sleep(0)  # 브라우저에 차례를 돌려준다. 없으면 페이지가 멈춘다


asyncio.run(main())
