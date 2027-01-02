import json

import pytest

from aipygame.ai_chat import AIChat, open_chat
from aipygame.ai_formats import AnthropicWay, OpenAIWay
from aipygame.ai_prompt import MAX_TOOL_CALLS, OUTPUT_TOKENS
from aipygame.memories import load_memories

COPY = load_memories()[0]


# 모델 정보(GET /v1/models/{id})에서 페이지가 옮겨 오는 것. 앞은 effort low와 대신 답할 모델이
# 있는 모델, 뒤는 둘 다 없는 모델이다.
FULL = {
    "effort": {"low": {"supported": True}, "high": {"supported": True}},
    "fallback_models": ["claude-opus-4-8"],
}
BARE = {"effort": {"low": {"supported": False}}, "fallback_models": []}


def anthropic(model="claude-opus-5-5", facts=FULL):
    return AIChat(COPY, AnthropicWay(model, facts))


def openai(model="m", provider="local"):
    return AIChat(COPY, OpenAIWay(model, provider))


# ---- Anthropic ----


def test_anthropic_runs_tools_and_shows_only_the_final_reply():
    session = anthropic()
    body = session.player_says("00을 01에 복사해 줘")
    assert [tool["name"] for tool in body["tools"]] == ["set_logic", "set_names"]
    assert body["max_tokens"] == OUTPUT_TOKENS == 4096
    content = [
        {"type": "text", "text": "Working note."},
        {"type": "tool_use", "id": "t1", "name": "set_logic", "input": {"lines": ["move 00"]}},
    ]
    step = session.on_response({"stop_reason": "tool_use", "content": content})
    assert step["say"] == []
    assert [line["text"] for line in step["logic"]] == ["move 00"]
    done = {"stop_reason": "end_turn", "content": [{"type": "text", "text": "적었어요."}]}
    step = session.on_response(done)
    assert step == {"say": [("ai", "적었어요.")], "request": None, "logic": None, "names": None}


def test_anthropic_gets_its_own_response_back_unchanged():
    session = anthropic()
    session.player_says("적어 줘")
    content = [
        {"type": "thinking", "thinking": "", "signature": "abc"},
        {"type": "tool_use", "id": "t1", "name": "set_logic", "input": {"lines": []}},
    ]
    step = session.on_response({"stop_reason": "tool_use", "content": content})
    assert step["request"]["messages"][1] == {"role": "assistant", "content": content}
    result = step["request"]["messages"][2]["content"][0]
    assert result["tool_use_id"] == "t1" and result["is_error"] is False


def test_anthropic_marks_a_refused_call_as_an_error():
    session = anthropic()
    session.player_says("적어 줘")
    call = {"type": "tool_use", "id": "t1", "name": "set_logic", "input": {"lines": ["날기"]}}
    step = session.on_response({"stop_reason": "tool_use", "content": [call]})
    result = step["request"]["messages"][-1]["content"][0]
    assert result["is_error"] is True and "날기" in result["content"]
    assert step["logic"] is None


def set_logic(count: int, id_: str = "t1") -> dict:
    """그 줄 수만큼 'read'를 적는 set_logic 답."""
    lines = ["read"] * count
    call = {"type": "tool_use", "id": id_, "name": "set_logic", "input": {"lines": lines}}
    return {"stop_reason": "tool_use", "content": [call]}


DONE = {"stop_reason": "end_turn", "content": [{"type": "text", "text": "적었어요."}]}
TOO_MANY = ("warning", "로직이 9줄이라 넣지 못했어요. 이 메모리는 8줄까지예요.")


def test_a_logic_too_long_to_set_is_told_in_red_when_the_answer_ends():
    session = anthropic()
    session.player_says("적어 줘")
    step = session.on_response(set_logic(9))
    assert step["logic"] is None and step["say"] == []
    assert session.on_response(DONE)["say"] == [("ai", "적었어요."), TOO_MANY]
    # 다음 차례에는 다시 알리지 않는다.
    session.player_says("고마워")
    assert session.on_response(DONE)["say"] == [("ai", "적었어요.")]


