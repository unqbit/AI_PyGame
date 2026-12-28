# 명령

저장소 루트에서 실행하는 명령이다. 각 명령이 무엇을 하는지는 그 기능의 문서에 있다.

절마다 어느 기계에서, 어느 계정으로 돌리는 명령인지 밝힌다. 여러 단계면 한 블록에 하나씩 끊어 적는다. 개발 서버의 **작업 계정**은 sudo가 없는 `claude`이고, **관리 계정**은 sudo가 있는 계정이다([D23](ARCHITECTURE.md)). `sudo`가 붙은 명령은 관리 계정만 할 수 있다. 작업 계정이 그런 명령이 필요하면 명령과 이유를 정리해 사람에게 요청한다.

## 저장소 받기

개발 서버의 작업 계정. 처음 한 번만 한다. 이 저장소 전용 deploy key를 만든다([D24](ARCHITECTURE.md)).

```bash
mkdir -p ~/.ssh && chmod 700 ~/.ssh
```

```bash
ssh-keygen -t ed25519 -N "" -f ~/.ssh/id_ed25519_ai_pygame
```

`~/.ssh/config`(권한 `600`)에 별칭 호스트를 둔다.

```text
Host github-ai-pygame
    HostName github.com
    User git
    IdentityFile ~/.ssh/id_ed25519_ai_pygame
    IdentitiesOnly yes
```

`~/.ssh/id_ed25519_ai_pygame.pub`의 내용을 저장소 Settings > Deploy keys > Add deploy key에 붙이고 **Allow write access**를 켠다. 이 등록은 저장소 관리자인 사람이 한다. 개인키는 서버 밖으로 내보내지 않는다.

github.com 호스트 키를 받아 지문이 GitHub이 공개한 값(ed25519 `SHA256:+DiY3wvvV6TuJJhbpZisF/zLDA0zPMSvHdkr4UvCOqU`)과 같은지 본 뒤에 넣는다.

```bash
ssh-keyscan -t ed25519 github.com > /tmp/github_hostkey && ssh-keygen -lf /tmp/github_hostkey
```

```bash
cat /tmp/github_hostkey >> ~/.ssh/known_hosts && rm /tmp/github_hostkey
```

```bash
ssh -T github-ai-pygame
```

`Hi unqbit/AI_PyGame!`이 나오면 된다. 받은 뒤 커밋 작성자를 이 저장소에만 정한다.

```bash
git clone git@github-ai-pygame:unqbit/AI_PyGame.git ~/workspace/AI_PyGame
```

```bash
git -C ~/workspace/AI_PyGame config --local user.name "Claude"
```

```bash
git -C ~/workspace/AI_PyGame config --local user.email "noreply@anthropic.com"
```

## 개발 환경 만들기

개발 서버, 또는 다른 개발 기계.

```bash
python3 -m venv .venv
```

```bash
.venv/bin/pip install -r requirements-dev.txt -e .
```

`.venv/`가 생기고 `aipygame`(`python/aipygame/`)이 편집 가능 모드로 설치된다. 게임의 Python 코드는 표준 라이브러리만 쓰므로 개발 의존성은 pytest와 ruff뿐이다. 설치하지 않아도 pytest는 `python/`을 import 길에 더한다. Ubuntu에서 `venv` 모듈이 없다고 나오면 관리 계정이 `python3-venv` 패키지를 설치한다. 개발 서버의 작업 계정에서 이 두 줄로 설치되고 린트와 테스트가 통과한다 (2026-12-12).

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

`pytest`는 게임 테스트(`tests/game/`)만 돈다. API(`online/`)의 시험(`tests/online/`)은 게임과 따로 `online/.venv/`에서 돌린다. CI는 이 시험을 돌리지 않고 개발 서버의 `check_all.sh`만 돌린다([D215](ARCHITECTURE.md)). 처음 한 번 가상환경을 만든다. 시험은 PostgreSQL 16의 `initdb`(`/usr/lib/postgresql/16/bin/`, 다른 곳이면 `AIPYGAME_PG_BIN`)로 임시 DB를 만들어 쓰고 끝나면 지운다. 운영 DB와 `/etc/aipygame/`은 쓰지 않는다. PostgreSQL이 없으면 건너뛴다.

```bash
python3 -m venv online/.venv && online/.venv/bin/pip install -r online/requirements-dev.txt
```

```bash
online/.venv/bin/python -m pytest -q -p no:cacheprovider tests/online
```

## 웹 빌드

