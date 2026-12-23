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

`.venv/`가 생기고 `aipygame`이 편집 가능 모드로 설치된다. Ubuntu에서 `venv` 모듈이 없다고 나오면 관리 계정이 `python3-venv` 패키지를 설치한다. 개발 서버의 작업 계정에서 이 두 줄로 설치되고 린트와 테스트가 통과한다 (2026-12-12).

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

## 웹 빌드

Node.js(npm)가 있는 기계. CI는 Node 24를 쓰고, 개발 서버에는 Ubuntu 패키지의 Node v18.19.1이 있다. 서버에서도 아래 빌드가 통과한다 (2026-12-12). 판을 맞출지는 [Q12](../QUESTIONS.md)에 있다. 처음 한 번은 SDK와 esbuild를 `web/node_modules/`에 설치한다.

```bash
npm ci --prefix web
```

```bash
.venv/bin/python tools/build_web.py
```

먼저 모든 메모리 파일을 검사하고([D92](ARCHITECTURE.md)), 틀린 파일이 있으면 빌드하지 않고 멈춘다. `dist/`에 페이지 넷과 시작 페이지를 뺀 세 페이지의 묶은 스크립트, CSS, 글꼴, 그림, 메모리 목록(`board.json`), 플레이할 수 있는 메모리(`memories/NN.json`), 엔진 묶음이 생긴다(약 24MB, 대부분 pygbag 런타임). esbuild는 `web/node_modules/.bin/esbuild`를 바로 부른다. 런타임은 처음에 `pygame-web.github.io`에서 받아 `.cache/runtime/`에 두고, `web/runtime.lock`의 해시와 다르면 `MISMATCH`를 찍고 멈춘다. pygbag을 올린 뒤에는 `tools/fetch_runtime.py --relock`으로 해시를 새로 적고, 바뀐 파일이 무엇인지 확인한다.

로그인 화면까지 넣은 판은 `dist-login/`에 따로 만든다. 공개하지 않는 판이라 준비 폴더에 복사하지 않는다([D135](ARCHITECTURE.md)).

```bash
.venv/bin/python tools/build_web.py --login
```

