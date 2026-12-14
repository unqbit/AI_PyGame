"""What the AI reads and may do in the memory game.

The AI writes the logic, only through the set_logic tool, and every line goes
through the checks in memory_rules. Anything outside the rules is refused with
an error the AI can read and correct. The AI never sees the memory or the tests.

The manual is built from the map and features.json. The player sees it as the
AI's first message, and the AI reads the same features in its system prompt.
"""

from aipygame import memory_rules
from aipygame.memory_rules import features_for, hex_address, new_features
from aipygame.rules import ToolSpec
from aipygame.turns import ToolCall, ToolResult

HELP = "/help"


def limits_text(the_map: dict) -> str:
    limits = the_map["limits"]
    if limits is None:
        return "제한: 없음"
    return f"제한: 메시지 {limits['messages']}번, 메시지당 {limits['tokens']}토큰"


def manual(the_map: dict) -> str:
    """The manual: the map, the features it can use, and the tips for new ones."""
    lines = [
        f"스테이지 {the_map['stage']} · {the_map['title']}",
        f"문제: {the_map['text']}",
        "",
        "쓸 수 있는 기능 (로직 한 줄에 하나)",
    ]
    for feature in features_for(the_map["stage"]):
        lines.append(f"- {feature['line']} ({feature['steps']}스텝)")
    tips = new_features(the_map["stage"])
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
    lines = []
    for feature in features_for(the_map["stage"]):
        lines.append(f'- "{feature["line"]}" ({feature["steps"]} step): {feature["tip"]}')
    return "\n".join(lines)


def system_prompt(the_map: dict) -> str:
    """Instructions the AI reads before every conversation on this map."""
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

The game runs the logic on hidden tests. Each test sets some cells first;
every other cell starts at 0. Only the cells the problem names are graded.
You cannot see the memory or the tests. The player presses 실행 to run.

Rules:
- Write or change the logic only when the player asks for it. Otherwise just talk.
- set_logic replaces the whole logic. Only say it worked if its result says so.
- Do not write any text before or between tool calls. Call the tools first.
- When you are done, reply once, in one or two short sentences.
- Always reply in the same language as the player's latest message."""


LOGIC = {
    "type": "array",
    "items": {"type": "string", "description": 'One logic line, like "커서 00".'},
    "description": "Every logic line, top to bottom. An empty list clears the logic.",
}

TOOLS = (
    ToolSpec(
        "set_logic",
        "Replace the whole logic with these lines. Every line must use a feature of this map.",
        {
            "type": "object",
            "properties": {"lines": LOGIC},
            "required": ["lines"],
            "additionalProperties": False,
        },
    ),
)


def use_tool(play: dict, call: ToolCall) -> str:
    """Apply one tool call to the play and say what happened. Refusals raise ValueError."""
    if call.name != "set_logic":
        raise ValueError(f"쓸 수 없는 도구예요: {call.name}")
    lines = call.arguments.get("lines")
    if not isinstance(lines, list) or not all(isinstance(line, str) for line in lines):
        raise ValueError("lines는 글줄의 목록이어야 해요.")
    logic = memory_rules.parse_logic(play["map"], lines)
    play["logic"] = logic
    return f"로직을 {len(logic)}줄로 바꿨어요. 모두 {memory_rules.total_steps(logic)}스텝이에요."


def run_memory_tool(play: dict, call: ToolCall) -> ToolResult:
    """Check a tool call against the rules and apply it to the play."""
    try:
        text = use_tool(play, call)
    except ValueError as err:
        return ToolResult(call.id, str(err), is_error=True)
    return ToolResult(call.id, text)


def failure_report(the_map: dict, results: list[dict]) -> str:
    """The message sent to the AI after a run fails, so it can say why."""
    failed = [result for result in results if not result["passed"]]
    lines = [f"[채점] 테스트 {len(results)}개 가운데 {len(failed)}개가 틀렸어요."]
    for number, result in enumerate(results, start=1):
        if result["passed"]:
            continue
        test = the_map["tests"][number - 1]
        last = result["frames"][-1]
        if last["error"]:
            lines.append(f"테스트 {number}: 실행이 멈췄어요. {last['doing']}")
        for address in result["wrong"]:
            lines.append(
                f"테스트 {number}: {hex_address(address)} 칸이 {test['answer'][address]}이어야 "
                f"하는데 {last['cells'][address]}이에요."
            )
    lines.append("왜 틀렸는지 플레이어에게 짧게 설명해 주세요. 로직은 고치지 마세요.")
    return "\n".join(lines)
