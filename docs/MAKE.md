# 게임 직접 만들어보기

Explain It to Me의 메모리 화면을 파이썬으로 직접 만든다. 화면 자체(칸, 커서, 버튼, 대화창)는 완성된 웹 화면을 그대로 받아 쓰고, 그 화면에 무엇을 보일지 정하는 파이썬만 쓴다. 파이썬은 브라우저 안에서 돈다. pygame처럼 따로 설치할 것은 없다.

단계마다 그림, 완성된 코드, 줄마다 설명, 바뀐 화면 순으로 읽는다. 단계마다의 완성된 코드는 `make/steps/`에 있다. `tests/test_make.py`가 이 문서의 코드가 그 파일에 그대로 있는지, 그 코드가 화면 값을 맞게 만드는지 본다.

| 단계 | 화면에 생기는 것 | 쓰는 파일 |
| :--- | :--- | :--- |
| [0](#0-준비) | 빈 메모리 화면 | `make/steps/step0_ready.py` |
| [1](#1-메모리-그리기) | 칸과 시작값 | `make/steps/step1_memory.py` |
| [2](#2-커서-이동) | 커서 | `make/steps/step2_cursor.py` |
| 3 | 읽기와 쓰기 | 아직 없다 |
| 4 | 한 단계씩 재생 | 아직 없다 |
| 5 | 클리어 | 아직 없다 |
| 6 | 나머지 명령 | 아직 없다 |
| 7 | AI에게 말하기 | 아직 없다 |

클리어 뒤에는 실행한 파이썬 줄을 모아 코드 하나로 보는 것을 더 해 본다.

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

받은 웹 화면은 `make/web/`에 둔다. 웹 화면을 내려받는 곳은 아직 정하지 않았다([Q87](../QUESTIONS.md)). 저장소에서 웹 화면을 빌드했다면(`dist/`) `start.py`가 그것을 쓴다.

### 켜기

Windows에서는 `make` 폴더의 `start.py`를 더블클릭한다. macOS와 Linux에서는 `make` 폴더에서 `python3 start.py`를 돌린다. 검은 창이 열리고 브라우저가 저절로 열린다.

```text
게임 주소: http://127.0.0.1:8000/
쓰는 코드: game.py
이 창을 닫으면 게임이 꺼져요.
```

검은 창은 닫지 않고 둔다. 이 창이 게임을 내주고 있고, 고친 파일에 문법 오류가 있으면 여기에 짧게 알린다. 켜다가 오류로 멈추면 까닭을 보이고 Enter를 누를 때까지 창을 닫지 않는다.

브라우저에서 `시작`, 보드에서 메모리 00, 키 고르기 창에서 `키 없이 보기`를 누르면 메모리 화면이 나온다. `python3 start.py steps/step1_memory.py`처럼 파일을 주면 `game.py` 대신 그 파일로 켠다.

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

<img src="images/make-web-step0.png" alt="메모리 화면. 칸이 하나도 없고 로직도 비어 있다." width="640">

`game.py`를 고치고 저장한 뒤 브라우저를 새로고침하면 고친 코드로 다시 그린다. 고친 코드에서 오류가 나면 메모리 화면의 로직 칸과 대화창에 `game.py 3줄: NameError: name 'celss' is not defined`처럼 파일 이름, 줄 번호, 오류가 보인다. 문법 오류는 검은 창에도 `game.py 1줄: 문법 오류 (expected ':')`처럼 보인다.

## 1. 메모리 그리기

<img src="images/make-web-memory.svg" alt="시작값을 칸에 넣는 그림. 메모리 파일의 size 8과 start {&quot;00&quot;: 3}에서 여덟 칸이 생기고 0번 칸에만 3이 들어간다. cells = [3, 0, 0, 0, 0, 0, 0, 0]이다.">

메모리 파일에는 칸 수(`size`)와 시작값(`tests`의 첫 `start`)이 있다. 메모리 00의 파일은 이렇다.

```json
"size": 8,
"tests": [
  {"start": {"00": 3}, "expected": {"01": 3}},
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

- `cells = [0] * memory["size"]` 칸 수만큼 0이 든 리스트를 만든다. 메모리 00은 `[0, 0, 0, 0, 0, 0, 0, 0]`이다.
- `start = memory["tests"][0]["start"]` 첫 시작값 `{"00": 3}`을 꺼낸다.
- `for address, value in start.items():` 주소와 값을 하나씩 꺼낸다. 메모리 00에서는 `"00"`과 `3` 한 번이다.
- `cells[int(address, 16)] = value` 주소는 16진수 글이라 `int(address, 16)`으로 수로 바꾼다. `"00"`은 0, `"0A"`는 10이다. 그 칸에 값을 넣는다.
- `return {"cells": cells}` 칸 값을 화면에 보낸다. 화면은 이 리스트 하나로 칸을 그린다.

### 바뀐 화면

<img src="images/make-web-step1.png" alt="메모리 화면. 여덟 칸이 있고 0번 칸에 3, 나머지는 0이다. 1번 칸은 파랗게 칠해져 있다." width="640">

1번 칸이 파란 것은 판정하는 칸(`expected`의 `"01"`)이라서다. 이것은 `link.py`가 메모리 파일에서 채운다.

## 2. 커서 이동

<img src="images/make-web-cursor.svg" alt="move 03이 커서를 옮기는 그림. 줄 move 03을 낱말로 나누면 move와 03이고, 03을 16진수로 읽으면 3이다. 커서 괄호가 3번 칸에 놓인다. cursor = 3이다.">

로직은 명령 한 줄씩의 리스트다. 명령은 영어로 쓴다. 이 단계에서는 커서를 옮기는 `move 주소` 하나만 읽는다. 로직은 아직 AI가 아니라 `game.py`에 직접 적어 둔다.

### 완성된 코드

<!-- 코드: make/steps/step2_cursor.py -->
```python
LOGIC = ["move 03"]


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

- `LOGIC = ["move 03"]` 돌릴 로직이다. 줄이 여럿이면 차례대로 읽는다.
- 칸을 만드는 네 줄은 1단계와 같다.
- `cursor = None` 처음에는 커서가 없다. `None`이면 화면에 커서를 그리지 않는다.
- `words = line.split()` 줄을 빈칸으로 나눈다. `"move 03"`은 `["move", "03"]`이 된다.
- `if words[0] == "move":` 첫 낱말이 명령이다. `move`일 때만 커서를 옮긴다.
- `cursor = int(words[1], 16)` 둘째 낱말이 주소다. 16진수로 읽어 커서를 그 칸에 둔다.
- `return {"cells": cells, "cursor": cursor, "lines": LOGIC}` 칸, 커서, 로직을 보낸다. `lines`는 오른쪽의 로직 칸에 줄마다 보인다.

### 바뀐 화면

<img src="images/make-web-step2.png" alt="메모리 화면. 3번 칸에 초록 커서 괄호가 있고, 오른쪽 로직 칸에 1 move 03이 보인다." width="640">

## 화면 값

`screen`이 돌려주는 딕셔너리의 이름은 웹 화면이 그리는 값의 이름이다. 지금까지 쓴 것은 셋이다.

| 이름 | 값 | 화면 |
| :--- | :--- | :--- |
| `cells` | 칸 값의 리스트 | 칸과 그 값 |
| `cursor` | 커서가 있는 칸의 번호, 없으면 `None` | 칸의 네 모서리 괄호 |
| `lines` | 로직 줄의 리스트 | 오른쪽 로직 칸 |

나머지 값(레지스터, 재생 막대, 판정 등)은 `link.py`가 비어 있는 값으로 채운다.

## 더 볼 문서

- [메모리 게임 구조](PRACTICE.md): 파일마다 하는 일, 명령 목록, 로직, 판정, 제한, AI 함수
- [게임 설계](GAME_DESIGN.md): 메모리, 스텝, 판정 같은 게임 규칙

같은 파이썬 코드로 만든 웹 게임도 있다: [explain.unqbit.com](https://explain.unqbit.com)
