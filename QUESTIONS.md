# 질문

아직 정하지 않은 것들. 대화 중 언제든 `Q65: A`처럼 번호와 함께 답하면 된다. 답이 정해지면 [ARCHITECTURE 결정 기록](docs/ARCHITECTURE.md)으로 옮기고 여기서 지운다.

새 질문은 지금 문서에 있는 가장 큰 번호 다음을 받는다(Q67). 답한 질문의 번호는 다시 쓰지 않는다.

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

## Q34. 메시지 제한을 무엇으로 세는가

메시지당 토큰 제한([D56](docs/ARCHITECTURE.md))은 지금 어림 셈(`cpu.estimate_tokens`)으로 센다. 띄어쓰기 0, ASCII 글자·숫자 4개까지 1, 다른 글자 하나에 1이다. 토큰을 세는 법은 회사와 모델마다 달라서, 고를 수 있는 AI가 늘면([D97](docs/ARCHITECTURE.md)) 같은 메시지의 실제 토큰 수도 AI마다 다르다.

- **고를 것**
  - **응답의 사용량**: AI가 응답에 적어 주는 사용량으로 센다. 그 AI의 실제 수다. 보낸 뒤에만 알 수 있어 긴 메시지를 미리 막지 못하고, 규칙과 앞선 대화까지 함께 세어진다. 어느 AI를 고르느냐에 따라 같은 메모리의 난이도가 달라진다.
  - **글자 수**: 제한을 토큰이 아니라 글자 수로 바꾼다. 어느 AI에서나 같고, 보내기 전에 막을 수 있고, 플레이어가 바로 이해한다. 메모리 파일의 `limits.tokens`와 화면의 "토큰"을 바꿔야 한다.
  - **어림 셈**: 지금 그대로다. 어느 AI에서나 같지만 숫자가 실제 청구와 다르다.