Node.js(npm)가 있는 기계. CI와 개발 서버 모두 Node 24를 쓴다. 개발 서버는 작업 계정에만 nodejs.org의 공식 바이너리 v24.24.0을 `~/.local/lib/`에 풀고 `~/.local/bin/`에 `node`, `npm`, `npx`를 이어 두었다. 받을 때 같은 곳의 `SHASUMS256.txt`로 체크섬을 확인했고, 시스템의 Node v18.19.1은 그대로다 (2026-12-26, [D192](ARCHITECTURE.md#결정-기록)). 로그인 셸은 `~/.profile`이 `~/.local/bin`을 PATH 앞에 둔다. 그렇지 않은 셸에서는 `export PATH=$HOME/.local/bin:$PATH`를 먼저 한다. 처음 한 번은 SDK와 esbuild를 `web/node_modules/`에 설치한다.

```bash
npm ci --prefix web
```

```bash
.venv/bin/python tools/build_web.py
```

먼저 모든 메모리 파일을 검사하고([D92](ARCHITECTURE.md)), 틀린 파일이 있으면 빌드하지 않고 멈춘다. `dist/`에 페이지 넷과 시작 페이지를 뺀 세 페이지의 묶은 스크립트, CSS, 글꼴, 그림, 메모리 목록(`board.json`), 플레이할 수 있는 메모리(`memories/NN.json`), 게임의 Python 코드 묶음(`python.tar.gz`), Pyodide 런타임(`cdn/pyodide-<판>/`)이 생긴다(약 13.7MB, 대부분 런타임) (2026-12-26). esbuild는 `web/node_modules/.bin/esbuild`를 바로 부른다. 런타임은 처음에 GitHub 릴리스에서 core 묶음을 받아 `.cache/`에 두고, `web/runtime.lock`의 해시와 다르면 `MISMATCH`를 찍고 멈춘다. 맞으면 페이지가 쓰는 파일만 `.cache/runtime/pyodide-<판>/`에 꺼낸다. Pyodide를 올릴 때는 `web/runtime.lock`의 판, 해시, 묶음 이름을 함께 고친다. 해시는 GitHub 릴리스 화면의 그 묶음 digest와 맞춰 본다.

로그인 화면까지 넣은 판은 `dist-login/`에 따로 만든다. 공개하지 않는 판이라 준비 폴더에 복사하지 않는다([D135](ARCHITECTURE.md)).

```bash
.venv/bin/python tools/build_web.py --login
```

로고(`web/icons/icon.svg`)를 바꿨을 때만 PNG 아이콘 다섯 개를 다시 그린다([D89](ARCHITECTURE.md)). [브라우저 검사](#브라우저-검사)의 Playwright가 있어야 한다.

```bash
.venv/bin/python tools/draw_icons.py
```

## 내 컴퓨터에 띄우기

내 PC에서 받기, 설치, 테스트, 띄우기를 처음부터 하는 순서는 Windows와 macOS·Linux로 나눠 [내 PC에서 따라 하기](SETUP.md)에 있다. 개발 서버에서는 [웹 빌드](#웹-빌드)를 한 뒤 같은 방법으로 `dist/`를 띄워 브라우저 검사가 통과한다 (2026-12-17).

## 개발 서버에 배포

준비는 작업 계정이, 배포는 관리 계정 `ubuntu`가 한다([D100](ARCHITECTURE.md)).

**1. 준비 — 작업 계정.** main에 합친 커밋에서 한다([D26](ARCHITECTURE.md)). [린트와 테스트](#린트와-테스트)를 통과시키고, [웹 빌드](#웹-빌드)로 `dist/`를 만들어 [브라우저 검사](#브라우저-검사)를 통과시킨 뒤 준비 폴더에 복사한다. 판 번호와 바뀌는 파일을 사용자에게 알린다.

커밋하기 전에는 고친 곳 하나만 본다. 이름 하나만 받고(`game`, `login`, `server`), 다른 인자를 주면 멈춘다.

```bash
tools/check_part.sh game
```

`game`은 공개 판을 빌드해 `127.0.0.1:8092`에 띄우고 `check_web.py`를, `login`은 로그인 판을 빌드해 `127.0.0.1:8093`에 띄우고 `check_login.py`를 돌린 뒤 띄운 서버를 끈다. `server`는 `tests/online`을 `online/.venv`로 돌린다. 셋 다 작업 계정에서 통과한다 (2026-12-28). 전체 검사는 아래 `ship.sh` 안에서 한 번만 돈다.

올리는 차례는 스크립트 둘로 돈다. `ship.sh`가 `check_all.sh`를 부르므로 `check_all.sh`를 따로 돌리지 않는다. 받는 인자는 없고, 검사를 건너뛰는 길도 없다.

```bash
tools/check_all.sh
```

린트, 포맷, 게임 테스트, 공개 판과 로그인 판의 빌드를 차례로 돌린 뒤, 서로 영향을 주지 않는 `check_web.py`, `check_login.py`, `check_engine.py`(Chromium), API 테스트를 함께 돌리고, 끝나면 `check_make.py`를 혼자 돌린다. `check_make.py`는 단계마다 페이지를 새로 켜 10초를 기다리는데, 함께 돌리면 CPU가 모자라 시간을 넘긴 적이 있다 (2026-12-27). 차례로 도는 검사가 실패하면 그 자리에서, 함께 도는 검사가 실패하면 모두 끝난 뒤에 실패한 검사의 출력 끝부분과 `FAIL 이름`을 찍고 멈춘다. 다 통과하면 걸린 시간을 찍는다. 개발 서버(CPU 2개)에서 모두 차례로 돌리면 약 400초였고, 다섯을 함께 돌리면 312초였다 (2026-12-27). 가장 긴 `check_web.py`가 끝나는 때가 전체 시간을 정한다. 검사마다의 전체 출력은 `.cache/check/`에 남는다. 검사용 서버는 `127.0.0.1`의 8090, 8091번에 띄우고, 그 포트를 다른 프로그램이 쓰고 있으면 멈춘다.

```bash
tools/ship.sh
```

지금 브랜치를 올린다. 커밋하지 않은 변경이 있거나, 이 컴퓨터의 main이 GitHub의 main과 다르거나, main이 이 브랜치보다 앞서 있으면 멈춘다. 다음으로 `tools/find_secrets.py`가 GitHub의 main에 없는 커밋마다 새로 더한 줄과, 지우지 않은 파일의 이름을 보고, 키, 토큰, 비밀번호, 개인 키처럼 보이는 것이나 `.env`, `.pem` 같은 이름이 있으면 커밋, 파일, 줄 번호, 종류만 찍고 멈춘다. 값은 찍지 않는다. 앞 커밋에 더하고 뒤 커밋에서 지운 것도 잡는다. 한글 같은 ASCII 밖의 이름도 그대로 읽고(`core.quotepath=false`), 바이너리나 `-diff` 파일은 줄을 보지 못해도 이름은 본다. 비밀번호 대입은 따옴표로 싼 값과, `.env`처럼 따옴표 없이 `PASSWORD=값`으로 쓴 줄을 모두 본다. `fake`가 든 값(검사의 가짜 키)과 `http`로 시작하는 주소는 비밀값으로 보지 않는다. 임시 저장소에서 가짜 Anthropic·OpenAI 키, GitHub 토큰, 주소 속 비밀번호, 비밀번호 대입, 개인 키 머리글, ntfy 토큰, `.env` 파일이 모두 막히고 (2026-12-28), `비밀.key`, 바이너리로 표시한 `.p12`, `-diff`로 표시한 `.pem`, 따옴표 없는 `DB_PASSWORD=…`와 `export API_KEY=…`(한글 폴더 안), 이름에 따옴표가 든 파일의 `PASSWORD=…`도 막혔다. 같은 커밋의 `token = make_token(user)`, `token=session_token,`, `TOKEN_FILE=$(cat path)`, `PASSWORD=<비밀번호를-여기에>` 같은 줄은 걸리지 않았고, 이 저장소의 커밋 185개도 하나도 걸리지 않았다 (2026-12-28). 그 다음 `check_all.sh`가 통과해야 main을 이 브랜치까지 앞으로만 옮겨(fast-forward) push한다. 강제 push는 하지 않는다. 그 커밋의 GitHub 검사(CI)를 30분까지 기다려, 통과하면 검사한 `dist/`, `dist-login/`을 아래 두 폴더에 복사하고 판 번호와 웹 루트와 다른 파일을 찍는다. 실패하면 어디서 멈췄는지 찍고, 준비 폴더는 건드리지 않는다. 손으로 할 때의 명령은 아래와 같다.

```bash
rsync -a --delete --chmod=D755,F644 dist/ ~/aipygame-ready/ && git rev-parse main > ~/aipygame-ready/.commit
```

```bash
rsync -rcn --delete --exclude=.commit --itemize-changes ~/aipygame-ready/ /var/www/aipygame/
```

`.commit`은 그 폴더를 빌드한 main 커밋이다. 배포 명령은 이것으로 API에 같은 커밋을 넣고, 사이트에는 올리지 않는다([D174](ARCHITECTURE.md)). 두 번째 줄은 무엇이 바뀌는지 보기만 한다. `dist/` 끝의 `/`를 빼면 폴더째 한 단계 아래로 들어가니 그대로 적는다.

로그인 판(`dist-login/`)은 같은 커밋에서 [브라우저 검사](#브라우저-검사)의 `check_login.py`까지 통과시킨 뒤 다른 폴더에 준비한다. `~/aipygame-ready/`에는 넣지 않는다([D172](ARCHITECTURE.md)). 옮기는 것은 [로그인 판 공개하기](#로그인-판-공개하기)에서 사람이 한다.

```bash
rsync -a --delete --chmod=D755,F644 dist-login/ ~/aipygame-ready-login/ && git rev-parse main > ~/aipygame-ready-login/.commit
```

**2. 배포 — `ubuntu`.** `sudo`를 앞에 붙이지 않는다. 바뀌는 파일을 `바뀜`, `새로`, `지움`, `권한`으로 보여 주고, `y`를 넣어야 올라간다. 바뀐 것이 없으면 `바뀐 파일이 없어요.`로 끝난다. 준비 폴더에 꼭 있어야 할 파일이 없으면 멈춘다.

[API를 설치했으면](#api-서버-켜기) 같은 명령이 준비 폴더의 `.commit`으로 API도 고친다([D174](ARCHITECTURE.md)). 목록 아래에 `API: 옛 커밋 → 새 커밋 …`이 나오고, `y`를 넣으면 그 커밋의 서버 파일 넣기(API 서버 켜기의 1번), 바뀌었을 때만 패키지(2번), 메모리 넣기(4번의 첫 줄), API 다시 켜기와 답하는지 확인을 한 뒤 페이지를 올린다. 한 단계라도 실패하면 `멈췄어요. … 단계에서 실패했어요.`로 멈추고 페이지는 올리지 않는다. 오류를 작업 계정에 알리고, 고친 뒤 다시 돌리면 처음부터 다시 한다. API를 설치하지 않았으면 `API: 설치하지 않아서 페이지만 올려요.`가 나오고 페이지만 올린다. 중간의 `sudo`는 관리 계정의 비밀번호를 물을 수 있다.

```bash
aipygame-publish
```

같은 내용을 준비해 돌리면 `바뀐 파일이 없어요.`가 나온다 (2026-12-17). API까지 고치는 길은 `sudo`, `systemctl`, `curl`, `seed.py`를 가짜로 바꾼 임시 폴더에서 돌려 봤다: API가 없으면 페이지만 올리고, `.commit`이 없으면 멈추고, 메모리 넣기나 답 확인이 실패하면 그 단계 이름을 알리고 페이지와 `COMMIT`을 그대로 두며, 다 되면 `COMMIT`을 적고 다시 돌리면 `바뀐 파일이 없어요.`다 (2026-12-25). 실제 서버에서는 아직 돌리지 않았다. 목록, 거절, 올리기, 되돌리기는 임시 폴더에서 확인했고 (2026-12-17), 사용자가 0.6.23을 실제 사이트에 `y`로 올렸다 (2026-12-19).

**3. 공개 검사 — 작업 계정.** [브라우저 검사](#브라우저-검사)를 `https://explain.unqbit.com/`에 돌린다.

**되돌리기 — `ubuntu`.** 바로 전 사이트로 돌린다. 더 앞으로 가려면 그 main 커밋을 다시 빌드해 1번부터 한다.

```bash
rsync -rpc --delete --chmod=D755,F644 ~/aipygame-prev/ /var/www/aipygame/
```

**배포 명령 설치 — `ubuntu`.** `deploy/aipygame-publish`가 바뀌면 다음 배포 전에 반드시 다시 넣는다. 설치한 것은 `/usr/local/bin/`의 사본이라 저장소를 고쳐도 바뀌지 않는다. 운영 명령을 `online/admin/`으로 옮기며 고쳤다(2026-12-28, [D219](ARCHITECTURE.md)). 옛 배포 명령은 옛 경로의 `migrate.py`와 `seed.py`를 찾다가 멈춘다. 배포 명령은 준비 폴더에 꼭 있어야 할 파일(페이지 넷, 페이지 스크립트 셋, `board.json`, `memories/00.json`, `css/base.css`, `manifest.json`, `python.tar.gz`)과 Python 런타임 폴더(`cdn/pyodide-<판>/`, 하나뿐이어야 한다)의 다섯 파일이 있는지 먼저 본다. 판 번호는 폴더 이름에서 읽어, 런타임을 바꿔도 배포 명령은 고치지 않는다. 관리 계정은 작업 계정의 홈을 바로 읽지 못하므로, 작업 계정의 권한으로 읽어 넣는다. 넣기 전에 내용을 읽어 본다.

```bash
sudo -u claude cat /home/claude/workspace/AI_PyGame/deploy/aipygame-publish
```

```bash
sudo -u claude cat /home/claude/workspace/AI_PyGame/deploy/aipygame-publish | sudo install -o root -g root -m 755 /dev/stdin /usr/local/bin/aipygame-publish
```

## 만들어보기의 웹 화면 내주기

[게임 직접 만들어보기](MAKE.md#받기)가 받는 `web.zip`은 태그를 push하면 GitHub Actions가 만든다([D213](ARCHITECTURE.md)). main에 합친 커밋에 판 번호(`VERSION`)를 붙여 push한다. 태그 push는 사람이 하거나, 사람이 허락한 뒤 작업 계정이 한다.

```bash
git tag v$(cat VERSION) main
```

```bash
git push origin v$(cat VERSION)
```

릴리스는 `https://github.com/unqbit/AI_PyGame/releases`에 태그 이름으로 생긴다. 같은 태그를 다시 쓰지 않는다. 고치면 판 번호를 올려 새 태그를 붙인다.

## DB 만들기

로그인과 기록의 DB를 처음 만든다. 모두 `ubuntu`가 위에서부터 한 번씩 돌리고, 한 단계가 실패하면 다음으로 가지 않는다. 표와 권한은 [ONLINE의 표](ONLINE.md#표)와 `online/migrations/`에, 정한 까닭은 [D162](ARCHITECTURE.md)에 있다. 백업을 PC로 가져오는 길과 실패 알림은 서버 운영 문서가 쥐고([D163](ARCHITECTURE.md)), 복구 연습은 [Q75](../QUESTIONS.md)다.

**1. 시스템 계정.** 로그인할 수 없고 홈이 없는 `aipygame`을 만든다. API와 정리 타이머가 이 계정으로 돈다. 다른 계정의 홈에서 `sudo -u postgres`를 부르면 디렉터리 경고가 나오므로 `/`에서 돌린다.

```bash
cd /
sudo useradd --system --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin aipygame
```

**2. DB 역할과 DB.** 역할 `aipygame`은 로그인만 되고 다른 권한이 없다. DB의 주인은 `postgres`다. 다른 역할은 이 DB에 접속하지 못하게 한다.

```bash
sudo -u postgres createuser aipygame
sudo -u postgres createdb --owner=postgres --encoding=UTF8 --locale=C.UTF-8 --template=template0 aipygame
sudo -u postgres psql -X -d aipygame -c "REVOKE ALL ON DATABASE aipygame FROM PUBLIC" -c "GRANT CONNECT ON DATABASE aipygame TO aipygame"
```

**3. 서버 파일 넣기.** main의 `online/`, 백업 스크립트, systemd 파일을 `/opt/aipygame/`에 넣는다. 관리 계정은 작업 계정의 홈을 바로 읽지 못하므로 작업 계정의 권한으로 꺼낸다. main에 커밋된 것만 나온다.

```bash
sudo install -d -o root -g root -m 755 /opt/aipygame
sudo -u claude git -C /home/claude/workspace/AI_PyGame -c tar.umask=022 archive main online deploy/aipygame-backup deploy/systemd | sudo tar -x -C /opt/aipygame --no-same-owner
sudo ls -lR /opt/aipygame
```

**4. 표 만들기.** `--check`로 무엇을 적용할지 먼저 본다. 적용한 뒤 `aipygame` 계정으로 표 16개(게임용 15개와 `schema_versions`)가 보이면 peer 인증과 권한이 맞다. 0001만 적용한 서버에서는 11개였다.

```bash
sudo -u postgres python3 /opt/aipygame/online/admin/migrate.py --check
sudo -u postgres python3 /opt/aipygame/online/admin/migrate.py
sudo -u aipygame psql -X -d aipygame -c '\dt'
```

나중에 마이그레이션 파일이 늘면 3과 4만 다시 한다. 적용한 파일이 바뀌었으면 `migrate.py`는 아무것도 적용하지 않고 멈춘다. API를 설치한 뒤에도 마이그레이션은 이 차례로 사람이 적용한다. `aipygame-publish`는 적용하지 않은 파일이 있으면 API를 고치기 전에 멈춘다([D176](ARCHITECTURE.md)).

**0002~0006 넣기 — `ubuntu`.** 서버의 DB에는 0001까지 적용돼 있다. 약관의 바뀐 점 요약 칸(`0002_terms_changes.sql`)과 운영자의 일에 쓰는 칸, 표, 함수(`0003_moderation.sql`), 영구 정지한 소셜 계정의 다시 가입 막기(`0004_blocked_accounts.sql`), 통계의 숫자 표와 온 날 표, 기록의 판과 마지막으로 깬 때(`0005_stats.sql`), 한 회원에 세션 하나(`0006_one_session.sql`)를 [API 서버 켜기](#api-서버-켜기)의 4번(약관 넣기) 전에 넣는다. PC에서 터널로 서버에 들어가 아래를 차례로 돌린다. 첫 줄과 둘째 줄이 3번, 나머지가 4번이다. 새 정리 SQL은 0003의 함수와 0005의 표를 부르므로, 3번으로 파일을 넣었으면 그날 정리 타이머가 돌기 전(4시 30분)에 4번까지 한다.

```bash
cd /
sudo -u claude git -C /home/claude/workspace/AI_PyGame -c tar.umask=022 archive main online deploy/aipygame-backup deploy/systemd | sudo tar -x -C /opt/aipygame --no-same-owner
sudo -u postgres python3 /opt/aipygame/online/admin/migrate.py --check
sudo -u postgres python3 /opt/aipygame/online/admin/migrate.py
sudo -u postgres psql -X -d aipygame -c '\d terms' -c '\d bans' -c '\d blocked_accounts' -c '\d stat_counts' -c '\d visits'
sudo install -o root -g root -m 644 /opt/aipygame/deploy/systemd/aipygame-cleanup.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl start aipygame-cleanup.service
sudo journalctl -u aipygame-cleanup -n 5 --no-pager
```

`--check`가 `적용할 파일:` 줄로 0002~0006을 보이면(먼저 넣은 것은 빠진다) 다음 줄로 간다. 적용하면 `적용함:` 줄이 같은 수만큼 나온다. `\d terms`의 칸 목록에 `changes | jsonb | not null | '[]'::jsonb`가 있고 `\d bans`, `\d blocked_accounts`, `\d stat_counts`, `\d visits`가 칸 목록을 보이면 된다. 정리를 한 번 돌려 로그에 오류가 없으면 새 정리 SQL이 0003의 함수와 0005의 표를 부를 수 있는 것이다. 0006은 한 회원의 겹치는 세션을 지운 뒤 `UNIQUE`를 건다. 0002~0006은 작업 계정이 임시 PostgreSQL 16에서 0001 다음에 적용해 시험했다(`tests/online/`) (2026-12-28).

백업 스크립트나 정리 SQL을 고쳤을 때는 3만 다시 한다. 정리 SQL이 새 마이그레이션에 기대면 4까지 한다. systemd 파일을 고쳤으면 6의 `install`과 `daemon-reload`도 다시 한다. 백업 보관을 15일로 늘린 것은 3을 다시 해 넣었다 (2026-12-24).

**5. 백업 키.** 백업은 age 공개 키로 암호화하고, 푸는 개인 키는 PC에만 둔다. PC에 age를 깐다. Windows는 관리자가 아닌 보통 PowerShell에서 `winget install FiloSottile.age`로 깔고, `age`가 PATH에 잡히도록 PowerShell 창을 새로 연다. macOS는 `brew install age`다. 그다음 PC에서 키를 만든다.

```bash
age-keygen -pq=false -o aipygame-backup.key
```

`-pq=false`를 꼭 붙인다. age 1.4.0의 `age-keygen`은 기본으로 양자 내성 키(`age1pq1…`)를 만드는데, 서버의 age 1.1.1은 이 키를 읽지 못해 백업이 `age-plugin-pq not found`로 실패한다. 이 옵션이면 서버가 읽는 일반 키(`age1…`)가 나온다 (2026-12-24).

나오는 `Public key: age1…`의 `age1…`만 서버에 넣는다. 개인 키 파일은 PC 밖으로 내보내지 않는다. 잃으면 모든 백업을 풀 수 없으므로 PC 안의 다른 곳에도 사본을 둔다. 서버에서:

```bash
sudo install -d -o root -g root -m 755 /etc/aipygame
echo 'age1…' | sudo tee /etc/aipygame/backup-recipients.txt
sudo install -d -o postgres -g postgres -m 700 /var/backups/aipygame
```

**6. 백업과 정리 타이머.** 백업은 매일 4시(KST)에 `postgres`로, 정리는 4시 30분에 `aipygame`으로 돈다. 켜기 전에 한 번씩 돌려 본다.

```bash
sudo install -o root -g root -m 644 /opt/aipygame/deploy/systemd/aipygame-* /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl start aipygame-backup.service aipygame-cleanup.service
sudo journalctl -u aipygame-backup -u aipygame-cleanup -n 20 --no-pager
sudo ls -l /var/backups/aipygame
sudo systemctl enable --now aipygame-backup.timer aipygame-cleanup.timer
systemctl list-timers 'aipygame-*'
```

로그에 `backup ready: /var/backups/aipygame/aipygame-YYYYMMDD.dump.age`가 있고, 그 파일이 `postgres` 소유 `600`이면 된다. 백업 파일은 15일치만 남는다.

2와 4의 SQL, 정리 SQL, 백업 스크립트는 작업 계정이 임시 PostgreSQL 16(같은 판, `C.UTF-8`)에서 먼저 돌려 봤다 (2026-12-23). 사용자가 서버에서 1~6을 차례대로 돌렸다. 계정 `aipygame`(uid 996)이 생기고, 표 11개가 `aipygame` 계정의 `\dt`로 보였다. 첫 백업은 양자 내성 키 때문에 실패했고, 일반 키로 바꾼 뒤 백업과 정리가 모두 성공했으며 두 타이머가 켜졌다 (2026-12-24).

## API 서버 켜기

로그인과 기록의 API를 서버에 처음 설치한다. 모두 `ubuntu`가 위에서부터 한 번씩 돌리고, 한 단계가 실패하면 다음으로 가지 않는다. [DB 만들기](#db-만들기)를 마친 뒤에 한다. 정한 까닭은 [D166](ARCHITECTURE.md)에 있다. 비밀값 넷(`google`, `github`, `discord`, `cookie-key`)은 사람이 `/etc/aipygame/secrets/`(root, 폴더 700, 파일 600, 끝에 줄바꿈 없음)에 넣어 두었다. 아래 명령은 그 값을 화면에 내지 않는다.

**1. 서버 파일 넣기.** main의 API 코드, 게임 규칙 코드, 메모리 파일, 판 번호, systemd 파일을 `/opt/aipygame/`에 넣는다. 옛 코드가 남지 않게 코드 폴더를 먼저 지운다. `game`은 지금의 `python` 폴더가 예전에 쓰던 이름이라 함께 지운다. 가상환경(`venv/`)은 지우지 않는다.

```bash
cd /
sudo rm -rf /opt/aipygame/online /opt/aipygame/python /opt/aipygame/game /opt/aipygame/memories
sudo -u claude git -C /home/claude/workspace/AI_PyGame -c tar.umask=022 archive main online python/aipygame memories VERSION deploy/aipygame-backup deploy/systemd | sudo tar -x -C /opt/aipygame --no-same-owner
sudo ls /opt/aipygame /opt/aipygame/online
```

**2. 패키지.** `/opt/aipygame/venv/`에 가상환경을 만들고 `online/requirements.txt`의 고정한 판만 깐다. 처음 한 번만 `venv`를 만든다. `requirements.txt`가 바뀌면 두 번째 줄만 다시 한다.

```bash
sudo python3 -m venv /opt/aipygame/venv
sudo /opt/aipygame/venv/bin/pip install --no-cache-dir -r /opt/aipygame/online/requirements.txt
sudo /opt/aipygame/venv/bin/pip check
```

**3. 클라이언트 ID.** 세 회사의 클라이언트 ID는 비밀이 아니고 `/etc/aipygame/api.env`에 둔다. `…` 자리에 각 회사 개발자 화면의 클라이언트 ID를 넣는다. 비밀값이 제자리에 있는지는 이름과 권한만 본다.

```bash
printf 'AIPYGAME_GOOGLE_CLIENT_ID=…\nAIPYGAME_GITHUB_CLIENT_ID=…\nAIPYGAME_DISCORD_CLIENT_ID=…\n' | sudo install -o root -g root -m 644 /dev/stdin /etc/aipygame/api.env
sudo ls -l /etc/aipygame/secrets
```

`cookie-key`가 root `-rw-------`로 보이면 된다. 우리 서버는 회사의 비밀값을 따로 보관하므로, `api.env`에 `AIPYGAME_LOGIN_HELPER=`(그 보관 장치의 유닉스 소켓 경로)를 한 줄 더하고 `secrets`에는 `cookie-key`만 둔다. 이 줄이 없으면 API가 회사에 직접 묻고, 그때는 `google`, `github`, `discord`도 같은 권한으로 두고 서비스 파일의 주석 처리한 `LoadCredential` 세 줄을 살린다([D217](ARCHITECTURE.md)).

**4. 첫 데이터.** 공식 메모리의 번호·버전·해시와 약관을 DB에 넣는다. 표의 주인인 `postgres`로 넣는다. 메모리는 배포할 때마다 다시 넣으면 새 버전만 더해진다.

```bash
sudo -u postgres /opt/aipygame/venv/bin/python /opt/aipygame/online/admin/seed.py memories
sudo -u postgres psql -X -d aipygame -c "INSERT INTO reserved_names (name_key) VALUES ('운영자'), ('관리자'), ('admin'), ('administrator'), ('unqbit') ON CONFLICT DO NOTHING"
```

약관은 공개 전의 시험이냐 공개냐에 따라 다르다. **시험**(로그인 시험을 하는 동안)에는 처리방침과 이용약관 초안을 오늘 날짜로 넣는다. 이용약관 초안은 `--draft`가 있어야 들어간다. 시험이 끝나면 9번으로 모두 지운다.

```bash
sudo -u postgres /opt/aipygame/venv/bin/python /opt/aipygame/online/admin/seed.py terms /opt/aipygame/online/terms/privacy.json "$(TZ=Asia/Seoul date +%F)"
sudo -u postgres /opt/aipygame/venv/bin/python /opt/aipygame/online/admin/seed.py terms /opt/aipygame/online/terms/terms.json "$(TZ=Asia/Seoul date +%F)" --draft
```

**공개**할 때는 사람이 확인한 이용약관(`"draft": false`)과 처리방침을 정한 시행일로 넣는다. 누군가 동의한 판은 고치거나 지울 수 없다.

**5. 서비스 켜기.** 소켓은 nginx(`www-data`)만 읽고 쓸 수 있다. 소켓을 켜면 첫 요청에 API가 뜬다.

```bash
sudo install -o root -g root -m 644 /opt/aipygame/deploy/systemd/aipygame-api.* /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now aipygame-api.socket
sudo -u www-data curl -s --unix-socket /run/aipygame-api.sock http://localhost/api/terms; echo
sudo systemctl status aipygame-api.service --no-pager
sudo journalctl -u aipygame-api -n 20 --no-pager
```

`{"terms":[…]}`가 나오면 된다. `missing settings: …`가 로그에 있으면 그 이름의 비밀값이나 클라이언트 ID가 빠진 것이다(값은 찍히지 않는다). `api.env`를 바꾼 뒤에는 `sudo systemctl restart aipygame-api.service`로 다시 켠다. 이 소켓이 생긴 뒤로는 새 판의 서버 파일 넣기, 메모리 넣기, 다시 켜기를 `aipygame-publish`가 한다([D174](ARCHITECTURE.md)).

**6. nginx `/api/`.** `deploy/nginx-aipygame-public.conf`에 IP마다 횟수 제한(`limit_req_zone` 두 줄, 파일 맨 위)과 `location /api/`, `location = /api/signup`을 더했다. 지금 설정을 `/root`에 남기고 넣는다. 넣기 전에 바뀐 곳을 본다.

```bash
sudo -u claude git -C /home/claude/workspace/AI_PyGame show main:deploy/nginx-aipygame-public.conf | diff /etc/nginx/sites-available/aipygame-public -
sudo cp -a /etc/nginx/sites-available/aipygame-public /root/aipygame-public.before-api
sudo -u claude git -C /home/claude/workspace/AI_PyGame show main:deploy/nginx-aipygame-public.conf | sudo install -o root -g root -m 644 /dev/stdin /etc/nginx/sites-available/aipygame-public
sudo nginx -t && sudo systemctl reload nginx
```

`nginx -t`가 실패하거나 사이트가 이상하면 되돌린다.

```bash
sudo cp -a /root/aipygame-public.before-api /etc/nginx/sites-available/aipygame-public
sudo nginx -t && sudo systemctl reload nginx
```

**7. 확인.** 밖에서 API가 보이고, 다른 곳에서 온 쓰기를 막고, 게임 페이지는 그대로인지 본다.

```bash
curl -s https://explain.unqbit.com/api/terms; echo
curl -s https://explain.unqbit.com/api/notices; echo
curl -s -X POST https://explain.unqbit.com/api/logout; echo
curl -sI https://explain.unqbit.com/api/terms | grep -iE '^(HTTP|cache-control|x-frame)'
curl -sI https://explain.unqbit.com/ | grep -iE '^(HTTP|cache-control)'
```

차례로 약관 목록, `{"notices":[]}`, `{"error":"bad_origin"}`, `200`과 `no-store`와 `DENY`, 게임 페이지의 `200`과 `no-cache`가 나오면 된다. 작업 계정에게 알리면 공개 주소의 브라우저 검사를 다시 돌린다.

**8. 세 회사 로그인 시험.** 브라우저에서 아래 주소를 하나씩 열어 그 회사로 로그인한다. 로그인 판 페이지를 아직 올리지 않았으면 돌아온 페이지가 404여도 된다. 주소창이 `…/welcome.html`(처음 온 사람)이면 그 회사와의 로그인이 된 것이고, `…/login.html?error=login`이면 안 된 것이다.

- `https://explain.unqbit.com/api/auth/google`
- `https://explain.unqbit.com/api/auth/github`
- `https://explain.unqbit.com/api/auth/discord`

`error=login`이면 `sudo journalctl -u aipygame-api -n 50 --no-pager`와 그 회사 개발자 화면의 돌아오는 주소(`https://explain.unqbit.com/api/auth/<회사>/callback`), 클라이언트 ID를 본다. 가입부터 기록, 순위까지의 시험은 로그인 판 페이지를 올린 뒤에 한다.

**9. 시험 데이터 지우기.** 공개 전에, 시험으로 만든 회원·기록·약관 동의·약관 판을 모두 지운다. **공개한 뒤에는 절대 돌리지 않는다.** 회원 번호는 되돌리지 않으므로 다음 회원은 이어지는 번호를 받는다.

```bash
sudo -u postgres psql -X -d aipygame -v ON_ERROR_STOP=1 --single-transaction -c "DELETE FROM records" -c "DELETE FROM agreements" -c "DELETE FROM members" -c "DELETE FROM terms"
```

API 코드는 작업 계정이 임시 PostgreSQL 16과 가짜 로그인 회사로 시험했고(`tests/online/`, 31개 통과), 실제 uvicorn을 소켓 활성화로 띄워 약관 목록, 로그인 시작의 302와 쿠키, `bad_origin`을 확인했다. nginx 설정은 임시 폴더에서 `nginx -t`로 문법만 확인했다 (2026-12-25).

## 운영자가 하는 일

부정한 기록 숨기기와 이의, 영구 정지, 닉네임 바꾸기 요구, 만 14세 미만 계정 지우기, 로그아웃시키기다. 하는 일과 까닭은 [ONLINE의 운영자가 하는 일](ONLINE.md#운영자가-하는-일)에 있다. 모두 `ubuntu`가 PC에서 터널로 서버에 들어가 돌린다. 명령마다 무엇을 바꿀지 먼저 보이고 `y`를 적어야 바꾼다. 다른 답이면 아무것도 바꾸지 않는다.

```bash
cd /
M="sudo -u postgres /opt/aipygame/venv/bin/python /opt/aipygame/online/admin/moderate.py"
$M show 메모리왕                       # 회원, 영구 정지, 기록 번호와 문의 번호를 본다
$M find 7                              # 문의에 적힌 문의 번호 7이 무엇인지 본다
$M hide 12 "다른 사람의 로직을 그대로 냈어요"   # 12는 기록 번호
$M appeal 7                            # 숨긴 기록에 이의를 받으면 먼저 적는다
$M accept 7                            # 받아들여 되돌린다
$M reject 7                            # 받아들이지 않아 기록을 지운다
$M ban 메모리왕 "부정한 기록을 되풀이했어요"   # 그 소셜 계정의 다시 가입도 막는다
$M bans                                # 영구 정지와 막은 소셜 계정을 문의 번호마다 본다
$M unban 8                             # 문의 번호 8의 정지와 다시 가입 막기를 푼다(탈퇴한 뒤에도)
$M rename 메모리왕 "다른 사람을 흉내 낸 이름이에요"
$M child 메모리왕                       # 만 14세 미만으로 확인한 계정과 그 게임 기록을 바로 지운다
$M logout 메모리왕                      # 한 사람을 로그아웃시킨다
$M logout-all                          # 모두 로그아웃시킨다
$M recheck                             # 지금 판의 기록을 모두 다시 검사한다
$M recheck 4                           # 메모리 04의 기록만 다시 검사한다
```

회원은 닉네임 대신 `#12`처럼 번호로도 고른다. 까닭은 본인에게 그대로 보이니 개인정보를 적지 않는다. 문의는 지금 GitHub 이슈로 오고, 본인은 닉네임 대신 화면에 보인 문의 번호를 적는다([D190](ARCHITECTURE.md)). 숨긴 기록의 이의는 숨긴 날부터 30일까지 받고, 지난 것은 `appeal`이 받지 않는다. 기한이 지났고 이의가 없는 숨긴 기록은 하루 한 번 정리가 지운다. 영구 정지에는 기한이 없다. 문의가 오면 다시 보고 `unban`하거나 그대로 둔다([D191](ARCHITECTURE.md)). `recheck`는 통과하지 못한 기록을 보이고, `y`면 그 기록들을 숨긴다(까닭은 `다시 검사에서 통과하지 못했다`). 지금 판의 메모리가 아니거나 그 뒤로 메모리 파일이 바뀐 기록은 건너뛰고 수만 보인다([D185](ARCHITECTURE.md)). 서버에서는 아직 돌리지 않았고, 임시 DB에서 API 시험으로 확인했다 (2026-12-25).

운영 숫자(요청과 오류, 응답 시간, 막은 요청, 로그인 실패, 가입하다 그만둔 수, 탈퇴, 운영자의 일, DB 크기)는 API로 내보내지 않고 이 명령으로만 본다. 뒤의 수는 며칠을 볼지(오늘 포함, 기본 7)다.

```bash
sudo -u postgres /opt/aipygame/venv/bin/python /opt/aipygame/online/admin/report.py 30
```

## 로그인 판 공개하기

로그인과 기록을 공개하는 차례다. 위에서부터 하고, 한 단계가 끝나지 않으면 다음으로 가지 않는다. 작업 계정이 할 일은 사람이 알리면 한다.

1. **약관 확인 — 사람.** `online/terms/terms.json`의 `content`(아홉 조항)를 읽고 고칠 곳을 작업 계정에 알린다. `off`(꺼 둔 유료 조항)는 DB에 들어가지 않으니 읽지 않아도 된다([D168](ARCHITECTURE.md)).
2. **확정본 준비 — 작업 계정.** 고친 약관을 `"draft": false`로 바꿔 main에 합치고, 공개 판(`~/aipygame-ready/`)과 로그인 판(`~/aipygame-ready-login/`)을 **같은 커밋**에서 준비한다. API는 `/opt/aipygame/VERSION`과 페이지의 판이 같아야 기록을 받는다.
3. **API 설치 — `ubuntu`.** 아직 하지 않았으면 [DB 만들기](#db-만들기)의 0002~0006 넣기를 먼저 한다. 그다음 [API 서버 켜기](#api-서버-켜기)의 1~7번을 한다. 4번의 약관은 **공개** 쪽으로, 시행일은 오늘(`"$(TZ=Asia/Seoul date +%F)"`)이나 정한 날로 넣는다.
4. **로그인 판 올리기 — `ubuntu`.** 준비한 로그인 판을 배포 준비 폴더로 옮기고 배포한다. 바뀌는 파일에 `login.html`, `welcome.html`, `terms.html`, `privacy.html`, `login.js` 들이 `새로`로 보여야 한다. 로그인 판의 `.commit`도 함께 옮겨져, 배포 명령이 그 커밋으로 API의 파일과 메모리를 한 번 더 맞추고 다시 켠다([D174](ARCHITECTURE.md)).

```bash
sudo -u claude rsync -a --delete /home/claude/aipygame-ready-login/ /home/claude/aipygame-ready/
aipygame-publish
```

5. **시험 — 사람.** 세 회사로 한 번씩 로그인해 가입하고(닉네임은 시험용), 메모리 하나를 클리어해 로직 아래에 `기록을 남겼어요`가 뜨는지, 다시 열면 그 로직이 들어 있는지, 마이페이지와 시작 화면의 통계에 그 기록이 더해졌는지 본다. 마이페이지에서 닉네임 바꾸기는 가입하고 24시간 뒤에야 된다. 하나는 탈퇴한 뒤 다시 로그인해 `탈퇴 취소`를 눌러 본다. 이 동안 사이트는 이미 공개 상태라 다른 사람도 가입할 수 있다. 짧게 끝낸다.
6. **공개 검사 — 작업 계정.** 공개 주소에 로그인 판 검사를 돌린다. 지금 검사는 가짜 API를 쓰므로, 진짜 서버에서는 화면이 뜨고 밖으로 가는 요청이 없는지를 본다.
7. **시험 데이터 지우기 — `ubuntu`.** [API 서버 켜기](#api-서버-켜기)의 9번을 돌리면 약관 판도 지워지므로, 4번의 공개 약관 두 줄을 다시 넣는다. 이 뒤로 9번은 다시 돌리지 않는다.

**되돌리기 — `ubuntu`.** 로그인 판을 내리려면 [개발 서버에 배포](#개발-서버에-배포)의 되돌리기로 바로 전 사이트(공개 판)로 돌린다. API는 그대로 두어도 페이지가 부르지 않는다. 끄려면 `sudo systemctl disable --now aipygame-api.socket aipygame-api.service`다.

## nginx 설정

개발 서버의 관리 계정. 작업 계정은 하지 않고, 바꿀 일이 생기면 바뀐 `deploy/*.conf`와 아래 명령을 정리해 요청한다. 이 저장소의 nginx 사이트는 `deploy/nginx-aipygame-public.conf` 하나다. 443은 `explain.unqbit.com`만 받고, IP와 `unqbit.com`, `www.unqbit.com`은 서버 운영 쪽 nginx 파일이 새 주소로 넘긴다([D115](ARCHITECTURE.md)). 공개 사이트(80 → 443)로 `/var/www/aipygame/`을 내준다. `gzip_*` 줄은 wasm과 엔진의 JavaScript까지 압축한다. 공개 주소에 적용돼 있다 (2026-12-17). 메모리 페이지가 받는 13.6MB는 같은 4단계 gzip으로 약 6.5MB다 (2026-12-26). 캐시 규칙은 둘이다([D101](ARCHITECTURE.md)). `/cdn/` 아래의 런타임은 `public, max-age=31536000, immutable`이라 브라우저가 1년 동안 다시 묻지 않고 쓴다. 나머지(페이지, 페이지 스크립트, `board.json`과 `memories/`, `python.tar.gz`, `manifest.json`, 아이콘, 오류 응답)는 `no-cache`라 쓸 때마다 바뀌었는지 묻고, 안 바뀌었으면 304로 끝난다. `location /cdn/` 안에는 보안 헤더를 다시 적는다. nginx는 location에 `add_header`가 하나라도 있으면 server 단의 것을 물려받지 않는다. `/cdn/`의 `Cache-Control`에는 `always`를 붙이지 않아 404가 1년 동안 남지 않는다. 저장소 파일은 서버에 깔린 설정과 같고, 공개 주소에서 두 규칙과 보안 헤더가 나오는 것을 확인했다 (2026-12-18).

바꿀 때는 넣을 파일을 읽어 보고, 지금 설정을 `/root`에 남긴 뒤 넣는다.

```bash
cat deploy/nginx-aipygame-public.conf
```

```bash
sudo cp -a /etc/nginx/sites-available/aipygame-public /root/aipygame-public.before-change
```

```bash
sudo install -o root -g root -m 644 deploy/nginx-aipygame-public.conf /etc/nginx/sites-available/aipygame-public
```

```bash
sudo ln -sf /etc/nginx/sites-available/aipygame-public /etc/nginx/sites-enabled/aipygame-public
```

Ubuntu nginx의 `default` 사이트는 지워 둔다.

공개 주소로 들어오는 길은 두 겹이 모두 열려 있어야 한다. Oracle Cloud 콘솔의 서브넷 Default Security List에 TCP 80·443 수신 규칙(`0.0.0.0/0`)이 있고, 서버의 iptables에도 같은 두 포트가 열려 있다. iptables는 `sudo netfilter-persistent save`로 저장해 재부팅 뒤에도 남는다.

```bash
sudo nginx -t && sudo systemctl reload nginx
```

`nginx -t`가 실패하면 reload하지 말고 남긴 설정을 다시 넣는다. 넣은 뒤에는 헤더를 본다. `/cdn/`은 `immutable`, 나머지는 `no-cache`가 나오고 모든 응답에 보안 헤더가 있어야 한다.

```bash
for p in / /memory.html /memory.js /board.json /memories/00.json /python.tar.gz /manifest.json /cdn/pyodide-0.29.5/pyodide.js /nope; do echo "== $p"; curl -sI "https://explain.unqbit.com$p" | grep -iE '^(HTTP|cache-control|x-content-type|cross-origin)'; done
```

## 브라우저 검사

어디서든. CI도 같은 검사를 돌리지만 로그인 판의 `check_login.py`는 개발 서버의 `check_all.sh`에서만 돈다([D215](ARCHITECTURE.md)). AI는 가짜 응답이라 키가 필요 없다. 실제 키로 하는 시험은 사용자가 한다([D22](ARCHITECTURE.md)). 처음 한 번은 Playwright와 Chromium을 설치한다. 브라우저는 계정 홈의 `~/.cache/ms-playwright/`에 받아져 sudo가 필요 없다. Ubuntu에서 Chromium이 쓰는 시스템 라이브러리가 없으면 관리 계정이 `sudo .venv/bin/playwright install-deps chromium-headless-shell`을 한다. 개발 서버에는 이미 있어 작업 계정에서 검사가 통과한다 (2026-12-12).

```bash
.venv/bin/pip install -r requirements-check.txt
```

```bash
.venv/bin/python -m playwright install chromium-headless-shell
```

배포하기 전의 `dist/`는 로컬 서버로 띄워 검사한다. 검사가 끝나면 띄운 서버를 끈다.

```bash
.venv/bin/python -m http.server 8090 --bind 127.0.0.1 --directory dist
```

```bash
.venv/bin/python checks/check_web.py http://127.0.0.1:8090/ check_web.png
```

`check_web.py`는 화면별 검사를 모두 돌린다. 한 화면만 볼 때는 그 파일(`web_pages.py`, `web_memory.py`, `web_keys.py`, `web_play.py`, `web_ai.py`, `web_phone.py`)을 같은 주소로 돌린다.

```bash
.venv/bin/python checks/web_phone.py http://127.0.0.1:8090/
```

다른 브라우저 엔진에서 Python이 켜지고 메모리를 푸는지는 `check_engine.py`로 본다. 두 번째 인자는 `chromium`, `webkit`, `firefox` 가운데 하나이고 그 브라우저를 먼저 설치해야 한다. CI는 WebKit으로 돌린다. 개발 서버에서는 WebKit의 시스템 라이브러리가 없어 Chromium만 돈다 (2026-12-26).

```bash
.venv/bin/python checks/check_engine.py http://127.0.0.1:8090/ chromium
```

[게임 직접 만들어보기](MAKE.md)는 `check_make.py`로 본다. 빌드한 `dist/`를 웹 화면으로 쓰고, 단계 파일마다 `make/start.py`를 켜서 확인한다. 서버를 따로 띄우지 않는다. 폴더를 주면 단계마다의 화면 그림(1280×800, 2배)을 그 폴더에 남긴다. MAKE의 그림은 이것으로 찍는다.

```bash
.venv/bin/python checks/check_make.py
.venv/bin/python checks/check_make.py .cache/make-shots
```

로그인 화면을 바꿨으면 [로그인 판](#웹-빌드)도 띄워 검사한다. 두 번째 인자를 주면 화면마다 PNG를 그 폴더에 남긴다.

```bash
.venv/bin/python -m http.server 8091 --bind 127.0.0.1 --directory dist-login
```

```bash
.venv/bin/python checks/check_login.py http://127.0.0.1:8091/ .cache/login-shots
```

배포한 뒤에는 공개 주소 `https://explain.unqbit.com/`을 같은 방법으로 검사한다. 작업 계정에서 두 방법 모두 통과한다 (2026-12-19). 모두 통과하면 `ok`, 아니면 `FAIL`과 까닭을 찍고 종료 코드 1로 끝난다. 두 번째 인자를 주면 마지막 화면을 PNG로 남긴다. `check_web.py`는 GitHub Actions 안에서는 `FAIL` 줄을 GitHub 주석(`::error::`)으로도 찍어, 로그인하지 않아도 그 실행의 화면에서 까닭이 보인다. 예외로 멈추면 멈춘 곳의 함수와 줄 번호를 함께 적는다. 키처럼 보이는 글(`sk-`로 시작하는 것, `Bearer` 뒤의 값)은 `FAIL` 줄과 주석 모두에서 가린다([D201](ARCHITECTURE.md#결정-기록)).

## HTTPS 인증서

개발 서버의 관리 계정. `/var/www/acme`도 관리 계정이 쥔다. 게임 주소의 인증서는 Let's Encrypt의 도메인 인증서 하나로 `unqbit.com`, `www.unqbit.com`, `explain.unqbit.com` 셋을 담고, 이름은 `unqbit.com`이다([D115](ARCHITECTURE.md)). 기본 프로필(약 90일)이고 키는 ecdsa다. certbot은 snap으로 설치했고(`sudo snap install --classic certbot`), 하루 두 번 도는 `snap.certbot.renew.timer`가 만료가 가까우면 갱신한 뒤 nginx를 다시 읽힌다. 처음 받을 때 쓴 명령은 아래다. 이메일은 등록하지 않았다. 지금 인증서는 2027-03-19까지다 (2026-12-19).

```bash
sudo certbot certonly --non-interactive --agree-tos --register-unsafely-without-email --webroot --webroot-path /var/www/acme --key-type ecdsa --cert-name unqbit.com -d unqbit.com -d www.unqbit.com -d explain.unqbit.com --deploy-hook "systemctl reload nginx"
```

갱신이 되는지는 아래로 확인한다. `--non-interactive`가 없으면 입력을 기다리며 멈춘다.

```bash
sudo certbot renew --dry-run --non-interactive --cert-name unqbit.com
```

`all simulated renewals succeeded`가 나오면 된다. 서버의 IP 주소 인증서는 IP로 오는 접속을 새 주소로 넘기는 데 계속 쓰고, 서버 운영 쪽에서 다룬다.

## 흐름 그림 문법 검사

개발 서버. 검사기는 저장소 밖 `~/.local/share/mermaid-check/`에 둔다(mermaid, jsdom). 저장소에는 JS를 두지 않는다. 작업 계정에는 아직 설치하지 않았다 (2026-12-12).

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