def test_a_logic_shortened_in_the_same_answer_is_not_told():
    session = anthropic()
    session.player_says("적어 줘")
    session.on_response(set_logic(9))
    step = session.on_response(set_logic(8, "t2"))
    assert len(step["logic"]) == 8
    assert session.on_response(DONE)["say"] == [("ai", "적었어요.")]


def test_other_refused_logic_is_not_told_as_too_long():
    session = anthropic()
    session.player_says("적어 줘")
    call = {"type": "tool_use", "id": "t1", "name": "set_logic", "input": {"lines": ["날기"]}}
    session.on_response({"stop_reason": "tool_use", "content": [call]})
    assert session.on_response(DONE)["say"] == [("ai", "적었어요.")]


def test_a_refusal_drops_the_whole_turn():
    session = anthropic()
    session.player_says("적어 줘")
    call = {"type": "tool_use", "id": "t1", "name": "set_logic", "input": {"lines": []}}
    session.on_response({"stop_reason": "tool_use", "content": [call]})
    step = session.on_response({"stop_reason": "refusal", "content": []})
    assert step["request"] is None
    assert step["say"] == [("system", "AI가 이 부탁을 거절했어요.")]
    assert session.messages == []


def test_effort_and_fallbacks_follow_what_the_model_list_says():
    body = anthropic().player_says("안녕")
    assert body["model"] == "claude-opus-5-5" and body["output_config"] == {"effort": "low"}
    assert body["fallbacks"] == "default" and body["betas"] == ["server-side-fallback-2026-07-01"]
    # 이름은 보지 않는다. 같은 이름이라도 목록이 받지 않는다고 하면 넣지 않는다.
    body = anthropic("claude-opus-5-5", BARE).player_says("안녕")
    assert not {"output_config", "fallbacks", "betas"} & body.keys()


def test_an_unknown_model_gets_the_plain_request():
    for facts in [None, {}, {"effort": None, "fallback_models": None}]:
        body = anthropic("claude-new-model", facts).player_says("안녕")
        assert body["model"] == "claude-new-model"
        assert not {"output_config", "fallbacks", "betas"} & body.keys()


def test_an_empty_anthropic_model_is_refused():
    for model in ["", "  ", "c" * 201]:
        with pytest.raises(ValueError):
            AnthropicWay(model)


def test_a_cut_reply_is_told_to_the_ai_with_the_next_message():
    session = anthropic()
    session.player_says("안녕")
    long = {"stop_reason": "end_turn", "content": [{"type": "text", "text": "가" * 1100}]}
    step = session.on_response(long)
    assert step["say"] == [
        ("ai", "가" * 1000 + "…"),
        ("system", "AI의 답이 3000 byte를 넘어 잘렸어요."),
    ]
    # 받은 답은 고치지 않고 그대로 둔다.
    assert session.messages[-1]["content"][0]["text"] == "가" * 1100
    body = session.player_says("다시")
    note = "[알림] 앞 답이 3000바이트를 넘어 잘렸어요. 답은 500자 안으로 짧게 해 주세요."
    assert body["messages"][-1]["content"].startswith(note)
    assert body["messages"][-1]["content"].endswith("\n\n다시")
    body = session.player_says("또")
    assert body["messages"][-1]["content"] == "또"


# ---- OpenAI 호환 ----


def call(lines, call_id="c1"):
    arguments = json.dumps({"lines": lines}, ensure_ascii=False)
    return {
        "id": call_id,
        "type": "function",
        "function": {"name": "set_logic", "arguments": arguments},
    }


def reply(message, finish="stop"):
    return {"choices": [{"message": {"role": "assistant", **message}, "finish_reason": finish}]}


def test_the_openai_request_has_the_system_prompt_and_the_tool():
    body = openai("llama3.1").player_says("안녕")
    assert body["model"] == "llama3.1" and body["max_tokens"] == OUTPUT_TOKENS
    assert body["messages"][0]["role"] == "system"
    assert body["messages"][1] == {"role": "user", "content": "안녕"}
    assert [tool["function"]["name"] for tool in body["tools"]] == ["set_logic", "set_names"]
    assert body["tools"][0]["function"]["parameters"]["required"] == ["lines"]


