"""Game entry point: runs the loop and connects the chat panel to the AI session.

The game runs in the browser (pygbag). The AI writes the logic through the chat, and
the page draws the memory board, the logic and the playback of each run
(game/practice.py). The canvas is hidden. The chat panel
lives in the web page and talks to us through window.aipg. Every value crosses
that boundary as ASCII-only JSON, so non-ASCII text (Korean, emoji) survives
whatever string conversion the runtime does.
The loop awaits asyncio.sleep(0) every frame so the browser gets control back.
"""

import asyncio
import json
import os
import sys

import pygame

from aipygame import memory_rules
from aipygame.memory_ai import HELP, failure_report, manual
from aipygame.memory_session import MemorySession
from aipygame.providers import anthropic
from practice import Practice

READY = "준비됐어요. AI에게 어떤 로직을 적을지 말해 보세요."

ADAPTERS = {anthropic.PROVIDER: anthropic.AnthropicAdapter}
OFFER = {anthropic.PROVIDER: list(anthropic.MODELS)}


def to_page(value) -> str:
    """Encode a value for the page as JSON with only ASCII characters.

    Non-ASCII characters become \\uXXXX escapes. Passing raw non-ASCII strings to
    the page turns them into mojibake, because their UTF-8 bytes arrive as Latin-1.
    """
    return json.dumps(value, ensure_ascii=True)


def from_page(raw):
    """Decode a JSON string from the page, or None when the page had nothing."""
    return json.loads(raw) if raw else None


class ChatPanel:
    """The web page's chat panel. Every value crosses the boundary as ASCII-only JSON."""

    def __init__(self):
        import platform  # pygbag's platform module exposes the page as platform.window

        self.page = platform.window.aipg

    def offer(self, choices: dict) -> None:
        self.page.offer(to_page(choices))

    def settings(self) -> dict | None:
        return from_page(self.page.settings())

    def take_player_message(self) -> str | None:
        return from_page(self.page.takePlayerMessage()) or None

    def say(self, speaker: str, text: str) -> None:
        self.page.say(to_page({"speaker": speaker, "text": text}))

    def clear(self) -> None:
        self.page.clearLog()

    def give_back(self, text: str) -> None:
        """Put a refused message back in the chat box, so the player can shorten it."""
        self.page.giveBack(to_page(text))

    def set_busy(self, busy: bool) -> None:
        self.page.setBusy(to_page(busy))

    def send(self, body: dict) -> None:
        self.page.request(to_page(body))

    def take_response(self) -> dict | None:
        return from_page(self.page.takeResponse())


class PracticePanel:
    """The web page's memory view. Values cross the boundary as ASCII-only JSON."""

    def __init__(self):
        import platform  # pygbag's platform module exposes the page as platform.window

        self.page = platform.window.aipg

    def take_command(self) -> dict | None:
        return from_page(self.page.takePracticeCommand())

    def show(self, state: dict) -> None:
        self.page.showPractice(to_page(state))


class Game:
    """Connects the AI session to the chat panel, one frame at a time."""

    def __init__(self, practice: Practice, panel: ChatPanel):
        self.practice = practice
        self.panel = panel
        self.play = None  # the play whose manual is in the chat
        self.session = None
        self.chosen = None  # provider and model from the login dialog, None without a key
        self.waiting = False
        panel.offer(OFFER)

    def new_session(self) -> None:
        """Start a new conversation about the play on screen."""
        adapter = ADAPTERS[self.chosen["provider"]]
        self.session = MemorySession(self.play, adapter, model=self.chosen["model"])

    def update(self) -> None:
        if self.waiting:
            self.wait_for_ai()
            return

        # A new play (another map, or 다시 하기) starts a clean chat with the manual.
        new_play = self.play is not self.practice.play
        if new_play:
            self.play = self.practice.play
            self.panel.clear()
            self.panel.say("ai", manual(self.play["map"]))

        # A new play, or a key put in or erased, starts a new conversation.
        chosen = self.panel.settings()
        if new_play or chosen != self.chosen:
            self.chosen = chosen
            self.session = None
            if chosen:
                self.new_session()
                self.panel.say("hint", READY)
        if self.session is None:
            return

        failed = self.practice.take_failure()
        if failed:
            # The wrong result goes to the AI so it can say why. This is not a player message.
            self.panel.say("system", "틀린 칸을 AI에게 알려 이유를 물어요.")
            self.start_turn(failure_report(self.play["map"], failed))
            return

        text = self.panel.take_player_message()
        if text:
            self.player_says(text)

    def player_says(self, text: str) -> None:
        if text.strip() == HELP:
            # /help never reaches the AI and costs nothing.
            self.panel.say("player", text)
            self.panel.say("ai", manual(self.play["map"]))
            return
        try:
            memory_rules.check_message(self.play, text)
        except ValueError as err:
            self.panel.say("system", str(err))
            self.panel.give_back(text)
            return
        self.play["used"] += 1
        self.panel.say("player", text)
        self.start_turn(text)

    def start_turn(self, text: str) -> None:
        self.waiting = True
        self.panel.set_busy(True)
        self.panel.send(self.session.player_says(text))

    def wait_for_ai(self) -> None:
        result = self.panel.take_response()
        if result is None:
            return
        if not result["ok"]:
            self.panel.say("system", result["error"])
            self.finish_turn()
            return
        step = self.session.on_response(result["message"])
        for speaker, text in step.say:
            self.panel.say(speaker, text)
        if step.request is None:
            self.finish_turn()
        else:
            self.panel.send(step.request)

    def finish_turn(self) -> None:
        self.waiting = False
        self.panel.set_busy(False)
        self.practice.show()  # the limits shown may have changed
        # With the last message used, the run plays from the start once to show the result.
        if memory_rules.messages_left(self.play) == 0 and not self.play["replayed"]:
            self.play["replayed"] = True
            self.practice.replay()


async def main() -> None:
    if sys.platform != "emscripten":
        print("The game runs in a web page. Build it with tools/build_web.py.")
        return
    # Without this, SDL listens for keys on the whole window and swallows typing
    # (letters, space, backspace) in the page's chat box. The game takes no keys.
    os.environ["SDL_EMSCRIPTEN_KEYBOARD_ELEMENT"] = "#canvas"
    pygame.init()
    # The page hides this canvas and draws everything itself, so nothing is drawn here.
    # The browser tab shows this name; without it pygame writes "pygame window" there.
    pygame.display.set_caption("Explain It to Me")
    pygame.display.set_mode((1, 1))
    clock = pygame.time.Clock()
    practice = Practice(PracticePanel())
    game = Game(practice, ChatPanel())

    while True:
        pygame.event.pump()
        game.update()
        practice.update()
        practice.step()
        clock.tick(30)
        await asyncio.sleep(0)


asyncio.run(main())
