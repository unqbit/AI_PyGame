"""메모리 게임에서 AI가 읽는 것과 할 수 있는 것.

AI는 set_logic 도구로만 로직을 적고, 명령마다 rules의 검사를 거친다.
플레이어가 칸에 이름을 붙이자고 하면 set_names 도구로 라벨을 붙이고, names.py의 검사를 거친다.
규칙에 어긋나면 AI가 읽고 고칠 수 있는 오류로 거절한다.
AI는 명령과 레지스터 하나만 알고, 메모리의 이름, 칸 수, 값, 테스트, 목적지는 보지 못한다.

AI는 플레이어가 보는 설명서(manual.py)와 같은 명령 목록을 시스템 프롬프트에서 읽는다.
AI는 로직을 영어 id로 적고, 플레이어에게 말할 때는 화면에 보이는 이름("이동", "읽기")으로
말한다.
"""

from aipygame import lang, names, rules
from aipygame.memlang.language import COMMANDS, form_of
from aipygame.rules import earned_for

# AI가 한 차례에 도구를 끝없이 부르면 이만큼에서 멈춘다.
MAX_TOOL_CALLS = 16

# 답의 길이. 두 수를 함께 본다.
# REPLY_CHARS_ASKED는 시스템 프롬프트가 AI에게 지키라고 하는 글자 수다.
# REPLY_BYTES는 게임이 실제로 자르는 UTF-8 바이트 수다(한글 약 1000자). 끝없이 되풀이하는
# 답만 막는 안전 한도다. 일부러 요청한 길이의 두 배쯤으로 두어, AI가 조금 넘겨 써도
# "…"로 잘리지 않는다.
REPLY_CHARS_ASKED = 500
REPLY_BYTES = 3000
# AI 회사에 보내는 답 한 번의 토큰 상한. 생각, 도구 호출, 보이는 말을 모두 센다.
# 작은 모델이 생각에만 1000토큰 넘게 써서, 넉넉하지 않으면 답이 중간에 잘린다.
OUTPUT_TOKENS = 4096


def cut_reply(text: str) -> tuple[str, bool]:
    """AI의 말이 REPLY_BYTES를 넘으면 글자가 깨지지 않는 자리까지만 남기고 …을 붙인다.
    (남긴 글, 잘랐는가)를 돌려준다."""
    if rules.utf8_bytes(text) <= REPLY_BYTES:
        return text, False
    kept = text.encode("utf-8")[:REPLY_BYTES].decode("utf-8", errors="ignore")
    return kept.rstrip() + "…", True


def cut_notice() -> str:
    """답을 잘랐을 때 플레이어에게 보이는 알림."""
    return lang.text("game.ai.cut_notice", most=REPLY_BYTES)


def cut_note_for_ai() -> str:
    """답을 잘랐을 때 다음 플레이어 메시지 앞에 붙여 AI에게 알리는 글."""
    return lang.text("game.ai.cut_note", most=REPLY_BYTES, asked=REPLY_CHARS_ASKED) + "\n\n"


def commands_for_ai(memory: dict) -> str:
    """시스템 프롬프트에 넣을 명령 목록: 기본 명령 일곱과 얻은 명령의 꼴, 플레이어가 보는 이름,
    설명. 얻은 명령은 플래시 메모리의 명령이라고 붙인다."""
    lines = []
    for command in COMMANDS:
        shown = lang.text(f"commands.{command['id']}.name")
        lines.append(f'- "{form_of(command)}" (the player sees "{shown}"): {command["tip"]}')
    for command in earned_for(memory):
        shown = lang.text(f"commands.{command['id']}.name")
        lines.append(
            f'- "{form_of(command)}" (the player sees "{shown}", a flash memory command): '
            + command["tip"]
        )
    return "\n".join(lines)


