"""Game entry point: draws the map and connects the chat panel to the AI session.

In the browser (pygbag), the chat panel lives in the web page and talks to us
through window.aipg. On a desktop there is no chat panel, so only the map is shown.
The loop awaits asyncio.sleep(0) every frame so the browser gets control back.
"""

import asyncio
import json
import sys

import pygame

from aipygame.providers import anthropic
from aipygame.session import Session
from aipygame.world import Position, World

CELL = 40
GRID_W, GRID_H = 12, 10
BG = (24, 26, 33)
LINE = (52, 56, 68)
HERO = (88, 200, 130)
HERO_EYE = (16, 38, 26)

ADAPTERS = {anthropic.PROVIDER: anthropic.AnthropicAdapter}
OFFER = {anthropic.PROVIDER: list(anthropic.MODELS)}


class ChatPanel:
    """The web page's chat panel. Every value crosses the boundary as a string."""

    def __init__(self):
        import platform  # pygbag's platform module exposes the page as platform.window

        self.page = platform.window.aipg

    def offer(self, choices: dict) -> None:
        self.page.offer(json.dumps(choices))

    def settings(self) -> dict | None:
        raw = self.page.settings()
        return json.loads(raw) if raw else None

    def take_player_message(self) -> str | None:
        return self.page.takePlayerMessage() or None

    def say(self, speaker: str, text: str) -> None:
        self.page.say(speaker, text)

    def set_busy(self, busy: bool) -> None:
        self.page.setBusy(busy)

    def send(self, body: dict) -> None:
        self.page.request(json.dumps(body))

    def take_response(self) -> dict | None:
        raw = self.page.takeResponse()
        return json.loads(raw) if raw else None


class Game:
    """Connects the session to the chat panel, one frame at a time."""

    def __init__(self, world: World, panel: ChatPanel):
        self.world = world
        self.panel = panel
        self.session = None
        self.waiting = False
        panel.offer(OFFER)

    def update(self) -> None:
        if self.session is None:
            chosen = self.panel.settings()
            if chosen:
                adapter = ADAPTERS[chosen["provider"]]
                self.session = Session(self.world, adapter, model=chosen["model"])
                self.panel.say("system", "Ready. Ask the AI to move the character.")
            return

        if self.waiting:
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
            return

        text = self.panel.take_player_message()
        if text:
            self.waiting = True
            self.panel.set_busy(True)
            self.panel.send(self.session.player_says(text))

    def finish_turn(self) -> None:
        self.waiting = False
        self.panel.set_busy(False)


def draw(screen: pygame.Surface, world: World, shown: pygame.Vector2) -> None:
    screen.fill(BG)
    for x in range(world.width + 1):
        pygame.draw.line(screen, LINE, (x * CELL, 0), (x * CELL, world.height * CELL))
    for y in range(world.height + 1):
        pygame.draw.line(screen, LINE, (0, y * CELL), (world.width * CELL, y * CELL))
    body = pygame.Rect(shown.x * CELL + 6, shown.y * CELL + 6, CELL - 12, CELL - 12)
    pygame.draw.rect(screen, HERO, body, border_radius=6)
    for dx in (-6, 6):
        pygame.draw.circle(screen, HERO_EYE, (body.centerx + dx, body.centery - 3), 3)


async def main() -> None:
    pygame.init()
    pygame.display.set_caption("AI_PyGame")
    screen = pygame.display.set_mode((GRID_W * CELL + 1, GRID_H * CELL + 1))
    clock = pygame.time.Clock()
    world = World(GRID_W, GRID_H, Position(GRID_W // 2, GRID_H // 2))
    game = Game(world, ChatPanel()) if sys.platform == "emscripten" else None

    # Where the character is drawn. It glides toward the real position.
    shown = pygame.Vector2(world.character.x, world.character.y)

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
        if game:
            game.update()
        target = pygame.Vector2(world.character.x, world.character.y)
        shown.move_towards_ip(target, 0.25)
        draw(screen, world, shown)
        pygame.display.flip()
        clock.tick(30)
        await asyncio.sleep(0)
    pygame.quit()


asyncio.run(main())
