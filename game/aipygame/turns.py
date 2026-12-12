"""Provider-neutral shapes for one exchange with the AI, and running its tool calls."""

from dataclasses import dataclass, field

from aipygame.rules import MAX_STEPS, MOVE_TOOL
from aipygame.world import Direction, World


@dataclass(frozen=True)
class ToolCall:
    """The AI asked to run a tool."""

    id: str
    name: str
    arguments: dict


@dataclass(frozen=True)
class ToolResult:
    """What running a tool produced. is_error tells the AI the call was rejected."""

    call_id: str
    content: str
    is_error: bool = False
    # Actions this call used: one per step taken, plus one for bumping into something.
    actions: int = 0


@dataclass(frozen=True)
class Reply:
    """One response from the AI, already parsed by a provider adapter.

    finished is False when the AI is waiting for tool results.
    notice is a short message for the player when something went wrong.
    """

    text: str = ""
    tool_calls: tuple[ToolCall, ...] = field(default_factory=tuple)
    finished: bool = True
    notice: str = ""


def run_tool(world: World, call: ToolCall) -> ToolResult:
    """Check a tool call against the rules and apply it to the world.

    The AI's arguments are never trusted: anything outside the rules is
    rejected with an error the AI can read and correct.
    """
    if call.name != MOVE_TOOL:
        return ToolResult(call.id, f"Unknown tool: {call.name}", is_error=True)

    direction_name = call.arguments.get("direction")
    steps = call.arguments.get("steps")

    try:
        direction = Direction[str(direction_name).upper()]
    except KeyError:
        return ToolResult(
            call.id,
            f"Unknown direction: {direction_name!r}. "
            "Use up, down, left or right; diagonal moves are not allowed.",
            is_error=True,
        )

    if isinstance(steps, bool) or not isinstance(steps, int) or not 1 <= steps <= MAX_STEPS:
        return ToolResult(call.id, f"steps must be an integer from 1 to {MAX_STEPS}", is_error=True)

    # Report only what happened to the character, never where it is or what blocked it:
    # the AI must not learn the map from tool results.
    way = direction.name.lower()
    taken = world.move(direction, steps)
    if taken == steps:
        return ToolResult(call.id, f"Moved {taken} {_steps(taken)} {way}.", actions=taken)
    if taken == 0:
        text = f"Bumped into something {way} and did not move."
    else:
        text = (
            f"Moved {taken} of {steps} steps {way}, then bumped into something and stopped. "
            "The rest of this move was cancelled."
        )
    return ToolResult(call.id, text, actions=taken + 1)


def _steps(n: int) -> str:
    return "step" if n == 1 else "steps"
