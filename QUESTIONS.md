# 질문

아직 정하지 않은 것들. 대화 중 언제든 `Q65: A`처럼 번호와 함께 답하면 된다. 답이 정해지면 [ARCHITECTURE 결정 기록](docs/ARCHITECTURE.md)으로 옮기고 여기서 지운다.

새 질문은 지금까지 쓴 가장 큰 번호 다음을 받는다(Q80). 답한 질문의 번호는 다시 쓰지 않는다.

---

## Q12. 개발 서버의 Node 판을 CI와 맞추는가

웹 빌드(`npm ci`, esbuild)에 쓰는 Node가 개발 서버는 Ubuntu 패키지의 v18.19.1이고, CI는 24다(`.github/workflows/ci.yml`). 서버에서도 빌드와 브라우저 검사는 통과한다 (2026-12-12). 다만 Node 18은 지원이 끝난 판이고, 두 곳의 판이 다르면 한쪽에서만 깨지는 일이 생길 수 있다.

- **고를 것**
  - **그대로 둔다**: 서버 빌드가 통과하는 동안은 손대지 않는다.
  - **작업 계정에 Node 24를 둔다**: nodejs.org의 공식 바이너리를 작업 계정 홈 아래에 풀거나 nvm을 쓴다. sudo가 필요 없고 시스템 Node는 그대로다.
  - **관리 계정이 시스템 Node를 올린다**: 서버의 모든 계정이 영향을 받는다.
- **추천**: 작업 계정에 Node 24를 둔다. CI와 같은 판이 되고 다른 계정을 건드리지 않는다.
- **영향**: [COMMANDS](docs/COMMANDS.md)의 웹 빌드 절.

---

## Q13. 플레이 중에 무엇을 더 보여 주는가

이 게임은 플레이보다 공부가 목적이다. 플레이 자체가 공부가 되게 더할지 남은 것은 둘이다.

- **고를 것** (여럿을 고를 수 있다)
  - **들여다보기 창**: 플레이 중에 AI에게 간 요청 본문, AI의 답, 엔진이 돌려준 결과와 판정을 옆에서 보여 준다.
  - **프롬프트 바꿔 보기**: 페이지에서 시스템 프롬프트를 고쳐 AI의 행동이 어떻게 바뀌는지 본다. 키를 쓰는 사람의 비용이 늘 수 있고, 규칙을 깨려는 프롬프트를 넣어도 엔진이 막는 것을 보여 줄 수 있다([D31](docs/ARCHITECTURE.md)).
- **영향**: `web/template.html`, `web/src/`, `game/main.py`, [WEB](docs/WEB.md).

---

## Q22. 메모리 진행을 기억하는가

지금은 깬 기록을 어디에도 남기지 않는다. 페이지 사이에 기록을 넘길 곳이 없어 보드 페이지에 깬 표시가 없고, 풀 수 있는 메모리는 모두 열려 있다([D107](docs/ARCHITECTURE.md)). 푼 메모리를 브라우저의 `localStorage`에 남길지 정한다. 깬 기록, DB, 기록 경쟁은 보류다(2026-12-18). 키를 다루는 규칙([D8](docs/ARCHITECTURE.md), [D103](docs/ARCHITECTURE.md))과는 따로이고, 남기는 것은 진행만이다. 서버에는 올리지 않는다([D33](docs/ARCHITECTURE.md)).

- **고를 것**: 기억하지 않는다, 브라우저에 진행만 남긴다.
- **영향**: `web/src/board.js`, `web/src/memory.js`, `tools/build_web.py`, [게임하기](docs/PLAY.md).

---

## Q35. 이번에 코드로 옮기며 정한 세부

D53~D59를 코드로 옮기며 결정에 적히지 않은 곳을 아래처럼 정했다. 맞는지, 바꿀지 하나씩 답하면 된다.

