# 게임 직접 만들어보기

터미널에서 하는 Explain It to Me를 만든다. 단계마다 터미널 화면이 하나씩 달라지므로, 눈으로 보면서 만든다. 웹에서 하는 게임은 같은 파이썬 코드로 우리가 만든 화면이다.

예제는 모두 이 저장소의 코드로 실제로 돈다. 아래에 적은 결과는 `tests/test_tutorial.py`가 예제를 돌려 같은지 본다. 처음부터 끝까지 AI 키는 없어도 된다.

## 완성된 모습

다 만들면 이런 구조가 된다. 화살표는 쓰는 쪽에서 쓰이는 쪽으로 간다. 위층만 아래층을 쓰고, 아래층은 위층을 모른다.

<img src="images/make-structure.svg" alt="게임 구조. 맨 위 점선 상자는 화면 연결인 game.py(웹)와 cli.py(터미널)이다. 그 아래 게임 진행 층에 play.py(판정, 클리어, 다시 하기)와 chat.py(대화 진행)가, 게임 기능 층에 ai_prompt와 ai_chat(AI 안내문, 대화), rules.py(판정, 제한), debugger.py(재생), memories.py(메모리 불러오기)가, 맨 아래 memlang 층에 language.py(명령이 하는 일), parse.py(읽기와 검사), run.py(실행과 기록), to_python.py(파이썬으로 변환)가 있다. 화살표는 위층에서 아래층으로 간다. 점선 상자 memories/*.json(문제 파일)은 memories.py가 읽는다.">

게임은 이 순서로 진행된다.

<img src="images/make-flow.svg" alt="게임 진행 순서. 1 대화로 설명, 2 AI가 로직 작성, 3 한 단계씩 실행, 4 기대값과 같으면 클리어. 다르면 AI에게 다시 말해 로직을 고친다.">

