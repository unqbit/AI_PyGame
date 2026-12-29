"""게임 직접 만들어보기를 켠다. 더블클릭하거나 `python start.py`로 연다.

받은 웹 화면(web/ 폴더)과, 이 폴더의 파이썬 코드(game.py, link.py)를 이 컴퓨터의
브라우저에 내준다. 이 컴퓨터(127.0.0.1)에서만 열리고, 밖에서는 들어올 수 없다.
파이썬 코드는 브라우저 안에서 돈다. 새로고침할 때마다 지금의 game.py를 다시 보낸다.

    python start.py                        game.py로 켠다
    python start.py steps/step1_memory.py  그 파일을 game.py 대신 쓴다
    python start.py --no-browser           브라우저를 저절로 열지 않는다

표준 라이브러리만 쓴다.
"""

import http.server
import io
import json
import sys
import tarfile
import traceback
import webbrowser
from pathlib import Path

HERE = Path(__file__).resolve().parent  # 만들어보기 폴더
REPO = HERE.parent  # 받은 저장소
MEMORIES = REPO / "memories"  # 저장소의 메모리 파일
FIRST_PORT = 8000  # 이 번호부터 비어 있는 곳을 찾는다


def web_folder() -> Path:
    """받은 웹 화면이 있는 폴더. web/이 없으면 저장소에서 빌드한 dist/를 쓴다."""
    for folder in [HERE / "web", REPO / "dist"]:
        if (folder / "memory.html").exists():
            return folder
    raise SystemExit("웹 화면이 없어요. 받은 웹 화면을 make/web/에 풀어 주세요.")


def memory_file(number: str) -> Path | None:
    """보드 번호(16진수 두 자리)의 메모리 파일. 메모리는 폴더와 이름 차례대로 번호가 붙는다."""
    files = sorted(MEMORIES.glob("*/*.json"))
    try:
        index = int(number, 16)
    except ValueError:
        return None
    return files[index] if index < len(files) else None


def syntax_error(path: Path) -> str | None:
    """파일에 문법 오류가 있으면 "game.py 3줄: ..." 꼴의 짧은 글을, 없으면 None을 돌려준다."""
    try:
        compile(path.read_text(encoding="utf-8"), path.name, "exec")
    except SyntaxError as err:
        return f"{path.name} {err.lineno}줄: 문법 오류 ({err.msg})"
    return None


def python_files(game: Path) -> bytes:
    """브라우저가 받을 파이썬 묶음(python.tar.gz). 페이지는 aipygame.web을 불러 게임을 만든다.
    link.py가 그 자리에 들어가고, 배우는 사람의 코드는 game.py라는 이름으로 들어간다."""
    files = {
        "aipygame/__init__.py": b"",
        "aipygame/web.py": (HERE / "link.py").read_bytes(),
        "game.py": game.read_bytes(),
    }
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w:gz") as tar:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return out.getvalue()


def make_handler(web: Path, game: Path):
    """요청 하나를 받는 클래스.

    파이썬 묶음과 메모리 파일은 그때그때 만들고 나머지는 web/에서 준다.
    """

    class Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(web), **kwargs)

        def do_GET(self):
            path = self.path.split("?")[0]
            if path == "/python.tar.gz":
                for checked in [game, HERE / "link.py"]:
                    error = syntax_error(checked)
                    if error:
                        print(error)
                self.send_bytes(python_files(game), "application/gzip")
            elif path.startswith("/memories/") and path.endswith(".json"):
                found = memory_file(path.removeprefix("/memories/").removesuffix(".json"))
                if found is None:
                    self.send_error(404)
                else:
                    self.send_bytes(found.read_bytes(), "application/json")
            elif path == "/board.json":
                # 만들어보기에서는 어느 메모리든 바로 열어 본다. 없으면 깨지 않은 메모리가 잠긴다.
                board = json.loads((web / "board.json").read_text(encoding="utf-8"))
                board["in_order"] = False
                self.send_bytes(json.dumps(board).encode("utf-8"), "application/json")
            else:
                super().do_GET()

        def send_bytes(self, data: bytes, kind: str) -> None:
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def end_headers(self):
            # 늘 새로 받게 한다. 없으면 새로고침해도 브라우저가 고치기 전의 코드를 쓴다.
            self.send_header("Cache-Control", "no-store")
            super().end_headers()

        def log_message(self, format, *args):
            pass  # 요청마다 줄을 찍으면 오류 줄이 묻힌다

    return Handler


def open_server(handler) -> http.server.ThreadingHTTPServer:
    """127.0.0.1의 빈 포트에 연다."""
    for port in range(FIRST_PORT, FIRST_PORT + 20):
        try:
            return http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
        except OSError:
            continue
    raise SystemExit(f"{FIRST_PORT}~{FIRST_PORT + 19}번 포트가 모두 쓰이고 있어요.")


def main(args: list[str]) -> None:
    browser = "--no-browser" not in args
    names = [arg for arg in args if not arg.startswith("--")]
    game = (HERE / names[0]) if names else HERE / "game.py"
    if not game.exists():
        raise SystemExit(f"{game.name} 파일이 없어요.")
    server = open_server(make_handler(web_folder(), game))
    address = f"http://127.0.0.1:{server.server_port}/"
    print(f"게임 주소: {address}")
    print(f"쓰는 코드: {game.relative_to(HERE)}")
    print("이 창을 닫으면 게임이 꺼져요.")
    error = syntax_error(game)
    if error:
        print(error)
    if browser:
        webbrowser.open(address)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("게임을 껐어요.")


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except SystemExit as stop:
        if stop.code not in (None, 0):
            print(stop.code)
            input("Enter를 누르면 창이 닫혀요.")
    except Exception:
        # 더블클릭으로 켠 창이 바로 닫히지 않게, 까닭을 보이고 기다린다.
        traceback.print_exc()
        input("Enter를 누르면 창이 닫혀요.")