| | 지금 코드 | 다른 길 |
| :--- | :--- | :--- |
| 2 | 메시지를 다 써도 실행, 되감기, `/help`는 된다. 막는 것은 AI에게 보내는 것뿐이다 | 다시 하기 말고는 모두 막는다 |
| 3 | 틀렸을 때 AI에게 이유를 묻는 결과 알림은 메시지 횟수와 토큰에 세지 않는다. 키 없이 보기에서는 보내지 않는다 | 결과 알림도 한 번으로 센다 |
| 4 | `line`은 명령을 쓰는 꼴(`커서 주소`), `tip`은 새 명령 팁이자 AI가 읽는 설명이다. 설명서 목록에는 꼴과 스텝만 보인다 | 명령마다 설명을 따로 둔다 |
| 5 | AI는 그 메모리에서 쓸 수 있는 명령만 읽는다 | 명령 목록 전체를 읽고, 쓸 수 없는 것은 실행이 거절한다 |
| 7 | AI 답 길이 상한은 1024토큰이다(요청의 `max_tokens`) | 다른 값 |

- **영향**: `game/debugger.py`, `game/main.py`, `game/aipygame/ai_prompt.py`, [게임 설계](docs/GAME_DESIGN.md).

---

## Q36. 판정과 PC 화면의 남은 세부

성공 판정([D55](docs/ARCHITECTURE.md))과 PC 화면 시안(디자인 캔버스의 PC 시안 석 장: 재생 중, 성공, 칸 정보 창)에서 아직 답이 필요한 것이다. 시안은 가운데 위에 밝은 재생 화면(메모리 가로 0~F 16칸)과 그 아래 결과 줄·기대값 줄, 그 아래 AI 대화창, 오른쪽에 위아래를 다 차지하는 로직 목록을 둔다.

| | 시안 | 다른 길 |
| :--- | :--- | :--- |
| 4 | 칸 정보 창은 누른 칸 바로 아래에 뜨고, 바깥을 누르거나 Esc로 닫는다 | 오른쪽 칸에 고정해 보인다 |

- 판정을 부르는 말은 `일치`와 `불일치`로 정했다([D67](docs/ARCHITECTURE.md), [D114](docs/ARCHITECTURE.md)).
- 2(건너뛰어 끝에 닿았을 때의 판정)와 3(테스트 목록의 꼴)은 답했다. 클리어 전에는 재생 막대가 꺼져 있어 건너뛸 수 없고([D121](docs/ARCHITECTURE.md)), 검증 도구가 시작값을 바꿔 가며 판정한다([D120](docs/ARCHITECTURE.md)).
- **지금 코드(임시)**: 4의 정보 창은 아직 없다. 전체 화면에서는 정보 창을 열지 않는다([D70](docs/ARCHITECTURE.md)).

- **영향**: `web/template.html`, `web/src/`, `game/debugger.py`, `game/aipygame/cpu.py`, `memories/`, `tools/check_web.py`, [게임 설계](docs/GAME_DESIGN.md), [PLAY](docs/PLAY.md).

---

## Q39. 폰 화면의 남은 세부

폰 화면([D114](docs/ARCHITECTURE.md))과 틀렸을 때([D67](docs/ARCHITECTURE.md))를 코드에 넣으며 결정에 없던 곳이다. "지금 코드" 칸은 써 보고 고르기 위해 **임시로** 넣은 것이다. 하나씩 답하면 된다.

| | 정할 것 | 지금 코드(임시) |
| :--- | :--- | :--- |
| 7 | 폰에서 칸을 눌렀을 때 정보 창([D62](docs/ARCHITECTURE.md))의 모양과 자리 | 없다 |
| 8 | 메모리를 밀 수 있다는 것을 어떻게 알리는가 | 따로 알리지 않는다. 밀면 `따라가기` 버튼이 나온다 |
| 9 | 폰을 가로로 들었을 때(전체 화면이 아닐 때)의 배치 | 세로와 같은 배치라 탭 내용 자리가 좁다 |

