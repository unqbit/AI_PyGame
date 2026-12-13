"""Practice area (experimental): what the AI may do to the memory, and running its tool calls.

The AI changes the level only through these tools, and each call goes through
the checks in memory_level. Anything outside the rules is refused with an error
the AI can read and correct. The cursor is also how the AI reads the memory:
every cursor result says what the cell under it holds.
"""

from aipygame import memory_level
from aipygame.memory_level import GARBAGE, LOGIC, MAX_WRITES, MEMORY_SIZE
from aipygame.rules import ToolSpec
from aipygame.turns import ToolCall, ToolResult


def logic_for_ai() -> str:
    lines = []
    for number, (source, target) in enumerate(LOGIC, start=1):
        lines.append(
            f"{number}. Copy the value at the address written in cell {source} into cell {target}."
        )
    return "\n".join(lines)


def system_prompt() -> str:
    """Instructions the AI reads before every conversation."""
    return f"""\
You work on a tiny memory in a learning game, only by calling tools.
The memory has {MEMORY_SIZE} cells, addresses 0 to {MEMORY_SIZE - 1}:
- Cells 0-3: the input zone. Empty at start. The only cells you may write.
- Cells 4-11: data, fixed by the level.
- Cells 12-15: the result zone. The logic fills them when the player presses Run.

The logic is fixed and runs top to bottom. You cannot change it:
{logic_for_ai()}
Reading an empty cell, or an address that does not exist, copies garbage ("{GARBAGE}").

You cannot see the memory. The player can.
- call_cursor shows the cursor on cell 0. move_cursor moves it. Each result tells
  you what the cell under the cursor holds, so the cursor is how you read.
- write_value writes a number into the cell under the cursor (cells 0-3 only).
  You have {MAX_WRITES} writes in total. Moving the cursor is free.
- After writing, call predict_result with the 4 values you expect in cells 12-15.
- The player runs the logic with the Run button. You cannot run it.

Rules:
- Write only when the player asks for it. Otherwise just talk.
- Only say something worked if its tool result says so.
- If the player asks what you can do, describe your tools in plain words.
- Do not write any text before or between tool calls. Call the tools first.
- When you are done, reply once, in one or two short sentences, saying what happened.
- Always reply in the same language as the player's latest message."""


ADDRESS = {"type": "integer", "description": f"A cell address, 0 to {MEMORY_SIZE - 1}."}


def arguments(properties: dict) -> dict:
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


TOOLS = (
    ToolSpec("call_cursor", "Show the cursor on cell 0 and read it.", arguments({})),
    ToolSpec(
        "move_cursor", "Move the cursor to a cell and read it.", arguments({"address": ADDRESS})
    ),
    ToolSpec(
        "write_value",
        "Write a number into the cell under the cursor. Uses one write.",
        arguments({"value": {"type": "integer", "description": "A number from 0 to 99."}}),
    ),
    ToolSpec(
        "predict_result",
        "Say which 4 values you expect in cells 12-15 after Run.",
        arguments(
            {
                "values": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": 'Four values, each a number like "7" or "?" for garbage.',
                }
            }
        ),
    ),
)


def whole_number(args: dict, name: str) -> int:
    value = args.get(name)
    # bool is also an int in Python, so rule it out first.
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be a whole number.")
    return value


def predicted_values(args: dict) -> list:
    values = args.get("values")
    if not isinstance(values, list):
        raise ValueError("values must be a list of 4 strings.")
    result = []
    for value in values:
        if value == GARBAGE:
            result.append(GARBAGE)
        elif isinstance(value, str) and value.isdigit():
            result.append(int(value))
        else:
            raise ValueError('Each value must be a number like "7" or "?".')
    return result


def read_text(level: dict) -> str:
    address = level["cursor"]
    value = level["cells"][address]
    if value is None:
        return f"The cursor is on cell {address}. It is empty."
    return f"The cursor is on cell {address}. It holds {value}."


def use_tool(level: dict, call: ToolCall) -> str:
    """Apply one tool call to the level and say what happened. Refusals raise ValueError."""
    if call.name == "call_cursor":
        memory_level.call_cursor(level)
        return read_text(level)
    if call.name == "move_cursor":
        memory_level.move_cursor(level, whole_number(call.arguments, "address"))
        return read_text(level)
    if call.name == "write_value":
        value = whole_number(call.arguments, "value")
        memory_level.write(level, value)
        left = MAX_WRITES - level["writes"]
        return f"Wrote {value} in cell {level['cursor']}. Writes left: {left}."
    if call.name == "predict_result":
        memory_level.predict(level, predicted_values(call.arguments))
        return "Prediction saved. The player can press Run."
    raise ValueError(f"Unknown tool: {call.name}")


def run_memory_tool(level: dict, call: ToolCall) -> ToolResult:
    """Check a tool call against the rules and apply it to the level."""
    try:
        text = use_tool(level, call)
    except ValueError as err:
        return ToolResult(call.id, str(err), is_error=True)
    return ToolResult(call.id, text)
