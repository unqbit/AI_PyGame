# 게임 직접 만들어보기

터미널에서 하는 Explain It to Me를 만든다. 단계마다 터미널 화면이 하나씩 달라지므로, 눈으로 보면서 만든다. 웹에서 하는 게임은 같은 파이썬 코드로 우리가 만든 화면이다.

예제는 모두 이 저장소의 코드로 실제로 돈다. 아래에 적은 결과는 `tests/test_tutorial.py`가 예제를 돌려 같은지 본다. 처음부터 끝까지 AI 키는 없어도 된다.

## 완성된 모습

다 만들면 이런 구조가 된다. 화살표는 쓰는 쪽에서 쓰이는 쪽으로 간다. 위층만 아래층을 쓰고, 아래층은 위층을 모른다.

<img src="images/make-structure.svg" alt="게임 구조. 맨 위 점선 상자는 화면 연결인 web.py(웹)와 cli.py(터미널)이다. 그 아래 게임 진행 층에 play.py(판정, 클리어, 다시 하기)와 chat.py(대화 진행)가, 게임 기능 층에 ai_prompt와 ai_chat(AI 안내문, 대화), rules.py(판정, 제한), debugger.py(재생), memories.py(메모리 불러오기)가, 맨 아래 memlang 층에 점선 상자 commands.json(명령과 파이썬 줄의 표), language.py(명령 목록 읽기), parse.py(읽기, 검사, 화면 글), run.py(파이썬 줄로 실행)가 있다. 화살표는 위층에서 아래층으로 간다. 점선 상자 memories/*.json(문제 파일)은 memories.py가 읽는다.">

게임은 이 순서로 진행된다.

<img src="images/make-flow.svg" alt="게임 진행 순서. 1 대화로 설명, 2 AI가 로직 작성, 3 한 단계씩 실행, 4 기대값과 같으면 클리어. 다르면 AI에게 다시 말해 로직을 고친다.">

