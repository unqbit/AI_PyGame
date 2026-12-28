"""메모리 게임에서 AI가 읽는 것과 할 수 있는 것.

AI는 set_logic 도구로만 로직을 적고, 명령마다 rules의 검사를 거친다.
규칙에 어긋나면 AI가 읽고 고칠 수 있는 오류로 거절한다.
AI는 명령과 레지스터 하나만 알고, 메모리의 이름, 값, 테스트, 목적지는 보지 못한다.

설명서는 메모리와 명령 목록(commands.json), 화면의 한국어(korean.py)로 만든다. 플레이어는
이것을 AI의 첫 메시지로 보고, AI는 같은 명령 목록을 시스템 프롬프트에서 읽는다. AI는 로직을
영어 id로 적고, 플레이어에게 말할 때는 화면에 보이는 이름("이동", "읽기")으로 말한다.
설명서는 화면 이름으로 쓴다.
"""

from aipygame import rules
from aipygame.korean import KO
from aipygame.memlang.language import form_of
from aipygame.memlang.parse import hex_address
from aipygame.memories import BIGGEST_VALUE
from aipygame.rules import commands_for, new_commands

HELP = "/help"  # 이 메시지는 AI에게 가지 않고 설명서를 다시 보여 준다
# 대화 맨 위 알림의 하는 법. 모든 메모리에 같다.
HOW_TO = "하는 법: AI에게 어떻게 풀지 말해 주세요. AI가 로직을 적으면 ▶로 한 스텝씩 실행해 봐요."

# AI가 한 차례에 도구를 끝없이 부르면 이만큼에서 멈춘다.
MAX_TOOL_CALLS = 16
# 두 대화 파일이 대화창에 같은 말로 알리는 것
TOO_MANY_TOOLS = "한 차례에 도구를 너무 많이 불러서 멈췄어요."
REFUSED = "AI가 이 부탁을 거절했어요."
CUT_BY_COMPANY = "답이 길어 잘렸어요."
# AI 회사는 답을 토큰으로만 자른다. 요청마다 보이는 말의 바이트 상한에 이만큼을 더해
# 토큰 상한으로 보낸다. 도구 호출과 생각에 쓰는 몫이다. 토큰 하나는 1바이트 이상이라
# 보이는 말이 바이트 상한보다 먼저 잘리지 않는다.
TOOL_ROOM_TOKENS = 512
# 제한이 없는 메모리의 토큰 상한
NO_LIMIT_TOKENS = 1024


def limits_text(memory: dict) -> str:
    limits = memory["limits"]
    if limits is None:
        return "제한: 없음"
    return (
        f"제한: 메시지 {limits['messages']}번, 메시지 하나 {limits['message_bytes']}바이트, "
        f"AI 답 하나 {limits['reply_bytes']}바이트"
    )


def output_tokens(memory: dict) -> int:
    """AI 회사에 보낼 답 한 번의 토큰 상한."""
    limits = memory["limits"]
    if limits is None:
        return NO_LIMIT_TOKENS
    return limits["reply_bytes"] + TOOL_ROOM_TOKENS


def cut_reply(memory: dict, text: str) -> tuple[str, bool]:
    """AI의 말이 바이트 상한을 넘으면 글자가 깨지지 않는 자리까지만 남기고 …을 붙인다.
    (남긴 글, 잘랐는가)를 돌려준다."""
    limits = memory["limits"]
    if limits is None or rules.utf8_bytes(text) <= limits["reply_bytes"]:
        return text, False
    kept = text.encode("utf-8")[: limits["reply_bytes"]].decode("utf-8", errors="ignore")
    return kept.rstrip() + "…", True


def cut_notice(memory: dict) -> str:
    """답을 잘랐을 때 플레이어에게 보이는 알림."""
    return f"AI의 답이 {memory['limits']['reply_bytes']}바이트를 넘어 잘렸어요."


def cut_note_for_ai(memory: dict) -> str:
    """답을 잘랐을 때 다음 플레이어 메시지 앞에 붙여 AI에게 알리는 글."""
    most = memory["limits"]["reply_bytes"]
    return (
        f"[알림] 앞 답이 {most}바이트를 넘어 잘렸어요. 답은 {most}바이트 안으로 짧게 해 주세요.\n\n"
    )


def reply_rule(memory: dict) -> str:
    """시스템 프롬프트의 답 길이 규칙."""
    limits = memory["limits"]
    if limits is None:
        return "When you are done, reply once, in one or two short sentences."
    return (
        "When you are done, reply once, in one or two short sentences, "
        f"at most {limits['reply_bytes']} bytes of UTF-8 (a Korean letter is 3 bytes). "
        "The game cuts anything longer."
    )


