"""One chat where the AI writes the logic of the memory game.

The session never talks to the network. It hands out request bodies and takes
back responses, so the same code runs in tests and in the browser.
"""

from dataclasses import dataclass

from aipygame.memory_ai import TOOLS, run_memory_tool, system_prompt

# Stop a runaway tool loop if the AI keeps calling tools.
MAX_ROUNDS = 16
# The longest reply the AI may write, the same on every map.
REPLY_TOKENS = 1024


@dataclass(frozen=True)
class Step:
    """What the game should do after a response.

    say: lines to show in the chat log, as (speaker, text).
    request: the next body to send, or None when the turn is over.
    """

    say: tuple[tuple[str, str], ...]
    request: dict | None


class MemorySession:
    def __init__(self, play: dict, adapter_class, **adapter_options):
        self.play = play
        self.adapter = adapter_class(
            system_prompt(play["map"]), TOOLS, max_tokens=REPLY_TOKENS, **adapter_options
        )
        self.rounds = 0

    def player_says(self, text: str) -> dict:
        """Start a turn. Returns the first request body to send."""
        self.rounds = 0
        self.adapter.add_player_message(text)
        return self.adapter.request()

    def on_response(self, message: dict) -> Step:
        reply = self.adapter.read(message)
        say = []
        # Text that comes with tool calls is the AI's working note, not its answer.
        if reply.text and reply.finished:
            say.append(("ai", reply.text))
        if reply.notice:
            say.append(("system", reply.notice))
        if reply.finished:
            return Step(tuple(say), None)

        self.rounds += 1
        results = [run_memory_tool(self.play, call) for call in reply.tool_calls]
        self.adapter.add_tool_results(results)
        if self.rounds >= MAX_ROUNDS:
            say.append(("system", "한 차례에 도구를 너무 많이 불러서 멈췄어요."))
            return Step(tuple(say), None)
        return Step(tuple(say), self.adapter.request())
