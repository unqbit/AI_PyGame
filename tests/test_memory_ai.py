import pytest

from aipygame.memory_ai import run_memory_tool, system_prompt, tools_for
from aipygame.memory_rules import new_level
from aipygame.memory_session import MAX_ROUNDS, MemorySession
from aipygame.providers.anthropic import AnthropicAdapter
from aipygame.turns import ToolCall

SUM, FOLLOW = 0, 1


def use(level, name, **arguments):
    return run_memory_tool(level, ToolCall("t", name, arguments))


def names(level):
    return [tool.name for tool in tools_for(level)]


def test_link_tools_are_offered_only_on_a_level_with_links():
    cursor_tools = [
        "call_cursor",
        "move_cursor",
        "next_cell",
        "resize_cursor",
        "write_value",
        "erase_value",
    ]
    assert names(new_level(SUM)) == cursor_tools
    assert names(new_level(FOLLOW)) == cursor_tools + ["connect", "disconnect"]


def test_link_tools_are_refused_on_a_level_without_links():
    result = use(new_level(SUM), "connect", start="00", end="01")
    assert result.is_error and result.content == "이 판에서 쓸 수 없는 도구예요: connect"


def test_the_prompt_carries_the_level():
    prompt = system_prompt(new_level(FOLLOW))
    assert "2판 연결 따라 더하기" in prompt
    assert "커서를 연결된 칸으로 옮긴다" in prompt
    assert "0F = 23" in prompt


def test_cursor_results_say_what_is_there_and_if_it_can_be_written():
    level = new_level(SUM)
    assert use(level, "call_cursor", address="00", size=1).content == (
        "커서가 00번 칸에 있어요. 00: 3, 읽기만"
    )
    assert use(level, "next_cell", count=2).content == (
        "커서가 02번 칸에 있어요. 02: 빈 칸(가비지), 쓸 수 있음"
    )
    use(level, "move_cursor", address="0E")
    assert use(level, "resize_cursor", size=2).content == (
        "커서가 0E~0F번 칸에 있어요. 0E: 빈 칸(가비지), 읽기만 / 0F: 빈 칸(가비지), 결과 칸, 읽기만"
    )


def test_cursor_results_say_where_a_cell_links_to():
    level = new_level(FOLLOW)
    assert use(level, "call_cursor", address="12", size=2).content == (
        "커서가 12~13번 칸에 있어요. 12: 7, 읽기만, 연결 → 15"
        " / 13: 빈 칸(가비지), 읽기만, 연결 없음"
    )


def test_ai_writes_and_erases():
    level = new_level(SUM)
    use(level, "call_cursor", address="02", size=1)
    assert not use(level, "write_value", value="6").is_error
    assert level["cells"][2] == 6
    assert not use(level, "erase_value").is_error
    assert level["cells"][2] is None


def test_writing_a_read_only_cell_is_refused():
    level = new_level(SUM)
    use(level, "call_cursor", address="01", size=2)
    result = use(level, "write_value", value="6")
    assert result.is_error and result.content == "01번 칸은 읽기만 할 수 있어요."
    assert level["cells"][1:3] == [5, None]


def test_ai_connects_and_disconnects():
    level = new_level(FOLLOW)
    assert use(level, "connect", start="15", end="1A").content == "15 → 1A로 이었어요."
    assert level["links"][0x15] == 0x1A
    assert use(level, "disconnect", start="15").content == "15에서 나가는 연결을 끊었어요."
    assert 0x15 not in level["links"]
    assert use(level, "disconnect", start="15").is_error


@pytest.mark.parametrize(
    ("name", "arguments"),
    [
        ("teleport", {}),
        ("move_cursor", {"address": "G1"}),
        ("move_cursor", {"address": "10"}),
        ("next_cell", {"count": -1}),
        ("next_cell", {"count": True}),
        ("resize_cursor", {"size": 0}),
        ("write_value", {"value": "100"}),
    ],
)
def test_bad_calls_are_refused(name, arguments):
    level = new_level(SUM)
    use(level, "call_cursor", address="00", size=1)
    assert use(level, name, **arguments).is_error


def test_nothing_works_before_the_cursor_is_called():
    level = new_level(SUM)
    assert use(level, "write_value", value="6").content == "먼저 커서를 불러야 해요."


def test_session_runs_tools_and_shows_only_the_final_reply():
    level = new_level(FOLLOW)
    session = MemorySession(level, AnthropicAdapter)
    body = session.player_says("커서 불러 줘")
    assert [tool["name"] for tool in body["tools"]][-2:] == ["connect", "disconnect"]
    call = {"address": "00", "size": 1}
    content = [
        {"type": "text", "text": "Working note."},
        {"type": "tool_use", "id": "t1", "name": "call_cursor", "input": call},
    ]
    step = session.on_response({"stop_reason": "tool_use", "content": content})
    assert step.say == ()
    assert level["cursor"] == 0
    done = {"stop_reason": "end_turn", "content": [{"type": "text", "text": "불렀어요."}]}
    step = session.on_response(done)
    assert step.request is None and step.say == (("ai", "불렀어요."),)


def test_session_stops_a_runaway_tool_loop():
    session = MemorySession(new_level(SUM), AnthropicAdapter)
    session.player_says("계속해")
    looping = {
        "stop_reason": "tool_use",
        "content": [{"type": "tool_use", "id": "t", "name": "erase_value", "input": {}}],
    }
    for _ in range(MAX_ROUNDS - 1):
        assert session.on_response(looping).request is not None
    step = session.on_response(looping)
    assert step.request is None
    assert ("system", "한 차례에 도구를 너무 많이 불러서 멈췄어요.") in step.say
