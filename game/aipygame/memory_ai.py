"""Practice area (experimental): what the AI may do to the memory, and running its tool calls.

The AI changes the level only through these tools, and each call goes through
the checks in memory_level. Anything outside the rules is refused with an error
the AI can read and correct. The cursor is also how the AI reads the memory:
every cursor result says what the cells under it hold and whether they can be written.
"""

from aipygame import memory_level
from aipygame.memory_level import ALGORITHM, GOAL, MEMORY_SIZE, RESULT, WRITABLE, hex_address
from aipygame.rules import ToolSpec
from aipygame.turns import ToolCall, ToolResult


def algorithm_for_ai() -> str:
    lines = []
    for number, step in enumerate(ALGORITHM, start=1):
        lines.append(f"{number} {step['text']}")
    return "\n".join(lines)


def system_prompt() -> str:
    """Instructions the AI reads before every conversation."""
    return f"""\
You work on a tiny memory in a learning game, only by calling tools.
The memory is one row of {MEMORY_SIZE} cells. Addresses are hexadecimal, 0 to F
(in tool arguments, write them as numbers 0 to {MEMORY_SIZE - 1}).
Some cells can be written; the others are read only. Cell F is the result cell.

The level runs this fixed algorithm (in Korean) when the player presses 시작 (start).
You cannot change it:
{algorithm_for_ai()}
[커서] means the cell under the cursor. An empty cell is garbage: adding it breaks the sum.
The goal is F = {GOAL}.

You cannot see the memory. The player can.
- call_cursor shows the cursor at an address with a size (how many cells it covers).
- move_cursor, next_cell and resize_cursor move or resize it.
- Every cursor result tells you the value of each cell under it and whether it can be written,
  so the cursor is how you read the memory.
- write_value writes into every cell under the cursor; erase_cell empties them.
  Both are refused if any cell under the cursor is read only.
- predict_result is optional: say what you expect in F after 시작.
- Only the player can press 시작.

Rules:
- Change the memory only when the player asks for it. Otherwise just talk.
- Only say something worked if its tool result says so.
- If the player asks what you can do, describe your tools in plain words.
- Do not write any text before or between tool calls. Call the tools first.
- When you are done, reply once, in one or two short sentences, saying what happened.
- Always reply in the same language as the player's latest message."""


def arguments(properties: dict) -> dict:
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


ADDRESS = {"type": "integer", "description": f"Cell address, 0 to {MEMORY_SIZE - 1} (hex 0 to F)."}
SIZE = {"type": "integer", "description": "How many cells the cursor covers, 1 or more."}
VALUE = {"type": "string", "description": "A number 0 to 99, or one letter."}

TOOLS = (
    ToolSpec(
        "call_cursor",
        "Show the cursor at an address, covering `size` cells, and read them.",
        arguments({"address": ADDRESS, "size": SIZE}),
    ),
    ToolSpec(
        "move_cursor", "Move the cursor to an address and read.", arguments({"address": ADDRESS})
    ),
    ToolSpec(
        "next_cell",
        "Move the cursor this many cells right (negative: left) and read.",
        arguments({"count": {"type": "integer", "description": "How many cells to move."}}),
    ),
    ToolSpec(
        "resize_cursor", "Change how many cells the cursor covers.", arguments({"size": SIZE})
    ),
    ToolSpec(
        "write_value",
        "Write a value into every cell under the cursor.",
        arguments({"value": VALUE}),
    ),
    ToolSpec("erase_cell", "Empty every cell under the cursor.", arguments({})),
    ToolSpec(
        "predict_result",
        "Optional: say what you expect in cell F after the algorithm runs.",
        arguments({"value": {"type": "string", "description": 'A number, or "?" for garbage.'}}),
    ),
)


def whole_number(args: dict, name: str) -> int:
    value = args.get(name)
    # bool is also an int in Python, so rule it out first.
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name}은(는) 정수여야 해요.")
    return value


def describe_cell(level: dict, address: int) -> str:
    value = level["cells"][address]
    shown = "빈 칸(가비지)" if value is None else str(value)
    if address in WRITABLE:
        kind = "쓸 수 있음"
    elif address == RESULT:
        kind = "결과 칸, 읽기만"
    else:
        kind = "읽기만"
    return f"{hex_address(address)}: {shown}, {kind}"


def read_text(level: dict) -> str:
    cells = memory_level.cursor_cells(level)
    where = hex_address(cells[0])
    if len(cells) > 1:
        where += "~" + hex_address(cells[-1])
    details = []
    for address in cells:
        details.append(describe_cell(level, address))
    return f"커서가 {where}번 칸에 있어요. " + " / ".join(details)


def use_tool(level: dict, call: ToolCall) -> str:
    """Apply one tool call to the level and say what happened. Refusals raise ValueError."""
    args = call.arguments
    if call.name == "call_cursor":
        memory_level.call_cursor(level, whole_number(args, "address"), whole_number(args, "size"))
        return read_text(level)
    if call.name == "move_cursor":
        memory_level.move_cursor(level, whole_number(args, "address"))
        return read_text(level)
    if call.name == "next_cell":
        memory_level.next_cell(level, whole_number(args, "count"))
        return read_text(level)
    if call.name == "resize_cursor":
        memory_level.resize_cursor(level, whole_number(args, "size"))
        return read_text(level)
    if call.name == "write_value":
        memory_level.write(level, memory_level.parse_value(args.get("value", "")))
        return "썼어요. " + read_text(level)
    if call.name == "erase_cell":
        memory_level.erase(level)
        return "지웠어요. " + read_text(level)
    if call.name == "predict_result":
        text = str(args.get("value", "")).strip()
        level["prediction"] = text if text == "?" else memory_level.parse_value(text)
        return "예측을 적어 뒀어요. 플레이어가 시작을 누르면 확인돼요."
    raise ValueError(f"모르는 도구예요: {call.name}")


def run_memory_tool(level: dict, call: ToolCall) -> ToolResult:
    """Check a tool call against the rules and apply it to the level."""
    try:
        text = use_tool(level, call)
    except ValueError as err:
        return ToolResult(call.id, str(err), is_error=True)
    return ToolResult(call.id, text)
