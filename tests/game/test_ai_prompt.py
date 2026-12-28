import json
from pathlib import Path

import pytest

from aipygame import lang
from aipygame.ai_chat import PROVIDER
from aipygame.ai_prompt import (
    NO_LIMIT_TOKENS,
    TOOLS,
    cut_reply,
    manual,
    memory_notice,
    output_tokens,
    result_notice,
    system_prompt,
    use_tool,
)
from aipygame.memories import load_memories

MEMORIES = load_memories()
COPY = MEMORIES[0]
PROVIDERS_FILE = Path(__file__).parents[2] / "python" / "aipygame" / "providers.json"


def use(name, **arguments):
    """도구를 부르고 (오류인가, 글)을 돌려준다."""
    try:
        _, text = use_tool(COPY, name, arguments)
        return False, text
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
    assert text.endswith(lang.text("game.ai.how_to"))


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
    with pytest.raises(ValueError, match="8줄까지"):
        use_tool(COPY, "set_logic", {"lines": ["read"] * 9})
    use_tool(COPY, "set_logic", {"lines": ["read"] * 8})


def test_the_prompt_carries_only_the_commands_and_one_register():
    prompt = system_prompt(COPY)
    assert "00 to 07" in prompt and "one register, r0" in prompt
    assert "빼기" not in prompt
    assert '- "move address" (the player sees "이동"): Put the cursor on that cell.' in prompt
    assert "더하기" not in prompt and "There is no cursor until move" in prompt
    # 로직은 영어 id로 적고, 플레이어에게는 화면 이름으로 말한다.
    assert "use the name the player sees, not its id" in prompt
    # 메모리 이름, 할 일, 읽기 전용 칸, 목적지, 값은 AI에게 가지 않는다.
    assert COPY["title"] not in prompt and "Read-only" not in prompt
    assert "expected" not in prompt and "start values" not in prompt


def test_set_logic_gives_the_new_logic():
    logic, text = use_tool(COPY, "set_logic", {"lines": ["move 00", "read", "move 01", "write"]})
    assert text == "로직을 4줄로 바꿨어요."
    assert [line["text"] for line in logic] == ["move 00", "read", "move 01", "write"]
    assert use("set_logic", lines=[]) == (False, "로직을 0줄로 바꿨어요.")


@pytest.mark.parametrize(
    ("name", "arguments", "error"),
    [
        (
            "set_logic",
            {"lines": ["move 00", "날기"]},
            "2줄: 이 메모리에서 쓸 수 없는 명령이에요: 날기. 쓸 수 있는 명령: move, read, write",
        ),
        ("set_logic", {"lines": "move 00"}, "lines는 글줄의 목록이어야 해요."),
        ("set_logic", {"lines": [1]}, "lines는 글줄의 목록이어야 해요."),
        ("write_value", {}, "쓸 수 없는 도구예요: write_value"),
    ],
)
def test_bad_calls_are_refused(name, arguments, error):
    assert use(name, **arguments) == (True, error)


def test_the_result_notice_names_no_cell_value_or_reason():
    notice = result_notice()
    assert notice.startswith("[결과] 불일치예요.")
    assert "칸이" not in notice and "중단" not in notice and "기대값" not in notice
    other = result_notice(other_starts=True)
    assert other.startswith("[결과] 다른 시작값에서 불일치예요.")
    assert "칸이" not in other and "중단" not in other and "기대값" not in other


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


def test_the_prompt_asks_for_one_reply_in_the_players_language():
    prompt = system_prompt(COPY)
    assert "before or between tool calls" in prompt
    assert "same language as the player's latest message" in prompt
