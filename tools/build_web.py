"""게임의 웹 판을 dist/에 만든다.

순서: 메모리 파일을 모두 검사하고, 페이지마다 하나씩 web/src/의 시작 파일을 esbuild로 묶고,
판을 고정한 pygbag 런타임을 확인하고, web/template.html로 game/을 pygbag으로 꾸린다.
그다음 페이지와 페이지가 불러오는 것을 모두 dist/에 모아, 정적 웹 서버 하나로 다 내줄
수 있게 한다.

    python tools/build_web.py
    python tools/build_web.py --login

--login은 로그인 화면까지 넣은 판을 dist-login/에 만든다. API 서버(/api/)가 있어야 도는 판이다.
dist/에는 로그인 페이지도, 그 스크립트도, 그리로 가는 링크도 들어가지 않는다.

페이지는 넷이고, 로그인 판에는 다섯이 더 있다. 엔진(Python)을 싣는 것은
메모리 페이지(memory.html) 하나다.
"""

import base64
import hashlib
import json
import re
import shutil
import subprocess  # noqa: S404 - 정해진 빌드 명령만 돌린다
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "game"))

from aipygame import anthropic_chat  # noqa: E402 - 위의 경로를 더한 뒤에 읽는다
from aipygame.cpu import is_ready  # noqa: E402
from aipygame.memories import load_memories, memory_files, page_memories, read_json  # noqa: E402
from aipygame.starts import page_tests  # noqa: E402

WEB = ROOT / "web"
LOGIN = "--login" in sys.argv
DIST = ROOT / ("dist-login" if LOGIN else "dist")
CDN_DIR = "cdn/"
PYGBAG_CDN = CDN_DIR + "0.9.3/"

# 페이지마다 묶을 시작 파일. 공개 판의 첫 페이지는 스크립트가 없다.
ENTRIES = ["memory.js", "board.js", "settings.js"]
LOGIN_PAGES = ["login.html", "welcome.html", "terms.html", "privacy.html", "mypage.html"]
if LOGIN:
    ENTRIES += [
        "start.js",
        "login.js",
        "welcome.js",
        "terms.js",
        "account-settings.js",
        "mypage.js",
    ]

# AI 제공사의 명단. 메모리 페이지는 여기 적힌 곳(connect)에만 연결할 수 있다. 페이지도 같은
# 파일로 보내므로, 새 제공사는 web/providers.json에만 더한다.
PROVIDERS = json.loads((WEB / "providers.json").read_text(encoding="utf-8"))
AI_HOSTS = [host for provider in PROVIDERS.values() for host in provider["connect"]]


def script_hashes(html: str) -> list[str]:
    """페이지 안에 적힌 스크립트의 해시. 이것만 실행을 허락한다."""
    hashes = []
    for attrs, body in re.findall(r"<script([^>]*)>(.*?)</script>", html, flags=re.S):
        if "src=" in attrs or not body.strip():
            continue
        digest = base64.b64encode(hashlib.sha256(body.encode()).digest()).decode()
        hashes.append(f"'sha256-{digest}'")
    return hashes


def engine_policy(html: str, connect: str) -> str:
    """엔진을 싣는 페이지의 CSP. Python 런타임은 pygame 같은 컴파일된 모듈을 이으려면
    eval이 필요하므로 'unsafe-eval'을 뺄 수 없다."""
    return "; ".join(
        [
            "default-src 'none'",
            "script-src 'self' 'unsafe-eval' 'wasm-unsafe-eval' " + " ".join(script_hashes(html)),
            "connect-src " + connect,
            "style-src 'self' 'unsafe-inline'",
            "img-src 'self' data: blob:",
            "manifest-src 'self'",
            "media-src 'self' data: blob:",
            "font-src 'self' data:",
            "worker-src 'self' blob:",
            "base-uri 'none'",
            "form-action 'none'",
            "object-src 'none'",
        ]
    )


def plain_policy(scripts: str, connect: str) -> str:
    """엔진이 없는 페이지의 CSP. eval도, 페이지 안의 스크립트도 허락하지 않는다."""
    return "; ".join(
        [
            "default-src 'none'",
            "script-src " + scripts,
            "connect-src " + connect,
            "style-src 'self'",
            "img-src 'self' data:",
            "font-src 'self'",
            "manifest-src 'self'",
            "base-uri 'none'",
            "form-action 'none'",
            "object-src 'none'",
        ]
    )


def with_policy(html: str, policy: str) -> str:
    meta = f'<meta http-equiv="Content-Security-Policy" content="{policy}">'
    if "<!--CSP-->" not in html:
        raise ValueError("page has no <!--CSP--> place")
    return html.replace("<!--CSP-->", meta)


def with_screen(html: str) -> str:
    """메모리 화면 부분(web/parts/screen.html)을 <!--SCREEN--> 자리에 넣는다."""
    if "<!--SCREEN-->" not in html:
        raise ValueError("page has no <!--SCREEN--> place")
    return html.replace("<!--SCREEN-->", (WEB / "parts" / "screen.html").read_text())


def with_login(html: str) -> str:
    """<!--LOGIN-->과 <!--/LOGIN--> 사이는 로그인 판에만, <!--PUBLIC-->과 <!--/PUBLIC--> 사이는
    공개 판에만 남긴다."""
    gone = "PUBLIC" if LOGIN else "LOGIN"
    return re.sub(rf"\s*<!--{gone}-->.*?<!--/{gone}-->", "", html, flags=re.S)


