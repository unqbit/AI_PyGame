"""게임의 웹 판을 dist/에 만든다.

순서: 맵 파일을 모두 검사하고, 페이지마다 하나씩 web/src/의 시작 파일을 esbuild로 묶고,
판을 고정한 pygbag 런타임을 확인하고, web/template.html로 game/을 pygbag으로 꾸린다.
그다음 페이지와 페이지가 불러오는 것을 모두 dist/에 모아, 정적 웹 서버 하나로 다 내줄
수 있게 한다.

    python tools/build_web.py

페이지는 다섯이다. 엔진(Python)을 싣는 것은 게임 페이지(play.html)와 주소 직접 입력
페이지(custom.html) 둘뿐이고, 둘은 body의 data-page와 CSP만 다르다.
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

from aipygame import ai_chat  # noqa: E402 - 위의 경로를 더한 뒤에 읽는다
from aipygame.memory_maps import load_maps, page_maps  # noqa: E402
from aipygame.memory_rules import is_ready  # noqa: E402

WEB = ROOT / "web"
DIST = ROOT / "dist"
CDN_DIR = "cdn/"
PYGBAG_CDN = CDN_DIR + "0.9.3/"

# 페이지마다 묶을 시작 파일. 첫 페이지는 스크립트가 없다.
ENTRIES = ["play.js", "stages.js", "settings.js"]

# AI 제공사에게 요청을 보낼 주소. CSP에 넣고 페이지도 같은 목록으로 보내므로, 새 제공사의
# 주소는 web/ai-hosts.json에만 더한다.
AI_HOSTS = list(json.loads((WEB / "ai-hosts.json").read_text()).values())

# 주소 직접 입력 페이지는 플레이어가 적은 주소로 보내야 하므로 넓게 연다.
CUSTOM_CONNECT = "'self' https: http://localhost:* http://127.0.0.1:*"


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
    """메모리 판 부분(web/parts/screen.html)을 <!--SCREEN--> 자리에 넣는다."""
    if "<!--SCREEN-->" not in html:
        raise ValueError("page has no <!--SCREEN--> place")
    return html.replace("<!--SCREEN-->", (WEB / "parts" / "screen.html").read_text())


def run(*cmd: str, cwd: Path = ROOT) -> None:
    print("+", " ".join(cmd))
    subprocess.run(cmd, cwd=cwd, check=True)  # noqa: S603 - 정해진 인자 목록


def bundle() -> None:
    """페이지마다 시작 파일 하나를 SDK와 함께 묶는다. 모델 목록은 Python에서 가져온다."""
    esbuild = WEB / "node_modules" / ".bin" / "esbuild"
    models = json.dumps({ai_chat.PROVIDER: ai_chat.MODELS})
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
        cwd=WEB,
    )


def write_maps() -> None:
    """단계 목록(stages.json)과, 플레이할 수 있는 맵만 단계마다 한 파일(maps/NN.json)로 쓴다."""
    (DIST / "maps").mkdir()
    stages = []
    for the_map, raw in zip(load_maps(), page_maps(), strict=True):
        number = f"{the_map['stage']:02X}"
        ready = is_ready(the_map)
        stages.append({"number": number, "title": the_map["title"], "open": ready})
        if ready:
            text = json.dumps(raw, ensure_ascii=False, indent=1)
            (DIST / "maps" / f"{number}.json").write_text(text + "\n")
    (DIST / "stages.json").write_text(json.dumps(stages, ensure_ascii=False, indent=1) + "\n")


def write_pages(build: Path) -> None:
    game = with_screen((build / "index.html").read_text())
    play_connect = "'self' " + " ".join(AI_HOSTS)
    (DIST / "play.html").write_text(with_policy(game, engine_policy(game, play_connect)))
    custom = game.replace('<body data-page="play">', '<body data-page="custom">')
    if custom == game:
        raise ValueError("game page has no data-page")
    (DIST / "custom.html").write_text(with_policy(custom, engine_policy(custom, CUSTOM_CONNECT)))

    policies = {
        "index.html": plain_policy("'none'", "'none'"),
        "settings.html": plain_policy("'self'", "'none'"),
        "stages.html": plain_policy("'self'", "'self'"),
    }
    for name, policy in policies.items():
        html = (WEB / "pages" / name).read_text()
        if "<!--SCREEN-->" in html:
            html = with_screen(html)
        (DIST / name).write_text(with_policy(html, policy))


def main() -> int:
    run(sys.executable, "-m", "pytest", "-q", "tests/test_maps.py")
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
    write_maps()
    for name in ENTRIES:
        shutil.copy2(WEB / "dist" / name, DIST / name)
    shutil.copytree(WEB / "css", DIST / "css")
    # 휴대폰이 게임을 홈 화면에 더할 때 필요한 파일이다.
    shutil.copy2(WEB / "manifest.json", DIST / "manifest.json")
    shutil.copytree(WEB / "icons", DIST / "icons")
    shutil.copytree(ROOT / ".cache" / "runtime", DIST / CDN_DIR)

    size = sum(f.stat().st_size for f in DIST.rglob("*") if f.is_file())
    print(f"dist/ ready: {size / 1_000_000:.1f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
