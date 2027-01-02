# 게임 직접 만들어보기

Explain It to Me의 메모리 화면을 파이썬으로 직접 만든다. 화면 자체(칸, 커서, 버튼, 대화창)는 완성된 웹 화면을 그대로 받아 쓰고, 그 화면에 무엇을 보일지 정하는 파이썬만 쓴다. 파이썬은 브라우저 안에서 돈다. pygame처럼 따로 설치할 것은 없다. 칩에 빗대면 받은 웹 화면은 IDE이고, 여기서 만드는 파이썬은 명령을 실행하는 MCU(게임에서는 `mcu.py`)다([메모리 게임 구조](PRACTICE.md#파일)).

단계마다 그림, 완성된 코드, 줄마다 설명, 바뀐 화면 순으로 읽는다. 단계마다의 완성된 코드는 `make/steps/`에 있다.

| 단계 | 화면에 생기는 것 | 쓰는 파일 |
| :--- | :--- | :--- |
| [0](#0-준비) | 빈 메모리 화면 | `make/steps/step0_ready.py` |
| [1](#1-메모리-그리기) | 칸과 시작값 | `make/steps/step1_memory.py` |
| [2](#2-커서-이동) | 커서 | `make/steps/step2_cursor.py` |
| [3](#3-읽기와-쓰기) | 레지스터와 바뀐 칸 | `make/steps/step3_read_write.py` |
| [4](#4-프레임-넘기기) | 재생 막대의 스텝 | `make/steps/step4_frames.py` |
| [5](#5-재생) | 재생과 속도 | `make/steps/step5_play.py` |
| [6](#6-클리어) | 통과, 불일치 | `make/steps/step6_clear.py` |
| [7](#7-나머지-명령) | 더하기, 건너뛰기, 멈춘 까닭 | `make/steps/step7_commands.py` |
| [8](#8-ai에게-말하기) | AI가 적은 로직 | `make/steps/step8_ai.py` |
| [더 해 보기](#파이썬-코드로-모으기) | 파이썬 코드와 걸린 시간 | `make/steps/more_python_code.py` |

단계마다 앞 단계의 코드에 조금씩 더한다. 이 문서에는 새로 더한 곳만 싣고, 전체는 그 단계의 파일에 있다. 단계 파일을 그대로 켜려면 `python3 start.py steps/step4_frames.py`처럼 쓴다.

## 0. 준비

<img src="images/make-web-flow.svg" alt="만들어보기가 도는 길. 내가 고치는 game.py를 start.py가 이 컴퓨터에서 브라우저로 내준다. 브라우저는 받은 웹 화면이고, 그 안의 파이썬에서 game.py의 screen(memory)가 그릴 값을 돌려주면 link.py가 빠진 값을 채워 화면에 보낸다. 새로고침하면 고친 game.py가 다시 간다.">

만들어보기 폴더 `make/`에는 이것들이 있다.

| 파일 | 하는 일 |
| :--- | :--- |
| `start.py` | 켜는 파일. 받은 웹 화면과 `game.py`를 이 컴퓨터의 브라우저에 내준다. 이 컴퓨터(`127.0.0.1`)에서만 열린다 |
| `game.py` | 내가 고치는 파일. 메모리 화면에 무엇을 보일지 정한다 |
| `link.py` | 웹 화면과 `game.py`를 잇는다. `game.py`가 돌려준 값에 빠진 값을 채워 화면에 보낸다. 고치지 않는다 |
| `steps/` | 단계마다 완성된 `game.py` |

시작 페이지와 보드는 받은 웹 화면 그대로다. 파이썬으로 만드는 것은 메모리 화면부터다. 메모리 파일은 저장소의 `memories/`에 있는 것을 쓰고, 게임 사이트에서 가져오는 것은 없다.

### 파이썬 설치

파이썬 3.12 이상이 필요하다.

| 운영체제 | 설치 | 버전 확인 |
| :--- | :--- | :--- |
| Windows | [python.org](https://www.python.org/downloads/)에서 받는다. 설치 첫 화면에서 **Add python.exe to PATH**에 체크한다 | `py --version` |
| macOS | [python.org](https://www.python.org/downloads/)에서 받는다 | `python3 --version` |
| Linux | 배포판의 `python3` 패키지를 쓴다 | `python3 --version` |

편집기는 아무것이나 된다. 처음이면 [Visual Studio Code](https://code.visualstudio.com/)를 권한다.

### 받기

이 저장소를 받는다. Git이 없으면 GitHub 페이지의 **Code → Download ZIP**으로 받아 푼다. 받는 방법은 [내 PC에서 따라 하기의 받기](SETUP.md#2-받기)에도 있다.

웹 화면은 [GitHub의 최신 릴리스](https://github.com/unqbit/AI_PyGame/releases/latest)에서 `web.zip`을 받는다. 받은 `web.zip`을 `make` 폴더에 두고 그 자리에 푼다. Windows에서는 오른쪽 단추로 **압축 풀기**를 고르고 대상 폴더를 `make\web`으로 둔다. 풀고 나면 `make/web/memory.html`이 있어야 한다. 저장소에서 웹 화면을 빌드했다면(`dist/`) 받지 않아도 `start.py`가 그것을 쓴다.

### 켜기

Windows에서는 `make` 폴더의 `start.py`를 더블클릭한다. macOS와 Linux에서는 `make` 폴더에서 `python3 start.py`를 돌린다. 검은 창이 열리고 브라우저가 저절로 열린다.

```text
게임 주소: http://127.0.0.1:8000/
쓰는 코드: game.py
이 창을 닫으면 게임이 꺼져요.
```

검은 창은 닫지 않고 둔다. 이 창이 게임을 내주고 있고, 고친 파일에 문법 오류가 있으면 여기에 짧게 알린다. 켜다가 오류로 멈추면 까닭을 보이고 Enter를 누를 때까지 창을 닫지 않는다.

브라우저에서 `시작`, 보드에서 `1-1` 칩(메모리 00)을 누르면 메모리 화면이 나온다. 키가 없으면 대화 입력칸 자리에 `AI 등록하기`가 있고, 키 없이도 화면은 그대로 볼 수 있다. `python3 start.py steps/step1_memory.py`처럼 파일을 주면 `game.py` 대신 그 파일로 켠다.

### 완성된 코드

<!-- 코드: make/steps/step0_ready.py -->
```python
def screen(memory):
    """웹 화면에 보일 값을 돌려준다. 빈 딕셔너리면 빈 화면이다."""
    return {}
```

### 줄마다 설명

- `def screen(memory):` 웹 화면이 그릴 때마다 부르는 함수다. `memory`는 보드에서 고른 메모리 파일을 읽은 딕셔너리다.
- `return {}` 화면에 보일 값을 딕셔너리로 돌려준다. 아무것도 없으면 `link.py`가 빈 값으로 채워, 칸이 하나도 없는 화면이 된다.

### 바뀐 화면

<img src="images/make-web-step0_ready.png" alt="메모리 화면. 칸이 하나도 없고 로직도 비어 있다." width="640">

`game.py`를 고치고 저장한 뒤 브라우저를 새로고침하면 고친 코드로 다시 그린다. 고친 코드에서 오류가 나면 메모리 화면의 로직 칸과 대화창에 `game.py 3줄: NameError: name 'celss' is not defined`처럼 파일 이름, 줄 번호, 오류가 보인다. 문법 오류는 검은 창에도 `game.py 1줄: 문법 오류 (expected ':')`처럼 보인다.

## 1. 메모리 그리기

<img src="images/make-web-memory.svg" alt="시작값을 칸에 넣는 그림. 메모리 파일의 size 2와 start {&quot;00&quot;: 7}에서 두 칸이 생기고 0번 칸에만 7이 들어간다. cells = [7, 0]이다.">

메모리 파일에는 칸 수(`size`)와 시작값(`tests`의 첫 `start`)이 있다. 메모리 00의 파일은 이렇다.

```json
"size": 2,
"tests": [
  {"start": {"00": 7}, "expected": {"01": 7}},
```

### 완성된 코드

<!-- 코드: make/steps/step1_memory.py -->
```python
def screen(memory):
    cells = [0] * memory["size"]
    start = memory["tests"][0]["start"]
    for address, value in start.items():
        cells[int(address, 16)] = value
    return {"cells": cells}
```

### 줄마다 설명

- `cells = [0] * memory["size"]` 칸 수만큼 0이 든 리스트를 만든다. 메모리 00은 `[0, 0]`이다.
- `start = memory["tests"][0]["start"]` 첫 시작값 `{"00": 7}`을 꺼낸다.
- `for address, value in start.items():` 주소와 값을 하나씩 꺼낸다. 메모리 00에서는 `"00"`과 `7` 한 번이다.
- `cells[int(address, 16)] = value` 주소는 16진수 글이라 `int(address, 16)`으로 수로 바꾼다. `"00"`은 0, `"0A"`는 10이다. 그 칸에 값을 넣는다.
- `return {"cells": cells}` 칸 값을 화면에 보낸다. 화면은 이 리스트 하나로 칸을 그린다.

### 바뀐 화면

<img src="images/make-web-step1_memory.png" alt="메모리 화면. 두 칸이 있고 0번 칸에 7, 1번 칸에 0이다. 1번 칸은 파랗게 칠해져 있다." width="640">

1번 칸이 파란 것은 판정하는 칸(`expected`의 `"01"`)이라서다. 이것은 `link.py`가 메모리 파일에서 채운다.

## 2. 커서 이동

<img src="images/make-web-cursor.svg" alt="move 01이 커서를 옮기는 그림. 줄 move 01을 낱말로 나누면 move와 01이고, 01을 16진수로 읽으면 1이다. 커서 괄호가 1번 칸에 놓인다. cursor = 1이다.">

로직은 명령 한 줄씩의 리스트다. 명령은 영어로 쓴다. 이 단계에서는 커서를 옮기는 `move 주소` 하나만 읽는다. 로직은 아직 AI가 아니라 `game.py`에 직접 적어 둔다.

### 완성된 코드

<!-- 코드: make/steps/step2_cursor.py -->
```python
LOGIC = ["move 01"]


def screen(memory):
    cells = [0] * memory["size"]
    start = memory["tests"][0]["start"]
    for address, value in start.items():
        cells[int(address, 16)] = value

    cursor = None
    for line in LOGIC:
        words = line.split()
        if words[0] == "move":
            cursor = int(words[1], 16)

    return {"cells": cells, "cursor": cursor, "lines": LOGIC}
```

### 줄마다 설명

- `LOGIC = ["move 01"]` 돌릴 로직이다. 줄이 여럿이면 차례대로 읽는다.
- 칸을 만드는 네 줄은 1단계와 같다.
- `cursor = None` 처음에는 커서가 없다. `None`이면 화면에 커서를 그리지 않는다.
- `words = line.split()` 줄을 빈칸으로 나눈다. `"move 01"`은 `["move", "01"]`이 된다.
- `if words[0] == "move":` 첫 낱말이 명령이다. `move`일 때만 커서를 옮긴다.
- `cursor = int(words[1], 16)` 둘째 낱말이 주소다. 16진수로 읽어 커서를 그 칸에 둔다.
- `return {"cells": cells, "cursor": cursor, "lines": LOGIC}` 칸, 커서, 로직을 보낸다. `lines`는 오른쪽의 로직 칸에 줄마다 보인다.

### 바뀐 화면

<img src="images/make-web-step2_cursor.png" alt="메모리 화면. 1번 칸에 초록 커서 괄호가 있고, 오른쪽 로직 칸에 1 move 01이 보인다." width="640">

## 3. 읽기와 쓰기

레지스터는 값 하나를 잠깐 담는 곳이다. `read`는 커서 칸의 값을 레지스터에 담고, `write`는 레지스터의 값을 커서 칸에 적는다. 메모리 00은 0번 칸의 7을 1번 칸에 옮기면 된다. 칸, 커서, 레지스터를 한 딕셔너리(기계)에 모아 두고, 명령 한 줄마다 기계를 바꾼다.

### 완성된 코드

<!-- 코드: make/steps/step3_read_write.py -->
```python
def new_machine(memory):
    """시작값이 든 칸, 커서, 레지스터. 커서와 레지스터는 처음에 비어 있다."""
    cells = [0] * memory["size"]
    start = memory["tests"][0]["start"]
    for address, value in start.items():
        cells[int(address, 16)] = value
    return {"cells": cells, "cursor": None, "register": None}


def do(machine, line):
    """명령 한 줄을 한다."""
    words = line.split()
    if words[0] == "move":
        machine["cursor"] = int(words[1], 16)
    elif words[0] == "read":
        machine["register"] = machine["cells"][machine["cursor"]]
    elif words[0] == "write":
        machine["cells"][machine["cursor"]] = machine["register"]


def screen(memory):
    machine = new_machine(memory)
    for line in LOGIC:
        do(machine, line)
    return {**machine, "lines": LOGIC}
```

### 줄마다 설명

- `new_machine` 1단계에서 칸을 만들던 줄을 함수로 옮겼다. 커서와 레지스터도 함께 담는다.
- `machine["register"] = machine["cells"][machine["cursor"]]` 커서 칸의 값을 레지스터에 담는다.
- `machine["cells"][machine["cursor"]] = machine["register"]` 레지스터의 값을 커서 칸에 적는다.
- `for line in LOGIC: do(machine, line)` 로직을 위에서부터 한 줄씩 한다.
- `return {**machine, "lines": LOGIC}` `**machine`은 기계의 `cells`, `cursor`, `register`를 그대로 펼쳐 넣는다. 화면 값의 이름과 기계의 이름이 같아서 된다.

### 바뀐 화면

<img src="images/make-web-step3_read_write.png" alt="메모리 화면. 0번과 1번 칸이 7이고 커서는 1번 칸에 있다. 아래 레지스터 칸에 7이 보인다. 로직 칸에 move 00, read, move 01, write 네 줄이 있다." width="640">

0번과 1번 칸이 7이고, 커서는 1번 칸에, 레지스터에 7이 보인다. 로직이 끝난 뒤의 모습 하나만 보인다.

## 4. 프레임 넘기기

명령마다 기계의 모습을 베껴 두면(프레임) 재생 막대로 앞뒤를 오갈 수 있다. 0번 프레임은 아무것도 하기 전, `n`번 프레임은 `n`번째 명령 뒤다. ◀▶나 로직 줄을 누르면 `link.py`가 `press(action)`를 부른다. 저절로 넘어가는 재생은 5단계에서 더한다.

### 완성된 코드

<!-- 코드: make/steps/step4_frames.py -->
```python
def run(memory):
    """로직을 처음부터 끝까지 하고, 명령마다의 모습과 실행한 줄 번호를 돌려준다."""
    machine = new_machine(memory)
    frames = [snapshot(machine)]
    ran = []
    for index, line in enumerate(LOGIC):
        do(machine, line)
        frames.append(snapshot(machine))
        ran.append(index)
    return frames, ran
```

<!-- 코드: make/steps/step4_frames.py -->
```python
def press(action):
    """재생 막대의 버튼 하나를 한다. 이 단계에서는 프레임을 옮기기만 한다."""
    if action["do"] == "seek":
        PLAYER["position"] = action["to"]
    elif action["do"] == "line" and action["index"] in PLAYER["ran"]:
        PLAYER["position"] = PLAYER["ran"].index(action["index"]) + 1
```

### 줄마다 설명

- `snapshot(machine)` 기계를 베낀다. 칸 리스트도 `list(...)`로 새로 만든다. 그러지 않으면 모든 프레임이 같은 리스트를 가리켜, 뒤의 명령이 앞 프레임의 칸까지 바꾼다.
- `ran.append(index)` 몇 번째 줄을 했는지 적는다. 지금은 모든 줄을 차례로 하지만, 7단계의 건너뛰기가 생기면 줄 번호와 스텝 번호가 달라진다.
- `PLAYER` 지금 보이는 프레임(`position`), 마지막 프레임 번호(`last`), 실행한 줄(`ran`)을 담는다. 함수가 끝나도 남아야 해서 함수 밖에 둔다.
- `press`의 `seek`는 ◀▶와 막대 끌기, `line`은 로직 줄 누르기다. `line`은 그 줄을 한 스텝으로 간다.
- `screen`은 `run`으로 프레임을 만들고, 위치가 마지막 프레임을 넘으면 마지막으로 맞춘 뒤 `frames[position]`을 보낸다. 재생 막대에 필요한 `position`, `total`, `step`, `steps`, `marks`, `limit`과 지금 줄(`line`), 실행한 줄(`ran`)도 함께 보낸다.

### 바뀐 화면

<img src="images/make-web-step4_frames.png" alt="메모리 화면. 재생 막대가 스텝 2 / 4에 있다. 커서는 0번 칸에 있고 레지스터에 7이 담겼으며 1번 칸은 아직 0이다." width="640">

처음에는 시작값만 보이고 `스텝 0 / 4`다. ◀▶로 한 스텝씩 오가면 커서가 0번 칸으로, 레지스터에 7이, 1번 칸에 7이 차례로 생기고, 로직 칸에서 지금 줄이 밝아진다.

## 5. 재생

▶를 누르면 프레임이 저절로 넘어간다. `screen`은 1초에 30번 불리므로, 재생 중이면 그때마다 조금씩 기다렸다가 한 스텝 앞으로 간다.

### 완성된 코드

<!-- 코드: make/steps/step5_play.py -->
```python
def press(action):
    """재생 막대의 버튼 하나를 한다."""
    if action["do"] == "run":
        if PLAYER["position"] >= PLAYER["last"]:
            PLAYER["position"] = 0
        PLAYER["playing"] = True
    elif action["do"] == "stop":
        PLAYER["playing"] = False
    elif action["do"] == "seek":
        PLAYER["position"] = action["to"]
        PLAYER["playing"] = False
    elif action["do"] == "line" and action["index"] in PLAYER["ran"]:
        PLAYER["position"] = PLAYER["ran"].index(action["index"]) + 1
        PLAYER["playing"] = False
    elif action["do"] == "speed":
        PLAYER["speed"] = action["value"]


def play():
    """재생 중이면 기다린 만큼 한 스텝 앞으로 간다. 끝에 닿으면 멈춘다."""
    if PLAYER["playing"]:
        PLAYER["wait"] += PLAYER["speed"]
        if PLAYER["wait"] >= FRAMES_PER_STEP:
            PLAYER["wait"] = 0
            PLAYER["position"] += 1
    if PLAYER["position"] >= PLAYER["last"]:
        PLAYER["position"] = PLAYER["last"]
        PLAYER["playing"] = False
```

### 줄마다 설명

- `PLAYER`에 재생 중인가(`playing`), 속도(`speed`), 기다린 횟수(`wait`)를 더했다.
- `press`에 `run`(▶), `stop`(일시정지), `speed`(속도 바꾸기)를 더했다. `run`은 끝에 있으면 처음부터 다시 한다. `seek`와 `line`으로 옮기면 재생을 멈춘다.
- `play`의 `PLAYER["wait"] += PLAYER["speed"]` 속도 1이면 15번, 속도 4면 4번 그릴 때마다 한 스텝 간다(`FRAMES_PER_STEP = 15`).
- 4단계의 `screen`에서 위치를 마지막 프레임에 맞추던 두 줄은 `play`의 끝으로 옮겼다. 끝에 닿으면 재생도 멈춘다.
- `screen`은 `run`으로 프레임을 만들고 `play`로 위치를 옮긴 뒤 `frames[position]`을 보낸다. 4단계의 값에 `playing`과 `speed`를 더 보낸다.

### 바뀐 화면

<img src="images/make-web-step5_play.png" alt="메모리 화면. 재생 막대가 끝인 스텝 4 / 4에 있다. 0번과 1번 칸이 7이고 커서는 1번 칸에 있으며 레지스터에 7이 담겼다." width="640">

▶를 누르면 커서가 0번 칸으로, 레지스터에 7이, 1번 칸에 7이 차례로 생기고 끝인 `스텝 4 / 4`에서 멈춘다. 속도 버튼으로 빠르기를 바꾼다.

## 6. 클리어

재생이 마지막 스텝에 닿으면 판정하는 칸(`expected`)이 기대값과 같은지 본다. 같으면 `통과`와 체크가, 다르면 `불일치`가 보인다. 처음 통과하면 화면 가득 통과 도장이 찍힌 뒤 레지스터 줄의 체크로 작아진다.

### 완성된 코드

<!-- 코드: make/steps/step6_clear.py -->
```python
def matched(memory, cells):
    """판정하는 칸이 모두 기대값과 같은가."""
    expected = memory["tests"][0]["expected"]
    for address, value in expected.items():
        if cells[int(address, 16)] != value:
            return False
    return True
```

<!-- 코드: make/steps/step6_clear.py -->
```python
    verdict = None
    if position == PLAYER["last"] and position > 0:
        if matched(memory, frames[position]["cells"]):
            verdict = "match"
            PLAYER["cleared"] = True
        else:
            verdict = "mismatch"
```

### 줄마다 설명

- `matched` 기대값의 칸을 하나씩 본다. 하나라도 다르면 바로 `False`다.
- `position == PLAYER["last"] and position > 0` 판정은 끝에서만, 명령이 하나라도 있을 때만 한다.
- `PLAYER["cleared"] = True` 한 번 통과하면 클리어다. 뒤로 돌아가도 클리어는 남고, `retry`(다시 하기)를 누르면 지운다.
- 화면 값에 `verdict`와 `cleared`를 더한다.

### 바뀐 화면

<img src="images/make-web-step6_clear.png" alt="메모리 화면. 스텝 4 / 4에서 레지스터 줄 오른쪽에 초록 체크와 통과, 스텝 4 · 메시지 0이 보인다." width="640">

메모리 00에서 끝까지 재생하면 `통과`와 `스텝 4 · 메시지 0`이 보인다. 같은 코드로 메모리 08(2-1 더하기)을 열면 2번 칸이 비어 있어 `불일치`다.

## 7. 나머지 명령

`add`는 커서 칸의 값을 레지스터에 더하고, `skip N`은 레지스터가 0이면 다음 `N`줄을 건너뛴다. 커서가 없는데 `read`를 하는 것처럼 할 수 없는 명령이면 그 자리에서 멈추고 까닭을 보인다. 이 단계의 로직은 메모리 08(2-1 더하기)을 푼다. 보드에서 `2-1` 칩을 연다.

### 완성된 코드

<!-- 코드: make/steps/step7_commands.py -->
```python
def check(machine, words):
    """명령을 할 수 없으면 그 까닭을 돌려준다. 할 수 있으면 빈 글이다."""
    if words[0] in ("read", "write", "add") and machine["cursor"] is None:
        return "커서가 없어요."
    if words[0] in ("write", "add", "skip") and machine["register"] is None:
        return "레지스터에 값이 없어요."
    return ""
```

<!-- 코드: make/steps/step7_commands.py -->
```python
    elif words[0] == "add":
        total = machine["register"] + machine["cells"][machine["cursor"]]
        machine["register"] = total % 256
        machine["carry"] = total >= 256
    elif words[0] == "skip" and machine["register"] == 0:
        return int(words[1])
    return 0
```

<!-- 코드: make/steps/step7_commands.py -->
```python
    index = 0
    while index < len(LOGIC):
        words = LOGIC[index].split()
        stop = check(machine, words)
        if stop:
            return frames, ran, f"{index + 1}줄에서 멈췄어요. {stop}"
        skipped = do(machine, LOGIC[index])
        frames.append(snapshot(machine))
        ran.append(index)
        index += 1 + skipped
    return frames, ran, ""
```

### 줄마다 설명

- `check` 명령을 하기 전에 본다. 할 수 있으면 빈 글 `""`이다.
- `total % 256` 한 칸에는 0~255만 담긴다. 256을 넘으면 0부터 다시 세고 올림(`carry`)을 켠다.
- `return int(words[1])` `skip`이 건너뛸 줄 수를 돌려준다. 다른 명령은 0이다.
- `while index < len(LOGIC):` 줄을 건너뛰어야 해서 `for` 대신 줄 번호(`index`)를 직접 옮긴다. `index += 1 + skipped`가 다음 줄로, 또는 건너뛴 뒤의 줄로 간다.
- `return frames, ran, f"{index + 1}줄에서 멈췄어요. {stop}"` 멈춘 까닭을 함께 돌려준다. `screen`은 끝에 닿았을 때 이것을 `notice`로 보이고 `불일치`로 판정한다.
- 기계와 프레임에 `carry`를 더했다. 화면의 레지스터 옆에 올림이 보인다.

### 바뀐 화면

<img src="images/make-web-step7_commands.png" alt="메모리 08의 화면. 0번 칸 3, 1번 칸 4, 2번 칸 7이고 통과가 보인다. 로직 칸에 add가 든 여섯 줄이 있다." width="640">

메모리 08에서 끝까지 재생하면 2번 칸이 3 + 4 = 7이 되고 `통과`다. 건너뛴 줄은 로직 칸에서 스텝이 없는 줄로 보인다.

## 8. AI에게 말하기

이제 로직을 AI가 적는다. 대화창에 메시지를 쓰면 `link.py`가 `ask(text, memory, chosen)`를 부르고, 그 요청을 웹 화면이 AI 회사에 보낸다. 답이 오면 `answer(message)`가 로직 줄만 골라 `LOGIC`에 넣고 처음부터 재생한다. 키는 웹 화면이 브라우저 안에만 두고, 파이썬은 키를 보지 않는다. 이 단계는 Anthropic 키로만 말한다. 입력칸 자리의 `AI 등록하기`를 눌러 설정 창에서 키를 넣으면 바로 이야기할 수 있다.

### 완성된 코드

<!-- 코드: make/steps/step8_ai.py -->
```python
def ask(text, memory, chosen):
    """플레이어의 말을 AI에게 보낼 요청으로 만든다. 보내는 것은 웹 화면이 한다."""
    MESSAGES.append({"role": "user", "content": text})
    last = f"{memory['size'] - 1:02X}"
    return {
        "model": chosen["model"],
        "max_tokens": 4000,
        "system": SYSTEM.format(last=last),
        "messages": MESSAGES,
        "output_config": {"effort": "low"},
    }


def answer(message):
    """AI의 답에서 로직 줄을 골라 LOGIC에 넣고 처음부터 재생한다. 대화창에 보일 글을 돌려준다."""
    MESSAGES.append({"role": "assistant", "content": message["content"]})
    text = ""
    for block in message["content"]:
        if block["type"] == "text":
            text += block["text"]

    LOGIC.clear()
    for line in text.splitlines():
        words = line.split()
        if words and words[0] in COMMANDS:
            LOGIC.append(" ".join(words))

    PLAYER["position"] = 0
    PLAYER["playing"] = True
    PLAYER["cleared"] = False
    return text
```

### 줄마다 설명

- `SYSTEM` AI에게 주는 설명이다. 기계와 명령을 알려 주고, 로직만 한 줄에 하나씩 답하게 한다. 무엇을 해야 하는지(기대값)는 알려 주지 않는다. 그것을 설명하는 것이 플레이어다.
- `MESSAGES.append(...)` 주고받은 메시지를 모두 남겨, 다음 요청에 앞의 대화를 함께 보낸다. AI는 앞의 대화를 기억하지 못하기 때문이다.
- `"model": chosen["model"]` 키 고르기 창에서 고른 모델이다.
- `"output_config": {"effort": "low"}` 짧게 생각하고 빨리 답하게 한다.
- `{"role": "assistant", "content": message["content"]}` AI의 답은 고치지 않고 그대로 남긴다. 답에 든 생각 블록을 빼거나 고치면 다음 요청이 거절될 수 있다.
- `if block["type"] == "text":` 답은 여러 블록이다. 글 블록만 모은다.
- `if words and words[0] in COMMANDS:` 명령으로 시작하는 줄만 로직으로 받는다. AI가 덧붙인 다른 말은 빠진다. 주소가 틀린 줄처럼 명령의 꼴에 맞지 않는 줄은 걸러지지 않아, 그런 줄을 받으면 화면에 오류와 줄 번호가 보인다.
- `PLAYER["playing"] = True` 새 로직을 받으면 바로 처음부터 재생한다.

### 바뀐 화면

<img src="images/make-web-step8_ai.png" alt="메모리 화면. 대화창에 0번 칸의 값을 1번 칸에 옮겨 줘라는 메시지와 AI가 답한 네 줄의 로직이 있고, 로직 칸에도 같은 네 줄이 채워져 통과가 보인다. 남은 메시지는 2 / 3이다." width="640">

대화창에 `0번 칸의 값을 1번 칸에 옮겨 줘`처럼 쓰면 AI의 답이 대화창에 보이고, 로직 칸에 그 줄이 채워진 뒤 재생된다. 남은 메시지 수가 하나 준다.

## 파이썬 코드로 모으기

클리어한 뒤에 더 해 본다. 명령마다 같은 일을 하는 파이썬 줄이 있다. 그 줄을 모으면 로직이 파이썬 코드 하나가 되고, 화면 없이 바로 돌릴 수 있다. 클리어하면 보이는 `실제 컴퓨터로 실행` 버튼을 누르면 `press`가 `real_run`을 받는다. 모은 코드는 여기서 배우려고 만드는 것이고, 화면에는 걸린 시간만 보인다.

### 완성된 코드

<!-- 코드: make/steps/more_python_code.py -->
```python
PYTHON = {
    "move": ["cursor = 0x{address}"],
    "read": ["register = memory[cursor]"],
    "write": ["memory[cursor] = register"],
    "add": ["total = register + memory[cursor]", "register = total % 256", "carry = total >= 256"],
}
```

<!-- 코드: make/steps/more_python_code.py -->
```python
def python_code():
    """로직의 명령마다 파이썬 줄을 모아 코드 하나로 만든다. 줄 끝에 로직 줄을 적어 둔다."""
    code = ["cursor = None", "register = None", "carry = False"]
    for line in LOGIC:
        words = line.split()
        if words[0] == "skip":
            return ["# skip이 있는 로직은 이 코드로 모으지 않는다"]
        for python in PYTHON[words[0]]:
            if words[0] == "move":
                python = python.format(address=words[1])
            code.append(f"{python}  # {line}")
    return code


def time_code(code, cells):
    """코드를 1000번 돌려 한 번에 걸린 시간(나노초)을 잰다."""
    program = compile("\n".join(code), "<logic>", "exec")
    began = time.perf_counter_ns()
    for _ in range(1000):
        exec(program, {"memory": list(cells)})  # noqa: S102 - 로직으로 만든 코드만
    return (time.perf_counter_ns() - began) / 1000
```

### 줄마다 설명

- `PYTHON` 명령 하나가 파이썬 몇 줄인지 적은 표다. `{address}` 자리에 주소가 들어간다. `0x03`은 16진수 3이다.
- `skip`은 `if register != 0:` 블록으로 바꿔야 해서 여기서는 모으지 않는다. 게임 코드(`python/aipygame/mcu.py`)는 블록으로 바꾼다.
- `compile(...)` 코드를 한 번 파이썬이 돌릴 수 있는 꼴로 바꿔 둔다. 1000번 돌릴 때마다 다시 읽지 않으려는 것이다.
- `exec(program, {"memory": list(cells)})` 시작값 칸의 복사본으로 코드를 돌린다.
- `time.perf_counter_ns()` 나노초 시계다. 한 번은 너무 짧아서 1000번 돌려 나눈다.
- `screen`은 `real_ns`(걸린 시간)를 더 보낸다. 코드 줄은 화면에 보내지 않는다.

### 바뀐 화면

<img src="images/make-web-more_python_code.png" alt="로직 칸 아래에 한 줄을 다 쓰는 실제 컴퓨터로 실행 버튼이 있고, 그 아래 가운데에 걸린 시간이 보인다." width="640">

로직 아래의 `실제 컴퓨터로 실행`을 누르면 버튼 아래에 한 번 돌리는 데 걸린 시간이 `걸린 시간 0.0058ms` 꼴로 보인다.

## 화면 값

`screen`이 돌려주는 딕셔너리의 이름은 웹 화면이 그리는 값의 이름이다. 이 문서에서 쓴 것은 이렇다.

| 이름 | 값 | 화면 | 단계 |
| :--- | :--- | :--- | :--- |
| `cells` | 칸 값의 리스트 | 칸과 그 값 | 1 |
| `cursor` | 커서가 있는 칸의 번호, 없으면 `None` | 칸의 네 모서리 괄호 | 2 |
| `lines` | 로직 줄의 리스트 | 오른쪽 로직 칸 | 2 |
| `register` | 레지스터의 값, 없으면 `None` | 레지스터 칸 | 3 |
| `position`, `total`, `step`, `steps`, `marks`, `limit` | 보이는 스텝, 마지막 스텝, 스텝마다의 자리, 갈 수 있는 끝 | 재생 막대와 `스텝 n / m`(게임은 `0:12 / 1:26` 꼴의 시간 글이고, 이 책은 시간 글(`time`)을 보내지 않아 스텝 글이 보인다) | 4 |
| `playing`, `speed` | 재생 중인가, 속도 | ▶와 속도 버튼 | 5 |
| `line` | 방금 한 줄의 번호 | 로직 칸의 밝은 줄 | 4 |
| `ran` | 스텝마다 한 줄의 번호. 웹 화면에 가지 않고 `link.py`가 로직 줄의 스텝을 셀 때 쓴다 | 재생 막대의 구간 | 4 |
| `verdict`, `cleared` | `"match"`, `"mismatch"`, `None`과 클리어했는가 | 판정과 큰 체크 | 6 |
| `carry`, `notice` | 올림, 멈춘 까닭 | 레지스터 옆 올림, 로직 칸의 알림 | 7 |
| `real_ns` | 걸린 시간 | 로직 아래 버튼 밑의 시간 | 더 해 보기 |

나머지 값과 메시지 수(`used`, `left`)는 `link.py`가 채운다.

## 더 볼 문서

- [메모리 게임 구조](PRACTICE.md): 파일마다 하는 일, 명령 목록, 로직, 판정, 제한, AI 함수
- [게임 설계](GAME_DESIGN.md): 메모리, 스텝, 판정 같은 게임 규칙

같은 파이썬 코드로 만든 웹 게임도 있다: [explain.unqbit.com](https://explain.unqbit.com)
