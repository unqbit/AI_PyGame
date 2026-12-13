import pytest

from aipygame.memory_ai import TOOLS, run_memory_tool
from aipygame.memory_pad import new_pad
from aipygame.memory_session import MAX_ROUNDS, MemorySession
from aipygame.providers.anthropic import AnthropicAdapter
from aipygame.turns import ToolCall


def use(pad, name, **arguments):
    return run_memory_tool(pad, ToolCall("t", name, arguments))


def test_tools_offered_to_the_ai():
    names = [t.name for t in TOOLS]
    assert names == [
        "call_cursor",
        "move_cursor",
        "resize_cursor",
        "write_block",
        "erase_block",
        "connect",
        "disconnect",
    ]


def test_ai_builds_a_small_program():
    pad = new_pad()
    assert use(pad, "call_cursor").content == "The cursor is on block 0, 1 block(s) wide."
    assert use(pad, "write_block", value="3").content == "Wrote 3 under the cursor."
    assert use(pad, "connect", label="next", target=1).content == "Drew a next arrow to block 1."
    use(pad, "move_cursor", address=1)
    use(pad, "write_block", value="jump")
    assert pad["blocks"][:3] == [3, "jump", None]
    assert pad["links"] == {0: {"next": 1}}
    assert pad["actions"] == 5


def test_refused_edits_come_back_as_errors_and_change_nothing():
    pad = new_pad()
    result = use(pad, "write_block", value="step")
    assert result.is_error and result.content == "Call the cursor first."
    assert result.actions == 0
    use(pad, "call_cursor")
    assert use(pad, "connect", label="next", target=1).is_error
    assert pad["links"] == {}


@pytest.mark.parametrize(
    ("name", "arguments"),
    [
        ("teleport", {}),
        ("move_cursor", {"address": "3"}),
        ("move_cursor", {"address": True}),
        ("resize_cursor", {}),
        ("write_block", {"value": "fly"}),
        ("write_block", {"value": 3}),
        ("connect", {"label": "maybe", "target": 1}),
        ("disconnect", {"label": None}),
    ],
)
def test_bad_calls_are_refused(name, arguments):
    pad = new_pad()
    use(pad, "call_cursor")
    assert use(pad, name, **arguments).is_error


def test_session_runs_tools_and_shows_only_the_final_reply():
    pad = new_pad()
    session = MemorySession(pad, AnthropicAdapter)
    body = session.player_says("call the cursor")
    assert body["tools"][0]["name"] == "call_cursor"
    content = [
        {"type": "text", "text": "Working note."},
        {"type": "tool_use", "id": "t1", "name": "call_cursor", "input": {}},
    ]
    step = session.on_response({"stop_reason": "tool_use", "content": content})
    assert step.say == ()
    assert pad["cursor"] == 0
    assert step.request["messages"][-1]["content"][0]["tool_use_id"] == "t1"
    done = {"stop_reason": "end_turn", "content": [{"type": "text", "text": "Done."}]}
    step = session.on_response(done)
    assert step.request is None and step.say == (("ai", "Done."),)


def test_session_stops_a_runaway_tool_loop():
    session = MemorySession(new_pad(), AnthropicAdapter)
    session.player_says("keep going")
    looping = {
        "stop_reason": "tool_use",
        "content": [{"type": "tool_use", "id": "t", "name": "call_cursor", "input": {}}],
    }
    for _ in range(MAX_ROUNDS - 1):
        assert session.on_response(looping).request is not None
    step = session.on_response(looping)
    assert step.request is None
    assert ("system", "Too many edits in one turn. Stopped.") in step.say
