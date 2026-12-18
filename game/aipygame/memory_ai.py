"""메모리 게임에서 AI가 읽는 것과 할 수 있는 것.

AI는 set_logic 도구로만 로직을 적고, 줄마다 memory_rules의 검사를 거친다.
규칙에 어긋나면 AI가 읽고 고칠 수 있는 오류로 거절한다.
AI는 메모리나 테스트를 보지 못한다.

설명서는 맵과 features.json으로 만든다. 플레이어는 이것을 AI의 첫 메시지로 보고,
AI는 같은 기능 목록을 시스템 프롬프트에서 읽는다.
"""

from aipygame import memory_rules
from aipygame.memory_rules import features_for, hex_address, new_features

HELP = "/help"  # 이 메시지는 AI에게 가지 않고 설명서를 다시 보여 준다


def limits_text(the_map: dict) -> str:
    limits = the_map["limits"]
    if limits is None:
        return "제한: 없음"
    return f"제한: 메시지 {limits['messages']}번, 메시지당 {limits['tokens']}토큰"


def manual(the_map: dict) -> str:
    """설명서: 맵 이름, 쓸 수 있는 기능, 새 기능의 팁, 제한."""
    lines = [
        f"단계 {hex_address(the_map['stage'])} · {the_map['title']}",
        "",
        "쓸 수 있는 기능 (로직 한 줄에 하나)",
    ]
    for feature in features_for(the_map):
        lines.append(f"- {feature['line']} ({feature['steps']}스텝)")
    tips = new_features(the_map)
    if tips:
        lines.append("")
        lines.append("새 기능 팁")
        for feature in tips:
            lines.append(f"- {feature['name']}: {feature['tip']}")
    lines.append("")
    lines.append(limits_text(the_map))
    lines.append(f"{HELP}를 보내면 이 설명서를 다시 보여 줘요.")
    return "\n".join(lines)


def features_for_ai(the_map: dict) -> str:
    """시스템 프롬프트에 넣을 기능 목록."""
    lines = []
    for feature in features_for(the_map):
        lines.append(f'- "{feature["line"]}" ({feature["steps"]} step): {feature["tip"]}')
    return "\n".join(lines)


def system_prompt(the_map: dict) -> str:
    """AI가 이 맵에서 대화할 때마다 먼저 읽는 지시문."""
    readonly = ", ".join(hex_address(address) for address in the_map["readonly"]) or "none"
    last = hex_address(the_map["size"] - 1)
    return f"""\
You write the logic for a tiny memory machine in a learning game, only by calling set_logic.
The map is "{the_map["title"]}". The problem (in Korean): {the_map["text"]}
The memory has {the_map["size"]} cells, addresses 00 to {last} in hexadecimal.
Each cell holds one byte, 0 to 255. Read-only cells: {readonly}.

The logic is a list of lines. Each line uses one feature, written exactly like
its form below, with a real 2-digit hex address in place of 주소:
{features_for_ai(the_map)}
The machine also remembers one value: 읽기 sets it and 쓰기 writes it.

The game runs the logic once on the start memory: some cells are set first and
every other cell starts at 0. At the end it compares the answer cells with the
answer. You cannot see the memory. The player presses 실행 to run.

Rules:
- Write or change the logic only when the player asks for it. Otherwise just talk.
- set_logic replaces the whole logic. Only say it worked if its result says so.
- Do not write any text before or between tool calls. Call the tools first.
- When you are done, reply once, in one or two short sentences.
- Always reply in the same language as the player's latest message."""


# set_logic이 받는 줄 목록의 모양 (JSON Schema)
LINES = {
    "type": "array",
    "items": {"type": "string", "description": 'One logic line, like "커서 00".'},
    "description": "Every logic line, top to bottom. An empty list clears the logic.",
}

# AI가 부를 수 있는 도구. Anthropic API가 받는 모양 그대로다.
TOOLS = [
    {
        "name": "set_logic",
        "description": (
            "Replace the whole logic with these lines. Every line must use a feature of this map."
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


def use_tool(play: dict, name: str, arguments: dict) -> str:
    """AI가 부른 도구를 플레이에 적용하고 결과를 글로 돌려준다. 거절은 ValueError다."""
    if name != "set_logic":
        raise ValueError(f"쓸 수 없는 도구예요: {name}")
    lines = arguments.get("lines")
    if not isinstance(lines, list) or not all(isinstance(line, str) for line in lines):
        raise ValueError("lines는 글줄의 목록이어야 해요.")
    logic = memory_rules.parse_logic(play["map"], lines)
    play["logic"] = logic
    return f"로직을 {len(logic)}줄로 바꿨어요. 모두 {memory_rules.total_steps(logic)}스텝이에요."


def failure_report(the_map: dict, result: dict) -> str:
    """화면의 실행이 틀렸을 때 AI에게 보내는 글. AI가 이유를 설명하게 한다."""
    test = the_map["tests"][0]
    last = result["frames"][-1]
    lines = ["[결과] 결과 줄이 목표 줄과 달라요."]
    if last["error"]:
        line = last["line"]
        lines.append(f"{line + 1}줄에서 실행이 멈췄어요: {last['stop']}")
    for address in result["wrong"]:
        lines.append(
            f"{hex_address(address)} 칸이 {test['answer'][address]}이어야 "
            f"하는데 {last['cells'][address]}이에요."
        )
    lines.append("왜 틀렸는지 플레이어에게 짧게 설명해 주세요. 로직은 고치지 마세요.")
    return "\n".join(lines)