def system_prompt(memory: dict) -> str:
    """AI가 이 메모리에서 대화할 때마다 먼저 읽는 지시문.

    AI는 컴파일러다. 아는 것은 주소를 쓰는 법(16진수와 그 예), 쓸 수 있는 명령(기본 명령 일곱과
    플래시 메모리의 명령), 이번 한 판의 대화뿐이다. 주소의 범위, 칸 수, 칸의 값과 그 범위,
    넘칠 때의 일, 할 일은 넣지 않는다. 푸는 방법은 플레이어가 대화로 말한다.
    """
    return f"""\
You are a compiler in a learning game. You turn the player's actions into logic
for a tiny machine with a cursor and one register, r0, only by calling set_logic.
Addresses are hexadecimal, like 00, 0A or 10.

Commands. Write each like its form, with an address for address and a number for count:
{commands_for_ai(memory)}

Rules:
1. Turn the actions the player says into commands, in the order they said them.
2. Do not add an action the player did not say. An action with an address includes
   moving there: "read 05" is move 05, then read.
3. If an action is not one of the commands you have, do not write logic.
   Say which words are not a command. Do not explain how to do it.
4. Reply briefly, with only what is needed, in under {REPLY_CHARS_ASKED} characters.
   Always reply in the language of the player's latest message, even if this prompt is English.
   Write plain text only, with no Markdown such as ** or #: the chat shows every character as is.
   Line breaks and numbered lines are fine.
- set_logic replaces the whole logic. Say it worked only if its result says so.
- Write no text before or between tool calls.
- When you talk about a command, use the name the player sees, not its id.

Names. The player may name cells, like "call 0C and the three cells after it score"
or "0A is the letter a". Naming is not an action, so rule 3 does not refuse it:
call set_names and leave the logic as it is.
- A name covers one cell or an array of cells in a row, from its start address.
  The first cell of an array is number 0: "score 2" is the start address plus 2.
- kind is "text" only when the player says the cells hold letters, a word or text.
  Otherwise it is "number".
- If the player gives no start address, choose one that no name uses yet, and say where.
- If the player gives no name, or a name that is already used, choose a short new one,
  and say it.
- set_names replaces every name, so send the names you keep too.
  Say it worked only if its result says so.
- Logic has addresses only: when the player uses a name, write its address."""


# set_logic이 받는 줄 목록의 모양 (JSON Schema)
LINES = {
    "type": "array",
    "items": {"type": "string", "description": 'One command, like "move 00".'},
    "description": "Every command, top to bottom. An empty list clears the logic.",
}

# set_names가 받는 라벨 목록의 모양 (JSON Schema)
NAMES = {
    "type": "array",
    "items": {
        "type": "object",
        "properties": {
            "name": {
                "type": "string",
                "description": f"What the player calls them, at most {names.NAME_CHARS} letters.",
            },
            "start": {"type": "string", "description": 'The first address, like "08".'},
            "count": {
                "type": "integer",
                "description": "How many cells in a row: 1 for one value, more for an array.",
            },
            "kind": {
                "type": "string",
                "enum": names.KINDS,
                "description": '"text" shows the values as letters, "number" as numbers.',
            },
        },
        "required": ["name", "start", "count", "kind"],
        "additionalProperties": False,
    },
    "description": "Every name, kept and new.",
}

# AI가 부를 수 있는 도구. Anthropic API가 받는 모양 그대로다.
TOOLS = [
    {
        "name": "set_logic",
        "description": (
            "Replace the whole logic with these commands. Use only the commands of this memory."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"lines": LINES},
            "required": ["lines"],
            "additionalProperties": False,
        },
        "strict": True,
    },
    {
        "name": "set_names",
        "description": (
            "Replace every name on the memory cells with these. Names only show on the screen: "
            "they do not change the logic. An empty list removes every name."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"names": NAMES},
            "required": ["names"],
            "additionalProperties": False,
        },
        "strict": True,
    },
]


def use_tool(memory: dict, name: str, arguments: dict) -> tuple[dict, str]:
    """AI가 부른 도구를 검사해 (바꿀 것, AI에게 돌려줄 결과 글)을 돌려준다. 거절은 ValueError다.
    바꿀 것은 set_logic이면 {"logic": 새 로직}, set_names면 {"names": 새 라벨 목록}이다."""
    if name == "set_names":
        labels = names.read_names(memory, arguments.get("names"))
        return {"names": labels}, names.names_text(labels)
    if name != "set_logic":
        raise ValueError(lang.text("game.ai.unknown_tool", name=name))
    lines = arguments.get("lines")
    if not isinstance(lines, list) or not all(isinstance(line, str) for line in lines):
        raise ValueError(lang.text("game.ai.bad_lines"))
    limits = memory["limits"]
    if len(lines) > limits["lines"]:
        raise ValueError(lang.text("game.ai.too_many_lines", most=limits["lines"]))
    logic = rules.parse_logic(memory, lines)
    return {"logic": logic}, lang.text("game.ai.logic_set", count=len(logic))


def result_notice(other_starts: bool = False, broke: bool = False) -> str:
    """판정이 불일치나 오류일 때 AI에게 보내는 알림. 틀린 칸, 기대값, 시작값,
    멈춘 까닭은 넣지 않는다. AI가 플레이어의 설명과 로직만 보고 이유를 짐작하게 한다.

    other_starts는 화면의 시작값에서는 맞았고 다른 시작값에서만 틀렸는가,
    broke는 실행이 끝까지 돌지 못하고 중간에 멈췄는가(오류)다.
    """
    if broke:
        first = lang.text("game.ai.result_error")
    elif other_starts:
        first = lang.text("game.ai.result_other")
    else:
        first = lang.text("game.ai.result_wrong")
    return first + "\n" + lang.text("game.ai.result_ask")
