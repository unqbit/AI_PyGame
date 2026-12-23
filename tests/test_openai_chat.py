import json

import pytest

from aipygame.ai_prompt import MAX_TOOL_CALLS, output_tokens
from aipygame.cpu import new_state
from aipygame.memories import load_memories
from aipygame.openai_chat import OpenAIChat

COPY = load_memories()[0]


def call(lines, call_id="c1"):
    arguments = json.dumps({"lines": lines}, ensure_ascii=False)
    return {
        "id": call_id,
        "type": "function",
        "function": {"name": "set_logic", "arguments": arguments},
    }


def reply(message, finish="stop"):
    return {"choices": [{"message": {"role": "assistant", **message}, "finish_reason": finish}]}


def test_the_request_has_the_system_prompt_and_the_tool():
    body = OpenAIChat(new_state(COPY), "llama3.1", "local").player_says("안녕")
    assert body["model"] == "llama3.1" and body["max_tokens"] == output_tokens(COPY)
    assert body["messages"][0]["role"] == "system"
    assert body["messages"][1] == {"role": "user", "content": "안녕"}
    assert [tool["function"]["name"] for tool in body["tools"]] == ["set_logic"]
    assert body["tools"][0]["function"]["parameters"]["required"] == ["lines"]


def test_openai_gets_the_new_token_field():
    body = OpenAIChat(new_state(COPY), "gpt-x", "openai").player_says("안녕")
    assert body["max_completion_tokens"] == output_tokens(COPY) and "max_tokens" not in body


def test_tool_calls_change_the_logic_and_only_the_final_reply_shows():
    state = new_state(COPY)
    session = OpenAIChat(state, "m", "local")
    session.player_says("00을 01에 복사해 줘")
    step = session.on_response(
        reply({"content": "note", "tool_calls": [call(["커서 00"])]}, "tool_calls")
    )
    assert step["say"] == []
    assert [line["text"] for line in state["logic"]] == ["커서 00"]
    sent = step["request"]["messages"]
    assert sent[2] == {"role": "assistant", "content": "note", "tool_calls": [call(["커서 00"])]}
    assert sent[3]["role"] == "tool" and sent[3]["tool_call_id"] == "c1"
    step = session.on_response(reply({"content": "적었어요."}))
    assert step == {"say": [("ai", "적었어요.")], "request": None}


def test_tool_calls_run_even_when_the_finish_reason_says_stop():
    state = new_state(COPY)
    session = OpenAIChat(state, "m", "local")
    session.player_says("적어 줘")
    step = session.on_response(reply({"content": None, "tool_calls": [call(["커서 00"])]}))
    assert step["request"] is not None and state["logic"]


@pytest.mark.parametrize("arguments", ["{not json", "[1, 2]", json.dumps({"lines": [1]})])
def test_bad_arguments_go_back_to_the_ai_as_an_error(arguments):
    state = new_state(COPY)
    session = OpenAIChat(state, "m", "local")
    session.player_says("적어 줘")
    bad = {
        "id": "c1",
        "type": "function",
        "function": {"name": "set_logic", "arguments": arguments},
    }
    step = session.on_response(reply({"content": None, "tool_calls": [bad]}, "tool_calls"))
    assert step["request"]["messages"][-1]["content"].startswith("Error: ")
    assert state["logic"] == []


def test_a_refusal_or_an_unreadable_expected_drops_the_turn():
    for answer in [reply({"content": None, "refusal": "no"}), {"error": "x"}]:
        session = OpenAIChat(new_state(COPY), "m", "local")
        session.player_says("적어 줘")
        step = session.on_response(answer)
        assert step["request"] is None and session.messages == []


def test_a_long_expected_is_marked_as_cut():
    session = OpenAIChat(new_state(COPY), "m", "local")
    session.player_says("적어 줘")
    step = session.on_response(reply({"content": "긴 답"}, "length"))
    assert ("system", "답이 길어 잘렸어요.") in step["say"]


def test_a_runaway_tool_loop_stops():
    session = OpenAIChat(new_state(COPY), "m", "local")
    session.player_says("계속해")
    looping = reply({"content": None, "tool_calls": [call([])]}, "tool_calls")
    for _ in range(MAX_TOOL_CALLS - 1):
        assert session.on_response(looping)["request"] is not None
    assert session.on_response(looping)["request"] is None


def test_an_empty_model_is_refused():
    with pytest.raises(ValueError):
        OpenAIChat(new_state(COPY), "  ", "local")
