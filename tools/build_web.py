"""게임의 웹 판을 dist/에 만든다.

순서: 메모리 파일을 모두 검사하고, 페이지마다 하나씩 web/src/의 시작 파일을 esbuild로 묶고,
판을 고정한 Pyodide 런타임을 확인하고, 게임의 Python 코드(python/aipygame)를 python.tar.gz로
묶는다. 그다음 페이지와 페이지가 불러오는 것을 모두 dist/에 모아, 정적 웹 서버 하나로 다 내줄
수 있게 한다.

    python tools/build_web.py
    python tools/build_web.py --login

--login은 로그인 화면까지 넣은 판을 dist-login/에 만든다. API 서버(/api/)가 있어야 도는 판이다.
dist/에는 로그인 페이지도, 그 스크립트도, 그리로 가는 링크도 들어가지 않는다.

페이지는 넷이고, 로그인 판에는 다섯이 더 있다. 엔진(Python)을 싣는 것은
메모리 페이지(memory.html) 하나다.
"""

import gzip
import json
import re
import shutil
import subprocess  # noqa: S404 - 정해진 빌드 명령만 돌린다
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "python"))

from fetch_runtime import read_lock, runtime_dir  # noqa: E402 - 같은 tools/ 폴더의 파일

from aipygame import ai_formats, demos, lang  # noqa: E402 - 위의 경로를 더한 뒤에 읽는다
from aipygame.debugger import Debugger  # noqa: E402
from aipygame.memlang.language import COMMANDS, EARNED  # noqa: E402
from aipygame.memlang.parse import hex_address  # noqa: E402
from aipygame.memories import (  # noqa: E402
    BOARD_PLACES,
    board_title,
    load_boards,
    load_memories,
    memory_files,
    read_json,
)
from aipygame.memory_hash import file_hash  # noqa: E402
from aipygame.starts import page_tests  # noqa: E402
from aipygame.web import cycle_ms  # noqa: E402

WEB = ROOT / "web"
LOGIN = "--login" in sys.argv
DIST = ROOT / ("dist-login" if LOGIN else "dist")
PACKAGE = ROOT / "python" / "aipygame"

# 페이지마다 묶을 시작 파일: 묶은 파일의 이름 → web/src/ 안의 시작 파일. 공개 판의 첫 페이지는
# 스크립트가 없다. 로그인 판에만 있는 것은 web/src/login/에 있다.
ENTRIES = {"memory": "memory.js", "board": "board.js", "flash": "flash.js"}
LOGIN_PAGES = ["login.html", "welcome.html", "terms.html", "privacy.html"]
if LOGIN:
    ENTRIES |= {
        "start": "login/start.js",
        "login": "login/login.js",
        "welcome": "login/welcome.js",
        "terms": "login/terms.js",
    }

# AI 제공사의 명단. 메모리 페이지는 여기 적힌 곳(connect)에만 연결할 수 있다. 페이지도 같은
# 파일로 보내므로, 새 제공사는 python/aipygame/providers.json에만 더한다.
PROVIDERS = json.loads((PACKAGE / "providers.json").read_text(encoding="utf-8"))
AI_HOSTS = [host for provider in PROVIDERS.values() for host in provider["connect"]]


# Python을 싣는 메모리 페이지의 스크립트. WebAssembly를 컴파일하려면 'wasm-unsafe-eval'이,
# 그것을 모르는 Safari 15에서는 'unsafe-eval'이 있어야 한다.
ENGINE_SCRIPTS = "'self' 'unsafe-eval' 'wasm-unsafe-eval'"


def page_policy(scripts: str, connect: str) -> str:
    """페이지의 CSP. 스크립트와 연결할 곳만 페이지마다 다르고, 페이지 안의 스크립트는 없다."""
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
    screen = (WEB / "parts" / "screen.html").read_text(encoding="utf-8")
    return html.replace("<!--SCREEN-->", screen)


def with_settings(html: str) -> str:
    """설정 창(web/parts/settings.html)을 <!--SETTINGS--> 자리에 넣는다. 자리가 없는 페이지는
    그대로 둔다. 창 안에도 로그인 판에만 있는 부분이 있어, 넣은 뒤에 with_login을 한 번 더 한다.
    공개 판의 시작 화면은 자리가 로그인 판에만 있어서 창을 받지 않는다."""
    settings = (WEB / "parts" / "settings.html").read_text(encoding="utf-8")
    return with_login(html.replace("<!--SETTINGS-->", settings))


