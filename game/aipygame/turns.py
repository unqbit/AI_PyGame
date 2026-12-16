"""Provider-neutral shapes for one exchange with the AI.

Nothing here depends on an AI provider. Each provider adapter turns these plain
values into its own request format and its responses back into them.
"""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ToolSpec:
    """A tool the AI can call, described with JSON Schema."""

    name: str
    description: str
    parameters: dict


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