| 단계 | 화면에 생기는 것 | 쓰는 파일 |
| :--- | :--- | :--- |
| [0](#0-개발환경) | 준비됐다는 두 줄 | — |
| [1](#1-메모리-그리기) | 칸과 값 | `memories.py` |
| [2](#2-커서-이동) | 커서 `^` | `memlang/commands.json`, `memlang/run.py` |
| [3](#3-값-복사) | 00의 3이 01에 생긴다 | `memlang/run.py` |
| [4](#4-한-단계씩-보기) | Enter마다 명령 하나 | `memlang/run.py`, `debugger.py` |
| [5](#5-클리어) | `클리어!` | `rules.py` |
| [6](#6-직접-명령-쓰기) | 명령을 써서 푸는 게임 | `memlang/parse.py`, `play.py` |
| [7](#7-나머지-명령) | 더하기와 올림, 건너뛰기 | `memlang/commands.json`, `memlang/run.py` |
| [8](#8-ai에게-말하기) | AI 고르기와 대화 | `ai_prompt.py`, `ai_chat.py`, `chat.py` |
| [9](#9-파이썬-코드로-모으기) | 실행한 파이썬 줄을 모은 코드 | `memlang/run.py` |

단계마다 모양이 같다. ① 무엇을 만드나, ② 핵심 코드, ③ 줄마다 설명, ④ 실행하는 방법과 결과, ⑤ 직접 해 보기, ⑥ 전체 코드.

## 0. 개발환경

### ① 무엇을 만드나

파이썬을 설치하고, 이 저장소를 받고, 첫 예제를 돌린다. 추가로 설치할 것은 없다. 게임 코드는 파이썬에 들어 있는 표준 라이브러리만 쓴다.

### ② 파이썬 설치

파이썬 3.12 이상이 필요하다. 테스트는 3.12에서 돌고, 웹에서는 브라우저 안의 파이썬 3.13.2로 돈다([WEB](WEB.md#바탕에-기대는-것)).

| 운영체제 | 설치 | 버전 확인 |
| :--- | :--- | :--- |
| Windows | [python.org](https://www.python.org/downloads/)에서 받는다. 설치 첫 화면에서 **Add python.exe to PATH**에 체크한다 | `py --version` |
| macOS | [python.org](https://www.python.org/downloads/)에서 받는다 | `python3 --version` |
| Linux | 배포판의 `python3` 패키지를 쓴다 | `python3 --version` |

`Python 3.12.3`처럼 3.12 이상이 나오면 된다. 아래 명령의 `python`은 Windows에서는 `py`, macOS와 Linux에서는 `python3`으로 바꿔 쓴다.

편집기는 아무것이나 된다. 처음이면 [Visual Studio Code](https://code.visualstudio.com/)를 권한다. 파이썬 파일을 색으로 나눠 보여 주고, 터미널도 안에 있다.

### ③ 저장소 받기

이 저장소를 내 컴퓨터에 받는다. 받는 방법은 [내 PC에서 따라 하기의 받기](SETUP.md#2-받기)에 있다. Git이 없으면 GitHub 페이지의 **Code → Download ZIP**으로 받아 풀어도 된다. 받은 `AI_PyGame` 폴더가 작업 폴더다. 직접 해 보기에서 만드는 파일은 `python/tutorial/` 폴더 안에 둔다.

### ④ 첫 실행

터미널을 열고 받은 폴더의 `python/` 폴더로 간다. 모든 예제는 이 폴더에서 돌린다.

```bash
cd AI_PyGame/python
```

<!-- 실행: step0_ready -->
```bash
python -m tutorial.step0_ready
```

```text
파이썬 3.12 이상이에요.
메모리 8개를 찾았어요.
```

`python -m 이름`은 그 이름의 모듈(파이썬 파일 하나)을 실행한다. `tutorial.step0_ready`는 `tutorial/step0_ready.py`다.

### ⑤ 직접 해 보기

`python -m aipygame.cli`로 완성된 게임을 먼저 해 본다. `1`(연습용 AI), `0`(메모리 00)을 고르고, `1`을 눌러 `move 00`, `read`, `move 01`, `write`를 한 줄씩 쓴 뒤 Enter를 여러 번 누른다. 쓴 명령은 화면에 `이동 00`, `읽기`처럼 보인다. 끝내려면 Ctrl+C를 누른다.

### ⑥ 전체 코드

[tutorial/step0_ready.py](../python/tutorial/step0_ready.py)

이 단계의 명령은 Linux(Ubuntu 24.04, 파이썬 3.12)에서만 돌려 보았다 (2026-12-26). Windows와 macOS의 명령은 돌려 보지 않았다.

## 1. 메모리 그리기

### ① 무엇을 만드나

메모리 00의 칸과 값을 터미널에 그린다. 메모리 하나는 `memories/` 폴더의 JSON 파일 하나다.

<img src="images/make-features.svg" alt="게임 기능. 문제 파일은 memories를 지나 메모리가 된다. 플레이어의 말은 ai_prompt와 ai_chat을 지나 로직이 된다. 메모리와 로직은 rules를 지나 판정과 실행 기록이 된다. 실행 기록은 debugger를 지나 지금 보여 줄 장면이 된다.">

이 단계는 그림의 첫 줄, 문제 파일이 메모리가 되는 곳이다.

### ② 핵심 코드

<!-- 코드: python/aipygame/memories.py -->
```python
def load_memories() -> list[dict]:
    """모든 메모리를 읽고 메모리 번호와 그때까지 나온 명령을 붙인다."""
    memories = []
    introduced = []
    for number, path in enumerate(memory_files()):
        memory = read_memory(path)
        introduced = introduced + memory["new"]
        memory["number"] = number
        memory["commands"] = introduced  # 지금까지 나온 모든 명령의 id
        memories.append(memory)
```

### ③ 줄마다 설명

- `def load_memories() -> list[dict]:` 함수를 만든다. **함수**는 이름을 붙인 코드 묶음이고, `-> list[dict]`는 돌려줄 값의 종류를 적은 것이다.
- `"""..."""` 함수가 하는 일을 적는 설명 글이다. 실행에는 쓰이지 않는다.
- `memories = []` 빈 **리스트**를 만든다. 리스트는 값을 차례대로 담는 목록이다.
- `for number, path in enumerate(memory_files()):` 메모리 파일마다 한 번씩 돈다. **for**는 목록의 값을 하나씩 꺼내 되풀이하고, `enumerate`는 0부터 센 번호를 함께 준다.
- `memory = read_memory(path)` 파일 하나를 읽어 **딕셔너리**로 만든다. 딕셔너리는 `memory["title"]`처럼 이름(키)으로 값을 찾는 묶음이다.
- `introduced + memory["new"]` 앞 메모리들의 명령에 이 메모리의 새 명령을 더한다.
- `memory["number"] = number` 키 `number`에 메모리 번호를 넣는다.
- `memories.append(memory)` 리스트 끝에 하나를 더한다.

예제는 첫 테스트의 시작값으로 칸을 만든다(`rules.start_cells`). 시작값이 없는 칸은 0이다.

### ④ 실행

<!-- 실행: step1_memory -->
```bash
python -m tutorial.step1_memory
```

```text
복사하기
주소     00  01  02  03  04  05  06  07
값        3   0   0   0   0   0   0   0
```

주소는 16진수 두 자리로 쓴다(`hex_address`). `f"{값}"` 꼴의 글은 **f-string**이고, 중괄호 안의 값을 글에 넣는다.

### ⑤ 직접 해 보기

`load_memories()[0]`의 `0`을 `4`로 바꿔 메모리 04(두 수 더하기)를 그려 본다. 대괄호 안의 수는 리스트에서 몇 번째(0부터)를 꺼낼지다.

### ⑥ 전체 코드

[memories.py](../python/aipygame/memories.py), [tutorial/step1_memory.py](../python/tutorial/step1_memory.py)

## 2. 커서 이동

### ① 무엇을 만드나

명령 `move`로 커서를 옮긴다. 커서는 지금 다루는 칸이다. 화면에서는 `^`로 보인다.

로직은 AI가 적고 게임이 실행하는 언어라, 명령을 영어 id(`move`, `read`, `write`, `add`, `skip`)로만 쓴다. 사람이 보는 화면에서만 `commands.json`의 한국어 이름으로 바꿔 `이동 01`처럼 보인다. 명령마다 하는 일은 파이썬 한 줄이고, 게임은 그 줄을 실제로 실행한다.

<img src="images/make-run.svg" alt="메모리 00이 실행되는 모습. 1 이동 00(move 00): 커서가 00에 가고 파이썬은 cursor = 0x00. 2 읽기(read): 00의 3이 레지스터에 담기고 register = memory[cursor]. 3 이동 01(move 01): 커서가 01에 가고 cursor = 0x01. 4 쓰기(write): 레지스터의 3이 01에 적히고 memory[cursor] = register. 00의 3이 01에 복사되어 기대값과 같아 클리어다.">

이 단계는 그림의 1번과 3번 줄이다. 그림의 값은 이 저장소의 코드로 메모리 00을 실제로 실행한 결과다.

### ② 핵심 코드

<!-- 코드: python/aipygame/memlang/commands.json -->
```json
  {"id": "move", "args": ["address"], "cycles": 2, "needs": [], "flow": null,
   "python": "cursor = {address}", "block": false,
```

<!-- 코드: python/aipygame/memlang/run.py -->
```python
def python_line(line: dict) -> str:
    """명령 하나의 파이썬 줄. skip은 조건(register != 0)이다."""
    address = None
    if line["address"] is not None:
        address = f"0x{line['address']:02X}"
    return command_of(line["id"])["python"].format(address=address)
```

<!-- 코드: python/aipygame/memlang/run.py -->
```python
    code = python_line(line)
    if not command_of(line["id"])["block"]:
        exec(code, machine)  # noqa: S102 - 정해진 꼴로 만든 줄만
        return 0
```

### ③ 줄마다 설명

- `commands.json` 명령 목록이다. **JSON**은 글로 적은 딕셔너리와 리스트다. 명령마다 id, 이름 뒤에 쓰는 값(`args`), 하는 일을 적은 파이썬 한 줄(`python`)이 있다. 화면 이름은 같은 줄의 `ko`에 있다.
- `"cursor = {address}"` move가 하는 일이다. `{address}` 자리에 진짜 주소가 들어간다.
- `line["address"]` 읽은 명령의 주소다. `move 01`을 읽으면 정수 1이다. 주소가 없는 명령은 **None**('아직 없음'을 뜻하는 값)이다.
- `f"0x{...:02X}"` 주소를 16진수 두 자리로 쓴다. 파이썬에서 `0x01`은 16진수 1이다.
- `.format(address=address)` 글의 `{address}` 자리에 값을 넣는다. 그래서 `move 01`은 `cursor = 0x01`이 된다.
- `exec(code, machine)` 파이썬 줄을 실제로 실행한다. `machine`은 그 줄이 읽고 쓰는 이름(`memory`, `cursor`, `register`, `carry`)을 담은 딕셔너리다. 줄은 `commands.json`의 꼴에 주소와 수만 넣어 만들므로, AI가 적은 글이 그대로 실행되지는 않는다. `# noqa: S102`는 린트 도구에게 알고 쓴 것이라고 알리는 표시다.

### ④ 실행

<!-- 실행: step2_move -->
```bash
python -m tutorial.step2_move
```

```text
주소     00  01  02  03
값        3   0   0   0
커서
레지스터 -   올림 꺼짐

move 01 → cursor = 0x01
주소     00  01  02  03
값        3   0   0   0
커서          ^
레지스터 -   올림 꺼짐
```

예제는 4단계에서 만들 `run`으로 로직 한 줄을 실행하고, 실행 전(`frames[0]`)과 뒤(`frames[1]`)를 그린다.

### ⑤ 직접 해 보기

`"move 01"`을 `"move 03"`으로 바꾸면 커서가 03 아래로 가고 파이썬 줄은 `cursor = 0x03`이 된다.

### ⑥ 전체 코드

[memlang/commands.json](../python/aipygame/memlang/commands.json), [memlang/run.py](../python/aipygame/memlang/run.py), [tutorial/step2_move.py](../python/tutorial/step2_move.py)

## 3. 값 복사

### ① 무엇을 만드나

`read`와 `write`로 00의 3을 01에 복사한다. read는 커서 칸의 값을 레지스터에 담고(`register = memory[cursor]`), write는 레지스터의 값을 커서 칸에 적는다(`memory[cursor] = register`). 레지스터는 값 하나를 잠깐 들고 있는 곳이다. [그림](#2-커서-이동)의 2번과 4번 줄이다.

파이썬 줄을 실행하기 전에 규칙을 먼저 본다. 커서 없이 읽거나, 값 없이 쓰거나, 읽기 전용 칸에 쓰면 실행하지 않고 멈춘다.

### ② 핵심 코드

<!-- 코드: python/aipygame/memlang/run.py -->
```python
    command = command_of(line["id"])
    if "cursor" in command["needs"] and machine["cursor"] is None:
        raise ValueError("커서가 없어요.")
    if "register" in command["needs"] and machine["register"] is None:
        raise ValueError("레지스터에 값이 없어요.")
    if command["flow"] == "write" and machine["cursor"] in readonly:
        raise ValueError("읽기 전용 칸이에요.")
```

### ③ 줄마다 설명

- `command_of(line["id"])` `commands.json`에서 그 명령의 줄을 찾는다.
- `command["needs"]` 실행하기 전에 있어야 하는 것이다. read는 `["cursor"]`, write는 `["cursor", "register"]`다. **in**은 목록 안에 그 값이 있는지 본다.
- `if ... is None:` **if**는 조건이 맞을 때만 아래 줄을 실행한다. `is None`은 '아직 없으면'이다.
- `raise ValueError("커서가 없어요.")` **예외**를 낸다. 예외는 '여기서 더 갈 수 없다'는 신호이고, 이유 글을 함께 들고 함수 밖으로 나간다. 게임은 이 글을 보여 주고 실행을 멈춘다.
- `command["flow"] == "write"` 값이 레지스터에서 칸으로 가는 명령(write)이다. 커서 칸이 읽기 전용이면 쓰지 못한다.

명령마다 갈래를 두지 않고 `commands.json`의 값으로 본다. 그래서 명령을 더할 때 이 함수는 고치지 않는다.

### ④ 실행

<!-- 실행: step3_copy -->
```bash
python -m tutorial.step3_copy
```

```text
read → register = memory[cursor]
주소     00  01  02  03
값        3   0   0   0
커서      ^
레지스터 3   올림 꺼짐

write → memory[cursor] = register
주소     00  01  02  03
값        3   3   0   0
커서          ^
레지스터 3   올림 꺼짐

커서 없이 read: 커서가 없어요.
```

### ⑤ 직접 해 보기

첫 `run`의 `readonly=[]`를 `readonly=[1]`로 바꿔 01을 읽기 전용 칸으로 만든다. write 뒤에도 01은 0이고, 기록의 그 장에 멈춘 이유 `읽기 전용 칸이에요.`가 남는다(`frames[4]["stop"]`).

### ⑥ 전체 코드

[memlang/run.py](../python/aipygame/memlang/run.py), [tutorial/step3_copy.py](../python/tutorial/step3_copy.py)

## 4. 한 단계씩 보기

### ① 무엇을 만드나

명령 목록(로직)을 한 번에 실행해 명령마다의 모습을 기록하고, Enter를 누를 때마다 명령 하나씩 보여 준다. 기록은 `run.py`가 만들고, 보여 주는 것은 `debugger.py`가 한다. [그림](#2-커서-이동)의 네 줄이 Enter 네 번이다.

### ② 핵심 코드

<!-- 코드: python/aipygame/memlang/run.py -->
```python
    machine = new_machine(cells)
    frames = [frame(machine, None)]
    index = 0
    while index < len(logic):
        line = logic[index]
        if most_steps is not None and len(frames) > most_steps:
            frames.append(frame(machine, index, line, f"스텝 상한 {most_steps}에 닿아 멈췄어요"))
            break
        try:
            skipped = do_line(machine, line, readonly)
        except ValueError as err:
            frames.append(frame(machine, index, line, str(err)))
            break
        frames.append(frame(machine, index, line))
        index += 1 + skipped
    return frames
```

<!-- 코드: python/aipygame/debugger.py -->
```python
    def next_step(self) -> None:
        """명령 하나만큼 앞으로 간다. 끝이면 그대로다."""
        step = self.step_at(self.position)
        if step < self.steps():
            self.seek(self.marks[step + 1])
```

### ③ 줄마다 설명

- `frames = [frame(machine, None)]` 기록(프레임 목록)의 첫 장은 아무 명령도 하기 전의 모습이다.
- `while index < len(logic):` **while**은 조건이 맞는 동안 되풀이한다. `len`은 목록의 길이다. 로직의 끝까지 간다.
- `most_steps` 스텝 상한이다. 끝나지 않는 로직은 여기서 멈춘다.
- `do_line(machine, line, readonly)` 2, 3단계의 규칙 검사와 파이썬 줄 실행이다. 명령 하나를 할 때마다 `frame`이 커서, 레지스터, 칸을 기록한다.
- `try:` … `except ValueError as err:` **try**는 예외가 날 수 있는 줄을 감싸고, 예외가 나면 **except** 아래를 실행한다. 거절된 명령은 이유를 기록하고 실행을 멈춘다(`break`).
- `index += 1 + skipped` 다음 줄로 간다. 건너뛰기가 있으면 그만큼 더 간다(7단계).
- `def next_step(self)` **클래스**(`Debugger`) 안의 함수(**메서드**)다. 클래스는 값과 그 값을 다루는 함수를 한데 묶은 것이고, `self`는 그 묶음 자신이다.
- `self.marks[step + 1]` 다음 명령이 끝나는 곳으로 건너뛴다.

예제의 `input("…")`은 글을 보이고 플레이어가 Enter를 누를 때까지 기다린다. `shown_line`은 읽은 명령을 화면에 보일 한국어(`이동 00`)로 쓴다.

### ④ 실행

Enter를 네 번 누른다.

<!-- 실행: step4_steps 입력: ["", "", "", ""] -->
```bash
python -m tutorial.step4_steps
```

```text
Enter: 다음 명령
스텝 1: 이동 00
주소     00  01  02  03
값        3   0   0   0
커서      ^
레지스터 -   올림 꺼짐

Enter: 다음 명령
스텝 2: 읽기
주소     00  01  02  03
값        3   0   0   0
커서      ^
레지스터 3   올림 꺼짐

Enter: 다음 명령
스텝 3: 이동 01
주소     00  01  02  03
값        3   0   0   0
커서          ^
레지스터 3   올림 꺼짐

Enter: 다음 명령
스텝 4: 쓰기
주소     00  01  02  03
값        3   3   0   0
커서          ^
레지스터 3   올림 꺼짐
```

### ⑤ 직접 해 보기

`lines`의 `"read"`를 지우고 돌려 본다. 3스텝에서 `레지스터에 값이 없어요.`로 멈춘다. 기록의 마지막 장에 멈춘 이유가 있다(`frames[-1]["stop"]`).

### ⑥ 전체 코드

[memlang/run.py](../python/aipygame/memlang/run.py), [debugger.py](../python/aipygame/debugger.py), [tutorial/step4_steps.py](../python/tutorial/step4_steps.py)

## 5. 클리어

### ① 무엇을 만드나

로직을 끝까지 실행한 칸이 기대값과 같으면 클리어다. 기대값은 메모리 파일의 테스트에 있다. [게임 기능 그림](#1-메모리-그리기)의 셋째 줄, 메모리와 로직이 판정이 되는 곳이다.

### ② 핵심 코드

<!-- 코드: python/aipygame/rules.py -->
```python
    frames = run_logic(memory, logic, start_cells(memory, test))
    last = frames[-1]
    mismatched = []
    for address, value in test["expected"].items():
        if last["cells"][address] != value:
            mismatched.append(address)
    matched = not mismatched and not last["error"]
    return {"matched": matched, "mismatched": mismatched, "frames": frames}
```

### ③ 줄마다 설명

- `frames[-1]` 리스트의 맨 끝, 다 끝난 모습이다.
- `test["expected"].items()` 기대값 딕셔너리의 (주소, 값) 쌍을 하나씩 꺼낸다.
- `!=` 같지 않으면이다. 기대값과 다른 칸의 주소를 모은다.
- `not mismatched` 다른 칸이 하나도 없으면 **True**(참)다. 실행이 멈췄으면(`error`) 클리어가 아니다.
- `return {...}` 판정(`matched`), 다른 칸, 실행 기록을 함께 돌려준다.

### ④ 실행

<!-- 실행: step5_clear -->
```bash
python -m tutorial.step5_clear
```

```text
기대값: {1: 3}
move 00, read, move 01, write
  클리어!
move 00, read, move 02, write
  기대값과 다른 칸: [1]
```

`{1: 3}`은 '주소 01이 3이어야 한다'는 딕셔너리다.

### ⑤ 직접 해 보기

두 번째 로직의 `"move 02"`를 `"move 01"`로 고쳐 두 줄 모두 클리어가 되게 한다.

### ⑥ 전체 코드

[rules.py](../python/aipygame/rules.py), [tutorial/step5_clear.py](../python/tutorial/step5_clear.py)

## 6. 직접 명령 쓰기

### ① 무엇을 만드나

명령을 직접 써서 메모리 00을 푼다. 여기까지 만든 것으로 이미 할 수 있는 게임이다. 명령은 AI가 쓰는 것과 같이 영어 id로 쓰고, 로직에는 한국어 이름으로 보인다. 글로 쓴 명령은 `parse.py`가 읽고 검사하고, 메모리 하나의 플레이(로직, 판정, 클리어)는 `play.py`가 맡는다. [게임 진행 순서](#완성된-모습)의 3과 4다.

### ② 핵심 코드

<!-- 코드: python/aipygame/cli.py -->
```python
def write_logic(play: Play) -> None:
    """명령을 한 줄씩 받아 로직으로 만든다. 빈 줄이면 끝이다."""
    print("명령을 영어로 한 줄에 하나씩 쓰세요. 다 쓰면 빈 줄에서 Enter.")
    for command in rules.commands_for(play.memory):
        print(f"  {form_of(command):<14}{command['ko']['name']}")
    lines = []
    while True:
        line = input(f"{len(lines) + 1}: ").strip()
        if not line:
            break
        lines.append(line)
    try:
        play.set_logic(rules.parse_logic(play.memory, lines))
    except ValueError as err:
        print(err)
```

### ③ 줄마다 설명

- `rules.commands_for(play.memory)` 이 메모리에서 쓸 수 있는 명령이다. 쓰는 꼴(`form_of`, `move address`)과 화면 이름을 나란히 보인다. `:<14`는 14칸에 왼쪽으로 맞춘다.
- `while True:` 끝없이 되풀이하다가 `break`에서 나온다.
- `input(...).strip()` 플레이어가 쓴 한 줄에서 앞뒤 빈칸을 뺀다.
- `if not line: break` 빈 줄이면 다 쓴 것이다.
- `rules.parse_logic(play.memory, lines)` 줄마다 명령으로 읽는다. 이 메모리에서 쓸 수 없는 명령이나 틀린 주소는 `1줄: …`처럼 줄 번호와 이유를 담은 예외가 된다.
- `play.set_logic(...)` 로직을 넣는다. `Play`가 바로 판정하고 재생을 처음으로 돌린다.
- `except ValueError as err: print(err)` 틀린 줄이 있으면 이유를 보이고, 로직은 그대로 둔다.

### ④ 실행

명령 네 줄과 빈 줄을 쓰고, Enter를 네 번 누른다.

<!-- 실행: step6_play 입력: ["move 00", "read", "move 01", "write", "", "", "", "", ""] -->
```bash
python -m tutorial.step6_play
```

```text

주소     00  01  02  03  04  05  06  07
값        3   0   0   0   0   0   0   0
커서
기대값        3
레지스터 -   올림 꺼짐
로직
  (비어 있어요)
스텝 0 / 0
명령을 영어로 한 줄에 하나씩 쓰세요. 다 쓰면 빈 줄에서 Enter.
  move address  이동
  read          읽기
  write         쓰기
1: move 00
2: read
3: move 01
4: write
5:

Enter: 한 단계

주소     00  01  02  03  04  05  06  07
값        3   0   0   0   0   0   0   0
커서      ^
기대값        3
레지스터 -   올림 꺼짐
로직
 >1 이동 00
  2 읽기
  3 이동 01
  4 쓰기
스텝 1 / 4

Enter: 한 단계

주소     00  01  02  03  04  05  06  07
값        3   0   0   0   0   0   0   0
커서      ^
기대값        3
레지스터 3   올림 꺼짐
로직
  1 이동 00
 >2 읽기
  3 이동 01
  4 쓰기
스텝 2 / 4

Enter: 한 단계

주소     00  01  02  03  04  05  06  07
값        3   0   0   0   0   0   0   0
커서          ^
기대값        3
레지스터 3   올림 꺼짐
로직
  1 이동 00
  2 읽기
 >3 이동 01
  4 쓰기
스텝 3 / 4

Enter: 한 단계

주소     00  01  02  03  04  05  06  07
값        3   3   0   0   0   0   0   0
커서          ^
기대값        3
레지스터 3   올림 꺼짐
로직
  1 이동 00
  2 읽기
  3 이동 01
 >4 쓰기
스텝 4 / 4
클리어! 4스텝
```

### ⑤ 직접 해 보기

첫 줄에 화면 이름인 `이동 00`을 써 본다. 로직은 영어 id로만 쓰므로 `1줄: 이 메모리에서 쓸 수 없는 명령이에요: 이동 00. 쓸 수 있는 명령: move, read, write`가 나오고 다시 쓰게 된다.

### ⑥ 전체 코드

[memlang/parse.py](../python/aipygame/memlang/parse.py), [play.py](../python/aipygame/play.py), [cli.py](../python/aipygame/cli.py), [tutorial/step6_play.py](../python/tutorial/step6_play.py)

## 7. 나머지 명령

### ① 무엇을 만드나

남은 명령 둘을 더한다. `add`(더하기)는 커서 칸의 값을 레지스터에 더하고, `skip`(0이면 건너뛰기)은 레지스터가 0이면 다음 줄을 그 수만큼 건너뛴다. 이것으로 명령이 다섯 개가 된다. 둘 다 `commands.json`에 한 줄씩이다.

### ② 핵심 코드

<!-- 코드: python/aipygame/memlang/commands.json -->
```json
   "python": "register, carry = add(register, memory[cursor])", "block": false,
```

<!-- 코드: python/aipygame/memlang/run.py -->
```python
ADD = [
    "def add(register, value):",
    "    total = register + value",
    f"    return total % {BYTE}, total >= {BYTE}",
]
```

<!-- 코드: python/aipygame/memlang/commands.json -->
```json
   "python": "register != 0", "block": true,
```

<!-- 코드: python/aipygame/memlang/run.py -->
```python
    if eval(code, machine):  # noqa: S307 - 정해진 꼴로 만든 조건만
        return 0
    return line["count"]
```

### ③ 줄마다 설명

- `add(register, memory[cursor])` add의 파이썬 줄은 함수 `add`를 부른다. 함수는 `ADD`의 세 줄이고, 기계를 만들 때(`new_machine`) 한 번 실행해 둔다.
- `BYTE` 256이다. 한 칸에는 0~255만 담긴다.
- `total % BYTE` `%`는 나눈 나머지다. 300을 256으로 나눈 나머지는 44다.
- `total >= BYTE` 256 이상이면 True가 되어 올림이 켜진다. 함수는 두 값을 함께 돌려주고, `register, carry = ...`가 둘을 나눠 받는다.
- `"register != 0", "block": true` skip의 파이썬 줄은 조건이다. `block`이 참인 명령은 조건을 계산만 한다.
- `eval(code, machine)` **eval**은 식 하나를 계산해 값을 돌려준다. 레지스터가 0이 아니면 참이라 건너뛰지 않고(`return 0`), 0이면 건너뛸 줄 수를 돌려준다. 4단계의 `index += 1 + skipped`가 이 값을 쓴다.

### ④ 실행

<!-- 실행: step7_more -->
```bash
python -m tutorial.step7_more
```

```text
move 00, read, move 01, add
add → register, carry = add(register, memory[cursor])
주소     00  01  02  03
값      200 100   0   0
커서          ^
레지스터 44   올림 켜짐

move 02, read, skip 1, move 03, write
skip → if register != 0:
레지스터가 0이라 조건이 거짓이고 4줄을 건너뛴다
실행한 줄: [1, 2, 3, 5]
```

### ⑤ 직접 해 보기

첫 `run`의 `100`을 `50`으로 바꾼다. 200 + 50 = 250이라 레지스터가 250이 되고 올림은 꺼진다.

### ⑥ 전체 코드

[memlang/commands.json](../python/aipygame/memlang/commands.json), [memlang/run.py](../python/aipygame/memlang/run.py), [tutorial/step7_more.py](../python/tutorial/step7_more.py)

## 8. AI에게 말하기

### ① 무엇을 만드나

말로 하면 AI가 로직을 적는다. AI에게 보낼 안내문과 도구는 `ai_prompt.py`가, AI와 주고받는 대화는 `ai_chat.py`가, 대화의 진행(메시지 수, 결과 알림)은 `chat.py`가 맡는다. [게임 기능 그림](#1-메모리-그리기)의 둘째 줄이다.

터미널 판의 시작 화면도 여기서 만든다.

1. AI 고르기: `1` 연습용 AI(키 없음), `2` Anthropic, `3` OpenAI, `4` 내 컴퓨터의 AI(키 없음, 이 컴퓨터의 주소만).
2. API 키 입력: Anthropic과 OpenAI만 묻는다. 쳐도 화면에 보이지 않는다. 돈이 들지 않는 모델 목록 요청으로 키가 맞는지 바로 보고, 틀리면 `키가 맞지 않아요.`처럼 짧게 알리고 다시 묻는다.
3. 모델 고르기: 번호로 고른다.
4. 메모리 고르기: 번호와 이름을 보고 고른다.

터미널 판에는 로그인이 없다. 키 확인이 그 일을 한다. 키는 실행하는 동안 변수에만 있고, 파일이나 화면에 남지 않으며, 고른 AI 회사의 주소로만 보낸다. 끄면 사라지므로 다시 켜면 다시 넣는다.

### ② 핵심 코드

<!-- 코드: python/aipygame/cli.py -->
```python
def ask_key() -> str:
    """키를 화면에 보이지 않게 받는다. 키는 이 변수에만 있고 어디에도 적지 않는다."""
    while True:
        key = getpass.getpass("API 키 (입력해도 보이지 않아요): ").strip()
        if key:
            return key
        print("키를 넣어 주세요.")
```

<!-- 코드: python/aipygame/terminal_ai.py -->
```python
def list_models(chosen: dict, key: str) -> list[str]:
    """고를 수 있는 모델. 모델 목록은 돈이 들지 않는 요청이라 키 확인도 이것으로 한다."""
    found = fetch(f"{base_url(chosen)}/models?limit=1000", headers(chosen, key))
    names = [model.get("id", "") for model in found.get("data", [])]
    if chosen["api_format"] == "anthropic":
        return [name for name in MODELS if name in names]
    return sorted(name for name in names if name)
```

### ③ 줄마다 설명

- `getpass.getpass(...)` `input`처럼 한 줄을 받지만, 친 글이 화면에 보이지 않는다. 표준 라이브러리의 `getpass` 모듈이다.
- `if key: return key` 빈 글이 아니면 돌려준다. 빈 글은 거짓으로 친다.
- `fetch(...)` 표준 라이브러리 `urllib`로 AI 회사에 https 요청을 보내고, 답의 **JSON**(글로 적은 딕셔너리와 리스트)을 읽는다. 실패하면 키가 들어가지 않은 짧은 이유로 예외를 낸다.
- `[model.get("id", "") for model in ...]` **리스트 내포**다. 목록의 값마다 식을 계산해 새 리스트를 만든다. `get`은 키가 없으면 둘째 값을 준다.
- `sorted(...)` 이름 순으로 늘어놓는다.

연습용 AI는 아무 데도 보내지 않는다. `terminal_ai.fake_answer`가 플레이어의 말을 쉼표로 나눠 그대로 로직으로 적는다. 그래서 예제는 키 없이 돌고, 말도 로직처럼 영어 id로 한다. 진짜 AI는 시스템 프롬프트(`ai_prompt.system_prompt`)에서 명령의 영어 꼴과 화면 이름을 함께 읽고, 로직은 영어 id로 적고 플레이어에게는 화면 이름으로 말한다.

### ④ 실행

<!-- 실행: step8_ai -->
```bash
python -m tutorial.step8_ai
```

```text
AI가 적은 로직: ['move 00', 'read', 'move 01', 'write']
ai: 말한 명령을 로직에 적었어요.
```

AI는 `set_logic` 도구를 불러 로직을 적는다. `on_response`가 돌려준 `request`가 있으면 그것을 다시 보내고(도구 결과), 없으면 그 차례가 끝난다.

### ⑤ 직접 해 보기

`python -m aipygame.cli`에서 `1`(연습용 AI)을 고르고, 메모리 00에서 `2`를 눌러 `move 00, read, move 01, write`라고 말해 본다. 진짜 AI를 쓰려면 `2`나 `3`을 고르고 내 키를 넣는다. 키 없이 이 컴퓨터의 AI(Ollama 등)를 쓰려면 `4`를 고른다.

### ⑥ 전체 코드

[ai_prompt.py](../python/aipygame/ai_prompt.py), [ai_chat.py](../python/aipygame/ai_chat.py), [chat.py](../python/aipygame/chat.py), [terminal_ai.py](../python/aipygame/terminal_ai.py), [cli.py](../python/aipygame/cli.py), [tutorial/step8_ai.py](../python/tutorial/step8_ai.py)

## 9. 파이썬 코드로 모으기

### ① 무엇을 만드나

클리어한 로직의 파이썬 줄을 모아 한 번에 실행한다. 게임은 이미 명령마다 파이썬 한 줄을 실행해 왔다(2~7단계). 그 줄들을 차례대로 모으면 같은 일을 하는 파이썬 코드가 된다. 웹 판의 "실제 코드로 실행해 보기"가 이 코드를 보이고, 한 번 돌리는 데 걸린 시간을 잰다. [그림](#2-커서-이동)의 오른쪽 줄이다.

### ② 핵심 코드

<!-- 코드: python/aipygame/memlang/run.py -->
```python
    for index, line in enumerate(logic):
        while ends and ends[-1] < index:
            ends.pop()
        indent = "    " * len(ends)
        text = python_line(line)
        if command_of(line["id"])["block"]:
            if index == len(logic) - 1:
                text = "pass"  # 건너뛸 줄이 없다
            else:
                text = f"if {text}:"
                ends.append(min(index + line["count"], len(logic) - 1))
        code.append(f"{indent}{text}  # {index + 1} {shown_line(line)}")
```

### ③ 줄마다 설명

- `python_line(line)` 2단계에서 실행한 것과 같은 줄이다. 줄은 한 곳(`commands.json`)에만 있으므로, 한 줄씩 실행한 결과와 모아 돌린 결과가 같다.
- `ends` 아직 열려 있는 `if` 블록의 마지막 줄 번호들이다. 블록 안의 줄은 그만큼 들여 쓴다(`"    " * len(ends)`).
- `f"if {text}:"` skip은 `if register != 0:` 블록이 되고, 건너뛰는 줄이 그 안으로 들어간다. 레지스터가 0이 아닐 때만 그 줄들을 실행하므로 skip과 같은 일이다.
- `"pass"` 마지막 줄의 skip은 건너뛸 줄이 없어 아무것도 하지 않는 `pass`다.
- `# {index + 1} {shown_line(line)}` 줄 끝의 주석에 로직의 줄 번호와 화면 이름을 적는다.

### ④ 실행

<!-- 실행: step9_python_code -->
```bash
python -m tutorial.step9_python_code
```

```text
cursor = None
register = None
carry = False
cursor = 0x00  # 1 이동 00
register = memory[cursor]  # 2 읽기
cursor = 0x01  # 3 이동 01
memory[cursor] = register  # 4 쓰기

실행한 뒤: {'memory': [3, 3, 0, 0], 'cursor': 1, 'register': 3, 'carry': False}
```

한 줄씩 실행한 결과(3단계)와 같다.

### ⑤ 직접 해 보기

출력된 코드 일곱 줄을 `memory = [3, 0, 0, 0]` 아래에 붙여 새 파일로 저장하고, 끝에 `print(memory)`를 더해 돌려 본다. `[3, 3, 0, 0]`이 나온다.

### ⑥ 전체 코드

[memlang/run.py](../python/aipygame/memlang/run.py), [tutorial/step9_python_code.py](../python/tutorial/step9_python_code.py)

## 정리

만든 것을 다시 그림으로 본다.

<img src="images/make-structure.svg" alt="게임 구조. 맨 위 점선 상자는 화면 연결인 web.py(웹)와 cli.py(터미널)이다. 그 아래 게임 진행 층에 play.py(판정, 클리어, 다시 하기)와 chat.py(대화 진행)가, 게임 기능 층에 ai_prompt와 ai_chat(AI 안내문, 대화), rules.py(판정, 제한), debugger.py(재생), memories.py(메모리 불러오기)가, 맨 아래 memlang 층에 점선 상자 commands.json(명령과 파이썬 줄의 표), language.py(명령 목록 읽기), parse.py(읽기, 검사, 화면 글), run.py(파이썬 줄로 실행)가 있다. 화살표는 위층에서 아래층으로 간다. 점선 상자 memories/*.json(문제 파일)은 memories.py가 읽는다.">

| 층 | 만든 단계 | 하는 일 |
| :--- | :--- | :--- |
| memlang | 2, 3, 4, 7, 9 | 명령과 그 파이썬 줄의 표, 읽기와 검사, 파이썬 줄로 실행과 기록, 줄을 모은 코드. 게임을 모른다 |
| 게임 기능 | 1, 4, 5, 8 | 메모리 불러오기, 재생, 판정, AI와의 대화 |
| 게임 진행 | 6, 8 | 플레이(판정, 클리어, 다시 하기)와 대화 진행 |
| 화면 연결 | 6, 8 | `cli.py`는 터미널을, `web.py`는 웹 페이지를 잇는다. 아래 층은 둘이 똑같이 쓴다 |

웹 판의 `web.py`도 같은 `play.py`와 `chat.py`를 쓴다. 터미널의 `input`과 `print` 자리에 웹 페이지의 버튼과 화면이 있을 뿐이다.

## 더 볼 문서

- [메모리 게임 구조](PRACTICE.md): 파일마다 하는 일, 명령 목록, 로직, 판정, 제한, AI 함수
- [게임 설계](GAME_DESIGN.md): 메모리, 스텝, 판정 같은 게임 규칙
- [내 PC에서 따라 하기](SETUP.md): 받기, 설치, 테스트
