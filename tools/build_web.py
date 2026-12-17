"""Build the web version of the game into dist/.

Steps: check every map file, bundle web/src/bridge.js with esbuild, verify the pinned
pygbag runtime, package game/ with pygbag using web/template.html, then put everything that the
page loads into dist/ so one static web server can serve it all.

    python tools/build_web.py
"""

import base64
import hashlib
import json
import re
import shutil
import subprocess  # noqa: S404 - runs fixed build commands only
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
CDN_DIR = "cdn/"
PYGBAG_CDN = CDN_DIR + "0.9.3/"

# Where the page may load from and connect to. Scripts come only from this site
# (plus the inline scripts of index.html, allowed by hash); network requests go
# only to this site (the game's own files) and the AI providers. The Python runtime
# needs eval to link compiled modules such as pygame, so 'unsafe-eval' cannot be left
# out. The page sends to the same list, so a new provider's address is added only there.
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
    subprocess.run(cmd, cwd=cwd, check=True)  # noqa: S603 - fixed argument lists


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
    # What a phone needs to add the game to its home screen.
    shutil.copy2(ROOT / "web" / "manifest.json", DIST / "manifest.json")
    shutil.copytree(ROOT / "web" / "icons", DIST / "icons")
    shutil.copytree(ROOT / ".cache" / "runtime", DIST / CDN_DIR)

    size = sum(f.stat().st_size for f in DIST.rglob("*") if f.is_file())
    print(f"dist/ ready: {size / 1_000_000:.1f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
