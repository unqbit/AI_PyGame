"""클리어한 로직을 웹어셈블리(WebAssembly) 모듈의 바이트로 옮긴다. `칩에서 실행`이 쓴다.

웹어셈블리는 브라우저가 기계어에 가깝게 바꿔 빠르게 돌리는 작은 명령 꼴이다. 이 파일은
바깥 라이브러리 없이 그 바이트를 한 바이트씩 적는다. 페이지는 받은 바이트를 켜서 돌리고
걸린 시간과 끝난 뒤의 칸 값만 돌려준다. 그 칸 값이 재생의 마지막 칸과 같은지는 play.py가 본다.

모듈에는 함수 run(횟수) 하나와 메모리 하나가 있다.

    메모리      칸 값. 0번 바이트부터 한 칸에 1바이트다
    지역 변수 0  횟수. run이 받는 수이고 한 번 돌 때마다 1씩 준다
    지역 변수 1  커서. 커서가 있는 칸의 주소
    지역 변수 2  레지스터

run은 횟수만큼 되풀이한다: 칸을 시작값으로 되돌리고, 커서와 레지스터를 0으로 두고, 로직을
한다. 로직은 parse_logic을 지난 명령(id, 주소, 수)으로만 만들어, 플레이어나 AI가 적은 글이
들어가지 않는다. 스텝 상한이 없으므로 끝나는 로직(클리어한 로직)만 옮긴다.
"""

# ---- 웹어셈블리 명령의 바이트 ----
# 이름은 웹어셈블리 명세의 이름 그대로다.

BLOCK = 0x02  # block: 구간을 연다. 그 구간으로 br하면 구간 끝으로 나간다
LOOP = 0x03  # loop: 구간을 연다. 그 구간으로 br하면 구간 처음으로 돌아간다
END = 0x0B  # end: 가장 안쪽의 열린 구간(이나 함수)을 닫는다
BR = 0x0C  # br n: 안쪽에서 n번째 바깥 구간으로 간다(0이 가장 안쪽)
BR_IF = 0x0D  # br_if n: 맨 위의 값이 0이 아니면 br n
LOCAL_GET = 0x20  # local.get i: 지역 변수 i의 값을 올린다
LOCAL_SET = 0x21  # local.set i: 맨 위의 값을 꺼내 지역 변수 i에 넣는다
LOAD8_U = 0x2D  # i32.load8_u: 주소를 꺼내 그 바이트(0~255)를 올린다
STORE8 = 0x3A  # i32.store8: 값과 주소를 꺼내 그 주소에 값의 낮은 1바이트를 쓴다
I32_CONST = 0x41  # i32.const v: 수 v를 올린다
I32_EQZ = 0x45  # i32.eqz: 값을 꺼내 0이면 1, 아니면 0을 올린다
I32_ADD = 0x6A  # i32.add: 두 값을 꺼내 더한 값을 올린다
I32_SUB = 0x6B  # i32.sub: 두 값을 꺼내 앞의 것에서 뒤의 것을 뺀 값을 올린다
I32_AND = 0x71  # i32.and: 두 값을 꺼내 비트마다 둘 다 1인 곳만 1인 값을 올린다

EMPTY = 0x40  # 구간이 값을 남기지 않는다는 표시(block, loop 뒤에 온다)
I32 = 0x7F  # 32비트 정수 값의 꼴
MEMARG = [0x00, 0x00]  # 메모리를 읽고 쓸 때의 정렬(0)과 더하는 주소(0)

TIMES = 0  # 지역 변수 번호: 횟수
CURSOR = 1  # 지역 변수 번호: 커서
REGISTER = 2  # 지역 변수 번호: 레지스터


# ---- 수와 글자를 바이트로 ----


def unsigned(number: int) -> list[int]:
    """0 이상의 수를 LEB128로 적는다. 7비트씩 끊어 낮은 쪽부터 적고, 뒤에 더 있으면
    그 바이트의 맨 위 비트를 켠다. 웹어셈블리는 크기와 번호를 이렇게 적는다."""
    out = []
    while True:
        low = number & 0x7F
        number >>= 7
        if number == 0:
            return out + [low]
        out.append(low | 0x80)


def signed(number: int) -> list[int]:
    """수를 부호 있는 LEB128로 적는다. i32.const의 수가 이 꼴이다. 남은 비트가 모두
    부호와 같아지면 멈춘다. 그래서 255는 두 바이트(0xFF 0x01)다."""
    out = []
    while True:
        low = number & 0x7F
        number >>= 7
        if (number == 0 and not low & 0x40) or (number == -1 and low & 0x40):
            return out + [low]
        out.append(low | 0x80)


def vector(items: list[list[int]]) -> list[int]:
    """목록 하나: 개수 뒤에 항목들을 잇는다."""
    out = unsigned(len(items))
    for item in items:
        out += item
    return out


def name(text: str) -> list[int]:
    """내보내는 이름: 바이트 수 뒤에 글자의 UTF-8 바이트."""
    data = list(text.encode("utf-8"))
    return unsigned(len(data)) + data


def section(number: int, body: list[int]) -> list[int]:
    """모듈의 한 절: 절 번호, 내용의 바이트 수, 내용."""
    return [number] + unsigned(len(body)) + body


def const(number: int) -> list[int]:
    """i32.const: 수 하나를 올린다."""
    return [I32_CONST] + signed(number)


# ---- 명령 한 줄 ----


