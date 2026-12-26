# 질문

아직 정하지 않은 것들. 대화 중 언제든 `Q65: A`처럼 번호와 함께 답하면 된다. 답이 정해지면 [ARCHITECTURE 결정 기록](docs/ARCHITECTURE.md)으로 옮기고 여기서 지운다.

새 질문은 지금까지 쓴 가장 큰 번호 다음을 받는다(Q86). 답한 질문의 번호는 다시 쓰지 않는다.

---

## Q13. 플레이 중에 무엇을 더 보여 주는가

이 게임은 플레이보다 공부가 목적이다. 플레이 자체가 공부가 되게 더할지 남은 것은 둘이다.

- **고를 것** (여럿을 고를 수 있다)
  - **들여다보기 창**: 플레이 중에 AI에게 간 요청 본문, AI의 답, 엔진이 돌려준 결과와 판정을 옆에서 보여 준다.
  - **프롬프트 바꿔 보기**: 페이지에서 시스템 프롬프트를 고쳐 AI의 행동이 어떻게 바뀌는지 본다. 키를 쓰는 사람의 비용이 늘 수 있고, 규칙을 깨려는 프롬프트를 넣어도 엔진이 막는 것을 보여 줄 수 있다([D31](docs/ARCHITECTURE.md)).
- **영향**: `web/pages/memory.html`, `web/src/`, `python/aipygame/game.py`, [WEB](docs/WEB.md).

---

## Q35. 이번에 코드로 옮기며 정한 세부

D53~D59를 코드로 옮기며 결정에 적히지 않은 곳을 아래처럼 정했다. 맞는지, 바꿀지 하나씩 답하면 된다.

| | 지금 코드 | 다른 길 |
| :--- | :--- | :--- |
| 2 | 메시지를 다 써도 실행, 되감기, `/help`는 된다. 막는 것은 AI에게 보내는 것뿐이다 | 다시 하기 말고는 모두 막는다 |
| 3 | 틀렸을 때 AI에게 이유를 묻는 결과 알림은 메시지 횟수와 토큰에 세지 않는다. 키 없이 보기에서는 보내지 않는다 | 결과 알림도 한 번으로 센다 |
| 4 | `line`은 명령을 쓰는 꼴(`이동 주소`), `tip`은 새 명령 팁이자 AI가 읽는 설명이다. 설명서 목록에는 꼴과 스텝만 보인다 | 명령마다 설명을 따로 둔다 |
| 5 | AI는 그 메모리에서 쓸 수 있는 명령만 읽는다 | 명령 목록 전체를 읽고, 쓸 수 없는 것은 실행이 거절한다 |
| 7 | AI 답 길이 상한은 1024토큰이다(요청의 `max_tokens`) | 다른 값 |

- **영향**: `python/aipygame/debugger.py`, `python/aipygame/game.py`, `python/aipygame/ai_prompt.py`, [게임 설계](docs/GAME_DESIGN.md).

---

## Q36. 판정과 PC 화면의 남은 세부

성공 판정([D55](docs/ARCHITECTURE.md))과 PC 화면 시안(디자인 캔버스의 PC 시안 석 장: 재생 중, 성공, 칸 정보 창)에서 아직 답이 필요한 것이다. 시안은 가운데 위에 밝은 재생 화면(메모리 가로 0~F 16칸)과 그 아래 결과 줄·기대값 줄, 그 아래 AI 대화창, 오른쪽에 위아래를 다 차지하는 로직 목록을 둔다.

| | 시안 | 다른 길 |
| :--- | :--- | :--- |
| 4 | 칸 정보 창은 누른 칸 바로 아래에 뜨고, 바깥을 누르거나 Esc로 닫는다 | 오른쪽 칸에 고정해 보인다 |

- 판정을 부르는 말은 `일치`와 `불일치`로 정했다([D67](docs/ARCHITECTURE.md), [D114](docs/ARCHITECTURE.md)).
- 2(건너뛰어 끝에 닿았을 때의 판정)와 3(테스트 목록의 꼴)은 답했다. 클리어 전에는 재생 막대가 꺼져 있어 건너뛸 수 없고([D121](docs/ARCHITECTURE.md)), 검증 도구가 시작값을 바꿔 가며 판정한다([D120](docs/ARCHITECTURE.md)).
- **지금 코드(임시)**: 4의 정보 창은 아직 없다. 전체 화면에서는 정보 창을 열지 않는다([D70](docs/ARCHITECTURE.md)).

