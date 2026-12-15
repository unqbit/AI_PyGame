# 웹

브라우저에서 게임이 어떻게 돌고, 대화가 어떻게 AI로 갔다가 캐릭터 이동으로 돌아오는지를 적는다. 빌드와 배포 명령은 [COMMANDS](COMMANDS.md)에, 이유는 [결정 기록](ARCHITECTURE.md#결정-기록)에 있다.

## 페이지를 이루는 것

| 파일 | 하는 일 |
| :--- | :--- |
| `web/template.html` | pygbag이 `index.html`로 바꾸는 틀. 처음에는 가운데 로그인 창(`<dialog>`)에서 제공사, 모델, 키를 받는다. `키 없이 보기`로 키 없이 들어갈 수도 있다. 넓은 화면은 PC 시안 배치다 — 맨 윗줄, 가운데 위의 재생 화면(SVG 메모리 판과 결과 줄·목표 줄)과 재생 막대, 가운데 아래 대화창, 오른쪽 로직 목록([D69](ARCHITECTURE.md)). 폰(900px 이하)은 메모리, 자막, 재생 막대, 로직, 대화 한 줄을 위에서 아래로 쌓는다([D71](ARCHITECTURE.md)). 전체 화면은 재생 화면을 화면에 꽉 채운다([D70](ARCHITECTURE.md)). 키 없이 보기에서는 대화창이 그대로 있고 `보내기`만 꺼지며, 입력칸을 누르면 로그인 창이 다시 열린다. 로직을 쓰는 기능은 없다([D60](ARCHITECTURE.md)). 화면 글은 한국어다([D44](ARCHITECTURE.md)). 이 페이지에서 게임 캔버스는 숨겨 둔다 |
| `web/src/bridge.js` | 로그인 창과 대화창을 다루고, 공식 SDK로 AI에 요청을 보낸다. 메모리 게임의 판(SVG, 결과 줄과 목표 줄 포함), 커서 네모, 로직 줄과 스텝 범위, 재생 막대, 자막, 판정을 Python이 보낸 대로 그리고, 누른 것을 명령으로 쌓는다. 커서 따라가기, 끌기, 휠과 두 손가락 크기 바꾸기, 전체 화면, 폰의 대화 시트와 메모리 손잡이는 페이지 안에서만 하고 Python에 알리지 않는다. esbuild가 SDK와 함께 `bridge.js` 한 파일로 묶는다 |
| `game/main.py` | 매 프레임 대화창에서 메시지를 꺼내 세션에 넘기고, 받은 응답을 다시 세션에 넘긴다. 브라우저에서는 메모리 게임의 `MemorySession`을 쓰고 캔버스에는 그리지 않는다 |
| `game/practice.py`, `game/aipygame/memory_*.py`, `maps/`, `features.json` | 메모리 게임. 맵과 기능 목록, 규칙, AI 함수, 대화 차례. 구조는 [메모리 게임 구조](PRACTICE.md)에 있다 |
| `game/aipygame/session.py` | 한 판의 대화. 요청 본문을 만들고 응답을 읽어 이동 도구를 실행한다 |
| `game/aipygame/rules.py` | AI에게 주는 시스템 프롬프트와 이동 도구 정의 |
| `game/aipygame/turns.py` | 제공사와 무관한 응답 모양, 이동 도구 인자 검사와 실행 |
| `game/aipygame/providers/anthropic.py` | 위 모양을 Anthropic Messages API 요청·응답으로 바꾼다 |
| `web/runtime.lock` | 우리 서버가 내주는 pygbag 런타임 파일 7개와 SHA-256 |

## Python과 페이지 사이

Python은 `platform.window.aipg`로 `bridge.js`의 함수를 부른다. 오가는 값은 양쪽 모두 **ASCII 글자만 쓴 JSON 문자열**이다. ASCII가 아닌 글자는 `\uXXXX`로 이스케이프한다(Python은 `json.dumps(..., ensure_ascii=True)`, 페이지는 `bridge.js`의 `toPython`). 값이 경계를 넘을 때 어떻게 바뀌는지에 기대지 않기 위해서다. 자세한 까닭은 [글자 인코딩](#글자-인코딩)에 있다.

| 함수 | 방향 | 하는 일 |
| :--- | :--- | :--- |
| `offer(json)` | Python → 페이지 | 고를 수 있는 제공사와 모델을 알린다. 이것이 와야 로그인 창의 `들어가기`와 `키 없이 보기`가 켜진다 |
| `settings()` | 페이지 → Python | 플레이어가 고른 제공사와 모델. 키는 들어 있지 않다 |
| `takePlayerMessage()` | 페이지 → Python | 플레이어가 보낸 메시지 하나(JSON 문자열), 없으면 `null` |
| `request(json)` | Python → 페이지 | 요청 본문을 받아 SDK로 보낸다 |
| `takeResponse()` | 페이지 → Python | `{ok, message}` 또는 `{ok: false, error}`, 아직이면 `null` |
| `say(json)`, `setBusy(json)` | Python → 페이지 | `{speaker, text}`로 대화창에 한 줄을 더하고, `true`/`false`로 응답을 기다리는 동안 보내기를 막는다(입력 칸은 읽기 전용이 되어 폰의 키보드가 닫히지 않는다). `speaker`는 `player`, `ai`, `system`, `hint`다. 플레이어의 메시지도 제한을 지난 뒤에 Python이 `player`로 보인다. `hint`는 시작 안내라 플레이어가 메시지를 보내면 지워진다 |
| `clearLog()`, `giveBack(json)` | Python → 페이지 | 새 `play`(다른 스테이지, 다시 하기)에서 대화창을 비운다. 제한에 걸린 메시지를 입력 칸에 돌려준다 |
| `takePracticeCommand()` | 페이지 → Python | `{do: "run"}`, `{do: "stop"}`, `{do: "seek", to}`, `{do: "line", index}`, `{do: "speed", value}`, `{do: "stage", index}`, `{do: "retry"}`, 키 없이 보기의 `{do: "add", text}`, `{do: "remove", index}`, `{do: "clear"}` 가운데 하나, 없으면 `null`. 처음, ◀, ▶, 끝, 진행바는 모두 `seek`이다. Python은 매 프레임 쌓인 명령을 모두 꺼낸다 |
| `showPractice(json)` | Python → 페이지 | `{stages, index, title, text, readonly, answers, goal, limits, left, logic, position, total, cells, cursor, held, line, stop, error, playing, speed, speeds, verdict, message}`(`Practice.show`). `logic`은 줄마다 `{text, steps, from, to}`(스텝 범위), `answers`와 `goal`은 목표 칸의 주소와 값, `verdict`는 마지막 스텝에서 `passed`나 `failed`이고 그 밖에는 `null`이다. 페이지는 받은 대로 그리기만 한다. 맵 이름, 문제, 로직 줄은 한국어라 이 경계를 ASCII JSON으로 넘는다 |

한 차례의 흐름은 [대화 한 차례](diagrams/chat-turn.md)에 그렸다. 페이지는 메모리 게임을 돌려, AI가 부르는 것은 [AI 함수](PRACTICE.md#ai-함수)이고 `memory_ai.run_memory_tool`이 `memory_rules`의 규칙으로 줄마다 검사한 뒤에만 로직을 바꾼다. 맵 게임(데스크톱, 노트북)에서는 AI가 이동 도구를 부르면 `turns.run_tool`이 방향과 칸 수를 규칙으로 검사한 뒤에만 캐릭터를 옮기고, 결과를 다시 AI에게 보낸다. AI가 도구를 그만 부르면 그 차례가 끝난다. 한 차례에 8번을 넘으면 멈춘다. 대화창에는 차례를 끝내는 응답의 글만 보인다. 도구를 부르는 응답에 함께 온 글은 AI의 작업 메모라 보이지 않고, 대화 기록에는 남아 AI에게 그대로 다시 간다. 시스템 프롬프트도 도구를 부르기 전과 사이에는 글을 쓰지 말고, 끝난 뒤 플레이어의 마지막 메시지와 같은 언어로 한 번만 답하라고 한다(`aipygame/rules.py`). 실제 모델이 도구를 부르며 영어 메모를 함께 써서 한국어 대화에 영어 말풍선이 하나 더 나온 일이 있었다(사용자 보고).

## 키를 지키는 방식

- 키 없이 들어가면(`키 없이 보기`) 키를 받지 않고 AI 요청도 하지 않는다.
- 키는 `bridge.js` 모듈 안의 변수에만 있다. Python에도 넘기지 않고, 로그인 창의 입력 칸은 `들어가기`를 누르면 비운다. 로그인 창은 Esc로 닫히지 않고, 들어가기 전에는 대화창 입력이 잠겨 있다. `localStorage`, 쿠키에 쓰지 않는다.
- 키는 SDK가 `Authorization: Bearer` 헤더에 넣어 AI 제공사로만 보낸다(Anthropic SDK 1.x의 방식이다).
- 페이지의 CSP가 스크립트를 우리 서버 것과 `index.html` 안의 해시가 맞는 인라인 스크립트로 묶고, 네트워크 연결을 우리 서버와 `https://api.anthropic.com`으로 묶는다. CSP는 `tools/build_web.py`가 빌드 때 인라인 스크립트의 해시를 계산해 넣는다.
- CSP에 `'unsafe-eval'`이 들어 있다. pygame의 WebAssembly 모듈을 이을 때 Emscripten이 문자열 eval을 쓰기 때문이다. 빼면 pygame이 불러지지 않는다 (2026-12-10).
- 페이지는 HTTPS로만 내준다. 80 포트로 오면 HTTPS로 넘긴다. nginx는 요청 로그를 남기지 않는다(`access_log off`).

이 성질들은 `tools/check_web.py`가 헤드리스 Chromium과 가짜 AI 응답으로 확인한다. 페이지가 우리 서버와 AI 제공사 말고 다른 곳에 요청하지 않는 것, 키가 저장소·쿠키·다른 요청에 나타나지 않는 것, AI의 답이 보이는 것까지다 (2026-12-10). 로그인 창이 들어가기 전까지 닫히지 않는 것도 확인한다. 메모리 게임은 이렇게 확인한다 (2026-12-15).

- 들어가면 설명서가 AI의 첫 메시지로 보이고, `/help`는 AI에게 가지 않고 설명서를 다시 보인다.
- 맵 01의 SVG 판에 첫 테스트의 메모리(00=3, 나머지 0), 머리글 0~7, 줄 주소 00, 쓰기 금지 00의 모양, 결과 줄(0, 위에 주소 01)과 목표 줄(3), 남은 메시지가 보인다. 문제 문장은 PC와 폰 어디에도 없다.
- 41토큰 메시지는 AI에게 가지 않고 거절돼 입력 칸에 돌아온다.
- 가짜 AI가 틀린 로직을 적으면 줄마다 스텝이 보이고, `실행`이 커서와 줄을 한 스텝씩 보인 뒤 판정 `일치하지 않아요`가 뜨고 결과 칸이 빨갛게 되며, 틀린 칸이 AI에게 가고 AI의 설명이 보인다.
- 고친 로직은 속도 버튼을 두 번 눌러 4배속(`4×`)으로 `성공`이 되고 결과 칸이 초록이 된다. 처음, ▶, 줄 누르기, ◀, 진행바, 끝이 재생 위치를 옮긴다.
- 넷째 메시지는 거절되고, `다시 하기`가 대화창, 로직, 메모리, 남은 메시지를 처음으로 돌린다.
- 맞는 로직이 성공한 뒤, 판이 자리에 맞으면 끌리지 않는다. 전체 화면에는 메모리와 두 줄, 자막 "3 이동 01"이 보이고, 자막 버튼이 자막을 끄며, Esc가 전체 화면을 나간다. 휠을 올리면 메모리가 커진다.
- 키 없는 탭에서 입력칸은 보이고 `보내기`는 꺼져 있으며, 입력칸을 누르면 로그인 알림과 로그인 창이 뜨고 `키 없이 보기`로 다시 닫힌다. 로직을 쓰는 기능이 없다. 빈 로직의 `실행`은 판정도 오류도 없고 AI 요청이 없다.
- 폰(390×844, 터치)에서 페이지가 화면보다 넓지 않고 로그인 창이 가운데에 있다. 메모리, 자막, 재생 막대, 로직, 대화가 위에서 아래로 놓인다. 입력칸을 누르면 대화가 올라오지 않고 재생 막대가 숨으며, 보낸 뒤에도 입력칸이 포커스를 지키고 AI 답이 입력칸 위에 보인다. 틀린 로직은 `일치하지 않아요`를 보이고 줄은 칠하지 않는다. 대화는 반, 전체(메모리만 남는다), 한 줄로 바뀐다. 손잡이를 올리면 메모리가 작아지고, 판을 끌면 `따라가기`가 나오며 누르면 사라진다. 전체 화면의 자막을 끄고 나가기로 나간다.

## 글자 인코딩

요청, 응답, 화면 모두 UTF-8이다. 구간마다 아래처럼 지킨다.

| 구간 | 어떻게 |
| :--- | :--- |
| 페이지 문서 | `<meta charset="UTF-8">`을 `index.html`의 맨 앞에 둔다. HTML 표준은 이 선언을 문서의 앞 1024바이트 안에서 찾는다. nginx 설정도 `charset utf-8`로 `Content-Type`에 UTF-8을 밝힌다. HTML과 JavaScript가 `charset=utf-8`을 달고 나간다 (2026-12-12) |
| 페이지 ↔ AI 제공사 | 공식 SDK가 JSON을 UTF-8로 보내고 받는다 |
| 페이지 ↔ Python | ASCII 글자만 쓴 JSON. pygbag은 Python 문자열을 JS 함수 인자로 넘길 때 UTF-8 바이트를 한 글자씩(Latin-1처럼) 넘긴다. 그래서 날것의 한글을 넘기면 `오`가 `ì˜¤`처럼 깨진다 (2026-12-12). JSON 이스케이프는 ASCII만 남겨 이 변환을 타지 않는다 |
| 화면 | 대화창은 HTML이라 브라우저가 그린다. 글꼴은 `system-ui` 뒤에 한글 글꼴(Apple SD Gothic Neo, Malgun Gothic, Noto Sans KR)을 둔다. 게임 캔버스에는 글자를 그리지 않는다 |

`tools/check_web.py`가 한글, BMP 밖의 이모지, Latin-1 글자, 굽은 따옴표가 섞인 AI 응답이 그대로 보이는 것과, 한글 메시지가 요청 본문에 그대로 들어가는 것을 확인한다 (2026-12-12).

## 키 입력

SDL(pygame-ce)은 기본으로 브라우저 창 전체의 키 입력을 받고, 글자 키를 가로챈다. 그러면 대화창에서 영어, 띄어쓰기, 지우기가 먹지 않는다. 사용자 보고로는 한글은 입력됐다. 입력기(IME)를 거친 글자는 SDL이 가로채는 키 이벤트로 오지 않기 때문으로 본다. `game/main.py`가 `pygame.init()` 전에 SDL 힌트 `SDL_EMSCRIPTEN_KEYBOARD_ELEMENT`를 `#canvas`로 두어 SDL이 캔버스의 키만 받게 한다. 게임은 키로 조작하지 않는다. `tools/check_web.py`가 실제 키 누름으로 영어, 띄어쓰기, 지우기를 확인한다 (2026-12-12).

## 바탕에 기대는 것

- **pygbag 0.9.3 런타임.** CPython 3.12 WebAssembly와 pygame-ce 휠을 `pygame-web.github.io/cdn/`에서 한 번 받아 해시를 고정하고 우리 서버의 `cdn/` 아래에서 내준다. 브라우저 안의 pygame-ce는 런타임이 주는 2.5.7이다 — 개발 서버의 2.5.8과 다르다.
- **패키지 주소는 페이지 주소로 넘긴다.** 런타임은 pygame-ce를 설치할 곳(`PYGPI`)을 페이지 주소의 쿼리에서만 읽고, 그것도 우리 로더 코드보다 먼저 읽는다. 그래서 `template.html`의 인라인 스크립트가 런타임보다 먼저 주소에 `?PYGPI=<이 사이트>/cdn/`을 붙인다. 주소창에 이 쿼리가 보이는 까닭이다.
- **pygbag은 캔버스 크기를 건드리지 않는다.** `user_canvas_managed: 1`로 두고 캔버스 배치는 CSS가 쥔다.
