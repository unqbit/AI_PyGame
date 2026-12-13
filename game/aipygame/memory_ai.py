"""Practice pad (experimental): what the AI may do to the memory, and running its tool calls.

The AI edits the memory only through these tools. Each call goes through the
same checks as memory_pad, so anything outside the rules is refused with an
error the AI can read and correct.
"""

from aipygame import memory_pad
from aipygame.memory_pad import MEMORY_SIZE
from aipygame.rules import ToolSpec
from aipygame.turns import ToolCall, ToolResult

VALUES = ["step", "jump", "wall?", "hole?", "1", "2", "3", "4", "5", "6", "7", "8", "9"]
LABELS = ["next", "yes", "no"]


def system_prompt() -> str:
    """Instructions the AI reads before every conversation."""
    return f"""\
You edit a tiny program in a learning game, only by calling tools.
The program is a row of {MEMORY_SIZE} memory blocks, addresses 0 to {MEMORY_SIZE - 1}.
The player can see the memory and a side-view stage with a character. You cannot see either.
Follow the player's directions.

Blocks:
- step: walk one cell right. jump: jump over one cell and land two cells right.
- 1 to 9: walk that many cells right.
- wall? and hole?: ask whether the cell ahead is a wall or a hole.
  They have a yes arrow and a no arrow.
- An empty block is garbage.

Cursor and arrows:
- The cursor is hidden until you call call_cursor. It then covers block 0, one block wide.
- Every edit works on the blocks under the cursor.
- connect draws an arrow from the blocks under the cursor to another block:
  next for step, jump and numbers; yes or no for wall? and hole?.
- The player runs the program with the Run button. You cannot run it.

Rules:
- Edit only when the player asks for it. Otherwise just talk.
- Only say an edit worked if its tool result says so.
- If the player asks what you can do, describe your tools in plain words.
- Do not write any text before or between tool calls. Call the tools first.
- When you are done, reply once, in one or two short sentences, saying what happened.
- Always reply in the same language as the player's latest message."""


def no_arguments() -> dict:
    return {"type": "object", "properties": {}, "additionalProperties": False}


def one_argument(name: str, schema: dict) -> dict:
    return {
        "type": "object",
        "properties": {name: schema},
        "required": [name],
        "additionalProperties": False,
    }


ADDRESS = {"type": "integer", "description": f"A block address, 0 to {MEMORY_SIZE - 1}."}
LABEL = {"type": "string", "enum": LABELS, "description": "next, or yes / no for a question."}

TOOLS = (
    ToolSpec("call_cursor", "Show the cursor on block 0, one block wide.", no_arguments()),
    ToolSpec("move_cursor", "Move the cursor's first block.", one_argument("address", ADDRESS)),
    ToolSpec(
        "resize_cursor",
        "Make the cursor cover this many blocks.",
        one_argument("size", {"type": "integer", "description": "How many blocks."}),
    ),
    ToolSpec(
        "write_block",
        "Write a value into every block under the cursor.",
        one_argument("value", {"type": "string", "enum": VALUES}),
    ),
    ToolSpec("erase_block", "Empty every block under the cursor.", no_arguments()),
    ToolSpec(
        "connect",
        "Draw an arrow from every block under the cursor to the target block.",
        {
            "type": "object",
            "properties": {"label": LABEL, "target": ADDRESS},
            "required": ["label", "target"],
            "additionalProperties": False,
        },
    ),
    ToolSpec(
        "disconnect",
        "Remove an arrow from every block under the cursor.",
        one_argument("label", LABEL),
    ),
)


def whole_number(arguments: dict, name: str) -> int:
    value = arguments.get(name)
    # bool is also an int in Python, so rule it out first.
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be a whole number.")
    return value


def label(arguments: dict) -> str:
    value = arguments.get("label")
    if value not in LABELS:
        raise ValueError("label must be next, yes or no.")
    return value


def block_value(arguments: dict):
    value = arguments.get("value")
    if value not in VALUES:
        raise ValueError("That is not a block value.")
    if value.isdigit():
        return int(value)
    return value


def cursor_text(pad: dict) -> str:
    return f"The cursor is on block {pad['cursor']}, {pad['cursor_size']} block(s) wide."


def edit(pad: dict, call: ToolCall) -> str:
    """Apply one tool call to the pad and say what changed. Refusals raise ValueError."""
    args = call.arguments
    if call.name == "call_cursor":
        memory_pad.call_cursor(pad)
        return cursor_text(pad)
    if call.name == "move_cursor":
        memory_pad.move_cursor(pad, whole_number(args, "address"))
        return cursor_text(pad)
    if call.name == "resize_cursor":
        memory_pad.resize_cursor(pad, whole_number(args, "size"))
        return cursor_text(pad)
    if call.name == "write_block":
        value = block_value(args)
        memory_pad.write(pad, value)
        return f"Wrote {value} under the cursor."
    if call.name == "erase_block":
        memory_pad.erase(pad)
        return "Emptied the blocks under the cursor."
    if call.name == "connect":
        target = whole_number(args, "target")
        memory_pad.connect(pad, target, label(args))
        return f"Drew a {args['label']} arrow to block {target}."
    if call.name == "disconnect":
        memory_pad.disconnect(pad, label(args))
        return f"Removed the {args['label']} arrow."
    raise ValueError(f"Unknown tool: {call.name}")


def run_memory_tool(pad: dict, call: ToolCall) -> ToolResult:
    """Check a tool call against the rules and apply it to the memory."""
    try:
        text = edit(pad, call)
    except ValueError as err:
        return ToolResult(call.id, str(err), is_error=True)
    return ToolResult(call.id, text, actions=1)
