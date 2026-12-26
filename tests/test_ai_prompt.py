import json
from pathlib import Path

import pytest

from aipygame.ai_prompt import (
    HOW_TO,
    MAX_TOOL_CALLS,
    NO_LIMIT_TOKENS,
    TOOL_ROOM_TOKENS,
    TOOLS,
    cut_reply,
    manual,
    memory_notice,
    output_tokens,
    result_notice,
    system_prompt,
    use_tool,
)
from aipygame.anthropic_chat import PROVIDER, AnthropicChat
from aipygame.cpu import new_state
from aipygame.memories import load_memories

MEMORIES = load_memories()
COPY = MEMORIES[0]
PROVIDERS_FILE = Path(__file__).parent.parent / "web" / "providers.json"


def use(state, name, **arguments):
    """도구를 부르고 (오류인가, 글)을 돌려준다."""
    try:
        return False, use_tool(state, name, arguments)
    except ValueError as err:
        return True, str(err)


def test_the_ai_has_one_tool_that_writes_the_logic():
    assert [tool["name"] for tool in TOOLS] == ["set_logic"]


def test_the_manual_lists_commands_tips_and_limits():
    text = manual(COPY)
    assert text.startswith("복사하기\n\n쓸 수 있는 명령")
    assert "00에 있는 값을" not in text
    assert "한 줄이 1스텝" in text and "- 이동 주소\n" in text and "- 쓰기\n" in text
    assert "새 명령 팁\n- 이동: 커서를 그 주소 칸에 둬요. 커서가 아직 없을 때도 써요." in text
    assert "제한: 메시지 3번, 메시지 하나 90바이트, AI 답 하나 150바이트" in text
    assert "/help" in text


def test_the_memory_notice_carries_the_number_the_intro_and_how_to_play():
    text = memory_notice(COPY)
    assert text.startswith("메모리 00\n\n기본 명령 셋")
    assert text.endswith(HOW_TO)


def test_a_memory_without_limits_says_so():
    assert "제한: 없음" in manual({**COPY, "limits": None})
    assert output_tokens({**COPY, "limits": None}) == NO_LIMIT_TOKENS
    assert "bytes" not in system_prompt({**COPY, "limits": None})


def test_the_prompt_tells_the_reply_byte_limit():
    assert "at most 150 bytes of UTF-8" in system_prompt(COPY)


def test_a_long_reply_is_cut_without_breaking_a_letter():
    assert cut_reply(COPY, "가" * 50) == ("가" * 50, False)
    shown, cut = cut_reply(COPY, "가" * 51)
    assert cut and shown == "가" * 50 + "…"
    shown, cut = cut_reply(COPY, "a" + "가" * 50)  # 151바이트: 150에서 자르면 글자가 깨진다
    assert cut and shown == "a" + "가" * 49 + "…"


def test_the_logic_cannot_be_longer_than_the_line_limit():
    state = new_state(COPY)
    with pytest.raises(ValueError, match="8줄까지"):
        use_tool(state, "set_logic", {"lines": ["읽기"] * 9})
    use_tool(state, "set_logic", {"lines": ["읽기"] * 8})


def test_a_cut_reply_is_told_to_the_ai_with_the_next_message():
    session = AnthropicChat(new_state(COPY))
    session.player_says("안녕")
    long = {"stop_reason": "end_turn", "content": [{"type": "text", "text": "가" * 60}]}
    step = session.on_response(long)
    assert step["say"] == [
        ("ai", "가" * 50 + "…"),
        ("system", "AI의 답이 150바이트를 넘어 잘렸어요."),
    ]
    # 받은 답은 고치지 않고 그대로 둔다.
    assert session.messages[-1]["content"][0]["text"] == "가" * 60
    body = session.player_says("다시")
    assert body["messages"][-1]["content"].startswith("[알림] 앞 답이 150바이트를 넘어 잘렸어요.")
    assert body["messages"][-1]["content"].endswith("\n\n다시")
    body = session.player_says("또")
    assert body["messages"][-1]["content"] == "또"


def test_the_prompt_carries_only_the_commands_and_one_register():
    prompt = system_prompt(COPY)
    assert "00 to 07" in prompt and "one register, r0" in prompt
    assert "빼기" not in prompt
    assert '- "이동 주소": 커서를 그 주소 칸에 둬요.' in prompt
    assert "더하기" not in prompt and "There is no cursor until 이동" in prompt
    # 메모리 이름, 할 일, 읽기 전용 칸, 목적지, 값은 AI에게 가지 않는다.
    assert COPY["title"] not in prompt and "Read-only" not in prompt
    assert "expected" not in prompt and "start values" not in prompt


def test_set_logic_replaces_the_logic():
    state = new_state(MEMORIES[0])
    result = use(state, "set_logic", lines=["이동 00", "읽기", "이동 01", "쓰기"])
    assert result == (False, "로직을 4줄로 바꿨어요.")
    assert [line["text"] for line in state["logic"]] == ["이동 00", "읽기", "이동 01", "쓰기"]
    assert use(state, "set_logic", lines=[]) == (False, "로직을 0줄로 바꿨어요.")
    assert state["logic"] == []