- **영향**: 메모리 파일의 `limits`, `cpu.py`, `tests/test_memories.py`, `web/src/`, [메모리 게임 구조](docs/PRACTICE.md#제한), [게임 설계](docs/GAME_DESIGN.md#제한).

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

## Q50. 로그인과 기록을 언제 어떻게 여는가

로그인과 기록을 더하는 것과 그 범위는 정했다([D33](docs/ARCHITECTURE.md), D140~D148). 할 일과 API 목록은 [로그인과 기록](docs/ONLINE.md)에 있다. 서버 쪽은 아직 없고 로그인은 화면만 있다([D135](docs/ARCHITECTURE.md)).

| | 정할 것 | 무엇이 걸리나 |
| :--- | :--- | :--- |
| 1 | 회사 셋(Google, GitHub, Discord, [D136](docs/ARCHITECTURE.md))에 우리 사이트를 언제 등록하는가 | 소셜 로그인을 쓰려면 회사마다 개발자 화면에서 우리 웹사이트를 등록해 클라이언트 번호와 비밀을 받고, 돌아오는 주소(`https://explain.unqbit.com/api/login/{회사}/callback`)를 적는다. 휴대폰 앱이 아니어도 회사들은 이것을 '앱 등록'이라 부른다. 사람의 계정으로 해야 한다. 돌아오는 주소가 실제로 돌아야 시험할 수 있다 |
| 2 | 탈퇴를 기다리는 사람이 로그인했을 때, 그리고 메모리 페이지에서 기록을 낸 뒤 무엇을 보이는가 | API는 있고 화면은 아직 없다 |

- **영향**: `online/`, `web/src/account.js`, [WEB](docs/WEB.md), CSP, `deploy/`, [COMMANDS의 nginx 설정](docs/COMMANDS.md#nginx-설정), 서버 운영 문서.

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

## Q65. 검증을 어떻게 굳히는가

지금 검증은 임시다([D127](docs/ARCHITECTURE.md)). 빌드가 메모리마다 시작값 32벌을 미리 만들고, 게임은 화면의 1벌과 나머지 7벌로 판정하며, 다른 벌에서만 틀리면 `다른 시작값에서 불일치`만 보인다.

- **정할 것**: 벌 수(8), 미리 만든 32벌에서 고르는 것과 게임 안에서 시작값을 새로 만드는 것 가운데 무엇을 둘지(새로 만들려면 기대값을 셈할 방법이 페이지에 있어야 한다), 메모리마다의 범위(`ranges`), 화면과 AI에게 가는 문구, 처음 들어갈 때의 시작값을 파일의 첫 테스트로 둘지.
- **영향**: `game/debugger.py`, `game/aipygame/starts.py`, `tools/build_web.py`, `memories/`, [게임 설계](docs/GAME_DESIGN.md), [PRACTICE](docs/PRACTICE.md).

## Q66. 로그인 화면의 빈자리에 무엇을 넣는가

화면은 있고([D136](docs/ARCHITECTURE.md)~[D139](docs/ARCHITECTURE.md)) 아래는 자리만 있거나 임시로 정한 값이다. 공개하기 전에 정한다.

| | 정할 것 | 지금 |
| :--- | :--- | :--- |
| 1 | 이용약관과 개인정보 처리방침의 조항 제목, 내용, 시행일 | 조항 제목은 임시, 내용은 `내용이 들어갈 자리예요.`, 시행일은 `0000년 0월 0일`이다. 백업에 남는 기간([D146](docs/ARCHITECTURE.md))도 적어야 한다. 법에 맞는지는 사람이 확인해야 한다 |
| 2 | 닉네임에 쓸 수 있는 글자 | 지금은 앞뒤 빈칸을 빼고 글자 수(2~12자)만 본다. 길이, 겹침, 바꾸기는 정했다([D143](docs/ARCHITECTURE.md)) |
| 3 | Google 버튼을 Google 안내에 맞추는가 | 안내의 밝은 버튼은 테두리 `#747775`, 글꼴 Google Sans Medium이다. 우리 버튼은 사용자가 정한 `#dadce0`과 우리 글꼴이다. 앱 확인에서 고치라고 할 수 있다 |

- **영향**: `web/pages/`, `web/src/account.js`, [로그인과 기록](docs/ONLINE.md).

## Q67. 통계를 두는가

순위에는 서버가 확인한 스텝만 쓴다([D141](docs/ARCHITECTURE.md)). 질문 수는 내 기록으로만 받고([D148](docs/ARCHITECTURE.md)), 플레이 시간, 시도 횟수 같은 숫자는 받지 않는다. 사용자는 로그인과 기록이 다 갖춰진 뒤 통계를 더할 수 있는지 다시 보기로 했다(2026-12-22).

- **정할 것**: 통계를 두는가, 둔다면 무엇을 누구에게 보이는가(순위가 아니라 참고 숫자로), 확인할 수 없다는 것을 화면에 어떻게 알리는가.
- **영향**: [로그인과 기록](docs/ONLINE.md), `online/`, 메모리 페이지.

## Q68. 권장 제한을 넘으면 게임이 어떻게 하는가

질문과 토큰의 횟수 제한은 권장 제한이다([D148](docs/ARCHITECTURE.md)). 지금 게임은 메모리의 `limits.messages`를 다 쓰면 메시지를 더 보내지 못하고(`cpu.check_message`), 토큰이 넘는 메시지도 막는다.

- **정할 것**: 넘어도 계속 보내게 할지, 넘을 때 화면에 무엇을 보일지, 넘은 클리어를 내 기록에서 어떻게 보일지.
- **영향**: `game/aipygame/cpu.py`, 메모리 페이지, [게임 설계](docs/GAME_DESIGN.md), [PRACTICE](docs/PRACTICE.md), [PLAY](docs/PLAY.md).

## Q69. 서버 제한 값을 얼마로 하는가

제한을 두는 것은 정했다([D147](docs/ARCHITECTURE.md)). 값의 제안은 [로그인과 기록의 제한](docs/ONLINE.md#제한)에 있다: 로직 200줄, 한 줄 32자, 한 번에 1,000스텝, 본문 16 KB, 기록 제출 회원마다 1분 10번과 하루 300번, 닉네임 바꾸기 하루 5번, nginx에서 IP마다 `/api/` 1초 10번(몰림 20)과 로그인 시작 1분 10번, 요청 처리 2초.

- **정할 것**: 이 값을 그대로 쓰는가.
- **영향**: [로그인과 기록](docs/ONLINE.md), `online/`, `game/aipygame/cpu.py`(스텝 상한), nginx 설정.

## Q70. 대화를 어디에 남기는가

서버는 대화를 받지 않는다([D141](docs/ARCHITECTURE.md)). 질문 수가 내 기록이 되면서(D148), 대화를 남길지 다시 정한다. 제안은 서버에는 남기지 않고, 남긴다면 그 브라우저에만 두는 것이다. 대화에는 플레이어가 적은 개인적인 글이 섞일 수 있고, 질문 수를 기록하는 데 대화 내용은 필요 없다. 브라우저에 남길지는 진행 저장([Q22](#q22-메모리-진행을-기억하는가))과 함께 본다.

- **정할 것**: 서버에 남기지 않는 것을 결정으로 굳히는가, 브라우저에 남기는가.
- **영향**: [로그인과 기록](docs/ONLINE.md), 메모리 페이지, [WEB](docs/WEB.md).