| 단계 | 화면에 생기는 것 | 쓰는 파일 |
| :--- | :--- | :--- |
| [0](#0-개발환경) | 준비됐다는 두 줄 | — |
| [1](#1-메모리-그리기) | 칸과 값 | `memories.py` |
| [2](#2-커서-이동) | 커서 `^` | `memlang/language.py` |
| [3](#3-값-복사) | 00의 3이 01에 생긴다 | `memlang/language.py` |
| [4](#4-한-단계씩-보기) | Enter마다 명령 하나 | `memlang/run.py`, `debugger.py` |
| [5](#5-클리어) | `클리어!` | `rules.py` |
| [6](#6-직접-명령-쓰기) | 명령을 써서 푸는 게임 | `memlang/parse.py`, `play.py` |
| [7](#7-나머지-명령) | 더하기와 올림, 건너뛰기 | `memlang/language.py` |
| [8](#8-ai에게-말하기) | AI 고르기와 대화 | `ai_prompt.py`, `ai_chat.py`, `chat.py` |
| [9](#9-파이썬-코드로-변환) | 같은 일을 하는 파이썬 코드 | `memlang/to_python.py` |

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

`python -m aipygame.cli`로 완성된 게임을 먼저 해 본다. `1`(연습용 AI), `0`(메모리 00)을 고르고, `1`을 눌러 `이동 00`, `읽기`, `이동 01`, `쓰기`를 한 줄씩 쓴 뒤 Enter를 여러 번 누른다. 끝내려면 Ctrl+C를 누른다.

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

명령 "이동"으로 커서를 옮긴다. 커서는 지금 다루는 칸이다. 화면에서는 `^`로 보인다.

<img src="images/make-run.svg" alt="메모리 00이 실행되는 모습. 1 이동 00: 커서가 00에 가고 파이썬은 cursor = 0x00. 2 읽기: 00의 3이 레지스터에 담기고 register = memory[cursor]. 3 이동 01: 커서가 01에 가고 cursor = 0x01. 4 쓰기: 레지스터의 3이 01에 적히고 memory[cursor] = register. 00의 3이 01에 복사되어 기대값과 같아 클리어다.">

이 단계는 그림의 1번과 3번 줄이다. 그림의 값은 이 저장소의 코드로 메모리 00을 실제로 실행한 결과다.

### ② 핵심 코드

<!-- 코드: python/aipygame/memlang/language.py -->
```python
def new_machine(cells: list[int], readonly: list[int]) -> dict:
    """칸의 복사본으로 새 기계를 만든다. 커서와 레지스터는 비어 있다."""
    return {
        "cells": list(cells),
        "cursor": None,
        "register": None,
        "carry": False,
        "readonly": readonly,
    }
```

<!-- 코드: python/aipygame/memlang/language.py -->
```python
def move(machine: dict, address: int) -> None:
    """이동: 커서를 그 칸에 둔다."""
    machine["cursor"] = address
```

### ③ 줄마다 설명

- `new_machine` 기계를 딕셔너리 하나로 만든다. 칸(`cells`), 커서, 레지스터, 올림, 읽기 전용 칸이 들어 있다.
- `list(cells)` 받은 칸의 복사본을 만든다. 복사본이라 기계가 칸을 바꿔도 원래 목록은 그대로다.
- `"cursor": None` **None**은 '아직 없음'을 뜻하는 값이다. 처음에는 커서가 없다.
- `return {...}` 만든 딕셔너리를 함수 밖으로 돌려준다.
- `machine["cursor"] = address` 이동은 이 한 줄이다. 커서 자리에 주소를 넣는다.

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

이동 01
주소     00  01  02  03
값        3   0   0   0
커서          ^
레지스터 -   올림 꺼짐
```

### ⑤ 직접 해 보기

`move(machine, 1)`의 `1`을 `3`으로 바꾸면 커서가 03 아래로 간다.

### ⑥ 전체 코드

[memlang/language.py](../python/aipygame/memlang/language.py), [tutorial/step2_move.py](../python/tutorial/step2_move.py)

## 3. 값 복사

### ① 무엇을 만드나

"읽기"와 "쓰기"로 00의 3을 01에 복사한다. 읽기는 커서 칸의 값을 레지스터에 담고, 쓰기는 레지스터의 값을 커서 칸에 적는다. 레지스터는 값 하나를 잠깐 들고 있는 곳이다. [그림](#2-커서-이동)의 2번과 4번 줄이다.

### ② 핵심 코드

<!-- 코드: python/aipygame/memlang/language.py -->
```python
def need_cursor(machine: dict) -> int:
    """커서가 있는 칸의 주소. 커서가 없으면 거절한다."""
    if machine["cursor"] is None:
        raise ValueError("커서가 없어요.")
    return machine["cursor"]
```

<!-- 코드: python/aipygame/memlang/language.py -->
```python
def read(machine: dict) -> None:
    """읽기: 커서 칸의 값을 레지스터에 담는다."""
    cursor = need_cursor(machine)
    machine["register"] = machine["cells"][cursor]
```

<!-- 코드: python/aipygame/memlang/language.py -->
```python
def write(machine: dict) -> None:
    """쓰기: 레지스터의 값을 커서 칸에 적는다. 읽기 전용 칸에는 적지 못한다."""
    cursor = need_cursor(machine)
    value = need_register(machine)
    if cursor in machine["readonly"]:
        raise ValueError("읽기 전용 칸이에요.")
    machine["cells"][cursor] = value
```

### ③ 줄마다 설명

- `if machine["cursor"] is None:` **if**는 조건이 맞을 때만 아래 줄을 실행한다. `is None`은 '아직 없으면'이다.
- `raise ValueError("커서가 없어요.")` **예외**를 낸다. 예외는 '여기서 더 갈 수 없다'는 신호이고, 이유 글을 함께 들고 함수 밖으로 나간다. 커서 없이 읽으면 게임은 이 글을 보여 주고 실행을 멈춘다.
- `machine["cells"][cursor]` 칸 목록에서 커서 자리의 값을 꺼낸다.
- `if cursor in machine["readonly"]:` **in**은 목록 안에 그 값이 있는지 본다. 읽기 전용 칸에는 쓰지 못한다.
- `machine["cells"][cursor] = value` 커서 칸을 레지스터의 값으로 바꾼다.

### ④ 실행

<!-- 실행: step3_copy -->
```bash
python -m tutorial.step3_copy
```

```text
이동 00
읽기
주소     00  01  02  03
값        3   0   0   0
커서      ^
레지스터 3   올림 꺼짐

이동 01
쓰기
주소     00  01  02  03
값        3   3   0   0
커서          ^
레지스터 3   올림 꺼짐
```

### ⑤ 직접 해 보기

예제에서 `move(machine, 0)` 줄을 지우고 돌려 본다. 커서가 없어 `ValueError: 커서가 없어요.`가 나온다.

### ⑥ 전체 코드

[memlang/language.py](../python/aipygame/memlang/language.py), [tutorial/step3_copy.py](../python/tutorial/step3_copy.py)

## 4. 한 단계씩 보기

### ① 무엇을 만드나

명령 목록(로직)을 한 번에 실행해 명령마다의 모습을 기록하고, Enter를 누를 때마다 명령 하나씩 보여 준다. 기록은 `run.py`가 만들고, 보여 주는 것은 `debugger.py`가 한다. [그림](#2-커서-이동)의 네 줄이 Enter 네 번이다.

### ② 핵심 코드

<!-- 코드: python/aipygame/memlang/run.py -->
```python
    machine = new_machine(cells, readonly)
    frames = [frame(machine, None)]
    index = 0
    while index < len(logic):
        line = logic[index]
        if most_steps is not None and len(frames) > most_steps:
            frames.append(frame(machine, index, line, f"스텝 상한 {most_steps}에 닿아 멈췄어요"))
            break
        try:
            skipped = do_command(machine, line)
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
- `try:` … `except ValueError as err:` **try**는 예외가 날 수 있는 줄을 감싸고, 예외가 나면 **except** 아래를 실행한다. 거절된 명령은 이유를 기록하고 실행을 멈춘다(`break`).
- `index += 1 + skipped` 다음 줄로 간다. 건너뛰기가 있으면 그만큼 더 간다(7단계).
- `def next_step(self)` **클래스**(`Debugger`) 안의 함수(**메서드**)다. 클래스는 값과 그 값을 다루는 함수를 한데 묶은 것이고, `self`는 그 묶음 자신이다.
- `self.marks[step + 1]` 다음 명령이 끝나는 곳으로 건너뛴다.

예제의 `input("…")`은 글을 보이고 플레이어가 Enter를 누를 때까지 기다린다.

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

`lines`의 `"읽기"`를 지우고 돌려 본다. 3스텝에서 `레지스터에 값이 없어요.`로 멈춘다. 기록의 마지막 장에 멈춘 이유가 있다(`frames[-1]["stop"]`).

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
이동 00, 읽기, 이동 01, 쓰기
  클리어!
이동 00, 읽기, 이동 02, 쓰기
  기대값과 다른 칸: [1]
```

`{1: 3}`은 '주소 01이 3이어야 한다'는 딕셔너리다.

### ⑤ 직접 해 보기

두 번째 로직의 `"이동 02"`를 `"이동 01"`로 고쳐 두 줄 모두 클리어가 되게 한다.

### ⑥ 전체 코드

[rules.py](../python/aipygame/rules.py), [tutorial/step5_clear.py](../python/tutorial/step5_clear.py)

## 6. 직접 명령 쓰기

### ① 무엇을 만드나

명령을 직접 써서 메모리 00을 푼다. 여기까지 만든 것으로 이미 할 수 있는 게임이다. 글로 쓴 명령은 `parse.py`가 읽고 검사하고, 메모리 하나의 플레이(로직, 판정, 클리어)는 `play.py`가 맡는다. [게임 진행 순서](#완성된-모습)의 3과 4다.

### ② 핵심 코드

<!-- 코드: python/aipygame/cli.py -->
```python
def write_logic(play: Play) -> None:
    """명령을 한 줄씩 받아 로직으로 만든다. 빈 줄이면 끝이다."""
    print("명령을 한 줄에 하나씩 쓰세요. 다 쓰면 빈 줄에서 Enter.")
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

- `while True:` 끝없이 되풀이하다가 `break`에서 나온다.
- `input(...).strip()` 플레이어가 쓴 한 줄에서 앞뒤 빈칸을 뺀다.
- `if not line: break` 빈 줄이면 다 쓴 것이다.
- `rules.parse_logic(play.memory, lines)` 줄마다 명령으로 읽는다. 이 메모리에서 쓸 수 없는 명령이나 틀린 주소는 `1줄: …`처럼 줄 번호와 이유를 담은 예외가 된다.
- `play.set_logic(...)` 로직을 넣는다. `Play`가 바로 판정하고 재생을 처음으로 돌린다.
- `except ValueError as err: print(err)` 틀린 줄이 있으면 이유를 보이고, 로직은 그대로 둔다.

### ④ 실행

명령 네 줄과 빈 줄을 쓰고, Enter를 네 번 누른다.

<!-- 실행: step6_play 입력: ["이동 00", "읽기", "이동 01", "쓰기", "", "", "", "", ""] -->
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
명령을 한 줄에 하나씩 쓰세요. 다 쓰면 빈 줄에서 Enter.
1: 이동 00
2: 읽기
3: 이동 01
4: 쓰기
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

첫 줄에 `점프`를 써 본다. `1줄: 이 메모리에서 쓸 수 없는 명령이에요: 점프`가 나오고 다시 쓰게 된다.

### ⑥ 전체 코드

[memlang/parse.py](../python/aipygame/memlang/parse.py), [play.py](../python/aipygame/play.py), [cli.py](../python/aipygame/cli.py), [tutorial/step6_play.py](../python/tutorial/step6_play.py)

## 7. 나머지 명령

### ① 무엇을 만드나

남은 명령 둘을 더한다. "더하기"는 커서 칸의 값을 레지스터에 더하고, "0이면 건너뛰기"는 레지스터가 0이면 다음 줄을 그 수만큼 건너뛴다. 이것으로 명령이 다섯 개가 된다.

### ② 핵심 코드

<!-- 코드: python/aipygame/memlang/language.py -->
```python
def add(machine: dict) -> None:
    """더하기: 커서 칸의 값을 레지스터에 더한다. 실제 1바이트 CPU처럼 255를 넘으면
    0부터 다시 세고, 넘었다는 것을 올림으로 남긴다."""
    cursor = need_cursor(machine)
    total = need_register(machine) + machine["cells"][cursor]
    machine["register"] = total % BYTE
    machine["carry"] = total >= BYTE


def skip(machine: dict, count: int) -> int:
    """0이면 건너뛰기: 레지스터가 0이면 건너뛸 줄 수, 아니면 0이다."""
    if need_register(machine) == 0:
        return count
    return 0
```

### ③ 줄마다 설명

- `BYTE` 256이다. 한 칸에는 0~255만 담긴다.
- `total % BYTE` `%`는 나눈 나머지다. 300을 256으로 나눈 나머지는 44다.
- `total >= BYTE` 256 이상이면 True가 되어 올림이 켜진다.
- `== 0` 같으면이다. 레지스터가 0이면 건너뛸 줄 수를 돌려준다.
- `return 0` 0이 아니면 건너뛰지 않는다. 4단계의 `index += 1 + skipped`가 이 값을 쓴다.

### ④ 실행

<!-- 실행: step7_more -->
```bash
python -m tutorial.step7_more
```

```text
이동 00, 읽기, 이동 01, 더하기
주소     00  01  02  03
값      200 100   0   0
커서          ^
레지스터 44   올림 켜짐

이동 02, 읽기, 0이면 건너뛰기 3
건너뛸 줄: 3
```

### ⑤ 직접 해 보기

`new_machine`의 `100`을 `50`으로 바꾼다. 200 + 50 = 250이라 레지스터가 250이 되고 올림은 꺼진다.

### ⑥ 전체 코드

[memlang/language.py](../python/aipygame/memlang/language.py), [memlang/commands.json](../python/aipygame/memlang/commands.json), [tutorial/step7_more.py](../python/tutorial/step7_more.py)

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

연습용 AI는 아무 데도 보내지 않는다. `terminal_ai.fake_answer`가 플레이어의 말을 쉼표로 나눠 그대로 로직으로 적는다. 그래서 예제는 키 없이 돈다.

### ④ 실행

<!-- 실행: step8_ai -->
```bash
python -m tutorial.step8_ai
```

```text
AI가 적은 로직: ['이동 00', '읽기', '이동 01', '쓰기']
ai: 말한 명령을 로직에 적었어요.
```

AI는 `set_logic` 도구를 불러 로직을 적는다. `on_response`가 돌려준 `request`가 있으면 그것을 다시 보내고(도구 결과), 없으면 그 차례가 끝난다.

### ⑤ 직접 해 보기

`python -m aipygame.cli`에서 `1`(연습용 AI)을 고르고, 메모리 00에서 `2`를 눌러 `이동 00, 읽기, 이동 01, 쓰기`라고 말해 본다. 진짜 AI를 쓰려면 `2`나 `3`을 고르고 내 키를 넣는다. 키 없이 이 컴퓨터의 AI(Ollama 등)를 쓰려면 `4`를 고른다.

### ⑥ 전체 코드

[ai_prompt.py](../python/aipygame/ai_prompt.py), [ai_chat.py](../python/aipygame/ai_chat.py), [chat.py](../python/aipygame/chat.py), [terminal_ai.py](../python/aipygame/terminal_ai.py), [cli.py](../python/aipygame/cli.py), [tutorial/step8_ai.py](../python/tutorial/step8_ai.py)

## 9. 파이썬 코드로 변환

### ① 무엇을 만드나

클리어한 로직을 같은 일을 하는 파이썬 코드로 바꾸고 실행한다. 명령 한 줄이 코드 한 줄이 된다. [그림](#2-커서-이동)의 오른쪽 줄이다.

### ② 핵심 코드

<!-- 코드: python/aipygame/memlang/to_python.py -->
```python
def command_code(line: dict) -> str:
    """명령 하나의 코드. 0이면 건너뛰기는 따로 만든다."""
    command = line["id"]
    if command == "move":
        return f"cursor = 0x{line['address']:02X}"
    if command == "read":
        return "register = memory[cursor]"
    if command == "write":
        return "memory[cursor] = register"
    if command == "add":
        return "register, carry = add(register, memory[cursor])"
    raise ValueError(f"모르는 명령이에요: {command}")
```

### ③ 줄마다 설명

- `line["id"]` 명령의 바뀌지 않는 이름이다: `move`, `read`, `write`, `add`, `skip`. 화면의 한글 이름은 `commands.json`의 `ko`에 따로 있다.
- `f"cursor = 0x{...:02X}"` 주소를 16진수 두 자리로 쓴다. 파이썬에서 `0x01`은 16진수 1이다.
- `memory[cursor]` 2단계의 `machine["cells"][cursor]`와 같은 일이다.
- `0이면 건너뛰기`는 `if register != 0:` 블록이 되고, 건너뛰는 줄이 그 안으로 들어간다(`to_python`).

### ④ 실행

<!-- 실행: step9_to_python -->
```bash
python -m tutorial.step9_to_python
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

메모리 언어로 실행한 결과(3단계)와 같다.

### ⑤ 직접 해 보기

출력된 코드 일곱 줄을 `memory = [3, 0, 0, 0]` 아래에 붙여 새 파일로 저장하고, 끝에 `print(memory)`를 더해 돌려 본다. `[3, 3, 0, 0]`이 나온다.

### ⑥ 전체 코드

[memlang/to_python.py](../python/aipygame/memlang/to_python.py), [tutorial/step9_to_python.py](../python/tutorial/step9_to_python.py)

## 정리

만든 것을 다시 그림으로 본다.

<img src="images/make-structure.svg" alt="게임 구조. 맨 위 점선 상자는 화면 연결인 game.py(웹)와 cli.py(터미널)이다. 그 아래 게임 진행 층에 play.py(판정, 클리어, 다시 하기)와 chat.py(대화 진행)가, 게임 기능 층에 ai_prompt와 ai_chat(AI 안내문, 대화), rules.py(판정, 제한), debugger.py(재생), memories.py(메모리 불러오기)가, 맨 아래 memlang 층에 language.py(명령이 하는 일), parse.py(읽기와 검사), run.py(실행과 기록), to_python.py(파이썬으로 변환)가 있다. 화살표는 위층에서 아래층으로 간다. 점선 상자 memories/*.json(문제 파일)은 memories.py가 읽는다.">

| 층 | 만든 단계 | 하는 일 |
| :--- | :--- | :--- |
| memlang | 2, 3, 4, 7, 9 | 명령이 하는 일, 읽기와 검사, 실행과 기록, 파이썬으로 변환. 게임을 모른다 |
| 게임 기능 | 1, 4, 5, 8 | 메모리 불러오기, 재생, 판정, AI와의 대화 |
| 게임 진행 | 6, 8 | 플레이(판정, 클리어, 다시 하기)와 대화 진행 |
| 화면 연결 | 6, 8 | `cli.py`는 터미널을, `game.py`는 웹 페이지를 잇는다. 아래 층은 둘이 똑같이 쓴다 |

웹 판의 `game.py`도 같은 `play.py`와 `chat.py`를 쓴다. 터미널의 `input`과 `print` 자리에 웹 페이지의 버튼과 화면이 있을 뿐이다.

## 더 볼 문서

- [메모리 게임 구조](PRACTICE.md): 파일마다 하는 일, 명령 목록, 로직, 판정, 제한, AI 함수
- [게임 설계](GAME_DESIGN.md): 메모리, 스텝, 판정 같은 게임 규칙
- [내 PC에서 따라 하기](SETUP.md): 받기, 설치, 테스트