- **영향**: `web/template.html`, `web/src/`, `tools/check_web.py`, [게임 설계의 폰 화면](docs/GAME_DESIGN.md#폰-화면), [PLAY](docs/PLAY.md).

---

## Q43. 다시 하기 횟수를 제한하는가

지금 `다시 하기`는 몇 번이든 된다([D57](docs/ARCHITECTURE.md)). 사용자가 나중에 다시 정하기로 했다(2026-12-15).

- **영향**: `game/debugger.py`, `game/aipygame/cpu.py`, 메모리 파일의 `limits`, [게임 설계의 다시 하기](docs/GAME_DESIGN.md#다시-하기).

---

## Q46. 잠금 없이 추천 순서만 두는가

지금은 깬 기록이 없어 풀 수 있는 메모리가 모두 열려 있다([D107](docs/ARCHITECTURE.md)). 깬 기록([Q22](#q22-메모리-진행을-기억하는가))을 정하면 다시 고른다.

- **고를 것**: 지금처럼 차례로 연다, 모두 열어 두고 추천 순서만 보인다. 필요한 명령이 없는 메모리([D80](docs/ARCHITECTURE.md))은 어느 쪽이든 풀 수 없다.
- **영향**: `tools/build_web.py`, `web/src/board.js`, `tools/check_web.py`, [게임 설계](docs/GAME_DESIGN.md).

---

## Q47. 플레이어가 만든 메모리를 나누게 하는가

서버에는 아무것도 올리지 않는다([D33](docs/ARCHITECTURE.md)). 플레이어가 만든 메모리를 다른 사람과 나누게 할지, 한다면 어떤 길로 할지 정하지 않았다.

- **영향**: `game/aipygame/memories.py`, `web/src/`, [게임 설계](docs/GAME_DESIGN.md).

---

## Q48. AI 연결을 코드로 옮기기 전에 정할 것

AI 연결 설계([D16](docs/ARCHITECTURE.md), [D97](docs/ARCHITECTURE.md), [D99](docs/ARCHITECTURE.md))에서 아직 답이나 확인이 필요한 곳이다. 알아본 사실은 [WEB](docs/WEB.md#알아본-것)에 있다.

| | 정할 것 | 무엇이 걸리나 |
| :--- | :--- | :--- |
| 2 | `내 컴퓨터`가 되지 않는 브라우저를 어떻게 하는가 | Safari는 HTTPS 페이지에서 `http://localhost`로 가는 요청을 막는 것으로 보이고, Chrome은 142부터 허락을 묻는다. 실제 브라우저로 확인하지 않았다 |
| 3 | 모델 목록에서 무엇을 먼저 고른 채로 두고, 무엇을 거르는가 | 지금은 불러온 목록의 이름순 첫 모델을 넣고 거르지 않는다. OpenAI의 목록에는 대화를 하지 못하는 모델도 섞일 수 있다 |
| 4 | 로직을 받는 글 형식의 꼴, 형식이 어긋났을 때 다시 묻는 횟수. 지금은 도구 호출로 받아, 도구를 부르지 못하는 로컬 모델은 로직을 적지 못한다 | 다시 물을 때마다 플레이어의 비용이 든다. 지금 한 차례 상한은 16번이다 |
| 6 | 맨 위 안내([D94](docs/ARCHITECTURE.md))를 AI마다 다르게 적는가 | "워크스페이스"는 Anthropic의 말이다. `내 컴퓨터`에는 키가 없고, 지금은 새 키 칸에서 내 컴퓨터를 고를 때만 따로 안내가 나온다 |

- **영향**: `web/template.html`, `web/src/`, `web/providers.json`, `tools/build_web.py`, `tools/check_web.py`, `game/main.py`, `game/aipygame/`, [WEB](docs/WEB.md), [PLAY](docs/PLAY.md).

## Q49. 웹 묶음에서 egg-info를 빼는가

웹 빌드가 `game/`을 통째로 `game.tar.gz`에 묶어, 개발 설치가 만든 `game/aipygame.egg-info/`(README 사본 포함)도 플레이어에게 함께 내려간다. 공개 사이트에 올라가 있는 `game.tar.gz`에는 `assets/aipygame.egg-info/`가 있다 (2026-12-18). 지금 개발 서버의 `game/`에는 egg-info가 없어, 0.6.22로 새로 만든 `dist/game.tar.gz`에는 들어 있지 않다 (2026-12-18). `pip install -e .`를 다시 하면 `game/` 안에 다시 생긴다. 비밀은 없고 크기는 몇 KB다. `game/build/`도 `game/` 안에 생긴다.

| | 길 | 무엇이 걸리나 |
| :--- | :--- | :--- |
| 1 | 그대로 둔다 | 플레이어에게 쓸모없는 파일이 함께 간다 |
| 2 | 빌드가 묶기 전에 빼거나, pygbag에 뺄 것을 알린다 | 빌드 코드가 길어질 수 있다. 쉬운 코드 원칙([D43](docs/ARCHITECTURE.md))과 견준다 |

- **영향**: `tools/build_web.py`, [COMMANDS의 웹 빌드](docs/COMMANDS.md#웹-빌드).

---

## Q51. 내 컴퓨터에서 Python만으로 하는 판을 두는가

지금은 자기 AI로 메모리 하나를 하려면 Python, pygbag, Node.js, JavaScript를 모두 지난다. 12-17 단순화 안은 같은 규칙 코드(`memories.py`, `cpu.py`, `ai_prompt.py`)를 불러 쓰는 `play.py`(터미널에서 AI와 플레이)와 `window.py`(pygame 창에 메모리 그리기)를 저장소 맨 위에 두자고 했다. 당시 저장소 밖에서 만든 시험판은 각각 66줄, 31줄이었고 가짜 AI로 거절, 불일치, 성공까지 됐다. 실제 AI로는 해 보지 않았다. 저장소에는 없다.

| | 정할 것 | 무엇이 걸리나 |
| :--- | :--- | :--- |
| 1 | `play.py`를 두는가 | 초급자가 Python만 보고 플레이, 메모리 만들기, 자기 AI를 따라 만들 수 있다. 키는 `getpass`로 받고 파일에 적지 않는다 |
| 2 | 화면은 터미널인가 pygame 창인가 | 안은 터미널을 먼저, pygame 창을 다음에 두자고 했다([Q54](#q54-pygame을-무엇에-쓰는가)) |
| 3 | 폴더를 초급자가 볼 것과 안 봐도 되는 것으로 다시 나누는가(`memories/`를 `game/aipygame/` 안으로, `play.py`와 `window.py`를 맨 위로, `docs/learn/`) | 파일이 줄어든 뒤에 옮겨야 두 번 일하지 않는다. 학습 자료([D6](docs/ARCHITECTURE.md))와 함께 본다 |
| 4 | 초급 쪽은 설치(`pip install -e .`) 없이 돌게 하는가 | `setuptools` 설치가 빠지면 테스트가 `aipygame`을 찾는 방법을 바꿔야 한다 |

- **영향**: 저장소 맨 위, `game/aipygame/`, `tests/`, [COMMANDS](docs/COMMANDS.md), [README](README.md).

## Q52. 확정한 웹 화면을 어디까지 단순하게 하는가

웹 코드는 `web/src/`와 `web/css/`를 합쳐 2250줄이고 그 가운데 `screen.js`가 737줄이다 (2026-12-19). 12-17 단순화 안이 줄일 수 있다고 본 곳은 모두 이미 확정한 화면 결정을 되돌리는 일이다. 줄 수는 그때 다른 파일 구조에서 어림한 것이다.

| | 줄일 것 | 대신 | 되돌리는 결정 |
| :--- | :--- | :--- | :--- |
| 1 | 메모리 끌기, 휠과 두 손가락 크기 바꾸기, 커서 따라가기 | 브라우저 기본 스크롤과 `scrollIntoView` | [D69](docs/ARCHITECTURE.md), [D78](docs/ARCHITECTURE.md), [D79](docs/ARCHITECTURE.md) |
| 2 | 전체 화면과 저절로 숨는 조작 막대 | 없애거나 같은 화면을 그대로 전체 화면으로 | [D70](docs/ARCHITECTURE.md) |
| 3 | 폰의 메모리 손잡이, 페이지 고정 | 위에서 아래로 놓고 페이지를 스크롤 | [D114](docs/ARCHITECTURE.md), [D83](docs/ARCHITECTURE.md), [D90](docs/ARCHITECTURE.md) |
| 4 | 메모리처럼 생긴 보드 | 메모리 버튼 목록 | [D73](docs/ARCHITECTURE.md), [D76](docs/ARCHITECTURE.md) |
| 5 | SVG로 그린 메모리 | HTML 표. 1과 함께 해야 한다 | — |
| 6 | 재생 속도 바꾸기 등 디버거의 재생 상태(`debugger.py`) | 속도 바꾸기를 빼고 남기기 | [D54](docs/ARCHITECTURE.md) |

- 안의 권함은 2와 1부터 줄이고, 3은 써 보며 정하는 것이었다.
- **영향**: `web/src/`, `web/css/`, `web/parts/`, `game/debugger.py`, `tools/check_web.py`, [WEB](docs/WEB.md), [게임 설계](docs/GAME_DESIGN.md).

## Q53. Anthropic 형식도 SDK 대신 fetch로 보내는가

OpenAI 호환 형식은 이미 브라우저 기본 `fetch`로 보내고, Anthropic 형식만 공식 JavaScript SDK를 쓴다([D9](docs/ARCHITECTURE.md)). SDK를 묶은 `dist/memory.js`는 약 435KB다 (2026-12-18). SDK를 빼면 esbuild와 Node.js도 빌드에서 뺄 수 있는지 함께 본다.

- **고를 것**: SDK를 그대로 둔다(공식 방식, 다시 시도와 오류 나누기를 SDK가 한다) / `fetch`로 바꾼다(내려받기가 줄고 두 형식이 같은 방식이 된다. D9를 바꾸고 다시 시도와 오류 나누기를 직접 적는다).
- **영향**: `web/src/ai.js`, `web/package.json`, `tools/build_web.py`, [WEB](docs/WEB.md), [Q12](#q12-개발-서버의-node-판을-ci와-맞추는가).

## Q54. pygame을 무엇에 쓰는가

이름은 Pygame 게임이지만 화면은 모두 SVG와 JavaScript가 그리고, pygame은 숨긴 1×1 창, 탭 제목, 게임 반복의 시계에만 쓴다(`game/main.py`). 이 코드로는 pygame의 그리기와 입력을 배울 수 없다.

- **고를 것**: 지금처럼 둔다 / 내 컴퓨터용 pygame 창([Q51](#q51-내-컴퓨터에서-python만으로-하는-판을-두는가)의 `window.py`)에서 제대로 쓴다 / 웹에서 빼고 순수 Python으로 돌린다(pygame-ce 휠 약 1.5MB와 켜는 시간 일부가 준다. CSP의 `'unsafe-eval'`을 뺄 수 있는지는 해 보지 않았다).
- **영향**: `game/main.py`, `requirements*.txt`, `tools/build_web.py`, [README](README.md), [D2](docs/ARCHITECTURE.md), [D7](docs/ARCHITECTURE.md).

## Q55. 테스트만 쓰는 코드를 두는가

게임은 쓰지 않고 테스트만 쓰는 이름이 있다.

| | 무엇 | 무엇이 걸리나 |
| :--- | :--- | :--- |
| 1 | `cpu.COMMANDS`(명령 이름 넷) | `tests/test_cpu.py`만 쓴다. 새 명령마다 이름을 `commands.json`, `cpu.do_command`, 여기 세 곳에 적게 한다. 빼면 그 테스트를 "명령마다 실제로 실행해 보기"로 바꾼다 |
| 2 | `cpu.judge_all` | `tests/test_memories.py`만 쓴다. 게임의 검증은 고른 여덟 벌마다 `judge`를 부른다([D127](docs/ARCHITECTURE.md)) |
| 3 | 주소 검사 둘: `memories.address_in`과 `cpu.parse_address` | 거의 같은 일을 한다. 오류 문구가 달라 하나로 합쳐도 줄어드는 것이 작다 |

- **영향**: `game/aipygame/cpu.py`, `game/aipygame/memories.py`, `tests/`.

## Q56. 브라우저 검사를 줄이는가

`tools/check_web.py`는 2133줄이고 `main` 함수 하나가 350줄이다 (2026-12-19). 실패를 리스트에 손으로 모은다.

- **고를 것**: 그대로 둔다 / 키, 메모리, 보드, 폰처럼 일별로 나눈다(게임에는 영향 없음) / `pytest-playwright`의 `expect`로 옮긴다(의존성 하나가 늘고, 키를 지키는 검사를 빠짐없이 옮겨야 한다). [Q52](#q52-확정한-웹-화면을-어디까지-단순하게-하는가)로 화면을 줄이면 검사도 함께 준다.
- **영향**: `tools/check_web.py`, `requirements-check.txt`, [COMMANDS의 브라우저 검사](docs/COMMANDS.md#브라우저-검사).

## Q57. 따라 만드는 사람을 위해 무엇을 더 갖추는가

12-17 점검에서 공개 저장소로 남은 빈 곳이다.

| | 무엇 | 지금 |
| :--- | :--- | :--- |
| 1 | 함께 내주는 pygame-ce, CPython, Anthropic SDK의 라이선스 글 | 저장소의 `LICENSE`(MIT)는 우리 코드의 것이다. 함께 내주는 것의 라이선스를 어디에 어떻게 두어야 하는지 정리하지 않았다 |
| 2 | 다른 컴퓨터에서 따라 해 보기 | 명령이 Linux 꼴(`.venv/bin/`)뿐이고 다른 컴퓨터나 Windows에서 해 본 적이 없다 |
| 3 | GitHub 저장소 설명과 주소 칸 | 사람이 바꾼다. 12-17에는 설명이 옛 것이고 주소가 비어 있었다. 그 뒤로 확인하지 않았다 |
| 4 | 흐름 그림 문법 검사기 | [COMMANDS](docs/COMMANDS.md#흐름-그림-문법-검사)의 검사기가 작업 계정에 설치되지 않아 적힌 명령이 돌지 않는다. 설치하거나, 절을 지우고 GitHub 화면으로 확인한다 |
| 5 | README의 "메모리 게임" 칸과 WEB의 긴 줄 | 한 칸에 너무 많아 읽기 어렵고 GAME_DESIGN, PRACTICE와 겹친다. 세 줄로 줄이고 링크할지 정한다 |

- **영향**: [README](README.md), [COMMANDS](docs/COMMANDS.md), [TOOLS](docs/TOOLS.md), 저장소 맨 위.

## Q64. AI가 컴파일러로서 게임 규칙을 지키는 법

AI는 플레이어의 말을 명령으로 옮기는 일을 뒤에서 한다([D125](docs/ARCHITECTURE.md)). AI가 아는 것은 명령과 레지스터 하나뿐이다([D122](docs/ARCHITECTURE.md)). 지금은 시스템 프롬프트의 규칙 몇 줄과 도구(`set_logic`)의 검사가 전부다.

- **정할 것**: AI가 게임 규칙을 벗어나지 않게 하는 법을 정리한 문서를 언제, 어디에(`docs/` 아래 새 문서) 두는지. 예: 플레이어가 말하지 않은 일을 하지 않기, 칸 값이나 목적지를 짐작해 맞추지 않기, 명령 목록 밖의 일을 하지 않기, 답의 길이.
- **영향**: `game/aipygame/ai_prompt.py`, [WEB](docs/WEB.md#ai-연결에서-바꿀-곳), CLAUDE.md의 문서 표.

## Q66. 로그인 화면의 빈자리에 무엇을 넣는가

화면은 있고([D136](docs/ARCHITECTURE.md)~[D139](docs/ARCHITECTURE.md)) 아래는 자리만 있거나 임시로 정한 값이다. 공개하기 전에 정한다.

| | 정할 것 | 지금 |
| :--- | :--- | :--- |
| 1 | 이용약관의 조항 내용을 확정하는가, 두 문서의 시행일, 법 검토 | 개인정보 처리방침은 내용을 채웠다([D150](docs/ARCHITECTURE.md)). 이용약관은 사용자가 맡겨(2026-12-24) AI가 **초안**을 `online/terms/terms.json`에 썼다(아홉 조항, `"draft": true`). 사람이 읽고 확인하기 전에는 확정이 아니고, 초안은 `seed.py`가 `--draft` 없이는 넣지 않는다. 시행일은 비워 두었고 DB에 넣을 때 정한다. 법에 맞는지는 사람이 확인해야 한다. 같은 파일의 꺼 둔 유료 조항(`off`, [D168](docs/ARCHITECTURE.md))은 표준약관의 요약만 보고 짰으니, 쓰게 될 때 조항 번호와 내용을 원문으로 다시 확인한다 |
| 3 | 공개 전에 연락처를 메일 주소로 바꾼다 | 메일 주소가 생길 때까지 처리방침과 이용약관의 연락처와 문의 창구는 모두 GitHub 저장소의 이슈다(사용자, 2026-12-23, [D156](docs/ARCHITECTURE.md)). 처리방침의 책임자는 운영자 unqbit이다([D150](docs/ARCHITECTURE.md)). 이슈는 공개 글이라 **공개 전에 메일 주소로 바꿔야 하고, 공개 전에 우눈님께 알린다** |

- **영향**: `web/pages/`, `web/src/account.js`, [로그인과 기록](docs/ONLINE.md).

## Q75. 백업 복구 연습을 어떻게 하는가

백업을 PC로 가져오는 길과 알림([D163](docs/ARCHITECTURE.md)), 보관 기간과 PC의 정리([D164](docs/ARCHITECTURE.md))는 정했다. 남은 것은 되살릴 수 있는지 확인하는 연습이다.

- **정할 것**: 개인 키는 PC에만 있으므로 PC에서 풀어 터널로 서버의 임시 DB에 넣는 안(`age -d -i aipygame-backup.key 파일 | ssh ubuntu@10.66.0.1 "sudo -u postgres createdb aipygame_restore_test && sudo -u postgres pg_restore -d aipygame_restore_test"`, 표마다 줄 수를 본 뒤 지운다). 한 달에 한 번인가, 누가 언제 하는가.
- **추천**: 위의 안으로 한 달에 한 번.
- **영향**: [COMMANDS](docs/COMMANDS.md#db-만들기), 서버 운영 문서.

---

## Q76. 게임 배포와 API 파일 넣기를 하나로 묶는가

API는 켜질 때 `/opt/aipygame/`의 메모리 파일과 `VERSION`을 읽는다([D166](docs/ARCHITECTURE.md)). 게임만 새 판으로 배포하고 `/opt/aipygame/`을 그대로 두면 새 판의 기록은 `409 old_version`으로, 메모리를 고쳤으면 `409 memory_changed`나 `503 server_memory`로 거절된다. 지금은 사람이 배포 뒤에 [COMMANDS의 API 서버 켜기](docs/COMMANDS.md#api-서버-켜기) 3번(넣기), 메모리 넣기, 다시 켜기를 한다.

- **고를 것**: 지금처럼 따로 한다 / `aipygame-publish`가 같은 커밋의 `/opt/aipygame/` 넣기, `seed.py memories`, API 다시 켜기까지 한다.
- **추천**: 로그인을 공개한 뒤에는 묶는다. 둘이 어긋나면 그동안의 기록이 모두 거절된다. 묶는 것은 배포 스크립트를 고치는 일이라 공개 전에 따로 한다.
- **영향**: `deploy/aipygame-publish`, [COMMANDS](docs/COMMANDS.md#개발-서버에-배포).

## Q77. 요청 횟수와 크기 제한의 숫자

[D166](docs/ARCHITECTURE.md)의 (7)에 적은 숫자는 실제로 써 본 값이 아니라 AI가 고른 처음 값이다. 기록 제출 회원마다 1분 10번, IP마다 `/api/` 1분 60번(한꺼번에 30번), 가입 1분 6번(5번), 본문 16KiB, 닉네임 코드 포인트 24개.

- **추천**: 이 값으로 공개하고, `429`가 실제 플레이어에게 나오는지 nginx 오류 기록으로 몇 주 본 뒤 고친다. 한 집이나 학교처럼 IP 하나를 여럿이 쓰면 IP마다 60번이 모자랄 수 있다.
- **영향**: `online/api/settings.py`, `deploy/nginx-aipygame-public.conf`, [ONLINE의 제한](docs/ONLINE.md#제한).

## Q78. `실제 코드로 실행해 보기`가 무엇을 하는가

[D160](docs/ARCHITECTURE.md)은 클리어한 경우에만 `실제 코드로 실행해 보기`와 실제 코드의 실행 시간(ms)을 보인다고만 정했다. 7단계에서는 가장 단순한 뜻으로 만들었다: 누르면 클리어한 로직을 화면과 재생 없이 게임 규칙 코드(`cpu.judge`)로 화면의 시작값에 한 번 돌리고, 한 번에 걸린 시간을 `0.123ms`처럼 보인다(브라우저의 시계가 거칠어 0.2초나 1000번까지 되풀이해 나눈다)([D172](docs/ARCHITECTURE.md)). 로그인 판에만 있다.

- **고를 것**: 지금처럼 규칙 코드로 한 번 돌린 시간 / 로직을 Python 코드로 바꿔 보여 주고 그 코드를 돌린 시간 / 다른 뜻.
- **추천**: 지금 것으로 시험하고, 로직을 Python 코드로 바꿔 보이는 것은 공부에 도움이 되면 따로 더한다. ms는 브라우저와 기기마다 달라 순위에 쓰지 않는다.
- **영향**: `game/debugger.py`의 `real_run`, `web/src/memory.js`, `web/template.html`.

## Q79. 바뀐 약관 창에 바뀐 점 요약을 어디서 받는가

[D138](docs/ARCHITECTURE.md)의 바뀐 약관 창에는 바뀐 점 요약이 있다. `terms` 표와 `/api/terms`에는 요약 칸이 없어, 지금 창은 바뀐 종류의 이름과 시행일, `전문 보기`만 보인다([D172](docs/ARCHITECTURE.md)). 첫 판에는 바뀐 점이 없어 공개를 막지 않는다.

- **고를 것**: `terms` 표에 요약 칸(`changes`, 글 목록)을 더하는 이전 파일 하나와 `/api/terms`에 그 칸 / 요약 없이 전문만 보인다.
- **추천**: 둘째 판을 넣기 전에 칸을 더한다. 운영자가 새 판을 넣을 때 요약도 함께 넣게 되어 잊지 않는다.
- **영향**: `online/migrations/`, `online/seed.py`, `online/api/public.py`, `web/src/login.js`, [ONLINE](docs/ONLINE.md).