def manual(memory: dict) -> str:
    """설명서: 메모리 이름, 쓸 수 있는 명령, 새 명령의 팁, 제한. 번호는 memory_notice에 있다."""
    lines = [
        memory["title"],
        "",
        "쓸 수 있는 명령 (로직 한 줄에 하나, 한 줄이 1스텝)",
    ]
    for command in commands_for(memory):
        lines.append(f"- {KO[command['id']]['line']}")
    tips = new_commands(memory)
    if tips:
        lines.append("")
        lines.append("새 명령 팁")
        for command in tips:
            words = KO[command["id"]]
            lines.append(f"- {words['name']}: {words['tip']}")
    lines.append("")
    lines.append(limits_text(memory))
    lines.append(f"{HELP}를 보내면 이 설명서를 다시 보여 줘요.")
    return "\n".join(lines)


def memory_notice(memory: dict) -> str:
    """대화 맨 위에 게임이 넣는 알림: 메모리 번호, 플레이어에게 하는 메모, 하는 법.
    AI가 쓴 글이 아니다."""
    return f"메모리 {hex_address(memory['number'])}\n\n{memory['intro']}\n\n{HOW_TO}"


def commands_for_ai(memory: dict) -> str:
    """시스템 프롬프트에 넣을 명령 목록: 로직에 쓰는 꼴, 플레이어가 보는 이름, 설명."""
    lines = []
    for command in commands_for(memory):
        shown = KO[command["id"]]["name"]
        lines.append(f'- "{form_of(command)}" (the player sees "{shown}"): {command["tip"]}')
    return "\n".join(lines)


def system_prompt(memory: dict) -> str:
    """AI가 이 메모리에서 대화할 때마다 먼저 읽는 지시문.

    AI는 명령과 레지스터 하나만 안다. 메모리 이름, 할 일, 칸 값, 읽기 전용 칸,
    목적지 칸은 넣지 않는다. 할 일은 플레이어가 대화로 말한다.
    """
    last = hex_address(memory["size"] - 1)
    top = BIGGEST_VALUE
    return f"""\
You turn the player's words into logic for a tiny memory machine in a learning game,
only by calling set_logic. The machine has a cursor and one register, r0.
Addresses are 2-digit hexadecimal, 00 to {last}. Each cell holds one byte, 0 to {top}.

The logic is a list of commands, one per line. Write each command exactly like
its form below, with a real 2-digit hex address in place of address
and a decimal number in place of count:
{commands_for_ai(memory)}
There is no cursor until move puts it on a cell. read copies the cell under
the cursor into r0, and write copies r0 into that cell.
Values wrap like a real byte: above {top} they start again from 0.
The player sees the commands by those names, like "이동 00" for move 00.

You do not know the cell values or what the player has to make. The player tells you.
The player presses 재생 to run the logic.

Rules:
- Write or change the logic only when the player asks for it. Otherwise just talk.
- Write only what the player describes. Do not guess values or goals.
- set_logic replaces the whole logic. Only say it worked if its result says so.
- Do not write any text before or between tool calls. Call the tools first.
- When you talk to the player about a command, use the name the player sees, not its id.
- {reply_rule(memory)}
- Always reply in the same language as the player's latest message."""


# set_logic이 받는 줄 목록의 모양 (JSON Schema)
LINES = {
    "type": "array",
    "items": {"type": "string", "description": 'One command, like "move 00".'},
    "description": "Every command, top to bottom. An empty list clears the logic.",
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
    }
]


def use_tool(memory: dict, name: str, arguments: dict) -> tuple[list[dict], str]:
    """AI가 부른 도구를 검사해 (새 로직, AI에게 돌려줄 결과 글)을 돌려준다. 거절은 ValueError다."""
    if name != "set_logic":
        raise ValueError(f"쓸 수 없는 도구예요: {name}")
    lines = arguments.get("lines")
    if not isinstance(lines, list) or not all(isinstance(line, str) for line in lines):
        raise ValueError("lines는 글줄의 목록이어야 해요.")
    limits = memory["limits"]
    if limits is not None and len(lines) > limits["lines"]:
        raise ValueError(f"로직은 {limits['lines']}줄까지 적을 수 있어요.")
    logic = rules.parse_logic(memory, lines)
    return logic, f"로직을 {len(logic)}줄로 바꿨어요."


def result_notice(other_starts: bool = False) -> str:
    """판정이 불일치일 때 AI에게 보내는 알림. 틀린 칸, 기대값, 시작값,
    멈춘 까닭은 넣지 않는다. AI가 플레이어의 설명과 로직만 보고 이유를 짐작하게 한다.

    other_starts는 화면의 시작값에서는 맞았고 다른 시작값에서만 틀렸는가다.
    """
    if other_starts:
        first = (
            "[결과] 다른 시작값에서 불일치예요. "
            "화면의 값에서는 맞았지만 다른 값으로 돌리면 맞지 않았어요.\n"
        )
    else:
        first = "[결과] 불일치예요. 로직을 끝까지 돌린 결과가 맞지 않았어요.\n"
    return (
        first
        + "플레이어의 설명과 로직을 견주어 어디가 다를지 짧게 말해 주세요. 로직은 고치지 마세요."
    )
