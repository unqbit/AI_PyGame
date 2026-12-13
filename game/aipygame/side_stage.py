"""Practice pad (experimental): a side-view stage, and running the memory program on it.

A stage is one line of text, one character per cell, seen from the side:

    .   ground
    #   wall (one cell high; walking into it is a bump, jumping goes over it)
    _   hole (walking or landing in it is a fall)
    F   flag (reaching it passes the stage)

The character always starts on cell 0. Running starts at address 0 and follows
the arrows until the flag, a fall, an empty block, or a block with no arrow out.
"""

STAGES = [
    "..#....F",
    "...#.._..#.F",
    "..#.._..#._.#.F.",
]

# Stops a program whose arrows go round in circles forever.
MOST_BLOCKS_RUN = 100


def cell_at(stage: str, x: int) -> str:
    """The cell at x. Past either end counts as a wall."""
    if x < 0 or x >= len(stage):
        return "#"
    return stage[x]


def walk(stage: str, x: int, moves: list) -> tuple[int, str]:
    """Walk one cell right. Returns the new x and "ok", "bump", "flag" or "hole"."""
    ahead = cell_at(stage, x + 1)
    if ahead == "#":
        moves.append(("bump", x))
        return x, "bump"
    if ahead == "_":
        moves.append(("fall", x + 1))
        return x + 1, "hole"
    moves.append(("walk", x + 1))
    if ahead == "F":
        return x + 1, "flag"
    return x + 1, "ok"


def jump(stage: str, x: int, moves: list) -> tuple[int, str]:
    """Jump over the next cell and land two cells right."""
    landing = cell_at(stage, x + 2)
    if landing == "#":
        moves.append(("bump", x))
        return x, "bump"
    moves.append(("jump", x + 2))
    if landing == "_":
        moves.append(("fall", x + 2))
        return x + 2, "hole"
    if landing == "F":
        return x + 2, "flag"
    return x + 2, "ok"


def answer(stage: str, x: int, question: str) -> str:
    """Answer a question block about the cell right ahead: "yes" or "no"."""
    ahead = cell_at(stage, x + 1)
    if question == "wall?" and ahead == "#":
        return "yes"
    if question == "hole?" and ahead == "_":
        return "yes"
    return "no"


def run(pad: dict, stage: str) -> dict:
    """Run the pad's program on the stage.

    Returns {"result", "moves", "visited"}. result is "flag" (passed), or one of
    "hole", "garbage", "stopped", "loop" (failed). moves is what the character did,
    as (kind, x) pairs, for drawing. visited is the addresses run, in order.
    """
    x = 0
    moves = []
    visited = []
    address = 0
    for _ in range(MOST_BLOCKS_RUN):
        visited.append(address)
        value = pad["blocks"][address]
        if value is None:
            return {"result": "garbage", "moves": moves, "visited": visited}

        status = "ok"
        if value == "wall?" or value == "hole?":
            label = answer(stage, x, value)
        else:
            label = "next"
            if value == "step":
                x, status = walk(stage, x, moves)
            elif value == "jump":
                x, status = jump(stage, x, moves)
            else:
                # A bump stops the rest of the walk.
                for _ in range(value):
                    x, status = walk(stage, x, moves)
                    if status != "ok":
                        break
        if status == "flag" or status == "hole":
            return {"result": status, "moves": moves, "visited": visited}

        address = pad["links"].get(address, {}).get(label)
        if address is None:
            return {"result": "stopped", "moves": moves, "visited": visited}
    return {"result": "loop", "moves": moves, "visited": visited}