로고(`web/icons/icon.svg`)를 바꿨을 때만 PNG 아이콘 다섯 개를 다시 그린다([D89](ARCHITECTURE.md)). [브라우저 검사](#브라우저-검사)의 Playwright가 있어야 한다.

```bash
.venv/bin/python tools/draw_icons.py
```

## 내 컴퓨터에 띄우기

Python 3.12 이상과 Node.js가 있는 기계. 저장소는 공개라 키 없이 받는다.

```bash
git clone https://github.com/unqbit/AI_PyGame.git
```

받은 폴더에서 [개발 환경 만들기](#개발-환경-만들기)와 [웹 빌드](#웹-빌드)를 한 뒤 `dist/`를 띄운다.

```bash
.venv/bin/python -m http.server 8090 --bind 127.0.0.1 --directory dist
```

브라우저에서 `http://localhost:8090/`을 연다. AI 요청이 가는 길은 공개 사이트와 같다([D33](ARCHITECTURE.md)). 개발 서버에서는 이렇게 띄운 페이지로 브라우저 검사가 통과한다 (2026-12-17). 다른 컴퓨터에서는 해 보지 않았다.

## 개발 서버에 배포

준비는 작업 계정이, 배포는 관리 계정 `ubuntu`가 한다([D100](ARCHITECTURE.md)).

**1. 준비 — 작업 계정.** main에 합친 커밋에서 한다([D26](ARCHITECTURE.md)). [린트와 테스트](#린트와-테스트)를 통과시키고, [웹 빌드](#웹-빌드)로 `dist/`를 만들어 [브라우저 검사](#브라우저-검사)를 통과시킨 뒤 준비 폴더에 복사한다. 판 번호와 바뀌는 파일을 사용자에게 알린다.

```bash
rsync -a --delete --chmod=D755,F644 dist/ ~/aipygame-ready/
```

```bash
rsync -rcn --delete --itemize-changes ~/aipygame-ready/ /var/www/aipygame/
```

두 번째 줄은 무엇이 바뀌는지 보기만 한다. `dist/` 끝의 `/`를 빼면 폴더째 한 단계 아래로 들어가니 그대로 적는다.

**2. 배포 — `ubuntu`.** `sudo`를 앞에 붙이지 않는다. 바뀌는 파일을 `바뀜`, `새로`, `지움`, `권한`으로 보여 주고, `y`를 넣어야 올라간다. 바뀐 것이 없으면 `바뀐 파일이 없어요.`로 끝난다. 준비 폴더에 꼭 있어야 할 파일이 없으면 멈춘다.

```bash
aipygame-publish
```

같은 내용을 준비해 돌리면 `바뀐 파일이 없어요.`가 나온다 (2026-12-17). 목록, 거절, 올리기, 되돌리기는 임시 폴더에서 확인했고 (2026-12-17), 사용자가 0.6.23을 실제 사이트에 `y`로 올렸다 (2026-12-19).

**3. 공개 검사 — 작업 계정.** [브라우저 검사](#브라우저-검사)를 `https://explain.unqbit.com/`에 돌린다.

**되돌리기 — `ubuntu`.** 바로 전 사이트로 돌린다. 더 앞으로 가려면 그 main 커밋을 다시 빌드해 1번부터 한다.

```bash
rsync -rpc --delete --chmod=D755,F644 ~/aipygame-prev/ /var/www/aipygame/
```

**배포 명령 설치 — `ubuntu`.** `deploy/aipygame-publish`를 고쳤을 때만 한다. 배포 명령은 준비 폴더에 꼭 있어야 할 파일(페이지 넷, 페이지 스크립트 셋, `board.json`, `memories/00.json`, `css/base.css`, `manifest.json`, 엔진 묶음, 런타임)이 있는지 먼저 본다. 관리 계정은 작업 계정의 홈을 바로 읽지 못하므로, 작업 계정의 권한으로 읽어 넣는다. 넣기 전에 내용을 읽어 본다.

```bash
sudo -u claude cat /home/claude/workspace/AI_PyGame/deploy/aipygame-publish
```

```bash
sudo -u claude cat /home/claude/workspace/AI_PyGame/deploy/aipygame-publish | sudo install -o root -g root -m 755 /dev/stdin /usr/local/bin/aipygame-publish
```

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

**4. 표 만들기.** `--check`로 무엇을 적용할지 먼저 본다. 적용한 뒤 `aipygame` 계정으로 표 11개(게임용 10개와 `schema_versions`)가 보이면 peer 인증과 권한이 맞다.

```bash
sudo -u postgres python3 /opt/aipygame/online/migrate.py --check
sudo -u postgres python3 /opt/aipygame/online/migrate.py
sudo -u aipygame psql -X -d aipygame -c '\dt'
```

나중에 마이그레이션 파일이 늘면 3과 4만 다시 한다. 적용한 파일이 바뀌었으면 `migrate.py`는 아무것도 적용하지 않고 멈춘다.

백업 스크립트나 정리 SQL을 고쳤을 때는 3만 다시 한다. systemd 파일을 고쳤으면 6의 `install`과 `daemon-reload`도 다시 한다. 백업 보관을 15일로 늘린 것은 3을 다시 해 넣었다 (2026-12-24).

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

## nginx 설정

개발 서버의 관리 계정. 작업 계정은 하지 않고, 바꿀 일이 생기면 바뀐 `deploy/*.conf`와 아래 명령을 정리해 요청한다. 이 저장소의 nginx 사이트는 `deploy/nginx-aipygame-public.conf` 하나다. 443은 `explain.unqbit.com`만 받고, IP와 `unqbit.com`, `www.unqbit.com`은 서버 운영 쪽 nginx 파일이 새 주소로 넘긴다([D115](ARCHITECTURE.md)). 공개 사이트(80 → 443)로 `/var/www/aipygame/`을 내준다. `gzip_*` 줄은 wasm과 엔진 데이터까지 압축해, 처음 열 때 받는 양을 약 23MB에서 약 11MB로 줄인다. 공개 주소에 적용돼 있다 (2026-12-17). 캐시 규칙은 둘이다([D101](ARCHITECTURE.md)). `/cdn/` 아래의 런타임은 `public, max-age=31536000, immutable`이라 브라우저가 1년 동안 다시 묻지 않고 쓴다. 나머지(페이지, 페이지 스크립트, `board.json`과 `memories/`, `game.tar.gz`, `manifest.json`, 아이콘, 오류 응답)는 `no-cache`라 쓸 때마다 바뀌었는지 묻고, 안 바뀌었으면 304로 끝난다. `location /cdn/` 안에는 보안 헤더를 다시 적는다. nginx는 location에 `add_header`가 하나라도 있으면 server 단의 것을 물려받지 않는다. `/cdn/`의 `Cache-Control`에는 `always`를 붙이지 않아 404가 1년 동안 남지 않는다. 저장소 파일은 서버에 깔린 설정과 같고, 공개 주소에서 두 규칙과 보안 헤더가 나오는 것을 확인했다 (2026-12-18).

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
for p in / /memory.html /memory.js /board.json /memories/00.json /game.tar.gz /manifest.json /cdn/0.9.3/pythons.js /nope; do echo "== $p"; curl -sI "https://explain.unqbit.com$p" | grep -iE '^(HTTP|cache-control|x-content-type|cross-origin)'; done
```

## 브라우저 검사

어디서든. CI도 같은 검사를 돌린다. AI는 가짜 응답이라 키가 필요 없다. 실제 키로 하는 시험은 사용자가 한다([D22](ARCHITECTURE.md)). 처음 한 번은 Playwright와 Chromium을 설치한다. 브라우저는 계정 홈의 `~/.cache/ms-playwright/`에 받아져 sudo가 필요 없다. Ubuntu에서 Chromium이 쓰는 시스템 라이브러리가 없으면 관리 계정이 `sudo .venv/bin/playwright install-deps chromium-headless-shell`을 한다. 개발 서버에는 이미 있어 작업 계정에서 검사가 통과한다 (2026-12-12).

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
.venv/bin/python tools/check_web.py http://127.0.0.1:8090/ check_web.png
```

로그인 화면을 바꿨으면 [로그인 판](#웹-빌드)도 띄워 검사한다. 두 번째 인자를 주면 화면마다 PNG를 그 폴더에 남긴다.

```bash
.venv/bin/python -m http.server 8091 --bind 127.0.0.1 --directory dist-login
```

```bash
.venv/bin/python tools/check_login.py http://127.0.0.1:8091/ .cache/login-shots
```

배포한 뒤에는 공개 주소 `https://explain.unqbit.com/`을 같은 방법으로 검사한다. 작업 계정에서 두 방법 모두 통과한다 (2026-12-19). 모두 통과하면 `ok`, 아니면 `FAIL`과 까닭을 찍고 종료 코드 1로 끝난다. 두 번째 인자를 주면 마지막 화면을 PNG로 남긴다.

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