def run(*cmd: str, cwd: Path = ROOT) -> None:
    print("+", " ".join(cmd))
    subprocess.run(cmd, cwd=cwd, check=True)  # noqa: S603 - 정해진 인자 목록


def bundle() -> None:
    """페이지마다 시작 파일 하나를 SDK와 함께 묶는다. 모델 목록은 Python에서 가져온다.
    LOGIN_EDITION이 false인 판에서는 서버에 묻는 코드가 묶음에서 빠진다."""
    esbuild = WEB / "node_modules" / ".bin" / "esbuild"
    models = json.dumps({anthropic_chat.PROVIDER: anthropic_chat.MODELS})
    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    shutil.rmtree(WEB / "dist", ignore_errors=True)
    run(
        str(esbuild),
        *[f"src/{name}" for name in ENTRIES],
        "--bundle",
        "--format=esm",
        "--minify",
        "--target=es2022",
        "--outdir=dist",
        "--define:AI_MODELS=" + models,
        "--define:LOGIN_EDITION=" + json.dumps(LOGIN),
        "--define:GAME_VERSION=" + json.dumps(version),
        cwd=WEB,
    )


def write_memories() -> None:
    """메모리 목록(board.json: 번호, id, 이름, 열림)과, 플레이할 수 있는 메모리의 파일
    (memories/NN.json)을 쓴다.
    메모리 파일의 테스트는 검증에 쓸 시작값 여러 벌로 늘린다. 저장소 파일의 해시를 함께 적어
    기록을 낼 때 서버가 같은 파일인지 본다."""
    (DIST / "memories").mkdir()
    memories = []
    for memory, raw, path in zip(load_memories(), page_memories(), memory_files(), strict=True):
        number = f"{memory['number']:02X}"
        ready = is_ready(memory)
        memories.append(
            {"number": number, "id": memory["id"], "title": memory["title"], "open": ready}
        )
        if ready:
            raw["tests"] = page_tests(memory, read_json(path))
            raw["hash"] = "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()
            text = json.dumps(raw, ensure_ascii=False, indent=1)
            (DIST / "memories" / f"{number}.json").write_text(text + "\n")
    (DIST / "board.json").write_text(json.dumps(memories, ensure_ascii=False, indent=1) + "\n")


def write_pages(build: Path) -> None:
    game = with_login(with_screen((build / "index.html").read_text()))
    memory_connect = "'self' " + " ".join(AI_HOSTS)
    (DIST / "memory.html").write_text(with_policy(game, engine_policy(game, memory_connect)))

    policies = {
        "index.html": plain_policy("'none'", "'none'"),
        "settings.html": plain_policy("'self'", "'none'"),
        "board.html": plain_policy("'self'", "'self'"),
    }
    if LOGIN:
        # 로그인 판의 페이지는 우리 서버의 /api/에 묻는다.
        policies["settings.html"] = plain_policy("'self'", "'self'")
        # 로그인 판의 첫 페이지는 로그인했는지와 전체 통계를 묻는다.
        policies["index.html"] = plain_policy("'self'", "'self'")
        policies |= {name: plain_policy("'self'", "'self'") for name in LOGIN_PAGES}
    for name, policy in policies.items():
        html = with_login((WEB / "pages" / name).read_text())
        if "<!--SCREEN-->" in html:
            html = with_screen(html)
        (DIST / name).write_text(with_policy(html, policy))


def main() -> int:
    run(sys.executable, "-m", "pytest", "-q", "tests/test_memories.py")
    if not (WEB / "node_modules" / ".bin" / "esbuild").exists():
        print("run 'npm ci --prefix web' first to install esbuild and the SDK")
        return 1
    bundle()
    run(sys.executable, "tools/fetch_runtime.py")

    build = ROOT / "game" / "build" / "web"
    build.mkdir(parents=True, exist_ok=True)
    run(
        sys.executable,
        "-m",
        "pygbag",
        "--build",
        "--template",
        "web/template.html",
        "--cdn",
        PYGBAG_CDN,
        "--title",
        "Explain It to Me",
        "--icon",
        str(ROOT / "game" / "favicon.png"),
        "game",
    )

    shutil.rmtree(DIST, ignore_errors=True)
    DIST.mkdir()
    for name in ("game.tar.gz", "favicon.png"):
        shutil.copy2(build / name, DIST / name)
    write_pages(build)
    write_memories()
    for name in ENTRIES:
        shutil.copy2(WEB / "dist" / name, DIST / name)
    # 이름이 login으로 시작하는 CSS와 그림은 로그인 판에만 넣는다.
    skip = None if LOGIN else shutil.ignore_patterns("login*")
    for name in ("css", "fonts", "images"):
        shutil.copytree(WEB / name, DIST / name, ignore=skip)
    # 휴대폰이 게임을 홈 화면에 더할 때 필요한 파일이다.
    shutil.copy2(WEB / "manifest.json", DIST / "manifest.json")
    shutil.copytree(WEB / "icons", DIST / "icons")
    shutil.copytree(ROOT / ".cache" / "runtime", DIST / CDN_DIR)

    size = sum(f.stat().st_size for f in DIST.rglob("*") if f.is_file())
    print(f"{DIST.name}/ ready: {size / 1_000_000:.1f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
