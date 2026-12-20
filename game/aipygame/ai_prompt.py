"""메모리 게임에서 AI가 읽는 것과 할 수 있는 것.

AI는 set_logic 도구로만 로직을 적고, 명령마다 cpu의 검사를 거친다.
규칙에 어긋나면 AI가 읽고 고칠 수 있는 오류로 거절한다.
AI는 명령과 레지스터 하나만 알고, 메모리의 이름, 값, 테스트, 목적지는 보지 못한다.

설명서는 메모리와 commands.json으로 만든다. 플레이어는 이것을 AI의 첫 메시지로 보고,
AI는 같은 명령 목록을 시스템 프롬프트에서 읽는다.
"""

from aipygame import cpu
from aipygame.cpu import commands_for, hex_address, new_commands

HELP = "/help"  # 이 메시지는 AI에게 가지 않고 설명서를 다시 보여 준다
# 대화 맨 위 알림의 하는 법. 모든 메모리에 같다.
HOW_TO = "하는 법: AI에게 어떻게 풀지 말해 주세요. AI가 로직을 적으면 ▶로 한 스텝씩 실행해 봐요."

# AI가 한 차례에 도구를 끝없이 부르면 이만큼에서 멈춘다. 두 대화 파일이 함께 쓴다.
MAX_TOOL_CALLS = 16
# AI 답 한 번의 출력 토큰 상한. 모든 메모리에서 같다.
OUTPUT_TOKENS = 1024


def limits_text(memory: dict) -> str:
    limits = memory["limits"]
    if limits is None:
        return "제한: 없음"
    return f"제한: 메시지 {limits['messages']}번, 메시지당 {limits['tokens']}토큰"


def manual(memory: dict) -> str:
    """설명서: 메모리 이름, 쓸 수 있는 명령, 새 명령의 팁, 제한. 번호는 memory_notice에 있다."""
    lines = [
        memory["title"],
        "",
        "쓸 수 있는 명령 (로직 한 줄에 하나, 한 줄이 1스텝)",
    ]
    for command in commands_for(memory):
        lines.append(f"- {command['line']}")
    tips = new_commands(memory)
    if tips:
        lines.append("")
        lines.append("새 명령 팁")
        for command in tips:
            lines.append(f"- {command['name']}: {command['tip']}")
    lines.append("")
    lines.append(limits_text(memory))
    lines.append(f"{HELP}를 보내면 이 설명서를 다시 보여 줘요.")
    return "\n".join(lines)


def memory_notice(memory: dict) -> str:
    """대화 맨 위에 게임이 넣는 알림: 메모리 번호, 플레이어에게 하는 메모, 하는 법.
    AI가 쓴 글이 아니다."""
    return f"메모리 {hex_address(memory['number'])}\n\n{memory['intro']}\n\n{HOW_TO}"


def commands_for_ai(memory: dict) -> str:
    """시스템 프롬프트에 넣을 명령 목록."""
    lines = []
    for command in commands_for(memory):
        lines.append(f'- "{command["line"]}": {command["tip"]}')
    return "\n".join(lines)


def system_prompt(memory: dict) -> str:
    """AI가 이 메모리에서 대화할 때마다 먼저 읽는 지시문.

    AI는 명령과 레지스터 하나만 안다. 메모리 이름, 할 일, 칸 값, 읽기 전용 칸,
    목적지 칸은 넣지 않는다. 할 일은 플레이어가 대화로 말한다.
    """
    last = hex_address(memory["size"] - 1)
    return f"""\
You turn the player's words into logic for a tiny memory machine in a learning game,
only by calling set_logic. The machine has a cursor and one register, r0.
Addresses are 2-digit hexadecimal, 00 to {last}. Each cell holds one byte, 0 to 255.

The logic is a list of commands, one per line. Write each command exactly like
its form below, with a real 2-digit hex address in place of 주소
and a decimal number in place of 수:
{commands_for_ai(memory)}
Every command uses r0: 읽기 sets it and 쓰기 writes it at the cursor.
Values wrap like a real byte: above 255 they start again from 0, below 0 from 255.

You do not know the cell values or what the player has to make. The player tells you.
The player presses 재생 to run the logic.

Rules:
- Write or change the logic only when the player asks for it. Otherwise just talk.
- Write only what the player describes. Do not guess values or goals.
- set_logic replaces the whole logic. Only say it worked if its result says so.
- Do not write any text before or between tool calls. Call the tools first.
- When you are done, reply once, in one or two short sentences.
- Always reply in the same language as the player's latest message."""


# set_logic이 받는 줄 목록의 모양 (JSON Schema)
LINES = {
    "type": "array",
    "items": {"type": "string", "description": 'One command, like "커서 00".'},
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


def use_tool(state: dict, name: str, arguments: dict) -> str:
    """AI가 부른 도구를 플레이에 적용하고 결과를 글로 돌려준다. 거절은 ValueError다."""
    if name != "set_logic":
        raise ValueError(f"쓸 수 없는 도구예요: {name}")
    lines = arguments.get("lines")
    if not isinstance(lines, list) or not all(isinstance(line, str) for line in lines):
        raise ValueError("lines는 글줄의 목록이어야 해요.")
    logic = cpu.parse_logic(state["memory"], lines)
    state["logic"] = logic
    return f"로직을 {len(logic)}줄로 바꿨어요."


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
