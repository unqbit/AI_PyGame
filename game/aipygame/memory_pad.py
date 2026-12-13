"""Practice pad (experimental): a row of memory blocks, a cursor, and arrows between blocks.

The pad is one plain dictionary:

    blocks       list of block values, one per address. None is an empty block (garbage).
    links        {address: {label: target address}} for the arrows leaving each block.
    cursor       address of the cursor's first block, or None while it is not called.
    cursor_size  how many blocks the cursor covers.
    actions      how many edits the player has made.

A block value is one of ACTIONS, one of QUESTIONS, or a whole number from 1 to 9
(walk that many cells). Every edit works on the blocks under the cursor.
A refused edit raises ValueError and changes nothing.
"""

ACTIONS = ["step", "jump"]
QUESTIONS = ["wall?", "hole?"]
SMALLEST_NUMBER = 1
BIGGEST_NUMBER = 9
MEMORY_SIZE = 16


def new_pad(size: int = MEMORY_SIZE) -> dict:
    """An empty pad: every block is garbage and the cursor is hidden."""
    return {
        "blocks": [None] * size,
        "links": {},
        "cursor": None,
        "cursor_size": 1,
        "actions": 0,
    }


def is_question(value) -> bool:
    return value in QUESTIONS


def is_valid_value(value) -> bool:
    if value in ACTIONS or value in QUESTIONS:
        return True
    # bool is also an int in Python, so rule it out first.
    if isinstance(value, bool) or not isinstance(value, int):
        return False
    return SMALLEST_NUMBER <= value <= BIGGEST_NUMBER


def labels_for(value) -> list[str]:
    """Which arrows a block may have: a question has yes and no, everything else has next."""
    if is_question(value):
        return ["yes", "no"]
    return ["next"]


def cursor_addresses(pad: dict) -> list[int]:
    """The addresses under the cursor, in order."""
    if pad["cursor"] is None:
        raise ValueError("Call the cursor first.")
    first = pad["cursor"]
    return list(range(first, first + pad["cursor_size"]))


def call_cursor(pad: dict) -> None:
    """Show the cursor on address 0, one block wide."""
    pad["cursor"] = 0
    pad["cursor_size"] = 1
    pad["actions"] += 1


def move_cursor(pad: dict, address: int) -> None:
    """Put the cursor's first block on an address. The whole cursor must stay in memory."""
    if pad["cursor"] is None:
        raise ValueError("Call the cursor first.")
    last = address + pad["cursor_size"] - 1
    if address < 0 or last >= len(pad["blocks"]):
        raise ValueError("The cursor cannot leave the memory.")
    pad["cursor"] = address
    pad["actions"] += 1


def resize_cursor(pad: dict, size: int) -> None:
    """Make the cursor cover `size` blocks, starting where it is now."""
    if pad["cursor"] is None:
        raise ValueError("Call the cursor first.")
    if size < 1 or pad["cursor"] + size > len(pad["blocks"]):
        raise ValueError("The cursor cannot leave the memory.")
    pad["cursor_size"] = size
    pad["actions"] += 1


def write(pad: dict, value) -> None:
    """Put a value in every block under the cursor. Arrows that no longer fit are dropped."""
    if not is_valid_value(value):
        raise ValueError("That is not a block value.")
    for address in cursor_addresses(pad):
        pad["blocks"][address] = value
        old_links = pad["links"].pop(address, {})
        kept = {}
        for label, target in old_links.items():
            if label in labels_for(value):
                kept[label] = target
        if kept:
            pad["links"][address] = kept
    pad["actions"] += 1


def erase(pad: dict) -> None:
    """Empty every block under the cursor and remove the arrows leaving it."""
    for address in cursor_addresses(pad):
        pad["blocks"][address] = None
        pad["links"].pop(address, None)
    pad["actions"] += 1


def connect(pad: dict, target: int, label: str = "next") -> None:
    """Draw an arrow from every block under the cursor to `target`."""
    addresses = cursor_addresses(pad)
    if target < 0 or target >= len(pad["blocks"]):
        raise ValueError("There is no block at that address.")
    # Check every block first, so a refused connect changes nothing.
    for address in addresses:
        value = pad["blocks"][address]
        if value is None:
            raise ValueError("An empty block cannot have an arrow.")
        if label not in labels_for(value):
            if is_question(value):
                raise ValueError("A question block needs a yes or no arrow.")
            raise ValueError("Only a question block has yes and no arrows.")
    for address in addresses:
        if address not in pad["links"]:
            pad["links"][address] = {}
        pad["links"][address][label] = target
    pad["actions"] += 1


def disconnect(pad: dict, label: str = "next") -> None:
    """Remove the `label` arrow from every block under the cursor."""
    addresses = cursor_addresses(pad)
    for address in addresses:
        if label not in pad["links"].get(address, {}):
            raise ValueError("There is no such arrow to remove.")
    for address in addresses:
        del pad["links"][address][label]
        if not pad["links"][address]:
            del pad["links"][address]
    pad["actions"] += 1
