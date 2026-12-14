"""Anthropic Claude adapter.

Builds request bodies for the Messages API and reads its responses. It does
not send anything: in the browser, the official JavaScript SDK sends the body.
The conversation history is kept in Anthropic's own format so that every
content block (thinking blocks included) is sent back unchanged.
"""

from aipygame.rules import ToolSpec
from aipygame.turns import Reply, ToolCall, ToolResult

PROVIDER = "anthropic"
MODELS = ("claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5")
DEFAULT_MODEL = MODELS[0]

# Models that accept the server-side refusal fallback.
_FALLBACK_MODELS = {"claude-opus-5-5", "claude-sonnet-5-5"}
_FALLBACK_BETA = "server-side-fallback-2026-07-01"


class AnthropicAdapter:
    def __init__(
        self,
        system: str,
        tools: tuple[ToolSpec, ...],
        model: str = DEFAULT_MODEL,
        max_tokens: int = 16000,
    ):
        if model not in MODELS:
            raise ValueError(f"unsupported model: {model}")
        self.system = system
        self.max_tokens = max_tokens  # the longest reply the AI may write
        self.tools = tools
        self.model = model
        self.messages: list[dict] = []
        self._turn_start = 0

    def add_player_message(self, text: str) -> None:
        self._turn_start = len(self.messages)
        self.messages.append({"role": "user", "content": text})

    def add_tool_results(self, results: list[ToolResult]) -> None:
        # All results of one response go back together in a single user message.
        blocks = [
            {
                "type": "tool_result",
                "tool_use_id": r.call_id,
                "content": r.content,
                "is_error": r.is_error,
            }
            for r in results
        ]
        self.messages.append({"role": "user", "content": blocks})

    def request(self) -> dict:
        """The body for client.beta.messages.create()."""
        body = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "system": self.system,
            "tools": [
                {
                    "name": t.name,
                    "description": t.description,
                    "input_schema": t.parameters,
                    "strict": True,
                }
                for t in self.tools
            ],
            "messages": self.messages,
            "output_config": {"effort": "low"},
        }
        if self.model in _FALLBACK_MODELS:
            body["betas"] = [_FALLBACK_BETA]
            body["fallbacks"] = "default"
        return body

    def read(self, message: dict) -> Reply:
        """Parse a Messages API response and remember it in the history."""
        content = message.get("content", [])
        self.messages.append({"role": "assistant", "content": content})

        text = "".join(b.get("text", "") for b in content if b.get("type") == "text").strip()
        calls = tuple(
            ToolCall(b["id"], b["name"], b.get("input") or {})
            for b in content
            if b.get("type") == "tool_use"
        )
        stop = message.get("stop_reason")

        if stop == "tool_use" and calls:
            return Reply(text=text, tool_calls=calls, finished=False)
        if stop == "refusal":
            # A refused turn must not be replayed; drop the whole turn so the player can go on.
            del self.messages[self._turn_start :]
            return Reply(text=text, notice="AI가 이 부탁을 거절했어요.")
        if stop == "max_tokens":
            return Reply(text=text, notice="답이 길어 잘렸어요.")
        return Reply(text=text)
