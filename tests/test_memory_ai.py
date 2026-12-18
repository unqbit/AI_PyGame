import json
from pathlib import Path

import pytest

from aipygame.ai_chat import MAX_ROUNDS, PROVIDER, REPLY_TOKENS, AIChat
from aipygame.memory_ai import TOOLS, failure_report, manual, system_prompt, use_tool
from aipygame.memory_maps import load_maps
from aipygame.memory_rules import judge, new_play, parse_logic

MAPS = load_maps()
COPY = MAPS[0]
AI_HOSTS = Path(__file__).parent.parent / "web" / "ai-hosts.json"


def use(play, name, **arguments):
    """도구를 부르고 (오류인가, 글)을 돌려준다."""
    try:
        return False, use_tool(play, name, arguments)
    except ValueError as err:
        return True, str(err)


def test_the_ai_has_one_tool_that_writes_the_logic():
    assert [tool["name"] for tool in TOOLS] == ["set_logic"]


def test_the_manual_lists_features_tips_and_limits():
    text = manual(COPY)
    assert text.startswith("단계 00 · 복사하기\n\n쓸 수 있는 기능")
    assert "00에 있는 값을" not in text
    assert "- 커서 주소 (1스텝)" in text and "- 쓰기 (1스텝)" in text
    assert "새 기능 팁\n- 커서: 커서를 그 주소 칸에 불러요. 예: 커서 00" in text
    assert "제한: 메시지 3번, 메시지당 40토큰" in text
    assert "/help" in text


def test_a_map_without_limits_says_so():
    assert "제한: 없음" in manual({**COPY, "limits": None})


def test_the_prompt_carries_the_map_and_its_features():
    prompt = system_prompt(COPY)
    assert "00에 있는 값을 01에도 똑같이 만들어라" in prompt
    assert "addresses 00 to 07" in prompt and "Read-only cells: 00." in prompt
    assert '- "이동 주소" (1 step): 커서를 그 주소 칸으로 옮겨요. 예: 이동 01' in prompt


def test_set_logic_replaces_the_logic():
    play = new_play(MAPS[0])
    result = use(play, "set_logic", lines=["커서 00", "읽기", "이동 01", "쓰기"])
    assert result == (False, "로직을 4줄로 바꿨어요. 모두 4스텝이에요.")
    assert [line["text"] for line in play["logic"]] == ["커서 00", "읽기", "이동 01", "쓰기"]
    assert use(play, "set_logic", lines=[]) == (False, "로직을 0줄로 바꿨어요. 모두 0스텝이에요.")
    assert play["logic"] == []


@pytest.mark.parametrize(
    ("name", "arguments", "error"),
    [
        (
            "set_logic",
            {"lines": ["커서 00", "날기"]},
            "2줄: 이 단계에서 쓸 수 없는 기능이에요: 날기",
        ),
        ("set_logic", {"lines": "커서 00"}, "lines는 글줄의 목록이어야 해요."),
        ("set_logic", {"lines": [1]}, "lines는 글줄의 목록이어야 해요."),
        ("write_value", {}, "쓸 수 없는 도구예요: write_value"),
    ],
)
def test_bad_calls_are_refused_and_change_nothing(name, arguments, error):
    play = new_play(MAPS[0])
    use(play, "set_logic", lines=["커서 00"])
    before = play["logic"]
    assert use(play, name, **arguments) == (True, error)
    assert play["logic"] is before


def test_the_failure_report_names_each_wrong_cell():
    result = judge(
        COPY, parse_logic(COPY, ["커서 00", "읽기", "이동 02", "쓰기"]), COPY["tests"][0]
    )
    assert failure_report(COPY, result) == (
        "[결과] 결과 줄이 목표 줄과 달라요.\n"
        "01 칸이 3이어야 하는데 0이에요.\n"
        "왜 틀렸는지 플레이어에게 짧게 설명해 주세요. 로직은 고치지 마세요."
    )


def test_the_failure_report_names_the_line_that_stopped():
    result = judge(COPY, parse_logic(COPY, ["커서 00", "읽기", "쓰기"]), COPY["tests"][0])
    assert (
        failure_report(COPY, result).splitlines()[1]
        == "3줄에서 실행이 멈췄어요: 쓰기 금지 칸이에요."
    )


def test_session_runs_tools_and_shows_only_the_final_reply():
    play = new_play(MAPS[0])
    session = AIChat(play)
    body = session.player_says("00을 01에 복사해 줘")
    assert [tool["name"] for tool in body["tools"]] == ["set_logic"]
    assert body["max_tokens"] == REPLY_TOKENS
    content = [
        {"type": "text", "text": "Working note."},
        {"type": "tool_use", "id": "t1", "name": "set_logic", "input": {"lines": ["커서 00"]}},
    ]
    step = session.on_response({"stop_reason": "tool_use", "content": content})
    assert step["say"] == []
    assert [line["text"] for line in play["logic"]] == ["커서 00"]
    done = {"stop_reason": "end_turn", "content": [{"type": "text", "text": "적었어요."}]}
    step = session.on_response(done)
    assert step["request"] is None and step["say"] == [("ai", "적었어요.")]


def test_session_stops_a_runaway_tool_loop():
    session = AIChat(new_play(MAPS[0]))
    session.player_says("계속해")
    looping = {
        "stop_reason": "tool_use",
        "content": [{"type": "tool_use", "id": "t", "name": "set_logic", "input": {"lines": []}}],
    }
    for _ in range(MAX_ROUNDS - 1):
        assert session.on_response(looping)["request"] is not None
    step = session.on_response(looping)
    assert step["request"] is None
    assert ("system", "한 차례에 도구를 너무 많이 불러서 멈췄어요.") in step["say"]


def test_the_provider_list_names_only_https_or_this_computer():
    providers = json.loads(AI_HOSTS.read_text(encoding="utf-8"))
    assert providers[PROVIDER]["style"] == "anthropic"
    for name, about in providers.items():
        assert about["style"] in ("anthropic", "openai") and about["name"]
        assert not about["url"].endswith("/")
        if name == "local":
            assert about["connect"] == ["http://localhost:*", "http://127.0.0.1:*"]
            assert about["url"].startswith("http://127.0.0.1:{port}/")
        else:
            assert about["url"].startswith("https://")
            host = about["url"].split("/")[2]
            assert about["connect"] == ["https://" + host]


def test_the_ai_never_sees_the_note_or_the_solution():
    for the_map in MAPS:
        assert "설명" not in the_map and "solution" not in the_map


def test_haiku_has_no_fallback():
    with_fallback = AIChat(new_play(MAPS[0])).player_says("안녕")
    assert with_fallback["model"] == "claude-opus-5-5" and with_fallback["fallbacks"] == "default"
    haiku = AIChat(new_play(MAPS[0]), model="claude-haiku-5-5")
    body = haiku.player_says("안녕")
    assert "fallbacks" not in body and "betas" not in body


def test_the_ai_gets_its_own_response_back_unchanged():
    session = AIChat(new_play(MAPS[0]))
    session.player_says("적어 줘")
    content = [
        {"type": "thinking", "thinking": "", "signature": "abc"},
        {"type": "tool_use", "id": "t1", "name": "set_logic", "input": {"lines": []}},
    ]
    step = session.on_response({"stop_reason": "tool_use", "content": content})
    assert step["request"]["messages"][1] == {"role": "assistant", "content": content}
    assert step["request"]["messages"][2]["content"][0]["tool_use_id"] == "t1"


def test_a_refusal_drops_the_whole_turn():
    session = AIChat(new_play(MAPS[0]))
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
