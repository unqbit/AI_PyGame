# 대화 한 차례

플레이어의 메시지 하나가 AI의 도구 호출이 되어 게임을 바꾸고 답으로 돌아오기까지를 따라간다. 페이지는 메모리 게임을 돌려 세션은 `MemorySession`, 도구는 로직을 적는 [AI 함수](../PRACTICE.md#ai-함수) `set_logic`, 검사는 `run_memory_tool`, 한 차례 상한은 16번이다. 플레이어의 메시지는 보내기 전에 `Game.player_says`가 맵의 제한으로 검사하고, `/help`는 AI에게 보내지 않는다. 스테이지가 바뀌거나 다시 하기를 누르면 `Game`이 `MemorySession`을 새로 만든다. 맵 게임의 `Session`은 이동 도구, `run_tool`, 8번이고 흐름은 같다. 따라간 코드는 `web/src/bridge.js`, `game/main.py`의 `Game.update`, `game/aipygame/memory_session.py`, `game/aipygame/memory_ai.py`이고, 경계는 [WEB](../WEB.md), 결정은 [D8, D9, D15](../ARCHITECTURE.md#결정-기록)다.

## 누가 누구를 부르는가

```mermaid
sequenceDiagram
    actor P as 플레이어
    participant B as bridge.js<br/>(대화창, 키)
    participant G as main.py<br/>Game.update
    participant S as MemorySession<br/>(aipygame)
    participant A as AI 제공사

    P->>B: 메시지 입력
    G->>B: takePlayerMessage()
    B-->>G: JSON "00을 읽어서 01에 써 줘"
    G->>G: check_message: 횟수와 토큰 검사
    G->>B: say(JSON: "player", 메시지)
    G->>S: player_says(text)
    S-->>G: 요청 본문(프롬프트, 도구)
    G->>B: request(json)
    B->>A: SDK로 전송(키는 여기서만 붙는다)
    A-->>B: 응답(도구 호출)
    G->>B: takeResponse()
    B-->>G: 응답 JSON
    G->>S: on_response(message)
    S->>S: run_memory_tool: 줄 검사 후 로직 바꾸기
    S-->>G: 다음 요청 본문(도구 결과)
    G->>B: request(json)
    B->>A: 도구 결과 전송
    A-->>B: 응답(답 텍스트, 끝)
    G->>B: takeResponse()
    B-->>G: 응답 JSON
    G->>S: on_response(message)
    S-->>G: 말할 것, 요청 없음
    G->>B: say(JSON: "ai", 답)
    B-->>P: AI의 답 표시
```

`Game.update`는 매 프레임 한 번 불리고, 기다릴 것이 아직 없으면 그냥 돌아간다. 그래서 응답을 기다리는 동안에도 화면 그리기는 멈추지 않는다.

## 응답 하나를 받으면 어디로 가는가

```mermaid
flowchart TD
    R[응답 도착] --> OK{요청이<br/>성공했나}
    OK -- 아니오 --> E[오류를 대화창에 보이고<br/>입력을 다시 연다]
    OK -- 예 --> ST{stop_reason}
    ST -- tool_use --> T[함께 온 글은 숨기고<br/>run_memory_tool로 검사·로직 바꾸기]
    T --> N{한 차례에<br/>16번을 넘었나}
    N -- 아니오 --> Q[도구 결과를 담아<br/>다음 요청]
    N -- 예 --> X[멈춤 안내 후<br/>차례 끝]
    ST -- refusal --> F[그 차례를 기록에서 지우고<br/>거절 안내]
    ST -- end_turn, max_tokens --> D[답을 보이고<br/>차례 끝]
```

인자가 규칙을 벗어나면 게임을 바꾸지 않고 `is_error` 결과를 AI에게 돌려준다. AI는 그것을 읽고 고쳐서 다시 부를 수 있다.
