"""Web and desktop entry point. Draws the map and the character.

The loop awaits asyncio.sleep(0) every frame so the browser (pygbag) gets control back.
"""

import asyncio

import pygame

from aipygame.world import Position, World

CELL = 32
GRID_W, GRID_H = 12, 10
BG = (24, 26, 33)
LINE = (52, 56, 68)
HERO = (88, 200, 130)


def draw(screen: pygame.Surface, world: World) -> None:
    screen.fill(BG)
    for x in range(world.width + 1):
        pygame.draw.line(screen, LINE, (x * CELL, 0), (x * CELL, world.height * CELL))
    for y in range(world.height + 1):
        pygame.draw.line(screen, LINE, (0, y * CELL), (world.width * CELL, y * CELL))
    c = world.character
    pygame.draw.rect(screen, HERO, (c.x * CELL + 4, c.y * CELL + 4, CELL - 8, CELL - 8))


async def main() -> None:
    pygame.init()
    pygame.display.set_caption("AI_PyGame")
    screen = pygame.display.set_mode((GRID_W * CELL + 1, GRID_H * CELL + 1))
    clock = pygame.time.Clock()
    world = World(GRID_W, GRID_H, Position(GRID_W // 2, GRID_H // 2))

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
        draw(screen, world)
        pygame.display.flip()
        clock.tick(30)
        await asyncio.sleep(0)
    pygame.quit()


asyncio.run(main())
