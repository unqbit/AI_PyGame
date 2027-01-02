import json
from pathlib import Path

import pytest

from aipygame import lang
from aipygame.ai_prompt import (
    REPLY_BYTES,
    REPLY_CHARS_ASKED,
    TOOLS,
    cut_reply,
    result_notice,
    system_prompt,
    use_tool,
)
from aipygame.memlang.language import COMMANDS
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


def test_the_ai_has_a_tool_for_the_logic_and_one_for_the_cell_names():
    assert [tool["name"] for tool in TOOLS] == ["set_logic", "set_names"]


def test_naming_cells_is_not_refused_as_an_action_and_keeps_the_logic():
    prompt = system_prompt(COPY)
    # 컴파일러 규칙 넷은 그대로이고, 이름 붙이기는 그 밖에서 따로 말한다.
    assert prompt.count("\n1. ") == 1 and "\n4. " in prompt and "\n5. " not in prompt
    assert "Naming is not an action, so rule 3 does not refuse it" in prompt
    assert "call set_names and leave the logic as it is" in prompt
    assert '"score 2" is the start address plus 2' in prompt
    assert "Logic has addresses only" in prompt
    # 칸 수는 여전히 AI에게 가지 않는다.
    assert str(COPY["size"]) + " cells" not in prompt


def test_the_prompt_asks_for_a_length_well_under_the_cut():
    prompt = system_prompt(COPY)
    assert f"in under {REPLY_CHARS_ASKED} characters" in prompt
    assert "bytes" not in prompt
    # 한글 한 글자는 3바이트다. 요청한 길이를 조금 넘겨도 잘리지 않는다.
    assert REPLY_CHARS_ASKED * 3 * 2 == REPLY_BYTES


def test_a_long_reply_is_cut_without_breaking_a_letter():
    assert cut_reply("가" * 1000) == ("가" * 1000, False)
    shown, cut = cut_reply("가" * 1001)
    assert cut and shown == "가" * 1000 + "…"
    shown, cut = cut_reply("a" + "가" * 1000)  # 3001바이트: 3000에서 자르면 글자가 깨진다
    assert cut and shown == "a" + "가" * 999 + "…"


def test_the_logic_cannot_be_longer_than_the_line_limit():
    with pytest.raises(ValueError, match="8줄까지"):
        use_tool(COPY, "set_logic", {"lines": ["read"] * 9})
    use_tool(COPY, "set_logic", {"lines": ["read"] * 8})


def test_the_prompt_carries_only_the_commands_and_one_register():
    prompt = system_prompt(COPY)
    # AI는 컴파일러다. 주소는 16진수로 쓰는 법과 예만 알고, 범위와 칸 수는 모른다.
    assert "You are a compiler" in prompt and "one register, r0" in prompt
    assert "Addresses are hexadecimal, like 00, 0A or 10." in prompt
    assert "00 to FF" not in prompt and "00 to 01" not in prompt
    # 한 칸의 크기, 값의 범위, 넘칠 때의 일은 AI에게 가지 않는다.
    assert "255" not in prompt and "byte, 0" not in prompt and "wrap" not in prompt
    assert "starts again from 0" not in prompt and "carry" not in prompt
    assert COPY["task"] not in prompt
    assert "빼기" not in prompt
    assert '- "move address" (the player sees "이동"): Put the cursor on that cell.' in prompt
    # 기본 명령 일곱은 1-1부터 늘 모두 나온다.
    for command in COMMANDS:
        shown = lang.text("commands." + command["id"] + ".name")
        assert '(the player sees "' + shown + '")' in prompt
    # 로직은 영어 id로 적고, 플레이어에게는 화면 이름으로 말한다.
    assert "use the name the player sees, not its id" in prompt
    # 메모리 이름, 할 일, 읽기 전용 칸, 목적지, 값은 AI에게 가지 않는다.
    assert COPY["title"] not in prompt and "Read-only" not in prompt
    assert "expected" not in prompt and "start values" not in prompt


def test_the_ai_writes_only_the_actions_the_player_said():
    prompt = system_prompt(COPY)
    # 플레이어가 말한 행동을 그 차례대로 명령으로 바꾼다.
    assert "Turn the actions the player says into commands, in the order they said them." in prompt
    # 말하지 않은 행동은 더하지 않는다. 주소가 있는 행동은 그곳으로 가는 것까지다.
    assert "Do not add an action the player did not say." in prompt
    assert '"read 05" is move 05, then read.' in prompt
    # 쓸 수 있는 명령이 아닌 행동이 있으면 로직을 적지 않고, 어느 말인지만 알린다.
    assert "If an action is not one of the commands you have, do not write logic." in prompt
    assert "Say which words are not a command. Do not explain how to do it." in prompt
    # 규칙의 예는 1-1의 주소와 답을 흘리지 않는다.
    rules = prompt.split("Rules:")[1].replace(str(REPLY_CHARS_ASKED), "")  # 답 길이의 500은 뺀다
    assert "00" not in rules and "01" not in rules and "copy" not in rules


def test_set_logic_gives_the_new_logic():
    done, text = use_tool(COPY, "set_logic", {"lines": ["move 00", "read", "move 01", "write"]})
    assert text == "로직을 4줄로 바꿨어요."
    assert list(done) == ["logic"]
    assert [line["text"] for line in done["logic"]] == ["move 00", "read", "move 01", "write"]
    assert use("set_logic", lines=[]) == (False, "로직을 0줄로 바꿨어요.")


@pytest.mark.parametrize(
    ("name", "arguments", "error"),
    [
        (
            "set_logic",
            {"lines": ["move 00", "날기"]},
            "2줄: 이 메모리에서 쓸 수 없는 명령이에요: 날기. "
            "쓸 수 있는 명령: move, read, write, add, skip, back, follow",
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
    # 오류도 멈춘 까닭(없는 주소, 빗금 칸 등)은 넣지 않는다.
    broke = result_notice(broke=True)
    assert broke.startswith("[결과] 오류예요.")
    assert "주소" not in broke and "빗금" not in broke and "커서" not in broke


def test_the_provider_list_names_only_https_or_this_computer():
    providers = json.loads(PROVIDERS_FILE.read_text(encoding="utf-8"))
    assert providers["anthropic"]["api_format"] == "anthropic"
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
    assert "Write no text before or between tool calls." in prompt
    assert "Always reply in the language of the player's latest message" in prompt
    # 대화창은 글자를 그대로 보이므로 꾸밈 기호 없이 쓰게 한다.
    assert "Write plain text only, with no Markdown" in prompt
