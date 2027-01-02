# 대화 한 차례

플레이어의 메시지 하나가 AI의 도구 호출이 되어 게임을 바꾸고 답으로 돌아오기까지를 따라간다. 대화는 `ai_chat.py`의 `AIChat` 하나이고, 회사마다 다른 요청 형식, 답 읽기, 도구 결과만 `ai_formats.py`의 어댑터(`AnthropicWay`, `OpenAIWay`)가 맡는다. AI가 로직을 적으면 `Chat`이 `Play.set_logic`으로, 칸 이름을 붙이면 `Play.set_names`로 플레이에 넣는다. 도구는 로직을 적는 `set_logic`과 칸 이름을 붙이는 `set_names`([AI 함수](../PRACTICE.md#ai-함수)), 검사는 `use_tool`(이름은 `names.read_names`), 한 차례에 도구를 부르는 응답의 상한은 16번(`MAX_TOOL_CALLS`)이다. 플레이어의 메시지는 보내기 전에 `Chat.player_says`가 메모리의 제한으로 검사하고, `/help`는 AI에게 보내지 않는다. 키를 처음 고르거나 다시 하기를 누르거나 `AI 바꾸기`를 하면 `Chat`이 `ai_chat.open_chat`으로 고른 제공사의 어댑터로 대화를 새로 연다. `AI 바꾸기`는 메모리도 처음부터 한다. 메모리를 나가면 `Chat.end`가 대화를 닫아 그 뒤로는 아무것도 보내지 않는다. 따라간 코드는 `web/src/memory.js`, `web/src/chat.js`, `web/src/ai.js`, `python/aipygame/chat.py`의 `Chat.update`, `python/aipygame/ai_chat.py`, `python/aipygame/ai_formats.py`, `python/aipygame/ai_prompt.py`, `python/aipygame/play.py`이고, 경계는 [WEB](../WEB.md), 결정은 [D8, D9](../ARCHITECTURE.md#결정-기록)다.

## 누가 누구를 부르는가

```mermaid
sequenceDiagram
    actor P as 플레이어
    participant B as memory.js<br/>(대화창, 키)
    participant G as chat.py<br/>Chat.update
    participant S as AIChat<br/>(ai_chat.py)
    participant A as AI 제공사

    P->>B: 메시지 입력
    G->>B: takePlayerMessage()
    B-->>G: JSON "00을 읽어서 01에 써 줘"
    G->>G: Play.check_message: 횟수와 바이트 검사
    G->>B: say(JSON: "player", 메시지)
    G->>S: player_says(text)
    S-->>G: 요청 본문(프롬프트, 도구)
    G->>B: request(json)
    B->>A: SDK나 fetch로 전송(키는 여기서만 붙는다)
    A-->>B: 응답(도구 호출)
    G->>B: takeResponse()
    B-->>G: 응답 JSON
    G->>S: on_response(message)
    S->>S: use_tool: 명령 검사 후 로직 만들기<br/>(set_names면 이름 목록 검사)
    S-->>G: 다음 요청 본문(도구 결과), 새 로직이나 새 이름
    G->>G: Play.set_logic: 판정하고 재생을 처음으로<br/>Play.set_names: 이름만 바꾼다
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

`Chat.update`는 플레이 화면에서 매 프레임 한 번 불리고, 기다릴 것이 아직 없으면 그냥 돌아간다. 그래서 응답을 기다리는 동안에도 화면 그리기는 멈추지 않는다.

## 응답 하나를 받으면 어디로 가는가

```mermaid
flowchart TD
    R[응답 도착] --> OK{요청이<br/>성공했나}
    OK -- 아니오 --> K{kind}
    K -- retry --> E1[메시지 수를 돌려주고<br/>다시 보내기, AI 바꾸기]
    E1 -- 다시 보내기 --> RS[같은 요청을<br/>다시 보낸다]
    K -- change --> E2[메시지 수를 돌려주고<br/>AI 바꾸기만]
    K -- 없음 --> E[오류를 보이고<br/>입력을 다시 연다]
    OK -- 예 --> M{OpenAI 형식인데<br/>message가 없나}
    M -- 예 --> U[그 차례를 기록에서 지우고<br/>읽지 못했다는 안내]
    M -- 아니오 --> ST{stop_reason<br/>finish_reason}
    ST -- tool_use, tool_calls --> T[함께 온 글은 숨기고<br/>use_tool로 검사·로직 바꾸기]
    T --> N{한 차례에 도구를 부른 응답이<br/>16번이 됐나}
    N -- 아니오 --> Q[도구 결과를 담아<br/>다음 요청]
    N -- 예 --> X[중단 안내 후<br/>차례 끝]
    ST -- refusal, content_filter --> F[그 차례를 기록에서 지우고<br/>거절 안내]
    ST -- end_turn, stop, max_tokens, length --> D[답을 보이고<br/>차례 끝]
```

`kind`는 페이지의 `ai.js`가 SDK의 오류나 `fetch` 응답의 상태로 정한다([D110](../ARCHITECTURE.md#결정-기록)). `다시 보내기`나 `AI 바꾸기`를 기다리는 동안에는 새 메시지를 받지 않는다.

인자가 규칙을 벗어나면 게임을 바꾸지 않고 오류 결과(Anthropic 형식은 `is_error`, OpenAI 호환 형식은 `Error:`로 시작하는 글)를 AI에게 돌려준다. AI는 그것을 읽고 고쳐서 다시 부를 수 있다. `set_names`의 거절이 차례가 끝날 때까지 남아 있으면 게임이 대화에 빨간 줄(`이름을 붙이지 못했어요.`)을 하나 더한다.
