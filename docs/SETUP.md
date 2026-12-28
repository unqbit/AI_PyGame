# 내 PC에서 따라 하기

게임을 만든 코드를 내 PC에 받아, 설치하고, 테스트를 돌리고, 게임을 띄우는 순서다. 처음 해 보는 사람이 위에서부터 하나씩 따라 하면 된다. 서버를 맡는 사람의 명령은 [COMMANDS](COMMANDS.md)에 따로 있다.

명령은 **터미널**에 한 줄씩 넣고 Enter를 누른다. Windows는 PowerShell을 쓴다. 시작 메뉴에서 "PowerShell"을 찾아 연다. macOS는 "터미널" 앱을 쓴다. 명령마다 Windows 칸과 macOS·Linux 칸이 따로 있으면 내 PC의 것만 넣는다.

| 해 본 곳 | 결과 |
| :--- | :--- |
| Linux (Ubuntu 24.04, ARM64) | 아래 순서대로 새로 받아 테스트와 띄우기까지 된다 (2026-12-26) |
| Windows | 해 보지 않았다 |
| macOS | 해 보지 않았다 |

## 1. 준비물 설치

| 무엇 | 어디에 쓰나 | 받는 곳 |
| :--- | :--- | :--- |
| **Python 3.12 이상** | 게임 규칙을 돌리고 테스트한다 | [python.org](https://www.python.org/downloads/). Windows 설치 첫 화면에서 **Add python.exe to PATH**에 체크한다. Linux는 배포판의 `python3`과 `python3-venv` 패키지를 쓴다 |
| **Node.js 24** | 게임 페이지를 묶는다. 4단계(띄우기)에만 쓴다 | [nodejs.org](https://nodejs.org/)의 LTS 판 |
| **Git** (없어도 된다) | 저장소를 받는다 | [git-scm.com](https://git-scm.com/). 없으면 2단계에서 ZIP으로 받는다 |

설치한 뒤 터미널을 새로 열고 판 번호가 나오는지 본다.

| Windows | macOS·Linux |
| :--- | :--- |
| `py --version` | `python3 --version` |
| `node --version` | `node --version` |

## 2. 받기

Git이 있으면 받을 곳으로 가서 받는다. `AI_PyGame` 폴더가 생긴다.

```bash
git clone https://github.com/unqbit/AI_PyGame.git
```

Git이 없으면 [저장소 화면](https://github.com/unqbit/AI_PyGame)에서 **Code > Download ZIP**을 눌러 받고 압축을 푼다.

그다음 터미널에서 그 폴더로 들어간다. 아래 명령은 모두 이 폴더에서 한다.

```bash
cd AI_PyGame
```

ZIP으로 받았으면 폴더 이름이 `AI_PyGame-main`이다.

## 3. 설치

가상환경(`.venv` 폴더)을 만들고 그 안에 테스트 도구를 설치한다. 내 PC의 다른 Python에는 손대지 않는다.

| | Windows | macOS·Linux |
| :--- | :--- | :--- |
| 가상환경 만들기 | `py -m venv .venv` | `python3 -m venv .venv` |
| 설치 | `.venv\Scripts\python -m pip install -r requirements-dev.txt -e .` | `.venv/bin/python -m pip install -r requirements-dev.txt -e .` |

설치하는 것은 pytest와 ruff, 그리고 게임 코드(`python/aipygame/`)다. 게임 코드는 표준 라이브러리만 쓴다.

## 4. 테스트

| Windows | macOS·Linux |
| :--- | :--- |
| `.venv\Scripts\python -m pytest` | `.venv/bin/python -m pytest` |

마지막 줄에 `passed`가 나오고 `failed`가 없으면 된다. 테스트는 `tests/game/`에 있고, 메모리 파일과 게임 규칙을 화면 없이 검사한다.

## 5. 띄우기

게임 페이지를 묶어 `dist/` 폴더를 만들고, 내 PC에서 띄워 브라우저로 연다. 처음 한 번은 페이지가 쓰는 도구를 `web/node_modules/`에 설치한다.

| | Windows | macOS·Linux |
| :--- | :--- | :--- |
| 도구 설치(처음 한 번) | `npm.cmd ci --prefix web` | `npm ci --prefix web` |
| 묶기 | `.venv\Scripts\python tools\build_web.py` | `.venv/bin/python tools/build_web.py` |
| 띄우기 | `.venv\Scripts\python -m http.server 8090 --bind 127.0.0.1 --directory dist` | `.venv/bin/python -m http.server 8090 --bind 127.0.0.1 --directory dist` |

- 묶기는 처음에 브라우저용 Python(Pyodide, 약 6MB)을 GitHub에서 받아 `.cache/`에 둔다. 인터넷이 있어야 한다. 받은 파일이 저장소에 적힌 해시와 다르면 `MISMATCH`를 찍고 멈춘다.
- Windows에서 `npm` 대신 `npm.cmd`를 쓰는 것은, PowerShell이 스크립트 실행을 막아 둔 PC에서도 되게 하려는 것이다.
- 묶기(`tools/build_web.py`)는 Windows에서는 npm이 만드는 `esbuild.cmd`를 부르고, 파일을 늘 UTF-8로 읽고 쓴다. Windows의 기본 글자 인코딩이 UTF-8이 아니어도 한글이 깨지지 않게 하려는 것이다. Windows에서 돌려 보지는 않았다.
- 띄운 뒤 브라우저에서 `http://localhost:8090/`을 연다. 끌 때는 터미널에서 Ctrl+C를 누른다.

AI는 공개 사이트와 같은 방법으로 고른다([준비물](PLAY.md#준비물)). 키는 그 브라우저에만 남고, 띄운 내 PC의 서버도 키를 받지 않는다.

## 6. 고쳐 보기

메모리 하나를 JSON 파일로 만들어 `memories/`의 주제 폴더에 넣는다. 키와 규칙은 [메모리](PRACTICE.md#메모리)에 있다. 넣은 뒤 4단계의 테스트를 다시 돌리면 새 파일도 검사한다. 5단계의 묶기와 띄우기를 다시 하면 보드에 나온다.

## 안 될 때

| 보이는 것 | 할 것 |
| :--- | :--- |
| Windows에서 `py`가 없다고 나온다 | Python을 python.org 설치 파일로 다시 설치한다 |
| Windows에서 `python`을 치면 Microsoft Store가 열린다 | 이 문서처럼 `py`를 쓴다 |
| `venv`가 없다고 나온다(Linux) | 배포판의 `python3-venv` 패키지를 설치한다 |
| 묶기가 `run 'npm ci --prefix web' first`를 찍는다 | 5단계의 도구 설치를 먼저 한다 |