def with_texts(html: str) -> str:
    """{{page.common.back}} 같은 자리를 언어 파일(ko.json)의 글로 채운다. 없는 키면 KeyError다.
    공개 판의 첫 페이지는 스크립트가 없어서 글을 빌드할 때 넣어야 한다. 다른 페이지도 같게 한다."""
    return re.sub(r"\{\{([\w.]+)\}\}", lambda found: lang.text(found.group(1)), html)


def with_login(html: str) -> str:
    """<!--LOGIN-->과 <!--/LOGIN--> 사이는 로그인 판에만, <!--PUBLIC-->과 <!--/PUBLIC--> 사이는
    공개 판에만 남긴다."""
    gone = "PUBLIC" if LOGIN else "LOGIN"
    return re.sub(rf"\s*<!--{gone}-->.*?<!--/{gone}-->", "", html, flags=re.S)


# npm은 Windows에서는 .cmd 파일로, 다른 곳에서는 실행 파일로 둔다.
# 맞지 않는 쪽을 부르면 묶기를 시작하지 못한다.
ESBUILD = WEB / "node_modules" / ".bin" / ("esbuild.cmd" if sys.platform == "win32" else "esbuild")


def run(*cmd: str, cwd: Path = ROOT) -> None:
    print("+", " ".join(cmd))
    subprocess.run(cmd, cwd=cwd, check=True)  # noqa: S603 - 정해진 인자 목록


def bundle() -> None:
    """페이지마다 시작 파일 하나를 SDK와 함께 묶는다. 모델 목록을 불러올 때 보낼 베타 이름은
    Python에서 가져온다. LOGIN_EDITION이 false인 판에서는 서버에 묻는 코드가 묶음에서 빠진다."""
    esbuild = ESBUILD
    beta = json.dumps(ai_formats.FALLBACK_BETA)
    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    shutil.rmtree(WEB / "dist", ignore_errors=True)
    run(
        str(esbuild),
        *[f"{name}=src/{path}" for name, path in ENTRIES.items()],
        "--bundle",
        "--format=esm",
        "--minify",
        "--target=es2022",
        "--outdir=dist",
        "--define:AI_FALLBACK_BETA=" + beta,
        "--define:LOGIN_EDITION=" + json.dumps(LOGIN),
        "--define:GAME_VERSION=" + json.dumps(version),
        "--define:PYODIDE_VERSION=" + json.dumps(read_lock()[0]),
        cwd=WEB,
    )


def page_memories() -> list[dict]:
    """페이지가 받을 메모리 파일들. 답과 시작값(values)은 빼고,
    메모리 번호, 화면에 보이는 번호, 이름, 할 일 한 줄을 더한다. 이름은 윗줄에,
    할 일은 그 바로 아래에 보인다."""
    pages = []
    for memory, path in zip(load_memories(), memory_files(), strict=True):
        raw = read_json(path)
        raw.pop("solution", None)
        raw.pop("values", None)
        raw["number"] = memory["number"]
        raw["place"] = memory["place"]
        raw["title"] = memory["title"]
        raw["task"] = memory["task"]
        pages.append(raw)
    return pages