def test_openai_gets_the_new_token_field():
    body = openai("gpt-x", "openai").player_says("안녕")
    assert body["max_completion_tokens"] == OUTPUT_TOKENS and "max_tokens" not in body


def test_openai_tool_calls_change_the_logic_and_only_the_final_reply_shows():
    session = openai()
    session.player_says("00을 01에 복사해 줘")
    step = session.on_response(
        reply({"content": "note", "tool_calls": [call(["move 00"])]}, "tool_calls")
    )
    assert step["say"] == []
    assert [line["text"] for line in step["logic"]] == ["move 00"]
    sent = step["request"]["messages"]
    assert sent[2] == {"role": "assistant", "content": "note", "tool_calls": [call(["move 00"])]}
    assert sent[3]["role"] == "tool" and sent[3]["tool_call_id"] == "c1"
    step = session.on_response(reply({"content": "적었어요."}))
    assert step == {"say": [("ai", "적었어요.")], "request": None, "logic": None, "names": None}


def test_tool_calls_run_even_when_the_finish_reason_says_stop():
    session = openai()
    session.player_says("적어 줘")
    step = session.on_response(reply({"content": None, "tool_calls": [call(["move 00"])]}))
    assert step["request"] is not None and step["logic"]


@pytest.mark.parametrize("arguments", ["{not json", "[1, 2]", json.dumps({"lines": [1]})])
def test_bad_arguments_go_back_to_the_ai_as_an_error(arguments):
    session = openai()
    session.player_says("적어 줘")
    bad = {
        "id": "c1",
        "type": "function",
        "function": {"name": "set_logic", "arguments": arguments},
    }
    step = session.on_response(reply({"content": None, "tool_calls": [bad]}, "tool_calls"))
    assert step["request"]["messages"][-1]["content"].startswith("Error: ")
    assert step["logic"] is None


def test_a_refusal_or_an_unreadable_answer_drops_the_turn():
    for answer in [reply({"content": None, "refusal": "no"}), {"error": "x"}]:
        session = openai()
        session.player_says("적어 줘")
        step = session.on_response(answer)
        assert step["request"] is None and session.messages == []


def test_a_long_answer_is_marked_as_cut():
    session = openai()
    session.player_says("적어 줘")
    step = session.on_response(reply({"content": "긴 답"}, "length"))
    assert ("system", "답이 길어 잘렸어요.") in step["say"]


def test_an_empty_model_is_refused():
    with pytest.raises(ValueError):
        OpenAIWay("  ", "local")


# ---- 둘 다 ----


def anthropic_loop():
    block = {"type": "tool_use", "id": "t", "name": "set_logic", "input": {"lines": []}}
    return {"stop_reason": "tool_use", "content": [block]}


def openai_loop():
    return reply({"content": None, "tool_calls": [call([])]}, "tool_calls")


@pytest.mark.parametrize(
    ("session", "looping"), [(anthropic, anthropic_loop), (openai, openai_loop)]
)
def test_a_runaway_tool_loop_stops(session, looping):
    chat = session()
    chat.player_says("계속해")
    for _ in range(MAX_TOOL_CALLS - 1):
        assert chat.on_response(looping())["request"] is not None
    step = chat.on_response(looping())
    assert step["request"] is None
    assert ("system", "한 차례에 도구를 너무 많이 불러서 멈췄어요.") in step["say"]


def test_open_chat_picks_the_way_by_the_api_format():
    opus = open_chat(COPY, {"provider": "anthropic", "model": "claude-opus-5-5", "facts": FULL})
    assert isinstance(opus.way, AnthropicWay) and opus.way.takes_fallbacks()
    # 예전에 골라 기억한 모델은 정보 없이 와도 열린다.
    old = open_chat(COPY, {"provider": "anthropic", "api_format": "anthropic", "model": "claude-x"})
    assert isinstance(old.way, AnthropicWay) and not old.way.takes_low_effort()
    local = open_chat(COPY, {"provider": "local", "api_format": "openai", "model": "llama3.1"})
    assert isinstance(local.way, OpenAIWay) and local.way.provider == "local"
