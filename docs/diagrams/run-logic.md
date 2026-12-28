# 로직 한 번 돌리기

`mcu.py`의 `run`이 로직을 한 번 돌릴 때 줄을 가져오고, 실행하고, 다음 줄로 가는 흐름을 따라간다. 명령마다 하는 일은 [게임 설계의 명령](../GAME_DESIGN.md#명령)에 있다.

```mermaid
flowchart TD
    fetch["가져오기: 지금 줄을 읽는다"] --> run["실행: 명령대로 값을 옮긴다"]
    run --> stop{"규칙에 걸리거나 스텝 상한에 닿았나"}
    stop -- 걸렸다 --> halt["멈춘 프레임을 남기고 끝"]
    stop -- 아니다 --> back{"돌아가기인가"}
    back -- 그렇다 --> up["그 수만큼 위의 줄로 간다"]
    back -- 아니다 --> skip{"0이면 건너뛰기이고 r0이 0인가"}
    skip -- 아니다 --> next["다음 줄로 간다"]
    skip -- 그렇다 --> jump["다음 줄에서 그 수만큼 더 간다"]
    up --> fetch
    next --> done{"줄이 남았나"}
    jump --> done
    done -- 남았다 --> fetch
    done -- 없다 --> judge["끝: 마지막 프레임을 판정에 넘긴다"]
```