def write_memories() -> None:
    """보드 목록(board.json)과 메모리마다 파일(memories/NN.json)을 쓴다.
    board.json에는 판 한 장의 자리 수, 보드(이름, 자리에 놓인 메모리 번호)와 메모리(번호, id,
    이름, 화면에 보이는 번호), 기본 명령(id, 화면 이름, 꼴, 뜻, 움직임), 통과하면 얻는 명령(id,
    주는 메모리의 id, 화면 이름, 뜻)과 한 사이클의 길이(cycle_ms)가 있다. 뜻은 설명서와 명령
    페이지가 같은 글을 쓴다. 얻는 명령의 움직임은 정답이 드러나므로 여기 두지 않는다.
    메모리 파일의 테스트는 검증에 쓸 시작값 여러 벌로 늘린다. 저장소 파일의 해시를 함께 적어
    기록을 낼 때 서버가 같은 파일인지 본다."""
    (DIST / "memories").mkdir()
    memories = []
    for memory, raw, path in zip(load_memories(), page_memories(), memory_files(), strict=True):
        number = hex_address(memory["number"])
        memories.append(
            {
                "number": number,
                "id": memory["id"],
                "title": memory["title"],
                "place": memory["place"],
            }
        )
        raw["tests"] = page_tests(memory, read_json(path))
        raw["hash"] = file_hash(path)
        text = json.dumps(raw, ensure_ascii=False, indent=1)
        (DIST / "memories" / f"{number}.json").write_text(text + "\n", encoding="utf-8")
    boards = [
        {"title": board_title(board), "memories": board["memories"]} for board in load_boards()
    ]
    texts = lang.TEXTS["commands"]
    shown_demos = demos.basic_demos()
    commands = [
        {
            "id": each["id"],
            "name": texts[each["id"]]["name"],
            "line": texts[each["id"]]["line"],
            "meaning": texts[each["id"]]["meaning"],
            "demo": shown_demos[each["id"]],
        }
        for each in COMMANDS
    ]
    earned = [
        {
            "id": each["id"],
            "from": each["from"],
            "name": texts[each["id"]]["name"],
            "meaning": texts[each["id"]]["meaning"],
        }
        for each in EARNED
    ]
    shown = {
        "places": BOARD_PLACES,
        "cycle_ms": cycle_ms(Debugger()),
        "boards": boards,
        "memories": memories,
        "commands": commands,
        "earned": earned,
    }
    (DIST / "board.json").write_text(
        json.dumps(shown, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )


def write_python() -> None:
    """게임의 Python 코드를 python.tar.gz 하나로 묶는다. 페이지가 이것을 받아 Pyodide 안에 푼다.
    .py 파일과 JSON(명령 목록 commands.json, 제공사 명단 providers.json, 언어 파일 ko.json)만
    넣는다."""
    files = sorted(PACKAGE.rglob("*.py")) + sorted(PACKAGE.rglob("*.json"))
    with (
        gzip.GzipFile(DIST / "python.tar.gz", "wb", mtime=0) as packed,
        tarfile.open(fileobj=packed, mode="w") as tar,
    ):
        for path in files:
            name = f"aipygame/{path.relative_to(PACKAGE).as_posix()}"
            tar.add(path, arcname=name, filter=same_every_time)


def same_every_time(info: tarfile.TarInfo) -> tarfile.TarInfo:
    """묶을 때마다 같은 파일이 되게 시각, 주인, 권한을 고정한다.
    없으면 코드가 그대로여도 빌드할 때마다 파일이 달라져, 배포할 때 바뀐 파일로 보인다."""
    info.mtime = 0
    info.uid = 0
    info.gid = 0
    info.uname = ""
    info.gname = ""
    info.mode = 0o644
    return info


def write_pages() -> None:
    memory = with_login(with_screen((WEB / "pages" / "memory.html").read_text(encoding="utf-8")))
    memory = with_texts(with_settings(memory))
    memory_connect = "'self' " + " ".join(AI_HOSTS)
    memory_policy = page_policy(ENGINE_SCRIPTS, memory_connect)
    (DIST / "memory.html").write_text(with_policy(memory, memory_policy), encoding="utf-8")

    policies = {
        "index.html": page_policy("'none'", "'none'"),
        "board.html": page_policy("'self'", "'self'"),
        "flash.html": page_policy("'self'", "'self'"),
    }
    if LOGIN:
        # 로그인 판의 첫 페이지는 로그인했는지와 깬 사람 수를 묻는다.
        policies["index.html"] = page_policy("'self'", "'self'")
        policies |= {name: page_policy("'self'", "'self'") for name in LOGIN_PAGES}
    for name, policy in policies.items():
        html = with_login((WEB / "pages" / name).read_text(encoding="utf-8"))
        if "<!--SCREEN-->" in html:
            html = with_screen(html)
        html = with_texts(with_settings(html))
        (DIST / name).write_text(with_policy(html, policy), encoding="utf-8")


def main() -> int:
    run(sys.executable, "-m", "pytest", "-q", "tests/game/test_memories.py")
    if not ESBUILD.exists():
        print("run 'npm ci --prefix web' first to install esbuild and the SDK")
        return 1
    bundle()
    run(sys.executable, "tools/fetch_runtime.py")

    shutil.rmtree(DIST, ignore_errors=True)
    DIST.mkdir()
    shutil.copy2(WEB / "favicon.png", DIST / "favicon.png")
    write_python()
    write_pages()
    write_memories()
    for name in ENTRIES:
        shutil.copy2(WEB / "dist" / f"{name}.js", DIST / f"{name}.js")
    # 이름이 login으로 시작하는 CSS와 그림은 로그인 판에만 넣는다.
    skip = None if LOGIN else shutil.ignore_patterns("login*")
    for name in ("css", "fonts", "images"):
        shutil.copytree(WEB / name, DIST / name, ignore=skip)
    # 휴대폰이 게임을 홈 화면에 더할 때 필요한 파일이다.
    shutil.copy2(WEB / "manifest.json", DIST / "manifest.json")
    shutil.copytree(WEB / "icons", DIST / "icons")
    runtime = runtime_dir()
    shutil.copytree(runtime, DIST / "cdn" / runtime.name)

    size = sum(f.stat().st_size for f in DIST.rglob("*") if f.is_file())
    print(f"{DIST.name}/ ready: {size / 1_000_000:.1f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
