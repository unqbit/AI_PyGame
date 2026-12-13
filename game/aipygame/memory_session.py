"""Practice pad (experimental): one chat where the AI edits the memory.

It works like session.Session, but the AI's tools edit the memory pad
instead of moving a character on the map.
"""

from aipygame.memory_ai import TOOLS, run_memory_tool, system_prompt
from aipygame.session import Step

# Stop a runaway tool loop if the AI keeps calling tools.
MAX_ROUNDS = 16


class MemorySession:
    def __init__(self, pad: dict, adapter_class, **adapter_options):
        self.pad = pad
        self.adapter = adapter_class(system_prompt(), TOOLS, **adapter_options)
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
        results = [run_memory_tool(self.pad, call) for call in reply.tool_calls]
        self.adapter.add_tool_results(results)
        if self.rounds >= MAX_ROUNDS:
            say.append(("system", "Too many edits in one turn. Stopped."))
            return Step(tuple(say), None)
        return Step(tuple(say), self.adapter.request())
