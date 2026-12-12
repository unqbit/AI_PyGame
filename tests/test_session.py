import pytest

from aipygame.providers.anthropic import AnthropicAdapter
from aipygame.rules import MAX_STEPS, MOVE_SPEC
from aipygame.session import MAX_ROUNDS, Session
from aipygame.turns import ToolCall, run_tool
from aipygame.world import Direction, Position, World


def make_session(model="claude-opus-5-5") -> Session:
    return Session(World(5, 4, Position(2, 2)), AnthropicAdapter, model=model)


def tool_use(call_id, direction, steps):
    return {
        "type": "tool_use",
        "id": call_id,
        "name": "move_character",
        "input": {"direction": direction, "steps": steps},
    }


def test_first_request_has_rules_tool_and_the_players_words_only():
    body = make_session().player_says("go right")
    assert body["model"] == "claude-opus-5-5"
    assert body["tools"][0]["name"] == "move_character"
    assert body["tools"][0]["strict"] is True
    assert body["messages"] == [{"role": "user", "content": "go right"}]
    assert body["fallbacks"] == "default"


def test_haiku_has_no_fallback():
    body = make_session("claude-haiku-5-5").player_says("hi")
    assert "fallbacks" not in body and "betas" not in body


def test_tool_call_moves_and_continues():
    s = make_session()
    s.player_says("go right twice")
    step = s.on_response({"stop_reason": "tool_use", "content": [tool_use("t1", "right", 2)]})
    assert s.world.character == Position(4, 2)
    result = step.request["messages"][-1]["content"][0]
    assert result["tool_use_id"] == "t1"
    assert result["content"] == "Moved 2 steps right."
    assert result["is_error"] is False

    step = s.on_response(
        {"stop_reason": "end_turn", "content": [{"type": "text", "text": "Done!"}]}
    )
    assert step.request is None
    assert step.say == (("ai", "Done!"),)


def test_text_beside_tool_calls_is_not_shown():
    s = make_session()
    s.player_says("(0, 0)으로 가 줘")
    note = {"type": "text", "text": "Need left 2, up 2."}
    content = [note, tool_use("t1", "left", 2), tool_use("t2", "up", 2)]
    step = s.on_response({"stop_reason": "tool_use", "content": content})
    assert step.say == ()
    assert step.request["messages"][1] == {"role": "assistant", "content": content}

    final = {"type": "text", "text": "(0, 0)에 도착했어요."}
    step = s.on_response({"stop_reason": "end_turn", "content": [final]})
    assert step.say == (("ai", "(0, 0)에 도착했어요."),)


def test_prompt_asks_for_one_reply_in_the_players_language():
    prompt = make_session().player_says("hi")["system"]
    assert "before or between tool calls" in prompt
    assert "same language as the player's latest message" in prompt


def test_thinking_blocks_are_sent_back_unchanged():
    s = make_session()
    s.player_says("go up")
    content = [{"type": "thinking", "thinking": "", "signature": "abc"}, tool_use("t1", "up", 1)]
    step = s.on_response({"stop_reason": "tool_use", "content": content})
    assert step.request["messages"][1] == {"role": "assistant", "content": content}


def test_refusal_drops_the_turn():
    s = make_session()
    s.player_says("go left")
    s.on_response({"stop_reason": "tool_use", "content": [tool_use("t1", "left", 1)]})
    step = s.on_response({"stop_reason": "refusal", "content": []})
    assert step.request is None
    assert step.say == (("system", "The AI declined this request."),)
    assert s.adapter.messages == []


def test_runaway_tool_loop_stops():
    s = make_session()
    s.player_says("dance")
    step = None
    for i in range(MAX_ROUNDS):
        step = s.on_response({"stop_reason": "tool_use", "content": [tool_use(f"t{i}", "up", 1)]})
    assert step.request is None


def test_bad_arguments_are_rejected_without_moving():
    world = World(5, 4, Position(2, 2))
    bad = [
        {"direction": "north", "steps": 1},
        {"direction": "up", "steps": 0},
        {"direction": "up", "steps": MAX_STEPS + 1},
        {"direction": "up", "steps": "2"},
        {"direction": "up", "steps": True},
        {},
    ]
    for args in bad:
        assert run_tool(world, ToolCall("x", "move_character", args)).is_error
    assert run_tool(world, ToolCall("x", "teleport", {})).is_error
    assert world.character == Position(2, 2)


DIAGONALS = [
    "northeast",
    "north-east",
    "up-left",
    "up_left",
    "upleft",
    "up right",
    "UP_RIGHT",
    "down-left",
    "southwest",
    "ne",
    "diagonal",
]


@pytest.mark.parametrize("direction", DIAGONALS)
def test_diagonal_moves_are_rejected(direction):
    world = World(5, 4, Position(2, 2))
    result = run_tool(world, ToolCall("x", "move_character", {"direction": direction, "steps": 1}))
    assert result.is_error
    assert "diagonal" in result.content
    assert world.character == Position(2, 2)


def test_only_four_directions_are_offered():
    assert [d.name.lower() for d in Direction] == ["up", "down", "left", "right"]
    assert all(abs(dx) + abs(dy) == 1 for dx, dy in (d.value for d in Direction))
    schema = MOVE_SPEC.parameters["properties"]["direction"]
    assert schema["enum"] == ["up", "down", "left", "right"]


def test_prompt_forbids_diagonal_moves():
    prompt = make_session().player_says("hi")["system"]
    assert "Move only up, down, left or right. There is no diagonal movement." in prompt


def move(world, direction, steps):
    return run_tool(
        world, ToolCall("x", "move_character", {"direction": direction, "steps": steps})
    )


def test_full_move_counts_one_action_per_step():
    world = World(5, 4, Position(0, 0))
    result = move(world, "right", 3)
    assert not result.is_error
    assert result.content == "Moved 3 steps right."
    assert result.actions == 3
    assert world.character == Position(3, 0)


def test_bump_stops_the_move_and_counts_as_an_action():
    # Two cells to the edge: 2 steps taken, then one bump; the third step is dropped.
    world = World(5, 4, Position(2, 2))
    result = move(world, "up", 5)
    assert not result.is_error
    assert "bumped into something" in result.content
    assert "cancelled" in result.content
    assert result.actions == 3
    assert world.character == Position(2, 0)


def test_bump_without_moving_still_counts():
    world = World(5, 4, Position(2, 0))
    result = move(world, "up", 3)
    assert result.content == "Bumped into something up and did not move."
    assert result.actions == 1
    assert world.character == Position(2, 0)


def test_rejected_calls_use_no_actions():
    world = World(5, 4, Position(2, 2))
    assert move(world, "northeast", 1).actions == 0
    assert move(world, "up", 0).actions == 0


def test_ai_is_told_nothing_about_the_map():
    world = World(5, 4, Position(2, 2))
    prompt = make_session().player_says("hi")["system"]
    assert "you do not know the size of the map" in prompt
    for text in (prompt, move(world, "up", 5).content, move(world, "left", 1).content):
        assert "(" not in text and "edge" not in text
        assert "5 cells" not in text and "wide" not in text


def test_prompt_forbids_claiming_a_move_that_failed():
    prompt = make_session().player_says("hi")["system"]
    assert "Only say a move worked if its tool result says so." in prompt