- **영향**: `web/pages/memory.html`, `web/src/`, `python/aipygame/debugger.py`, `python/aipygame/cpu.py`, `memories/`, `tools/check_web.py`, [게임 설계](docs/GAME_DESIGN.md), [PLAY](docs/PLAY.md).

---

## Q39. 폰 화면의 남은 세부

폰 화면([D114](docs/ARCHITECTURE.md))과 틀렸을 때([D67](docs/ARCHITECTURE.md))를 코드에 넣으며 결정에 없던 곳이다. "지금 코드" 칸은 써 보고 고르기 위해 **임시로** 넣은 것이다. 하나씩 답하면 된다.

| | 정할 것 | 지금 코드(임시) |
| :--- | :--- | :--- |
| 7 | 폰에서 칸을 눌렀을 때 정보 창([D62](docs/ARCHITECTURE.md))의 모양과 자리 | 없다 |
| 8 | 메모리를 밀 수 있다는 것을 어떻게 알리는가 | 따로 알리지 않는다. 밀면 `따라가기` 버튼이 나온다 |
| 9 | 폰을 가로로 들었을 때(전체 화면이 아닐 때)의 배치 | 세로와 같은 배치라 탭 내용 자리가 좁다 |

- **영향**: `web/pages/memory.html`, `web/src/`, `tools/check_web.py`, [게임 설계의 폰 화면](docs/GAME_DESIGN.md#폰-화면), [PLAY](docs/PLAY.md).

---

## Q43. 다시 하기 횟수를 제한하는가

지금 `다시 하기`는 몇 번이든 된다([D57](docs/ARCHITECTURE.md)). 사용자가 나중에 다시 정하기로 했다(2026-12-15).

- **영향**: `python/aipygame/debugger.py`, `python/aipygame/cpu.py`, 메모리 파일의 `limits`, [게임 설계의 다시 하기](docs/GAME_DESIGN.md#다시-하기).

---

## Q46. 잠금 없이 추천 순서만 두는가

지금은 풀 수 있는 메모리가 모두 열려 있다([D107](docs/ARCHITECTURE.md)). 로그인 판은 깬 메모리에 `클리어`를 붙인다([D175](docs/ARCHITECTURE.md)). 공개 판에는 깬 표시가 없다.

- **고를 것**: 지금처럼 차례로 연다, 모두 열어 두고 추천 순서만 보인다. 필요한 명령이 없는 메모리([D80](docs/ARCHITECTURE.md))은 어느 쪽이든 풀 수 없다.
- **영향**: `tools/build_web.py`, `web/src/board.js`, `tools/check_web.py`, [게임 설계](docs/GAME_DESIGN.md).

---

## Q47. 플레이어가 만든 메모리를 나누게 하는가

서버에는 아무것도 올리지 않는다([D33](docs/ARCHITECTURE.md)). 플레이어가 만든 메모리를 다른 사람과 나누게 할지, 한다면 어떤 길로 할지 정하지 않았다.

- **영향**: `python/aipygame/memories.py`, `web/src/`, [게임 설계](docs/GAME_DESIGN.md).

---

## Q48. AI 연결을 코드로 옮기기 전에 정할 것

AI 연결 설계([D16](docs/ARCHITECTURE.md), [D97](docs/ARCHITECTURE.md), [D99](docs/ARCHITECTURE.md))에서 아직 답이나 확인이 필요한 곳이다. 알아본 사실은 [WEB](docs/WEB.md#알아본-것)에 있다.

| | 정할 것 | 무엇이 걸리나 |
| :--- | :--- | :--- |
| 2 | `내 컴퓨터`가 되지 않는 브라우저를 어떻게 하는가 | Safari는 HTTPS 페이지에서 `http://localhost`로 가는 요청을 막는 것으로 보이고, Chrome은 142부터 허락을 묻는다. 실제 브라우저로 확인하지 않았다 |
| 3 | 모델 목록에서 무엇을 먼저 고른 채로 두고, 무엇을 거르는가 | 지금은 불러온 목록의 이름순 첫 모델을 넣고 거르지 않는다. OpenAI의 목록에는 대화를 하지 못하는 모델도 섞일 수 있다 |
| 4 | 로직을 받는 글 형식의 꼴, 형식이 어긋났을 때 다시 묻는 횟수. 지금은 도구 호출로 받아, 도구를 부르지 못하는 로컬 모델은 로직을 적지 못한다 | 다시 물을 때마다 플레이어의 비용이 든다. 지금 한 차례 상한은 16번이다 |
| 6 | 맨 위 안내([D94](docs/ARCHITECTURE.md))를 AI마다 다르게 적는가 | "워크스페이스"는 Anthropic의 말이다. `내 컴퓨터`에는 키가 없고, 지금은 새 키 칸에서 내 컴퓨터를 고를 때만 따로 안내가 나온다 |

- **영향**: `web/pages/memory.html`, `web/src/`, `web/providers.json`, `tools/build_web.py`, `tools/check_web.py`, `python/aipygame/game.py`, `python/aipygame/`, [WEB](docs/WEB.md), [PLAY](docs/PLAY.md).

## Q51. 내 컴퓨터에서 Python만으로 하는 판을 두는가

지금은 자기 AI로 메모리 하나를 하려면 브라우저의 웹 페이지를 지난다. 규칙 코드(`python/aipygame/`)는 화면을 모르는 평소의 Python이라 내 컴퓨터의 Python으로 그대로 불러 쓸 수 있다([D5](docs/ARCHITECTURE.md)). 12-17 단순화 안은 이 코드를 불러 쓰는 `play.py`(터미널에서 AI와 플레이)를 두자고 했다. 당시 저장소 밖에서 만든 시험판은 66줄이었고 가짜 AI로 거절, 불일치, 성공까지 됐다. 실제 AI로는 해 보지 않았다. 저장소에는 없다. 게임의 Python 코드는 pygame을 쓰지 않는다([D2](docs/ARCHITECTURE.md)).

| | 정할 것 | 무엇이 걸리나 |
| :--- | :--- | :--- |
| 1 | `play.py`를 두는가 | 초급자가 Python만 보고 플레이, 메모리 만들기, 자기 AI를 따라 만들 수 있다. 키는 `getpass`로 받고 파일에 적지 않는다. AI에 보내는 일은 지금 웹 쪽(`web/src/ai.js`)이 하므로 Python 쪽에 따로 둬야 한다 |
| 2 | 폴더를 더 나누는가(`memories/`를 `python/` 안으로, `play.py`를 `python/` 맨 위로, `docs/learn/`) | 서버의 기록 재검사와 빌드가 `memories/`를 저장소 맨 위에서 읽는다. 학습 자료([D6](docs/ARCHITECTURE.md))와 함께 본다 |
| 3 | 초급 쪽은 설치(`pip install -e .`) 없이 돌게 하는가 | 테스트는 이미 설치 없이 `python/`을 import 길에 더한다(`pyproject.toml`). `play.py`를 `python/` 안에 두면 설치 없이 돈다 |

- **영향**: `python/`, `memories/`, `tests/`, [COMMANDS](docs/COMMANDS.md), [README](README.md).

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
- **영향**: `web/src/`, `web/css/`, `web/parts/`, `python/aipygame/debugger.py`, `tools/check_web.py`, [WEB](docs/WEB.md), [게임 설계](docs/GAME_DESIGN.md).

## Q53. Anthropic 형식도 SDK 대신 fetch로 보내는가

OpenAI 호환 형식은 이미 브라우저 기본 `fetch`로 보내고, Anthropic 형식만 공식 JavaScript SDK를 쓴다([D9](docs/ARCHITECTURE.md)). SDK를 묶은 `dist/memory.js`는 약 435KB다 (2026-12-18). SDK를 빼면 esbuild와 Node.js도 빌드에서 뺄 수 있는지 함께 본다.

- **고를 것**: SDK를 그대로 둔다(공식 방식, 다시 시도와 오류 나누기를 SDK가 한다) / `fetch`로 바꾼다(내려받기가 줄고 두 형식이 같은 방식이 된다. D9를 바꾸고 다시 시도와 오류 나누기를 직접 적는다).
- **영향**: `web/src/ai.js`, `web/package.json`, `tools/build_web.py`, [WEB](docs/WEB.md).

## Q56. 브라우저 검사를 줄이는가

`tools/check_web.py`는 2133줄이고 `main` 함수 하나가 350줄이다 (2026-12-19). 실패를 리스트에 손으로 모은다.

- **고를 것**: 그대로 둔다 / 키, 메모리, 보드, 폰처럼 일별로 나눈다(게임에는 영향 없음) / `pytest-playwright`의 `expect`로 옮긴다(의존성 하나가 늘고, 키를 지키는 검사를 빠짐없이 옮겨야 한다). [Q52](#q52-확정한-웹-화면을-어디까지-단순하게-하는가)로 화면을 줄이면 검사도 함께 준다.
- **영향**: `tools/check_web.py`, `requirements-check.txt`, [COMMANDS의 브라우저 검사](docs/COMMANDS.md#브라우저-검사).

## Q57. 따라 만드는 사람을 위해 무엇을 더 갖추는가

12-17 점검에서 공개 저장소로 남은 빈 곳이다.

| | 무엇 | 지금 |
| :--- | :--- | :--- |
| 1 | 함께 내주는 Pyodide(CPython 포함), Anthropic SDK의 라이선스 글 | 저장소의 `LICENSE`(MIT)는 우리 코드의 것이다. 함께 내주는 것의 라이선스를 어디에 어떻게 두어야 하는지 정리하지 않았다 |
| 2 | 다른 컴퓨터에서 따라 해 보기 | 명령이 Linux 꼴(`.venv/bin/`)뿐이고 다른 컴퓨터나 Windows에서 해 본 적이 없다 |
| 3 | GitHub 저장소 설명과 주소 칸 | 사람이 바꾼다. 12-17에는 설명이 옛 것이고 주소가 비어 있었다. 그 뒤로 확인하지 않았다 |
| 4 | 흐름 그림 문법 검사기 | [COMMANDS](docs/COMMANDS.md#흐름-그림-문법-검사)의 검사기가 작업 계정에 설치되지 않아 적힌 명령이 돌지 않는다. 설치하거나, 절을 지우고 GitHub 화면으로 확인한다 |
| 5 | STATUS의 "메모리 게임" 칸과 WEB의 긴 줄 | 한 칸에 너무 많아 읽기 어렵고 GAME_DESIGN, PRACTICE와 겹친다. 세 줄로 줄이고 링크할지 정한다 |

- **영향**: [README](README.md), [STATUS](docs/STATUS.md), [COMMANDS](docs/COMMANDS.md), [TOOLS](docs/TOOLS.md), 저장소 맨 위.

## Q64. AI가 컴파일러로서 게임 규칙을 지키는 법

AI는 플레이어의 말을 명령으로 옮기는 일을 뒤에서 한다([D125](docs/ARCHITECTURE.md)). AI가 아는 것은 명령과 레지스터 하나뿐이다([D122](docs/ARCHITECTURE.md)). 지금은 시스템 프롬프트의 규칙 몇 줄과 도구(`set_logic`)의 검사가 전부다.

- **정할 것**: AI가 게임 규칙을 벗어나지 않게 하는 법을 정리한 문서를 언제, 어디에(`docs/` 아래 새 문서) 두는지. 예: 플레이어가 말하지 않은 일을 하지 않기, 칸 값이나 목적지를 짐작해 맞추지 않기, 명령 목록 밖의 일을 하지 않기, 답의 길이.
- **영향**: `python/aipygame/ai_prompt.py`, [WEB](docs/WEB.md#ai-연결에서-바꿀-곳), CLAUDE.md의 문서 표.

## Q66. 로그인 화면의 빈자리에 무엇을 넣는가

화면은 있고([D136](docs/ARCHITECTURE.md)~[D139](docs/ARCHITECTURE.md)) 아래는 자리만 있거나 임시로 정한 값이다. 공개하기 전에 정한다.

| | 정할 것 | 지금 |
| :--- | :--- | :--- |
| 1 | 이용약관의 조항 내용을 확정하는가, 두 문서의 시행일, 법 검토 | 개인정보 처리방침은 내용을 채웠다([D150](docs/ARCHITECTURE.md)). 이용약관은 사용자가 맡겨(2026-12-24) AI가 **초안**을 `online/terms/terms.json`에 썼다(아홉 조항, `"draft": true`). 사람이 읽고 확인하기 전에는 확정이 아니고, 초안은 `seed.py`가 `--draft` 없이는 넣지 않는다. 시행일은 비워 두었고 DB에 넣을 때 정한다. 법에 맞는지는 사람이 확인해야 한다. 같은 파일의 꺼 둔 유료 조항(`off`, [D168](docs/ARCHITECTURE.md))은 표준약관의 요약만 보고 짰으니, 쓰게 될 때 조항 번호와 내용을 원문으로 다시 확인한다 |

- **영향**: `web/pages/`, `web/src/account.js`, [로그인과 기록](docs/ONLINE.md).

## Q75. 백업 복구 연습을 어떻게 하는가

백업을 PC로 가져오는 길과 알림([D163](docs/ARCHITECTURE.md)), 보관 기간과 PC의 정리([D164](docs/ARCHITECTURE.md))는 정했다. 남은 것은 되살릴 수 있는지 확인하는 연습이다.

- **정할 것**: 개인 키는 PC에만 있으므로 PC에서 풀어 터널로 서버의 임시 DB에 넣는 안(`age -d -i aipygame-backup.key 파일 | ssh ubuntu@10.66.0.1 "sudo -u postgres createdb aipygame_restore_test && sudo -u postgres pg_restore -d aipygame_restore_test"`, 표마다 줄 수를 본 뒤 지운다). 한 달에 한 번인가, 누가 언제 하는가.
- **추천**: 위의 안으로 한 달에 한 번.
- **영향**: [COMMANDS](docs/COMMANDS.md#db-만들기), 서버 운영 문서.

---

## Q77. 요청 횟수와 크기 제한의 숫자

[D166](docs/ARCHITECTURE.md)의 (7)에 적은 숫자는 실제로 써 본 값이 아니라 AI가 고른 처음 값이다. 기록 제출 회원마다 1분 10번, IP마다 `/api/` 1분 60번(한꺼번에 30번), 가입 1분 6번(5번), 본문 16KiB, 닉네임 코드 포인트 24개.

- **추천**: 이 값으로 공개하고, `429`가 실제 플레이어에게 나오는지 nginx 오류 기록으로 몇 주 본 뒤 고친다. 한 집이나 학교처럼 IP 하나를 여럿이 쓰면 IP마다 60번이 모자랄 수 있다.
- **영향**: `online/api/settings.py`, `deploy/nginx-aipygame-public.conf`, [ONLINE의 제한](docs/ONLINE.md#제한).

## Q81. 개인정보 처리방침에 새로 적을 것

운영자의 일([D177](docs/ARCHITECTURE.md), [D179](docs/ARCHITECTURE.md)~[D182](docs/ARCHITECTURE.md)), 로그인한 사람의 브라우저 표시([D178](docs/ARCHITECTURE.md)), 통계([D183](docs/ARCHITECTURE.md)~[D187](docs/ARCHITECTURE.md))로 새로 생긴 정보다. 처리방침 초안(`online/terms/privacy.json`)은 고치지 않았다. 사용자가 문장을 정해 보내면 그대로 넣는다.

| 정보 | 어디에 | 지금 두는 기간 | 정할 것 |
| :--- | :--- | :--- | :--- |
| 영구 정지(까닭, 정지한 때, 문의 번호) | DB `bans`([D191](docs/ARCHITECTURE.md)) | 운영자가 풀 때까지, 또는 회원 줄을 지울 때까지(탈퇴 15일 뒤, 14세 미만 계정을 지울 때) | 모으는 정보와 목적, 두는 기간. 경고와 기간 정지는 없다는 것 |
| 숨긴 기록의 까닭, 문의 번호, 이의를 받은 때 | DB `records`의 `hidden_reason`, `inquiry`, `appeal_at` | 숨김을 풀 때까지, 또는 기록을 지울 때까지(이의 없이 30일, 받아들이지 않으면 바로, [D189](docs/ARCHITECTURE.md)) | 숨긴 기록과 로직을 지우는 것을 적을지 |
| 영구 정지한 소셜 계정의 다시 가입 막기(회사와 사용자 번호에 비밀 값을 섞은 해시, 까닭, 날짜, 문의 번호) | DB `blocked_accounts`, `block_key`([D182](docs/ARCHITECTURE.md)) | 운영자가 풀 때까지(탈퇴 뒤에도 남는다) | 두는 기간(예: 몇 년 뒤 지운다), 모으는 정보와 목적, 탈퇴 뒤에도 남긴다는 것, 문의로 풀 수 있다는 것 |
| 닉네임 바꾸기 요구의 까닭 | DB `members`의 `rename_reason` | 새 닉네임을 정할 때까지 | 적을지 |
| 규칙을 어긴 닉네임 | DB `reserved_names`(이름 키만, 누구 것인지는 남기지 않는다) | 운영자가 지울 때까지 | 개인정보로 보고 적을지 |
| 로그인한 사람의 깬 메모리 id 목록, 서버에 닿지 않을 때 깬 메모리 id 목록 | 브라우저 `localStorage`의 `member-cleared`, `member-offline-cleared` | 로그아웃, 탈퇴 요청, 로그인이 끝날 때까지 | 지금의 `모으지 않는 정보`(비로그인의 브라우저 저장)에 함께 적을지 |
| 온 날(회원 번호와 날짜) | DB `visits`([D183](docs/ARCHITECTURE.md)) | 31일. 탈퇴를 요청하면 바로 지운다 | 모으는 정보와 목적(오늘, 7일, 30일에 온 사람과 다시 온 사람 세기), 두는 기간 |
| 회원 번호 없는 시간별 횟수(로그인, 가입, 동작, 요청 들) | DB `stat_counts` | 계속 | 누구 것인지 남지 않는 통계라는 것을 적을지 |
| 열린 페이지의 신호와 누른 동작의 횟수(정한 이름만) | API 메모리(최근 2분, 회원 번호와 마지막 때), 숫자는 `stat_counts`([D184](docs/ARCHITECTURE.md)) | 메모리는 API가 다시 켜질 때까지, 숫자는 계속 | 로그인한 사람의 페이지가 1분마다 신호를 보낸다는 것, 세는 동작과 세지 않는 것(질문 수, AI와 모델, 대화, 토큰, IP, 지역, 기기) |
| 떠날 때 보내지 못한 동작 횟수 | 브라우저 `sessionStorage`의 `ping-left` | 다음 페이지의 첫 신호까지, 탭을 닫으면 사라진다 | `모으지 않는 정보`의 브라우저 저장에 함께 적을지 |
| 지난번에 게임을 켜다가 멈췄는지의 표시(값 `1`뿐) | 브라우저 `localStorage`의 `python-starting`([D197](docs/ARCHITECTURE.md)) | 게임이 켜지거나 켜지 못했다고 알릴 때까지. 켜는 동안 탭을 닫으면 다음에 들어올 때까지 남는다 | `모으지 않는 정보`의 브라우저 저장에 함께 적을지. 로그인하지 않아도 남는다 |
| 기록의 낸 판과 마지막으로 깬 때 | DB `records`의 `game_version`, `last_cleared_at` | 기록과 같다 | 기록 항목(42행)에 더할지 |
| 14세 미만 계정을 지울 때의 약관 동의 | DB `agreements` | 탈퇴처럼 옛 번호로 남는다(게임 기록은 함께 지운다, [D181](docs/ARCHITECTURE.md)) | 동의도 함께 지울지. 지우려면 `moderate.py child`를 고친다 |

- **약관에 더할 한 줄(닉네임 신고)**: 사용자가 닉네임 신고는 약관에 한 줄만 넣고 코드는 바꾸지 않기로 했다(2026-12-26). 약관 초안(`online/terms/terms.json`)은 확정할 때 사용자가 보내므로 고치지 않았다. 그때 넣을 것: 남을 흉내 내거나 불쾌한 닉네임은 문의로 알릴 수 있고, 운영자가 보고 바꾸라고 요구할 수 있다는 것([D180](docs/ARCHITECTURE.md)). 문의할 곳은 [D190](docs/ARCHITECTURE.md)이다.
- **이용제한, 이의 기한, 문의 번호**: 두 초안에는 이용제한과 이의 기한의 글이 아직 없다. 약관을 확정할 때 영구 정지 하나와 문의에 기한이 없다는 것([D191](docs/ARCHITECTURE.md)), 숨긴 기록의 이의 기한 30일([D189](docs/ARCHITECTURE.md)), 문의할 때 닉네임 대신 문의 번호를 적는다는 것([D190](docs/ARCHITECTURE.md))을 넣을지 정한다. 두 초안의 문의 조항(`terms.json` 68행, `privacy.json` 90행)은 GitHub 이슈 주소를 적고 있어, Gmail로 바꾸면 `web/src/contact.js`와 함께 고친다.
- **초안에 남은 지난 글**: 순위를 미루고(D186) 안내 창을 늘 띄우며 계정을 마이페이지로 옮겨(D187), 두 초안에 지금과 다른 글이 있다. 초안은 고치지 않았다. `privacy.json` 23행(`로그인 없이 시작` 안내를 봤는지는 더 남기지 않는다), 29행(순위 만들기), 35행(순위에 보이는 것), 41행(순위에서 바로 빠진다), 71행(설정 → 마이페이지). `terms.json` 9행(순위에 오르는), 18행(닉네임은 순위에 보인다), 22~25행(순위에 올린 로직), 34행(순위에서 숨긴다), 40행(설정 → 마이페이지, 순위에서 빠진다), 48행(버전의 순위), 81행(순위에 오르는 데).
- **영향**: `online/terms/privacy.json`(새 판), `online/terms/terms.json`(순위와 설정의 글), `online/moderate.py`(14세 미만에서 동의도 지우면), `online/cleanup.sql`(다시 가입 막기에 기간을 두면), [ONLINE](docs/ONLINE.md#운영자가-하는-일).

## Q84. 메모리 페이지의 CSP에서 `'unsafe-eval'`을 빼는가

Chromium에서는 `'wasm-unsafe-eval'`만으로 Python이 켜지고 메모리를 푼다 (2026-12-26). `'unsafe-eval'`은 `'wasm-unsafe-eval'`을 모르는 Safari 15를 위해 남겼다([D21](docs/ARCHITECTURE.md)). 진짜 Safari 15에서는 해 보지 않았다.

- **고를 것**: 그대로 둔다(아이폰 6s, 7, SE 1세대도 켜진다) / 뺀다(문자열 eval이 막혀 정책이 더 좁아진다. Safari 15에서는 켜지지 않고 안내가 뜬다, [D197](docs/ARCHITECTURE.md)).
- **영향**: `tools/build_web.py`, `tools/check_web.py`의 CSP 검사, [WEB의 CSP](docs/WEB.md#csp), D21.

## Q85. 코드 정리에서 고치지 않고 남긴 것

저장소 전체를 정리하며(2026-12-26) 화면, 하는 법, 저장된 기록이 달라지거나 서버와 보안에 닿아 고치지 않은 것이다.

| | 무엇 | 걸리는 것 |
| :--- | :--- | :--- |
| 1 | Anthropic 형식도 SDK 대신 `fetch`로 보낸다 | `dist/memory.js` 442KB의 대부분이 SDK다. [Q53](#q53-anthropic-형식도-sdk-대신-fetch로-보내는가)과 같다 |
| 2 | 로그인 판의 `login.css`에 있는 `.row`, `.value`가 보드의 재생 막대(`#player .row`)에도 걸린다 | 고치면 로그인 판의 보드 재생 막대 모양이 바뀐다. `.list .row`처럼 좁히면 공개 판과 같아진다 |
| 3 | 확인 창의 모양이 둘이다(`base.css`의 `#leave` 들은 폭 320px·둥글기 12px, `login.css`의 `.ask`는 340px·`--corner`) | 합치면 한쪽 모양이 바뀐다 |
| 4 | `border-radius` 8px, 12px, 6px을 여러 CSS가 따로 적는다 | `design.css`의 둥글기 값으로 모으면 일부 모양이 바뀔 수 있다 |
| 5 | 넓은 화면에서 보드의 메모리 줄을 8칸 단위로 채워 둘째 줄이 반만 찬다(`board.js`의 `BOARD_ROW`) | 16칸으로 채우면 보드 모양이 바뀐다 |
| 6 | 마이페이지의 날짜를 한국 시간으로 보인다(`mypage.js`는 기기의 시간대를 쓴다) | 한국 밖의 사람에게 보이는 때가 바뀐다 |
| 7 | 닉네임 규칙 글(2~12자, 24시간에 3번)을 화면 일곱 곳이 따로 적는다 | 규칙은 서버가 쥔다. 화면 글을 한 곳에서 만들지 정한다 |
| 8 | 서버 검사의 다른 시작값 수(`settings.RANDOM_STARTS`)와 브라우저 판정의 수(`debugger.OTHERS`)가 둘 다 7이다 | 하나로 묶으면 서버의 기록 재검사가 게임 코드의 값에 따른다 |
| 9 | `seed.py`의 메모리 해시를 `aipygame.memories.file_hash`로 쓴다 | 운영자가 `postgres`로 돌리는 명령이라 import 길을 더해야 한다. 해시의 꼴은 같다 |
| 10 | `moderate.py`, `stats.py`, `seed.py`의 `dbname=aipygame`을 한 곳에 둔다 | `settings.DATABASE`는 환경 변수를 읽어, 주인 계정으로 도는 명령이 게임 역할로 이어질 수 있다 |
| 11 | `keys.js`의 옛 저장 칸(`lock`)을 옮기는 코드를 지운다 | 옛 판에서 저장한 키를 더는 풀지 못한다 |
| 12 | `keys.js`의 기본 키 읽기와 쓰기가 `localStorage`를 try 없이 쓴다 | 저장소를 막은 브라우저에서 기본 키를 정할 때 오류가 난다. 키 보호 코드라 손대지 않았다 |
| 13 | nginx의 보안 헤더 다섯 줄이 location 넷에 되풀이된다 | 파일 하나로 빼면 서버에 넣을 파일이 늘어난다(사람이 넣는다). nginx는 location에 헤더가 있으면 위의 것을 물려받지 않아 지금은 꼭 필요하다 |
| 14 | 배포 명령이 옛 `/opt/aipygame/game` 폴더도 지운다 | API를 한 번 새 판으로 넣은 뒤에는 지워도 된다 |
| 15 | CI가 `online/tests`를 돌리지 않는다 | 임시 PostgreSQL 16이 있어야 한다 |
| 16 | 화면을 그릴 때마다 SVG와 로직 목록을 다시 만든다 | 메모리 04를 끝까지 재생하는 4.56초 동안 페이지가 일한 시간은 177ms였다 (2026-12-26). 느리지 않아 쉬운 코드를 두었다. 칸이 많은 메모리를 만들면 다시 잰다 |

- **영향**: 위 표의 파일들.


## Q86. 명령 다섯으로 바꾼 뒤 남은 것

명령을 다섯으로 바꾸며([D198](docs/ARCHITECTURE.md)) 정하지 않은 것이다.

| | 무엇 | 걸리는 것 |
| :--- | :--- | :--- |
| 1 | 메모리 여덟이 모두 버전 2가 되어, 버전 1로 깬 기록은 지우지 않지만 지금 버전의 깬 표시, 순위, 통계에 들지 않는다 | 이미 깬 사람에게 다시 깨야 한다고 알릴지, 알린다면 어디에 쓸지 정한다 |
| 2 | `읽기`, `쓰기`, `더하기`를 커서 없이 쓰면 `커서가 없어요.`로 멈춘다 | 글에 `이동`을 먼저 쓰라고 덧붙일지 정한다. 지금 거절 글은 걸린 규칙만 말한다([D67](docs/ARCHITECTURE.md)) |
| 3 | 게임 설계의 x86-64 짝은 Intel 문서로만 확인했고 AMD 문서는 읽지 못했다. Arm의 `CBZ`와 `STRB`는 2025-09 판에서 읽었다 | 다른 판이나 AMD 문서로 다시 볼지 정한다 |

- **영향**: [게임 설계의 명령](docs/GAME_DESIGN.md#명령), `python/aipygame/cpu.py`, `web/src/` 로그인 판의 알림.