def command(line: dict) -> list[int]:
    """블록을 열고 닫지 않는 명령 하나의 바이트. skip과 back은 line_code가 맡는다."""
    if line["id"] == "move":
        # 커서 = 주소
        return const(line["address"]) + [LOCAL_SET, CURSOR]
    if line["id"] == "read":
        # 레지스터 = 커서 칸의 값
        return [LOCAL_GET, CURSOR, LOAD8_U, *MEMARG, LOCAL_SET, REGISTER]
    if line["id"] == "write":
        # 커서 칸 = 레지스터. store8은 낮은 1바이트만 쓴다
        return [LOCAL_GET, CURSOR, LOCAL_GET, REGISTER, STORE8, *MEMARG]
    if line["id"] == "add":
        # 레지스터 = (레지스터 + 커서 칸의 값)의 낮은 1바이트. 255를 넘으면 0부터 다시 센다
        return [
            LOCAL_GET, REGISTER,
            LOCAL_GET, CURSOR, LOAD8_U, *MEMARG,
            I32_ADD,
            *const(255), I32_AND,
            LOCAL_SET, REGISTER,
        ]  # fmt: skip
    if line["id"] == "follow":
        # 커서 = 커서 칸에 적힌 주소
        return [LOCAL_GET, CURSOR, LOAD8_U, *MEMARG, LOCAL_SET, CURSOR]
    raise ValueError(f"no chip code for {line['id']}")


# ---- 로직 ----


def logic_code(logic: list[dict]) -> list[int]:
    """로직 전체의 바이트. 블록을 여닫는 차례는 파이썬 코드로 모을 때와 같다.

    back은 돌아가는 줄부터 그 back 줄까지를 감싼 loop이고, back 줄은 그 loop로 가는 br이다.
    back을 건너뛰면 loop 끝에 닿아 저절로 나온다. skip은 건너뛸 줄을 감싼 block이고,
    레지스터가 0이면 br_if로 그 block 끝으로 나간다. 구간이 엇갈리는 로직은 parse_logic이
    먼저 거절하므로 늘 안으로 겹친 블록이 된다.
    """
    code = []
    opened = []  # 아직 열린 블록: {"kind", "last"}. 안쪽 블록이 뒤에 온다
    for index, line in enumerate(logic):
        # 이 줄로 돌아오는 back마다 loop를 연다. 긴 구간(바깥 블록)이 먼저다.
        lasts = []
        for later_index in range(index, len(logic)):
            later = logic[later_index]
            if later["id"] == "back" and later_index - later["count"] == index:
                lasts.append(later_index)
        for last in sorted(lasts, reverse=True):
            code += [LOOP, EMPTY]
            opened.append({"kind": "loop", "last": last})
        if line["id"] == "back":
            # 이 줄에서 끝나는 loop 가운데 가장 안쪽 것으로 간다. br의 수는 그보다 안쪽의 블록 수다
            depth = 0
            for block in reversed(opened):
                if block["kind"] == "loop" and block["last"] == index:
                    break
                depth += 1
            code += [BR] + unsigned(depth)
        elif line["id"] == "skip":
            if index < len(logic) - 1 and line["count"] > 0:
                # block을 열고, 레지스터가 0이면 그 block 끝(건너뛴 줄 뒤)으로 나간다
                code += [BLOCK, EMPTY, LOCAL_GET, REGISTER, I32_EQZ, BR_IF, 0]
                opened.append({"kind": "block", "last": min(index + line["count"], len(logic) - 1)})
        else:
            code += command(line)
        # 이 줄에서 끝나는 블록을 닫는다.
        while opened and opened[-1]["last"] == index:
            opened.pop()
            code.append(END)
    return code


def run_code(logic: list[dict], cells: list[int]) -> list[int]:
    """함수 run의 몸통. 횟수가 0이 될 때까지 시작값으로 되돌리고 로직을 한다."""
    reset = []
    for address, value in enumerate(cells):
        reset += const(address) + const(value) + [STORE8, *MEMARG]  # 칸 = 시작값
    reset += const(0) + [LOCAL_SET, CURSOR]  # 커서 = 0
    reset += const(0) + [LOCAL_SET, REGISTER]  # 레지스터 = 0
    return [
        BLOCK, EMPTY,  # 다 돌면 이 block 끝으로 나간다
        LOOP, EMPTY,  # 한 번 돌 때마다 여기로 돌아온다
        LOCAL_GET, TIMES, I32_EQZ, BR_IF, 1,  # 횟수가 0이면 나간다
        LOCAL_GET, TIMES, *const(1), I32_SUB, LOCAL_SET, TIMES,  # 횟수 = 횟수 - 1
        *reset,
        *logic_code(logic),
        BR, 0,  # loop 처음으로
        END,  # loop 닫기
        END,  # block 닫기
        END,  # 함수 닫기
    ]  # fmt: skip


def module(logic: list[dict], cells: list[int]) -> bytes:
    """로직과 시작값으로 웹어셈블리 모듈 하나를 만든다. 내보내는 것은 run과 memory다."""
    run_type = [0x60] + vector([[I32]]) + vector([])  # (횟수: i32) -> 돌려주는 것 없음
    locals_ = vector([unsigned(2) + [I32]])  # 지역 변수 둘(커서, 레지스터)
    body = locals_ + run_code(logic, cells)
    out = [0x00, 0x61, 0x73, 0x6D, 0x01, 0x00, 0x00, 0x00]  # "\0asm"과 판 1
    out += section(1, vector([run_type]))  # 함수 꼴
    out += section(3, vector([unsigned(0)]))  # 함수 0은 꼴 0이다
    out += section(5, vector([[0x00] + unsigned(1)]))  # 메모리 하나, 처음 1쪽(64KiB)
    out += section(7, vector([name("run") + [0x00, 0x00], name("memory") + [0x02, 0x00]]))
    out += section(10, vector([unsigned(len(body)) + body]))  # 함수 0의 몸통
    return bytes(out)
