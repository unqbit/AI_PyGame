# 질문

아직 정하지 않은 것들. 대화 중 언제든 `Q37: A`처럼 번호와 함께 답하면 된다. 답이 정해지면 [ARCHITECTURE 결정 기록](docs/ARCHITECTURE.md)으로 옮기고 여기서 지운다.

새 질문은 지금 문서에 있는 가장 큰 번호 다음을 받는다(Q58). 답한 질문의 번호는 다시 쓰지 않는다.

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

## Q31. AI가 메모리를 보는가

지금 AI는 메모리도 테스트도 보지 못한다. 시스템 프롬프트로 문제, 칸 수, 읽기 전용 칸, 명령만 안다. 플레이어는 화면에서 테스트 1의 메모리를 본다.

- **고를 것**
  - **보지 않는다**: 지금 그대로다. 플레이어가 무엇이 어디 있는지 말해 줘야 한다.
  - **화면의 메모리를 알려 준다**: 시스템 프롬프트나 검사 결과에 테스트 1의 처음 메모리를 넣는다. 요청이 길어진다.
- **영향**: `game/aipygame/ai_prompt.py`, [메모리 게임 구조](docs/PRACTICE.md#ai-함수).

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
| 6 | 레지스터는 값 하나만 기억한다(`읽기`가 덮어쓴다). 화면에 "레지스터"로 보인다 | 기억 칸을 메모리 안에 둔다 |
| 7 | AI 답 길이 상한은 1024토큰이다(요청의 `max_tokens`) | 다른 값 |

- **영향**: `game/debugger.py`, `game/main.py`, `game/aipygame/ai_prompt.py`, [게임 설계](docs/GAME_DESIGN.md).

---

## Q36. 판정과 PC 화면의 남은 세부

성공 판정([D55](docs/ARCHITECTURE.md))과 PC 화면 시안(디자인 캔버스의 PC 시안 석 장: 재생 중, 성공, 칸 정보 창)에서 아직 답이 필요한 것이다. 시안은 가운데 위에 밝은 재생 화면(메모리 가로 0~F 16칸)과 그 아래 결과 줄·기대값 줄, 그 아래 AI 대화창, 오른쪽에 위아래를 다 차지하는 로직 목록을 둔다.

| | 시안 | 다른 길 |
| :--- | :--- | :--- |
| 2 | 로직이 바뀌면 재생을 처음으로 돌린다. 진행바나 끝 버튼으로 건너뛰어 끝에 닿은 것은 판정하지 않고, 처음부터 끝까지 재생했을 때만 판정한다 | 건너뛰어 닿아도 판정한다 |
| 3 | 메모리 파일의 `tests` 목록을 `start`와 `expected` 한 쌍으로 바꾼다. 첫 메모리는 00=3 → 01=3 하나다 | 목록 꼴은 두고 첫 테스트만 쓴다 |
| 4 | 칸 정보 창은 누른 칸 바로 아래에 뜨고, 바깥을 누르거나 Esc로 닫는다 | 오른쪽 칸에 고정해 보인다 |

- 판정을 부르는 말은 `일치`와 `불일치`로 정했다([D67](docs/ARCHITECTURE.md), [D114](docs/ARCHITECTURE.md)).
- **지금 코드(임시)**: 2는 건너뛰어 끝에 닿아도 판정한다. 3은 목록 꼴을 두고 첫 테스트만 재생하고 판정한다. 4의 정보 창은 아직 없다. 전체 화면에서는 정보 창을 열지 않는다([D70](docs/ARCHITECTURE.md)).

- **영향**: `web/template.html`, `web/src/`, `game/debugger.py`, `game/aipygame/cpu.py`, `memories/`, `tools/check_web.py`, [게임 설계](docs/GAME_DESIGN.md), [PLAY](docs/PLAY.md).

---

## Q37. 꼼수를 어떻게 막는가

숨은 테스트를 없앴으므로([D55](docs/ARCHITECTURE.md)) 기대값 하나에만 맞춘 로직(예: 처음 값과 상관없이 기대값을 바로 쓰는 로직)을 막던 것이 없어졌다. 막는 법은 천천히 정한다.

- **후보**: 메모리마다 시작값을 여러 벌 두고 재생 때마다 하나를 고른다, 쓸 수 있는 명령에 상수 쓰기를 넣지 않는다, 판정 뒤에 다른 시작값으로 한 번 더 돌린다.
- **영향**: 메모리 파일, `cpu.py`, [게임 설계의 성공](docs/GAME_DESIGN.md#성공).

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

## Q40. 클리어를 어떻게 알리는가

판정이 일치일 때 지금은 레지스터와 스텝 아래의 `일치 · 기대값과 같아요` 한 줄과 기대값 칸의 초록 테두리뿐이다([D114](docs/ARCHITECTURE.md)). 시험지처럼 들리는 말(정답, 채점, 오답)은 쓰지 않는다. 비슷한 퍼즐 게임이 클리어를 알리는 꼴은 이렇다. 여러 게임을 직접 조사한 것이 아니라 알려진 꼴을 모은 것이다.

| 꼴 | 어떻게 보이나 | 이 게임에 맞추면 |
| :--- | :--- | :--- |
| 큰 한마디 | 화면 가운데 "CLEAR", "STAGE CLEAR", "완료" 같은 글이 잠깐 뜨고 다음으로 넘어가는 버튼이 나온다 | 재생 화면 위에 `클리어`가 잠깐 뜨고 `다음 메모리`가 나온다 |
| 결과 카드 | 끝나면 작은 창에 기록(걸린 수, 쓴 명령 수)과 기준 기록을 나란히 보인다. 프로그래밍 퍼즐 게임에서 흔하다 | 쓴 스텝 수와 메시지 수를 보이고, 메모리가 정한 기준 스텝 수와 견준다 |
| 별 세 개 | 클리어하면 별 1개, 조건을 더 채우면 2~3개를 준다. 목록에 별이 남는다 | 클리어 1개, 기준 스텝 수 안 1개, 기준 메시지 수 안 1개 |
| 연출만 | 글 없이 화면 연출(빛, 소리, 칸이 차례로 초록으로 바뀜)로 알린다 | 기대값 칸이 하나씩 초록으로 바뀐다 |

- 고를 것: 부르는 말(`성공`, `클리어`, `완료` 등), 기록을 보이는가, 별 같은 등급을 두는가, 다음 메모리로 바로 넘기는가.
- 서버에는 기록을 두지 않는다([D33](docs/ARCHITECTURE.md)). 등급이나 기록을 남긴다면 브라우저 안이고 [Q22](#q22-메모리-진행을-기억하는가)와 이어진다. 지금은 깬 기록이 없어 보드 페이지에 깬 표시도 없다([D107](docs/ARCHITECTURE.md)).
- **영향**: `web/src/`, `web/template.html`, [게임 설계의 성공](docs/GAME_DESIGN.md#성공), [D55](docs/ARCHITECTURE.md), [D67](docs/ARCHITECTURE.md).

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

## Q50. 로그인과 기록을 켜는가

소셜 로그인, 손님 기록, 서버 검증, 랭킹을 `online/` 폴더와 설정 파일 하나로 켜는 초안이 [로그인과 기록 계획](docs/ONLINE_PLAN.md)에 있다. 계획일 뿐이고, 지금은 [D33](docs/ARCHITECTURE.md)(정적 파일만, 서버 DB와 로그인 없음) 그대로다.

| | 정할 것 | 무엇이 걸리나 |
| :--- | :--- | :--- |
| 1 | 로그인과 기록을 켜는가. 켜면 D33을 어떻게 바꾸는가 | 서버에 DB와 API가 생긴다. 서버 운영과 백업, 개인정보 처리를 사람이 맡는다 |
| 2 | 소셜 로그인 제공사. 후보는 GitHub, 카카오 | 제공사마다 앱 등록과 도메인이 필요하다. 게임 주소는 `explain.unqbit.com`이다([D115](docs/ARCHITECTURE.md)) |
| 3 | 손님 기록을 두는가, 90일이 맞는가 | 손님 번호를 쿠키에 둔다. 쿠키 안내가 필요한지 확인해야 한다 |
| 4 | 기록 표에 무엇을 남기는가(풀이, 시도 횟수, 플레이 시간) | 로직 글은 플레이어가 쓴 것이 아니라 AI가 쓴 것이다. 남길 칸이 늘면 지울 것도 는다 |
| 5 | 랭킹을 무엇으로 매기는가 | 스텝 수, 메시지 수, 시각 가운데 무엇을 앞에 둘지. [Q37](#q37-꼼수를-어떻게-막는가)의 꼼수와 함께 본다 |
| 6 | 서버 도구 후보(PostgreSQL, FastAPI, psycopg 3, Authlib, nginx `/api/`, systemd, `pg_dump`)를 그대로 쓰는가 | 새 의존성이 서버에 는다. 게임 저장소의 `requirements*.txt`와 따로 둘지도 정한다 |

- **영향**: [D33](docs/ARCHITECTURE.md), [WEB](docs/WEB.md), CSP, `deploy/`, [COMMANDS의 nginx 설정](docs/COMMANDS.md#nginx-설정), [로그인과 기록 계획](docs/ONLINE_PLAN.md).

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
| 2 | `cpu.judge_all` | `tests/test_memories.py`만 쓴다. 메모리의 둘째 테스트를 남길지([Q36](#q36-판정과-pc-화면의-남은-세부))와 함께 정한다 |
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
