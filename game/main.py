"""게임의 시작점: 매 프레임 게임을 돌리고, 페이지의 대화창과 AI 대화를 잇는다.

게임은 브라우저(pygbag)에서 돈다. AI가 대화로 로직을 적고, 페이지가 메모리 판과
로직, 실행 재생을 그린다(game/practice.py). pygame 캔버스는 숨겨 둔다.
대화창은 웹 페이지에 있고 window.aipg로 이 파일과 이야기한다.
"""

import asyncio
import json
import os
import sys

import pygame

from aipygame import memory_rules
from aipygame.ai_chat import MODELS, PROVIDER, AIChat
from aipygame.memory_ai import HELP, failure_report, manual
from practice import Practice

READY = "준비됐어요. AI에게 어떤 로직을 적을지 말해 보세요."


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

    # ---- 대화창 ----

    def offer(self, choices: dict) -> None:
        """키 입력 창에 고를 수 있는 제공사와 모델을 알린다."""
        self.page.offer(to_page(choices))

    def settings(self) -> dict | None:
        """키 입력 창에서 고른 제공사와 모델. 키가 없으면 None이다."""
        return from_page(self.page.settings())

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

    # ---- 메모리 판 ----

    def take_command(self) -> dict | None:
        """판에서 누른 버튼 하나(실행, 멈춤 등)."""
        return from_page(self.page.takePracticeCommand())

    def show(self, state: dict) -> None:
        self.page.showPractice(to_page(state))


class Game:
    """AI 대화와 대화창을 한 프레임씩 잇는다."""

    def __init__(self, practice: Practice, page: Page):
        self.practice = practice
        self.page = page
        self.play = None  # 대화창에 설명서가 떠 있는 플레이
        self.session = None
        self.chosen = None  # 키 입력 창에서 고른 제공사와 모델. 키가 없으면 None
        self.waiting = False
        page.offer({PROVIDER: MODELS})

    def update(self) -> None:
        if self.waiting:
            self.wait_for_ai()
            return

        # 새 플레이(다른 맵이나 다시 하기)는 설명서만 있는 깨끗한 대화창으로 시작한다.
        new_play = self.play is not self.practice.play
        if new_play:
            self.play = self.practice.play
            self.page.clear()
            self.page.say("ai", manual(self.play["map"]))

        # 새 플레이이거나 키를 넣거나 지웠으면 AI와 새 대화를 연다.
        chosen = self.page.settings()
        if new_play or chosen != self.chosen:
            self.chosen = chosen
            self.session = None
            if chosen:
                self.session = AIChat(self.play, model=chosen["model"])
                self.page.say("hint", READY)
        if self.session is None:
            return

        failed = self.practice.take_failure()
        if failed:
            # 틀린 결과를 AI에게 보내 이유를 묻는다. 플레이어의 메시지로 세지 않는다.
            self.page.say("system", "틀린 칸을 AI에게 알려 이유를 물어요.")
            self.start_turn(failure_report(self.play["map"], failed))
            return

        text = self.page.take_player_message()
        if text:
            self.player_says(text)

    def player_says(self, text: str) -> None:
        if text.strip() == HELP:
            # /help는 AI에게 가지 않고 메시지 수도 쓰지 않는다.
            self.page.say("player", text)
            self.page.say("ai", manual(self.play["map"]))
            return
        try:
            memory_rules.check_message(self.play, text)
        except ValueError as err:
            self.page.say("system", str(err))
            self.page.give_back(text)
            return
        self.play["used"] += 1
        self.page.say("player", text)
        self.start_turn(text)

    def start_turn(self, text: str) -> None:
        self.waiting = True
        self.page.set_busy(True)
        self.page.send(self.session.player_says(text))

    def wait_for_ai(self) -> None:
        result = self.page.take_response()
        if result is None:
            return
        if not result["ok"]:
            self.page.say("system", result["error"])
            self.finish_turn()
            return
        step = self.session.on_response(result["message"])
        for speaker, text in step["say"]:
            self.page.say(speaker, text)
        if step["request"] is None:
            self.finish_turn()
        else:
            self.page.send(step["request"])

    def finish_turn(self) -> None:
        self.waiting = False
        self.page.set_busy(False)
        self.practice.show()  # 남은 메시지 수가 바뀌었을 수 있다
        # 마지막 메시지를 썼으면 실행을 처음부터 한 번 보여 결과를 알린다.
        if memory_rules.messages_left(self.play) == 0 and not self.play["replayed"]:
            self.play["replayed"] = True
            self.practice.replay()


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
    page = Page()
    practice = Practice(page)
    game = Game(practice, page)

    while True:
        pygame.event.pump()
        game.update()
        practice.update()
        practice.step()
        clock.tick(30)
        await asyncio.sleep(0)  # 브라우저에 차례를 돌려준다. 없으면 페이지가 멈춘다


asyncio.run(main())
