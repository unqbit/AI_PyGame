"""게임의 웹 판을 dist/에 만든다.

순서: 맵 파일을 모두 검사하고, web/src/bridge.js를 esbuild로 묶고, 판을 고정한
pygbag 런타임을 확인하고, web/template.html로 game/을 pygbag으로 꾸린다. 그다음
페이지가 불러오는 것을 모두 dist/에 모아, 정적 웹 서버 하나로 다 내줄 수 있게 한다.

    python tools/build_web.py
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
DIST = ROOT / "dist"
CDN_DIR = "cdn/"
PYGBAG_CDN = CDN_DIR + "0.9.3/"

# 페이지가 어디서 불러오고 어디에 연결할 수 있는지 정한다(CSP). 스크립트는 이 사이트에서만
# 온다(index.html 안의 스크립트는 해시로 허락한다). 네트워크 요청은 이 사이트(게임 파일)와
# AI 제공자에게만 간다. Python 런타임은 pygame 같은 컴파일된 모듈을 이으려면 eval이
# 필요하므로 'unsafe-eval'을 뺄 수 없다. 페이지도 같은 목록으로 보내므로, 새 제공자의
# 주소는 web/ai-hosts.json에만 더한다.
AI_HOSTS = list(json.loads((ROOT / "web" / "ai-hosts.json").read_text()).values())


def content_security_policy(html: str) -> str:
    hashes = []
    for attrs, body in re.findall(r"<script([^>]*)>(.*?)</script>", html, flags=re.S):
        if "src=" in attrs or not body.strip():
            continue
        digest = base64.b64encode(hashlib.sha256(body.encode()).digest()).decode()
        hashes.append(f"'sha256-{digest}'")
    return "; ".join(
        [
            "default-src 'none'",
            "script-src 'self' 'unsafe-eval' 'wasm-unsafe-eval' " + " ".join(hashes),
            "connect-src 'self' " + " ".join(AI_HOSTS),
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


def run(*cmd: str, cwd: Path = ROOT) -> None:
    print("+", " ".join(cmd))
    subprocess.run(cmd, cwd=cwd, check=True)  # noqa: S603 - 정해진 인자 목록


def main() -> int:
    run(sys.executable, "-m", "pytest", "-q", "tests/test_maps.py")
    npm = shutil.which("npm")
    if npm is None:
        print("npm is required to bundle web/src/bridge.js")
        return 1
    run(npm, "run", "--silent", "build", cwd=ROOT / "web")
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
    html = (build / "index.html").read_text()
    csp = content_security_policy(html)
    html = html.replace(
        "<!--CSP-->", f'<meta http-equiv="Content-Security-Policy" content="{csp}">'
    )
    (DIST / "index.html").write_text(html)
    shutil.copy2(ROOT / "web" / "dist" / "bridge.js", DIST / "bridge.js")
    # 휴대폰이 게임을 홈 화면에 더할 때 필요한 파일이다.
    shutil.copy2(ROOT / "web" / "manifest.json", DIST / "manifest.json")
    shutil.copytree(ROOT / "web" / "icons", DIST / "icons")
    shutil.copytree(ROOT / ".cache" / "runtime", DIST / CDN_DIR)

    size = sum(f.stat().st_size for f in DIST.rglob("*") if f.is_file())
    print(f"dist/ ready: {size / 1_000_000:.1f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
