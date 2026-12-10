# 웹

브라우저에서 게임이 어떻게 돌고, 대화가 어떻게 AI로 갔다가 캐릭터 이동으로 돌아오는지를 적는다. 빌드와 배포 명령은 [COMMANDS](COMMANDS.md)에, 이유는 [결정 기록](ARCHITECTURE.md#결정-기록)에 있다.

## 페이지를 이루는 것

| 파일 | 하는 일 |
| :--- | :--- |
| `web/template.html` | pygbag이 `index.html`로 바꾸는 틀. 왼쪽은 게임 캔버스, 오른쪽은 키 입력과 대화창이다 |
| `web/src/bridge.js` | 대화창을 다루고, 공식 SDK로 AI에 요청을 보낸다. esbuild가 SDK와 함께 `bridge.js` 한 파일로 묶는다 |
| `game/main.py` | 매 프레임 대화창에서 메시지를 꺼내 `Session`에 넘기고, 받은 응답을 다시 `Session`에 넘긴다 |
| `game/aipygame/session.py` | 한 판의 대화. 요청 본문을 만들고 응답을 읽어 이동 도구를 실행한다 |
| `game/aipygame/rules.py` | AI에게 주는 시스템 프롬프트와 이동 도구 정의 |
| `game/aipygame/turns.py` | 제공사와 무관한 응답 모양, 이동 도구 인자 검사와 실행 |
| `game/aipygame/providers/anthropic.py` | 위 모양을 Anthropic Messages API 요청·응답으로 바꾼다 |
| `web/runtime.lock` | 우리 서버가 내주는 pygbag 런타임 파일 7개와 SHA-256 |

## Python과 페이지 사이

Python은 `platform.window.aipg`로 `bridge.js`의 함수를 부른다. 오가는 값은 모두 문자열(JSON)이다. 값이 경계를 넘을 때 어떻게 바뀌는지에 기대지 않기 위해서다.

| 함수 | 방향 | 하는 일 |
| :--- | :--- | :--- |
| `offer(json)` | Python → 페이지 | 고를 수 있는 제공사와 모델을 알린다. 이것이 와야 Start 버튼이 켜진다 |
| `settings()` | 페이지 → Python | 플레이어가 고른 제공사와 모델. 키는 들어 있지 않다 |
| `takePlayerMessage()` | 페이지 → Python | 플레이어가 보낸 메시지 하나, 없으면 `null` |
| `request(json)` | Python → 페이지 | 요청 본문을 받아 SDK로 보낸다 |
| `takeResponse()` | 페이지 → Python | `{ok, message}` 또는 `{ok: false, error}`, 아직이면 `null` |
| `say(speaker, text)`, `setBusy(busy)` | Python → 페이지 | 대화창에 한 줄을 더하고, 응답을 기다리는 동안 입력을 막는다 |

한 차례의 흐름은 [대화 한 차례](diagrams/chat-turn.md)에 그렸다. AI가 이동 도구를 부르면 `turns.run_tool`이 방향과 칸 수를 규칙으로 검사한 뒤에만 캐릭터를 옮기고, 결과를 다시 AI에게 보낸다. AI가 도구를 그만 부르면 그 차례가 끝난다. 한 차례에 8번을 넘으면 멈춘다.

## 키를 지키는 방식

- 키는 `bridge.js` 모듈 안의 변수에만 있다. Python에도 넘기지 않고, 입력 칸은 Start를 누르면 비운다. `localStorage`, 쿠키에 쓰지 않는다.
- 키는 SDK가 `Authorization: Bearer` 헤더에 넣어 AI 제공사로만 보낸다(Anthropic SDK 1.x의 방식이다).
- 페이지의 CSP가 스크립트를 우리 서버 것과 `index.html` 안의 해시가 맞는 인라인 스크립트로 묶고, 네트워크 연결을 우리 서버와 `https://api.anthropic.com`으로 묶는다. CSP는 `tools/build_web.py`가 빌드 때 인라인 스크립트의 해시를 계산해 넣는다.
- CSP에 `'unsafe-eval'`이 들어 있다. pygame의 WebAssembly 모듈을 이을 때 Emscripten이 문자열 eval을 쓰기 때문이다. 빼면 pygame이 불러지지 않는다 (2026-12-10).
- 페이지는 HTTPS로만 내준다. 80 포트로 오면 HTTPS로 넘긴다. nginx는 요청 로그를 남기지 않는다(`access_log off`).

이 성질들은 `tools/check_web.py`가 헤드리스 Chromium과 가짜 AI 응답으로 확인한다. 페이지가 우리 서버와 AI 제공사 말고 다른 곳에 요청하지 않는 것, 키가 저장소·쿠키·다른 요청에 나타나지 않는 것, 메시지 하나로 캐릭터가 움직이고 AI의 답이 보이는 것까지다 (2026-12-10).

## 바탕에 기대는 것

- **pygbag 0.9.3 런타임.** CPython 3.12 WebAssembly와 pygame-ce 휠을 `pygame-web.github.io/cdn/`에서 한 번 받아 해시를 고정하고 우리 서버의 `cdn/` 아래에서 내준다. 브라우저 안의 pygame-ce는 런타임이 주는 2.5.7이다 — 개발 서버의 2.5.8과 다르다.
- **패키지 주소는 페이지 주소로 넘긴다.** 런타임은 pygame-ce를 설치할 곳(`PYGPI`)을 페이지 주소의 쿼리에서만 읽고, 그것도 우리 로더 코드보다 먼저 읽는다. 그래서 `template.html`의 인라인 스크립트가 런타임보다 먼저 주소에 `?PYGPI=<이 사이트>/cdn/`을 붙인다. 주소창에 이 쿼리가 보이는 까닭이다.
- **pygbag은 캔버스 크기를 건드리지 않는다.** `user_canvas_managed: 1`로 두고 캔버스 배치는 CSS가 쥔다.
