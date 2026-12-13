# 공부하기

AI_PyGame은 플레이보다 **Python 공부**가 목적이다. 아래 노트북을 차례로 따라가면 맵부터 AI 연결, 그리기, 웹, 검사와 공개까지 이 게임을 같은 순서로 다시 만들 수 있다. 각 노트북은 게임의 실제 코드를 불러 쓰고, 같은 코드를 한 줄씩 직접 써 보게 한다.

처음이면 [Colab 쓰는 법](#colab-쓰는-법)부터 본다. 실제 AI를 부르는 것은 05뿐이고, 나머지는 키 없이 돈다. 게임을 먼저 해 보고 싶으면 [게임하기](PLAY.md)를 본다.

## 공부 순서

| | 노트북 | 열기 | 배우는 것 | 게임에서 쓰인 곳 |
| :--- | :--- | :--- | :--- | :--- |
| 00 | [시작하기](../notebooks/00_start.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/unqbit/AI_PyGame/blob/main/notebooks/00_start.ipynb) | 게임이 어떤 조각으로 되어 있나, 노트북에서 게임 코드 불러오기 | 저장소 전체 |
| 01 | [격자 맵과 캐릭터](../notebooks/01_world.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/unqbit/AI_PyGame/blob/main/notebooks/01_world.ipynb) | 화면 좌표계, `Enum`, `@dataclass(frozen=True)`, 가장자리에서 멈추기 | `game/aipygame/world.py` |
| 02 | [AI에게 규칙 알려 주기](../notebooks/02_rules.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/unqbit/AI_PyGame/blob/main/notebooks/02_rules.ipynb) | 시스템 프롬프트, 도구 정의와 JSON Schema, 위치 메모 | `game/aipygame/rules.py` |
| 03 | [AI의 명령을 검사하고 실행하기](../notebooks/03_tool_calls.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/unqbit/AI_PyGame/blob/main/notebooks/03_tool_calls.ipynb) | 밖에서 온 값 검사, `bool`도 `int`인 함정, 오류를 AI에게 돌려주기 | `game/aipygame/turns.py` |
| 04 | [대화 한 차례 돌려 보기](../notebooks/04_session.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/unqbit/AI_PyGame/blob/main/notebooks/04_session.ipynb) | 도구 루프, 가짜 AI로 한 판, 중간 메모 숨기기, 루프 상한 | `game/aipygame/session.py` |
| 05 | [진짜 Claude와 연결하기](../notebooks/05_claude_api.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/unqbit/AI_PyGame/blob/main/notebooks/05_claude_api.ipynb) | Messages API 요청 본문, `stop_reason`, Colab 비밀로 키 넣기, 공식 SDK | `game/aipygame/providers/anthropic.py`, `web/src/bridge.js` |
| 06 | [pygame으로 맵 그리기](../notebooks/06_pygame.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/unqbit/AI_PyGame/blob/main/notebooks/06_pygame.ipynb) | pygame-ce Surface, 화면 없이 PNG로 그리기, 미끄러지는 이동, 게임 루프 | `game/main.py`의 `draw`, `main` |
| 07 | [브라우저에서 돌리기](../notebooks/07_web.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/unqbit/AI_PyGame/blob/main/notebooks/07_web.ipynb) | pygbag, Python과 페이지 사이의 ASCII JSON, UTF-8 깨짐, CSP와 키 보호 | `game/main.py`, `web/`, `tools/build_web.py` |
| 08 | [검사하고 공개하기](../notebooks/08_test_deploy.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/unqbit/AI_PyGame/blob/main/notebooks/08_test_deploy.ipynb) | pytest, ruff, 브라우저 검사, CI, 정적 배포와 HTTPS | `tests/`, `tools/check_web.py`, `.github/`, `deploy/` |

노트북은 모두 맵 게임을 기준으로 쓴 것이다. 공개 페이지의 연습장(실험 중, [연습장 구조](PRACTICE.md))은 아직 노트북이 없고, 판이 생길 때마다 천천히 더한다.

노트북을 다 따라간 뒤에는 [ARCHITECTURE의 결정 기록](ARCHITECTURE.md#결정-기록)을 읽는다. 각 선택의 까닭이 거기 있다.

### 노트북이 자라는 방식

게임 코드는 초보자가 읽고 따라 쓸 수 있게 쉽게 쓴다([D43](ARCHITECTURE.md#결정-기록)). 게임에 새 기능이 들어와 코드가 새 개념(예: 집합, `enumerate`, `setTimeout`)을 쓰면, 그 개념을 맞는 노트북에 같은 변경 안에서 더한다. 다음에 더할 개념은 [게임 설계의 코드에 들어갈 자리](GAME_DESIGN.md#코드에-들어갈-자리) 표 마지막 열에 있다.

## Colab 쓰는 법

노트북은 [Google Colab](https://colab.research.google.com/)에서 연다. Colab은 브라우저에서 Python 노트북을 돌려 주는 무료 서비스라 내 컴퓨터에 아무것도 설치하지 않아도 된다.

### 준비물

- **Google 계정** 하나. Colab에 로그인하는 데 쓴다.
- **Claude API 키**는 [05](../notebooks/05_claude_api.ipynb)에서 실제 AI를 불러 볼 때만 필요하다. 나머지 노트북은 키 없이 돈다.

### 노트북 열기

세 가지 길이 있다. 셋 다 같은 노트북이 열린다.

1. **배지** — 위 [공부 순서](#공부-순서) 표나 각 노트북 맨 위의 **Open in Colab** 배지를 누른다.
2. **주소** — `https://colab.research.google.com/github/unqbit/AI_PyGame/blob/main/notebooks/<파일 이름>`을 연다. 예: `.../notebooks/01_world.ipynb`.
3. **Colab 메뉴** — Colab에서 `파일 → 노트북 열기 → GitHub` 탭을 고르고 `unqbit/AI_PyGame`을 넣으면 노트북 목록이 나온다.

저장소가 공개라 GitHub 로그인은 필요 없다.

### 사본 저장하기

GitHub에서 연 노트북은 고쳐서 돌릴 수는 있지만, 닫으면 고친 것이 사라진다. 남기고 싶으면 `파일 → Drive에 사본 저장`을 한다. 사본은 내 Google Drive의 `Colab Notebooks` 폴더에 저장되고, 저장소의 원본은 바뀌지 않는다.

### 칸 실행하기

- 칸을 고르고 `Shift + Enter`를 누르면 실행하고 다음 칸으로 간다. 칸 왼쪽의 ▶ 버튼도 같다.
- **위에서부터 차례로** 실행한다. 맨 위의 **준비** 칸이 게임 코드를 받아 오고, 뒤 칸들은 앞 칸이 만든 값을 쓴다.
- 한 번에 다 돌리려면 `런타임 → 모두 실행`을 쓴다.
- 처음 실행하면 "GitHub에서 가져온 노트북"이라는 경고가 나올 수 있다. 이 저장소의 노트북이 맞으면 `무시하고 계속`을 누른다.

### 런타임

노트북의 코드는 Google 서버의 가상 컴퓨터(런타임)에서 돈다.

| 하고 싶은 것 | 메뉴 |
| :--- | :--- |
| 변수를 다 지우고 처음부터 | `런타임 → 세션 다시 시작` 뒤 준비 칸부터 다시 |
| 설치한 패키지까지 다 지우기 | `런타임 → 런타임 연결 해제 및 삭제` |
| Python 판 확인 | [00](../notebooks/00_start.ipynb)의 코드 둘러보기 칸이 출력한다 |

오래 두면 런타임이 끊긴다. 다시 연결되면 준비 칸부터 다시 실행한다. 게임 코드는 Python 3.12 이상이 필요하다.

05, 06, 08은 필요한 패키지(`anthropic`, `pygame-ce`, `ruff`)를 판을 고정해 설치하는 칸이 있다. 이 칸은 Colab에서만 설치한다.

### API 키 넣기

키는 비밀번호와 같다. **노트북 칸에 직접 쓰지 않는다.** 노트북을 저장하거나 공유하면 키도 함께 나간다.

1. [Claude Console](https://platform.claude.com/)에서 API 키를 만든다. 요청마다 그 계정으로 비용이 나간다.
2. Colab 왼쪽 막대의 **열쇠 아이콘(보안 비밀)**을 누른다.
3. `새 보안 비밀 추가`로 이름 `ANTHROPIC_API_KEY`, 값에 키를 넣는다.
4. 그 줄의 **노트북 액세스**를 켠다.

[05](../notebooks/05_claude_api.ipynb)의 키 읽는 칸이 `google.colab.userdata`로 이 값을 읽는다. 보안 비밀은 Colab 계정에 저장되고 노트북 파일에는 들어가지 않는다. 다 쓰고 나면 보안 비밀을 지우거나 Console에서 키를 없앨 수 있다.

### 내 컴퓨터에서 열기

저장소를 받아 Jupyter나 VS Code로 노트북을 열어도 된다. 준비 칸이 저장소 안의 `game/`을 찾아 쓴다. 의존성은 [COMMANDS의 개발 환경 만들기](COMMANDS.md#개발-환경-만들기)대로 설치한다. 05에서 실제 AI를 부르려면 환경 변수 `ANTHROPIC_API_KEY`에 키를 두고 `anthropic` 패키지를 설치한다.

### 막혔을 때

| 증상 | 할 것 |
| :--- | :--- |
| `ModuleNotFoundError: aipygame` | 준비 칸을 먼저 실행한다 |
| `NameError` | 위 칸을 건너뛰었다. 위에서부터 다시 실행한다 |
| 06에서 pygame 관련 오류 | `런타임 → 세션 다시 시작` 뒤 준비 칸부터 다시 |
| 05에서 `No API key` | 보안 비밀 이름이 `ANTHROPIC_API_KEY`인지, 노트북 액세스가 켜졌는지 본다 |
