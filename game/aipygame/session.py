"""One play session: player messages in, AI replies and moves out.

The session never talks to the network. It hands out request bodies and
takes back responses, so the same code runs in tests, notebooks and the browser.
"""

from dataclasses import dataclass

from aipygame.rules import TOOLS, state_line, system_prompt
from aipygame.turns import run_tool
from aipygame.world import World

# Stop a runaway tool loop if the AI keeps calling tools.
MAX_ROUNDS = 8


@dataclass(frozen=True)
class Step:
    """What the game should do after a response.

    say: lines to show in the chat log, as (speaker, text).
    request: the next body to send, or None when the turn is over.
    """

    say: tuple[tuple[str, str], ...]
    request: dict | None


class Session:
    def __init__(self, world: World, adapter_class, **adapter_options):
        self.world = world
        self.adapter = adapter_class(system_prompt(world), TOOLS, **adapter_options)
        self.rounds = 0

    def player_says(self, text: str) -> dict:
        """Start a turn. Returns the first request body to send."""
        self.rounds = 0
        self.adapter.add_player_message(f"{state_line(self.world)} {text}")
        return self.adapter.request()

    def on_response(self, message: dict) -> Step:
        reply = self.adapter.read(message)
        say = []
        # Text that comes with tool calls is the AI's working note, not its answer.
        # It stays in the history the AI sees, but only the final reply is shown.
        if reply.text and reply.finished:
            say.append(("ai", reply.text))
        if reply.notice:
            say.append(("system", reply.notice))
        if reply.finished:
            return Step(tuple(say), None)

        self.rounds += 1
        results = [run_tool(self.world, call) for call in reply.tool_calls]
        self.adapter.add_tool_results(results)
        if self.rounds >= MAX_ROUNDS:
            say.append(("system", "Too many moves in one turn. Stopped."))
            return Step(tuple(say), None)
        return Step(tuple(say), self.adapter.request())