@pytest.mark.parametrize(
    ("name", "arguments", "error"),
    [
        (
            "set_logic",
            {"lines": ["이동 00", "날기"]},
            "2줄: 이 메모리에서 쓸 수 없는 명령이에요: 날기",
        ),
        ("set_logic", {"lines": "이동 00"}, "lines는 글줄의 목록이어야 해요."),
        ("set_logic", {"lines": [1]}, "lines는 글줄의 목록이어야 해요."),
        ("write_value", {}, "쓸 수 없는 도구예요: write_value"),
    ],
)
def test_bad_calls_are_refused_and_change_nothing(name, arguments, error):
    state = new_state(MEMORIES[0])
    use(state, "set_logic", lines=["이동 00"])
    before = state["logic"]
    assert use(state, name, **arguments) == (True, error)
    assert state["logic"] is before


def test_the_result_notice_names_no_cell_value_or_reason():
    notice = result_notice()
    assert notice.startswith("[결과] 불일치예요.")
    assert "칸이" not in notice and "중단" not in notice and "기대값" not in notice
    other = result_notice(other_starts=True)
    assert other.startswith("[결과] 다른 시작값에서 불일치예요.")
    assert "칸이" not in other and "중단" not in other and "기대값" not in other


def test_session_runs_tools_and_shows_only_the_final_reply():
    state = new_state(MEMORIES[0])
    session = AnthropicChat(state)
    body = session.player_says("00을 01에 복사해 줘")
    assert [tool["name"] for tool in body["tools"]] == ["set_logic"]
    assert body["max_tokens"] == 150 + TOOL_ROOM_TOKENS == output_tokens(MEMORIES[0])
    content = [
        {"type": "text", "text": "Working note."},
        {"type": "tool_use", "id": "t1", "name": "set_logic", "input": {"lines": ["이동 00"]}},
    ]
    step = session.on_response({"stop_reason": "tool_use", "content": content})
    assert step["say"] == []
    assert [line["text"] for line in state["logic"]] == ["이동 00"]
    done = {"stop_reason": "end_turn", "content": [{"type": "text", "text": "적었어요."}]}
    step = session.on_response(done)
    assert step["request"] is None and step["say"] == [("ai", "적었어요.")]


def test_session_stops_a_runaway_tool_loop():
    session = AnthropicChat(new_state(MEMORIES[0]))
    session.player_says("계속해")
    looping = {
        "stop_reason": "tool_use",
        "content": [{"type": "tool_use", "id": "t", "name": "set_logic", "input": {"lines": []}}],
    }
    for _ in range(MAX_TOOL_CALLS - 1):
        assert session.on_response(looping)["request"] is not None
    step = session.on_response(looping)
    assert step["request"] is None
    assert ("system", "한 차례에 도구를 너무 많이 불러서 멈췄어요.") in step["say"]


def test_the_provider_list_names_only_https_or_this_computer():
    providers = json.loads(PROVIDERS_FILE.read_text(encoding="utf-8"))
    assert providers[PROVIDER]["api_format"] == "anthropic"
    for name, about in providers.items():
        assert about["api_format"] in ("anthropic", "openai") and about["name"]
        assert not about["url"].endswith("/")
        if name == "local":
            assert about["connect"] == ["http://localhost:*", "http://127.0.0.1:*"]
            assert about["url"].startswith("http://127.0.0.1:{port}/")
        else:
            assert about["url"].startswith("https://")
            host = about["url"].split("/")[2]
            assert about["connect"] == ["https://" + host]


def test_the_ai_never_sees_the_note_or_the_solution():
    for memory in MEMORIES:
        assert "memo" not in memory and "solution" not in memory


def test_haiku_has_no_fallback():
    with_fallback = AnthropicChat(new_state(MEMORIES[0])).player_says("안녕")
    assert with_fallback["model"] == "claude-opus-5-5" and with_fallback["fallbacks"] == "default"
    haiku = AnthropicChat(new_state(MEMORIES[0]), model="claude-haiku-5-5")
    body = haiku.player_says("안녕")
    assert "fallbacks" not in body and "betas" not in body


def test_the_ai_gets_its_own_response_back_unchanged():
    session = AnthropicChat(new_state(MEMORIES[0]))
    session.player_says("적어 줘")
    content = [
        {"type": "thinking", "thinking": "", "signature": "abc"},
        {"type": "tool_use", "id": "t1", "name": "set_logic", "input": {"lines": []}},
    ]
    step = session.on_response({"stop_reason": "tool_use", "content": content})
    assert step["request"]["messages"][1] == {"role": "assistant", "content": content}
    assert step["request"]["messages"][2]["content"][0]["tool_use_id"] == "t1"


def test_a_refusal_drops_the_whole_turn():
    session = AnthropicChat(new_state(MEMORIES[0]))
    session.player_says("적어 줘")
    call = {"type": "tool_use", "id": "t1", "name": "set_logic", "input": {"lines": []}}
    session.on_response({"stop_reason": "tool_use", "content": [call]})
    step = session.on_response({"stop_reason": "refusal", "content": []})
    assert step["request"] is None
    assert step["say"] == [("system", "AI가 이 부탁을 거절했어요.")]
    assert session.messages == []


def test_the_prompt_asks_for_one_reply_in_the_players_language():
    prompt = system_prompt(COPY)
    assert "before or between tool calls" in prompt
    assert "same language as the player's latest message" in prompt
