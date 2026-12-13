import pytest

from aipygame.memory_ai import TOOLS, run_memory_tool
from aipygame.memory_level import new_level
from aipygame.memory_session import MAX_ROUNDS, MemorySession
from aipygame.providers.anthropic import AnthropicAdapter
from aipygame.turns import ToolCall


def use(level, name, **arguments):
    return run_memory_tool(level, ToolCall("t", name, arguments))


def test_tools_offered_to_the_ai():
    assert [t.name for t in TOOLS] == [
        "call_cursor",
        "move_cursor",
        "write_value",
        "predict_result",
    ]


def test_cursor_is_how_the_ai_reads():
    level = new_level()
    assert use(level, "call_cursor").content == "The cursor is on cell 0. It is empty."
    assert use(level, "move_cursor", address=5).content == "The cursor is on cell 5. It holds 7."


def test_ai_fills_the_input_zone_and_predicts():
    level = new_level()
    use(level, "call_cursor")
    assert use(level, "write_value", value=6).content == "Wrote 6 in cell 0. Writes left: 3."
    result = use(level, "predict_result", values=["2", "?", "?", "?"])
    assert not result.is_error
    assert level["prediction"] == [2, "?", "?", "?"]


def test_refused_calls_come_back_as_errors():
    level = new_level()
    result = use(level, "write_value", value=6)
    assert result.is_error and result.content == "Call the cursor first."
    use(level, "call_cursor")
    use(level, "move_cursor", address=12)
    assert use(level, "write_value", value=6).content == "Only cells 0 to 3 can be written."
    assert level["cells"][12] is None


@pytest.mark.parametrize(
    ("name", "arguments"),
    [
        ("teleport", {}),
        ("move_cursor", {"address": "3"}),
        ("move_cursor", {"address": True}),
        ("write_value", {"value": 100}),
        ("write_value", {"value": "6"}),
        ("predict_result", {"values": ["2", "x", "7", "9"]}),
        ("predict_result", {"values": "2 3 7 9"}),
        ("predict_result", {"values": ["2", "3"]}),
    ],
)
def test_bad_calls_are_refused(name, arguments):
    level = new_level()
    use(level, "call_cursor")
    assert use(level, name, **arguments).is_error


def test_session_runs_tools_and_shows_only_the_final_reply():
    level = new_level()
    session = MemorySession(level, AnthropicAdapter)
    body = session.player_says("call the cursor")
    assert body["tools"][0]["name"] == "call_cursor"
    content = [
        {"type": "text", "text": "Working note."},
        {"type": "tool_use", "id": "t1", "name": "call_cursor", "input": {}},
    ]
    step = session.on_response({"stop_reason": "tool_use", "content": content})
    assert step.say == ()
    assert level["cursor"] == 0
    assert step.request["messages"][-1]["content"][0]["tool_use_id"] == "t1"
    done = {"stop_reason": "end_turn", "content": [{"type": "text", "text": "Done."}]}
    step = session.on_response(done)
    assert step.request is None and step.say == (("ai", "Done."),)


def test_session_stops_a_runaway_tool_loop():
    session = MemorySession(new_level(), AnthropicAdapter)
    session.player_says("keep going")
    looping = {
        "stop_reason": "tool_use",
        "content": [{"type": "tool_use", "id": "t", "name": "call_cursor", "input": {}}],
    }
    for _ in range(MAX_ROUNDS - 1):
        assert session.on_response(looping).request is not None
    step = session.on_response(looping)
    assert step.request is None
    assert ("system", "Too many tool calls in one turn. Stopped.") in step.say
