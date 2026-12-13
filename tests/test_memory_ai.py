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
        "next_cell",
        "resize_cursor",
        "write_value",
        "erase_cell",
        "predict_result",
    ]


def test_cursor_results_say_what_is_there_and_if_it_can_be_written():
    level = new_level()
    assert use(level, "call_cursor", address=0, size=1).content == (
        "커서가 0번 칸에 있어요. 0: 3, 읽기만"
    )
    assert use(level, "next_cell", count=2).content == (
        "커서가 2번 칸에 있어요. 2: 빈 칸(가비지), 쓸 수 있음"
    )
    use(level, "move_cursor", address=14)
    assert use(level, "resize_cursor", size=2).content == (
        "커서가 E~F번 칸에 있어요. E: 빈 칸(가비지), 읽기만 / F: 빈 칸(가비지), 결과 칸, 읽기만"
    )


def test_ai_writes_erases_and_predicts():
    level = new_level()
    use(level, "call_cursor", address=2, size=1)
    assert not use(level, "write_value", value="6").is_error
    assert level["cells"][2] == 6
    assert not use(level, "erase_cell").is_error
    assert level["cells"][2] is None
    assert not use(level, "predict_result", value="20").is_error
    assert level["prediction"] == 20
    use(level, "predict_result", value="?")
    assert level["prediction"] == "?"


def test_writing_a_read_only_cell_is_refused():
    level = new_level()
    use(level, "call_cursor", address=1, size=2)
    result = use(level, "write_value", value="6")
    assert result.is_error and result.content == "1번 칸은 읽기만 할 수 있어요."
    assert level["cells"][1:3] == [5, None]


@pytest.mark.parametrize(
    ("name", "arguments"),
    [
        ("teleport", {}),
        ("move_cursor", {"address": "2"}),
        ("move_cursor", {"address": True}),
        ("move_cursor", {"address": 16}),
        ("next_cell", {"count": -1}),
        ("resize_cursor", {"size": 0}),
        ("write_value", {"value": "100"}),
        ("predict_result", {"value": "twenty"}),
    ],
)
def test_bad_calls_are_refused(name, arguments):
    level = new_level()
    use(level, "call_cursor", address=0, size=1)
    assert use(level, name, **arguments).is_error


def test_nothing_works_before_the_cursor_is_called():
    level = new_level()
    assert use(level, "write_value", value="6").content == "먼저 커서를 불러야 해요."


def test_session_runs_tools_and_shows_only_the_final_reply():
    level = new_level()
    session = MemorySession(level, AnthropicAdapter)
    body = session.player_says("커서 불러 줘")
    assert body["tools"][0]["name"] == "call_cursor"
    content = [
        {"type": "text", "text": "Working note."},
        {"type": "tool_use", "id": "t1", "name": "call_cursor", "input": {"address": 0, "size": 1}},
    ]
    step = session.on_response({"stop_reason": "tool_use", "content": content})
    assert step.say == ()
    assert level["cursor"] == 0
    done = {"stop_reason": "end_turn", "content": [{"type": "text", "text": "불렀어요."}]}
    step = session.on_response(done)
    assert step.request is None and step.say == (("ai", "불렀어요."),)


def test_session_stops_a_runaway_tool_loop():
    session = MemorySession(new_level(), AnthropicAdapter)
    session.player_says("계속해")
    looping = {
        "stop_reason": "tool_use",
        "content": [{"type": "tool_use", "id": "t", "name": "erase_cell", "input": {}}],
    }
    for _ in range(MAX_ROUNDS - 1):
        assert session.on_response(looping).request is not None
    step = session.on_response(looping)
    assert step.request is None
    assert ("system", "한 차례에 도구를 너무 많이 불러서 멈췄어요.") in step.say
