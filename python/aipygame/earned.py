"""메모리를 깨면 얻는 명령(copy 00 01 등)을 기본 명령으로 펼친다.

얻는 명령의 할 일은 플레이어가 그 메모리를 깬 로직(몸통)이다. 몸통은 기본 명령만 쓴 로직이고,
페이지가 이 브라우저의 기록에서 골라 메모리와 함께 넘긴다(memory["earned"]). 몸통의 주소
00, 01, …은 명령에 쓴 주소로 차례대로 바꾸고, 그 밖의 주소는 그대로 둔다.

펼친 로직은 얻는 명령의 줄 자리에 그 몸통을 넣은 것이다. 바깥 로직의 skip과 back은 얻는
명령을 한 줄로 세므로, 펼칠 때 펼친 줄 수로 다시 센다. 몸통 안의 skip이 몸통 끝을 넘어가면
몸통 끝까지만 건너뛴다. 원래 메모리에서는 거기서 로직이 끝났기 때문이다.
"""

from aipygame import lang
from aipygame.memlang import parse
from aipygame.memlang.language import COMMANDS, EARNED_IDS

BODY_SIZE = 256  # 몸통을 처음 읽을 때의 칸 수. 쓰는 메모리의 칸 수는 펼칠 때 본다
BASE_IDS = [command["id"] for command in COMMANDS]


def read_bodies(raw) -> dict:
    """페이지가 준 몸통({명령 id: 로직 줄})을 읽어 {명령 id: 읽은 로직}을 돌려준다.
    모르는 명령, 빈 몸통, 읽을 수 없는 몸통은 뺀다. 빠진 명령은 쓸 수 없을 뿐이다."""
    bodies = {}
    if not isinstance(raw, dict):
        return bodies
    for command_id, lines in raw.items():
        if command_id not in EARNED_IDS or not isinstance(lines, list) or not lines:
            continue
        if not all(isinstance(line, str) for line in lines):
            continue
        try:
            bodies[command_id] = parse.parse_logic(lines, BODY_SIZE, BASE_IDS, expanded=True)
        except ValueError:
            continue
    return bodies


def body_for(memory: dict, line: dict) -> list[dict]:
    """얻는 명령 한 줄을 이 메모리의 기본 명령으로 펼친다. 몸통이 이 메모리에 없는 칸이나
    아직 나오지 않은 명령을 쓰면 ValueError다."""
    body = memory["earned"][line["id"]]
    args = line["addresses"]
    texts = []
    for index, one in enumerate(body):
        address = one["address"]
        if address is not None and address < len(args):
            address = args[address]
        count = one["count"]
        if one["id"] == "skip":
            count = min(count, len(body) - 1 - index)
        texts.append(parse.line_text({**one, "address": address, "count": count}))
    try:
        return parse.parse_logic(texts, memory["size"], memory["commands"], expanded=True)
    except ValueError as err:
        name = lang.text(f"commands.{line['id']}.name")
        raise ValueError(lang.text("game.earned.bad_body", name=name, error=err)) from None


def expand(logic: list[dict]) -> tuple[list[dict], list[int]]:
    """로직을 기본 명령만의 로직으로 펼친다. (펼친 로직, 펼친 줄마다 바깥 로직의 줄 번호)다.
    얻는 명령의 줄에는 rules.parse_logic이 붙인 몸통("body")이 있다."""
    pieces = [line.get("body", [line]) for line in logic]
    starts = [0]
    for piece in pieces:
        starts.append(starts[-1] + len(piece))
    total = starts[-1]
    expanded = []
    owners = []
    for index, (line, piece) in enumerate(zip(logic, pieces, strict=True)):
        if line["id"] == "skip":
            last = index + line["count"]
            if last < len(logic):
                count = starts[last + 1] - starts[index] - 1
            else:
                count = total - starts[index] - 1 + last - (len(logic) - 1)
            piece = [{**line, "count": count, "text": f"skip {count}"}]
        elif line["id"] == "back":
            count = starts[index] - starts[index - line["count"]]
            piece = [{**line, "count": count, "text": f"back {count}"}]
        expanded += piece
        owners += [index] * len(piece)
    return expanded, owners
