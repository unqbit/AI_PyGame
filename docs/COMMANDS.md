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

Node.js(npm)가 있는 기계. 처음 한 번은 SDK와 esbuild를 설치한다.

```bash
npm ci --prefix web
```

```bash
.venv/bin/python tools/build_web.py
```

`dist/`에 페이지 전체가 생긴다(약 23MB, 대부분 pygbag 런타임). 런타임은 처음에 `pygame-web.github.io`에서 받아 `.cache/runtime/`에 두고, `web/runtime.lock`의 해시와 다르면 `MISMATCH`를 찍고 멈춘다. pygbag을 올린 뒤에는 `tools/fetch_runtime.py --relock`으로 해시를 새로 적고, 바뀐 파일이 무엇인지 확인한다.

## 개발 서버에 배포

개발 서버. nginx 사이트 설정은 `deploy/nginx-aipygame.conf`이고 `127.0.0.1:8080`에서만 듣는다.

```bash
sudo cp deploy/nginx-aipygame.conf /etc/nginx/sites-available/aipygame
```

```bash
sudo ln -sf /etc/nginx/sites-available/aipygame /etc/nginx/sites-enabled/aipygame
```

```bash
sudo nginx -t && sudo systemctl reload nginx
```

위 셋은 설정을 바꿀 때만 한다. 빌드할 때마다 하는 것은 아래 하나다.

```bash
sudo rsync -a --delete dist/ /var/www/aipygame/
```

## 브라우저 검사

어디서든. CI도 같은 검사를 돌린다. 처음 한 번은 Playwright와 Chromium을 설치한다. Ubuntu에서 Chromium이 쓰는 시스템 라이브러리가 없으면 `sudo .venv/bin/playwright install-deps chromium-headless-shell`을 한다.

```bash
.venv/bin/pip install -r requirements-check.txt
```

```bash
.venv/bin/python -m playwright install chromium-headless-shell
```

```bash
.venv/bin/python tools/check_web.py http://127.0.0.1:8080/ check_web.png
```

배포한 nginx 대신 `python -m http.server 8080 --bind 127.0.0.1 --directory dist`로 띄운 것도 검사할 수 있다. 모두 통과하면 `ok`, 아니면 `FAIL`과 까닭을 찍고 종료 코드 1로 끝난다. 두 번째 인자를 주면 마지막 화면을 PNG로 남긴다.

## 플레이하러 접속하기

내 PC. 도메인을 사기 전까지 게임은 서버 안(`127.0.0.1:8080`)에서만 열려 있다. 평소 서버에 SSH로 접속하는 명령에 `-L` 하나를 더하면, 접속해 있는 동안 내 PC의 `localhost:8080`이 서버의 게임으로 이어진다.

```bash
ssh -L 8080:127.0.0.1:8080 <평소 접속하는 사용자>@<서버 주소>
```

그 상태에서 브라우저로 `http://localhost:8080/`을 연다. 브라우저는 `localhost`를 안전한 곳으로 보므로 HTTPS 없이도 키를 넣어도 된다. Windows의 PowerShell에도 `ssh`가 있어 같은 명령을 쓴다. PuTTY라면 Connection → SSH → Tunnels에서 Source port `8080`, Destination `127.0.0.1:8080`을 더한다.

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
