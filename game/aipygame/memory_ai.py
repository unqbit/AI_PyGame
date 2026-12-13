"""Practice area (experimental): what the AI may do to the memory, and running its tool calls.

The AI changes the level only through these tools, and each call goes through
the checks in memory_rules. Anything outside the rules is refused with an error
the AI can read and correct. The cursor is also how the AI reads the memory:
every cursor result says what the cells under it hold, whether they can be
written and, on a level with links, where each one links to.
"""

from aipygame import memory_rules
from aipygame.memory_rules import has_links, hex_address
from aipygame.rules import ToolSpec
from aipygame.turns import ToolCall, ToolResult


def logic_for_ai(level: dict) -> str:
    lines = []
    for number, step in enumerate(level["data"]["logic"], start=1):
        lines.append(f"{number} {step['text']}")
    return "\n".join(lines)


def links_for_ai(level: dict) -> str:
    if not has_links(level):
        return "This level has no links."
    return """\
Each cell may link to one other cell (from -> to). The player sees the link target
in a strip at the bottom of each cell. connect links a cell, disconnect removes its link."""


def system_prompt(level: dict) -> str:
    """Instructions the AI reads before every conversation on this level."""
    data = level["data"]
    last = hex_address(data["size"] - 1)
    return f"""\
You work on a tiny memory in a learning game, only by calling tools.
The level is "{data["name"]}". The memory has {data["size"]} cells, addresses 00 to {last}
in hexadecimal. In tool arguments, write addresses as 2-digit hex strings like "0F".
Some cells can be written; the others are read only. Cell {hex_address(data["result"])}
is the result cell.
{links_for_ai(level)}

The level runs this fixed logic (in Korean) when the player presses 시작 (start).
One line run is one tick. You cannot change the logic:
{logic_for_ai(level)}
"커서 칸" means the cell under the cursor. An empty cell is garbage: adding it breaks the sum.
The wanted result is {hex_address(data["result"])} = {data["goal"]}.

You cannot see the memory. The player can.
- call_cursor shows the cursor at an address with a size (how many cells it covers).
- move_cursor, next_cell and resize_cursor move or resize it.
- Every cursor result tells you each cell under it, so the cursor is how you read the memory.
- write_value writes into every cell under the cursor; erase_value empties them.
  Both are refused if any cell under the cursor is read only.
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


ADDRESS = {"type": "string", "description": 'Cell address as 2-digit hex, like "0F".'}
SIZE = {"type": "integer", "description": "How many cells the cursor covers, 1 or more."}
VALUE = {"type": "string", "description": "A number 0 to 99, or one letter."}

CURSOR_TOOLS = (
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
        "Move the cursor this many cells on (negative: back) and read.",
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
    ToolSpec("erase_value", "Empty every cell under the cursor.", arguments({})),
)

LINK_TOOLS = (
    ToolSpec(
        "connect",
        "Link cell `start` to cell `end`. It replaces the old link of `start`.",
        arguments({"start": ADDRESS, "end": ADDRESS}),
    ),
    ToolSpec("disconnect", "Remove the link going out of `start`.", arguments({"start": ADDRESS})),
)


def tools_for(level: dict) -> tuple:
    """The AI's tools on this level. Link tools only where the level has links."""
    if has_links(level):
        return CURSOR_TOOLS + LINK_TOOLS
    return CURSOR_TOOLS


def whole_number(args: dict, name: str) -> int:
    value = args.get(name)
    # bool is also an int in Python, so rule it out first.
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name}은(는) 정수여야 해요.")
    return value


def describe_cell(level: dict, address: int) -> str:
    value = level["cells"][address]
    shown = "빈 칸(가비지)" if value is None else str(value)
    if address in level["data"]["writable"]:
        kind = "쓸 수 있음"
    elif address == level["data"]["result"]:
        kind = "결과 칸, 읽기만"
    else:
        kind = "읽기만"
    text = f"{hex_address(address)}: {shown}, {kind}"
    if has_links(level):
        if address in level["links"]:
            text += f", 연결 → {hex_address(level['links'][address])}"
        else:
            text += ", 연결 없음"
    return text


def read_text(level: dict) -> str:
    cells = memory_rules.cursor_cells(level)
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
    if call.name not in [tool.name for tool in tools_for(level)]:
        raise ValueError(f"이 판에서 쓸 수 없는 도구예요: {call.name}")
    if call.name == "call_cursor":
        address = memory_rules.parse_address(level, args.get("address", ""))
        memory_rules.call_cursor(level, address, whole_number(args, "size"))
        return read_text(level)
    if call.name == "move_cursor":
        memory_rules.move_cursor(level, memory_rules.parse_address(level, args.get("address", "")))
        return read_text(level)
    if call.name == "next_cell":
        memory_rules.next_cell(level, whole_number(args, "count"))
        return read_text(level)
    if call.name == "resize_cursor":
        memory_rules.resize_cursor(level, whole_number(args, "size"))
        return read_text(level)
    if call.name == "write_value":
        memory_rules.write(level, memory_rules.parse_value(args.get("value", "")))
        return "썼어요. " + read_text(level)
    if call.name == "erase_value":
        memory_rules.erase(level)
        return "지웠어요. " + read_text(level)
    if call.name == "connect":
        start = memory_rules.parse_address(level, args.get("start", ""))
        end = memory_rules.parse_address(level, args.get("end", ""))
        memory_rules.connect(level, start, end)
        return f"{hex_address(start)} → {hex_address(end)}로 이었어요."
    # The only tool left is disconnect.
    start = memory_rules.parse_address(level, args.get("start", ""))
    memory_rules.disconnect(level, start)
    return f"{hex_address(start)}에서 나가는 연결을 끊었어요."


def run_memory_tool(level: dict, call: ToolCall) -> ToolResult:
    """Check a tool call against the rules and apply it to the level."""
    try:
        text = use_tool(level, call)
    except ValueError as err:
        return ToolResult(call.id, str(err), is_error=True)
    return ToolResult(call.id, text)
