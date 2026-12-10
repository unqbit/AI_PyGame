# 명령

저장소 루트에서 실행하는 명령이다. 각 명령이 무엇을 하는지는 그 기능의 문서에 있다.

절마다 어느 기계에서 돌리는 명령인지 밝힌다. 여러 단계면 한 블록에 하나씩 끊어 적는다.

## 개발 환경 만들기

개발 서버, 또는 화면이 있는 개발 기계.

```bash
python3 -m venv .venv
```

```bash
.venv/bin/pip install -r requirements-dev.txt -e .
```

`.venv/`가 생기고 `aipygame`이 편집 가능 모드로 설치된다. Ubuntu에서 `venv` 모듈이 없다고 나오면 `python3-venv` 패키지를 설치한다.

## 린트와 테스트

어디서든. CI도 같은 명령을 돌린다(`.github/workflows/ci.yml`).

```bash
.venv/bin/ruff check .
```

```bash
.venv/bin/ruff format --check .
```

```bash
.venv/bin/pytest
```

포맷이 어긋났다고 나오면 `--check`를 빼고 돌려 고친다. `ruff check --fix .`는 고칠 수 있는 린트 오류를 고친다.

## 게임 실행

화면이 있는 기계.

```bash
.venv/bin/python game/main.py
```

개발 서버(화면 없음)에서는 앞에 `SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy`를 붙인다. 창은 보이지 않고 루프가 도는지만 확인된다. `timeout 3`을 앞에 붙이면 3초 뒤 끝나고 종료 코드 124를 낸다.

## 웹 빌드

어디서든. 처음 한 번은 pygbag 템플릿을 받느라 인터넷이 필요하다.

```bash
.venv/bin/python -m pygbag --build game
```

`game/build/web/`에 `index.html`과 `game.apk`가 생긴다. `--build`를 빼면 빌드 뒤 `http://localhost:8000`에 시험 서버를 띄운다.

## 흐름 그림 문법 검사

개발 서버. 검사기는 저장소 밖 `~/.local/share/mermaid-check/`에 있다(mermaid, jsdom). 저장소에는 JS를 두지 않는다.

```bash
node ~/.local/share/mermaid-check/check.mjs docs/diagrams/*.md
```

블록마다 `ok` 또는 `FAIL`과 오류 줄을 찍고, 하나라도 실패하면 종료 코드 1로 끝난다.

## 지식 그래프

개발 서버의 Claude Code 안에서.

```bash
/graphify --update
```

`graphify-out/`을 새로 만든다. 쓰는 법은 [TOOLS](TOOLS.md#graphify--지식-그래프)에 있다.
