"""칸 이름(라벨): 검사, AI 도구, 화면 값, 다시 하기."""

import pytest

from aipygame.ai_chat import AIChat
from aipygame.ai_formats import AnthropicWay
from aipygame.ai_prompt import use_tool
from aipygame.memories import load_memories
from aipygame.names import NAME_CHARS, names_text, read_names
from aipygame.play import Play

MEMORIES = load_memories()
WORD = next(memory for memory in MEMORIES if memory["id"] == 53)  # 16칸
TABLE = next(memory for memory in MEMORIES if memory["id"] == 39)  # 64칸


def label(name, start, count=1, kind="number"):
    return {"name": name, "start": start, "count": count, "kind": kind}


def refused(entries, memory=WORD):
    """읽기를 거절한 까닭. 거절하지 않았으면 None이다."""
    try:
        read_names(memory, entries)
    except ValueError as err:
        return str(err)
    return None


def test_a_name_covers_one_cell_or_an_array_from_its_start():
    names = read_names(WORD, [label("a", "00"), label("단어", "08", 6, "text")])
    assert names == [
        {"name": "a", "start": 0, "count": 1, "kind": "number"},
        {"name": "단어", "start": 8, "count": 6, "kind": "text"},
    ]


def test_names_next_to_each_other_do_not_overlap():
    assert refused([label("앞", "08", 4), label("뒤", "0C", 4)]) is None


def test_overlapping_names_are_refused_whole():
    text = refused([label("점수", "08", 4), label("a", "00"), label("끝", "0B", 2)])
    assert text == "'점수'와 '끝'의 칸이 겹쳐서 붙이지 않았어요."


def test_a_name_past_the_end_of_the_memory_is_refused():
    assert refused([label("끝", "0F")]) is None
    assert refused([label("넘침", "0F", 2)]) == "'넘침': 메모리 끝을 넘어서 붙이지 않았어요."
    assert refused([label("밖", "10")]) == "'밖': 메모리 끝을 넘어서 붙이지 않았어요."


def test_the_same_name_twice_is_refused():
    text = refused([label("점수", "00"), label("점수", "08")])
    assert text == "'점수'이라는 이름이 둘이에요. 이름은 하나에 하나만 붙여요."
    # 앞뒤 빈칸만 다른 이름도 같은 이름이다.
    assert refused([label("점수", "00"), label(" 점수 ", "08")]) is not None


@pytest.mark.parametrize("name", ["", "   ", "줄\n바꿈", "가" * (NAME_CHARS + 1)])
def test_an_empty_long_or_broken_name_is_refused(name):
    assert refused([label(name, "00")]) == f"이름은 줄바꿈 없이 1~{NAME_CHARS}자예요: '{name}'"


def test_a_long_name_up_to_the_limit_is_kept_trimmed():
    names = read_names(WORD, [label(" " + "가" * NAME_CHARS + " ", "00")])
    assert names[0]["name"] == "가" * NAME_CHARS


@pytest.mark.parametrize(
    ("entry", "reason"),
    [
        (label("a", "8"), "'a': 시작 주소는 00, 0A처럼 16진수 두 자리예요."),
        (label("a", "GG"), "'a': 시작 주소는 00, 0A처럼 16진수 두 자리예요."),
        (label("a", "00", 0), "'a': 칸 수는 1 이상의 정수예요."),
        (label("a", "00", True), "'a': 칸 수는 1 이상의 정수예요."),
        (label("a", "00", 1, "letter"), "'a': 종류는 number나 text예요."),
    ],
)
def test_a_wrong_start_count_or_kind_is_refused(entry, reason):
    assert refused([entry]) == reason


def test_a_name_with_missing_or_extra_keys_is_refused():
    assert refused([{"name": "a", "start": "00"}]) is not None
    assert refused([{**label("a", "00"), "color": "red"}]) is not None
    assert refused("a") is not None


def test_an_array_may_run_past_a_row_of_sixteen():
    # 줄바꿈: 64칸 메모리에서 0C부터 여덟 칸은 두 줄에 걸친다.
    assert refused([label("긴 배열", "0C", 8)], TABLE) is None


def test_the_ai_reads_back_every_name():
    assert names_text([]) == "이름을 모두 지웠어요."
    names = [label("점수", 8, 4), label("a", 0, 1, "text")]
    assert names_text(names) == "이름을 바꿨어요: 점수 08~0B number, a 00 text"


def test_set_names_changes_only_the_names():
    done, text = use_tool(WORD, "set_names", {"names": [label("a", "00")]})
    assert done == {"names": [label("a", 0)]}
    assert text == "이름을 바꿨어요: a 00 number"


def naming_call(entries):
    tool = {"type": "tool_use", "id": "t1", "name": "set_names", "input": {"names": entries}}
    return {"stop_reason": "tool_use", "content": [tool]}


def said(text):
    return {"stop_reason": "end_turn", "content": [{"type": "text", "text": text}]}


def test_a_refused_name_is_told_in_the_chat_and_changes_nothing():
    session = AIChat(WORD, AnthropicWay("claude-opus-5-5"))
    session.player_says("0F부터 두 칸은 점수라고 하자")
    step = session.on_response(naming_call([label("점수", "0F", 2)]))
    assert step["names"] is None and step["logic"] is None
    step = session.on_response(said("붙이지 못했어요."))
    assert step["say"][-1] == (
        "warning",
        "이름을 붙이지 못했어요. '점수': 메모리 끝을 넘어서 붙이지 않았어요.",
    )


def test_a_name_set_after_a_refusal_clears_the_warning():
    session = AIChat(WORD, AnthropicWay("claude-opus-5-5"))
    session.player_says("점수라고 하자")
    session.on_response(naming_call([label("점수", "0F", 2)]))
    step = session.on_response(naming_call([label("점수", "0E", 2)]))
    assert step["names"] == [label("점수", 14, 2)]
    step = session.on_response(said("붙였어요."))
    assert step["say"] == [("ai", "붙였어요.")]


def test_names_do_not_change_the_logic_or_the_verdict_and_a_new_play_clears_them():
    play = Play(WORD)
    play.set_names([label("단어", 8, 6, "text")])
    assert play.names and play.logic == [] and not play.matched
    play.new_play()
    assert play.names == []
