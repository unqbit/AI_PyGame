"""Practice area (experimental): one chat where the AI works on the memory level.

It works like session.Session, but the AI's tools read and write the memory
instead of moving a character on the map.
"""

from aipygame.memory_ai import run_memory_tool, system_prompt, tools_for
from aipygame.session import Step

# Stop a runaway tool loop if the AI keeps calling tools.
MAX_ROUNDS = 16


class MemorySession:
    def __init__(self, level: dict, adapter_class, **adapter_options):
        self.level = level
        self.adapter = adapter_class(system_prompt(level), tools_for(level), **adapter_options)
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
        results = [run_memory_tool(self.level, call) for call in reply.tool_calls]
        self.adapter.add_tool_results(results)
        if self.rounds >= MAX_ROUNDS:
            say.append(("system", "한 차례에 도구를 너무 많이 불러서 멈췄어요."))
            return Step(tuple(say), None)
        return Step(tuple(say), self.adapter.request())
