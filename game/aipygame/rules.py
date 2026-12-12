"""The rules the AI plays by: the system prompt and the one tool it may use.

Nothing here depends on an AI provider. Each provider adapter turns these
plain values into its own request format.
"""

from dataclasses import dataclass

from aipygame.world import Direction, World

MAX_STEPS = 5
MOVE_TOOL = "move_character"


@dataclass(frozen=True)
class ToolSpec:
    """A tool the AI can call, described with JSON Schema."""

    name: str
    description: str
    parameters: dict


def system_prompt(world: World) -> str:
    """Instructions the AI reads before every conversation.

    Edit this text to change how the AI behaves. The map size is fixed for a
    game, so the prompt stays the same from turn to turn.
    """
    return f"""\
You control a character on a grid map in a small learning game.
The player cannot move the character. Only you can, by calling the {MOVE_TOOL} tool.

Map:
- The map is {world.width} cells wide and {world.height} cells tall.
- Cells are (x, y). (0, 0) is the top-left corner. x grows to the right, y grows downward.
- The character stops at the edge of the map.

Rules:
- Move only when the player asks for movement. Otherwise just talk.
- Move only up, down, left or right. There is no diagonal movement.
- One call moves 1 to {MAX_STEPS} steps in one direction. Make several calls for longer paths.
- Each message from the player starts with the character's current position.
- Do not write any text before or between tool calls. Call the tools first.
- When you are done, reply once, in one or two short sentences, saying where the character is now.
- Always reply in the same language as the player's latest message."""


MOVE_SPEC = ToolSpec(
    name=MOVE_TOOL,
    description=(
        "Move the character on the map. "
        f"steps must be an integer from 1 to {MAX_STEPS}. "
        "Returns the new position and whether the character hit the edge."
    ),
    parameters={
        "type": "object",
        "properties": {
            "direction": {
                "type": "string",
                "enum": [d.name.lower() for d in Direction],
                "description": (
                    "Which way to move: up, down, left or right. No diagonals. up is toward y = 0."
                ),
            },
            "steps": {
                "type": "integer",
                "description": f"How many cells to move, 1 to {MAX_STEPS}.",
            },
        },
        "required": ["direction", "steps"],
        "additionalProperties": False,
    },
)

TOOLS = (MOVE_SPEC,)


def state_line(world: World) -> str:
    """The position note put in front of every player message."""
    c = world.character
    return f"[character at ({c.x}, {c.y})]"
