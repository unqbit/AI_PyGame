"""게임 직접 만들어보기(make/)를 브라우저로 확인한다. 진짜 AI에는 아무것도 보내지 않는다.

단계마다 make/start.py를 그 단계 파일로 켜고, 헤드리스 Chromium으로 메모리 화면을 열어
칸, 레지스터, 재생 막대, 판정, 대화창이 문서에 적은 대로 보이는지 본다. 8단계와 더 해 보기는
가짜 Anthropic 답으로 AI가 적은 로직을 받는다. 웹 화면은 저장소의 dist/를 쓰므로 먼저
tools/build_web.py로 빌드해 둔다.

    python checks/check_make.py              확인만 한다
    python checks/check_make.py <폴더>       단계마다의 화면 그림도 그 폴더에 남긴다

모두 통과하면 ok, 아니면 FAIL과 까닭을 찍고 종료 코드 1로 끝난다.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

import fake_ai
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
PROVIDERS = json.loads((ROOT / "python" / "aipygame" / "providers.json").read_text("utf-8"))
API = PROVIDERS["anthropic"]["url"] + "/"
FAKE_KEY = "sk-ant-fake-key-for-checking-0000"
PC = {"width": 1280, "height": 800}
ASK = "0번 칸의 값을 1번 칸에 옮겨 줘"
COPY = "move 00\nread\nmove 01\nwrite"  # 가짜 AI가 적는 로직


def start(step: str) -> tuple[subprocess.Popen, str]:
    """start.py를 그 단계 파일로 켜고 게임 주소를 돌려준다."""
    server = subprocess.Popen(  # noqa: S603 - 저장소의 start.py와 단계 파일 이름만 넘긴다
        [sys.executable, "-u", str(ROOT / "make" / "start.py"), "--no-browser", step],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    for line in server.stdout:
        found = re.search(r"http://127\.0\.0\.1:\d+/", line)
        if found:
            return server, found.group(0)
    raise RuntimeError(f"start.py가 주소를 찍지 않았어요: {step}")


def answer_ai(route) -> None:
    """가짜 Anthropic 답. 로직만 한 줄에 하나씩 적는다."""
    if route.request.method == "OPTIONS":
        route.fulfill(status=204, headers=fake_ai.CORS)
        return
    if fake_ai.is_models(route.request.url):
        status, body = fake_ai.models_answer(route.request.url)
        route.fulfill(status=status, headers=fake_ai.HEADERS, body=body)
        return
    body = json.loads(route.request.post_data or "{}")
    message = {
        "id": "msg_fake",
        "type": "message",
        "role": "assistant",
        "model": body.get("model"),
        "stop_reason": "end_turn",
        "stop_sequence": None,
        "usage": {"input_tokens": 10, "output_tokens": 10},
        "content": [
            {"type": "thinking", "thinking": "", "signature": "fake"},
            {"type": "text", "text": COPY},
        ],
    }
    route.fulfill(status=200, headers=fake_ai.HEADERS, body=json.dumps(message))


def cells(page) -> list[str]:
    return page.eval_on_selector_all(
        "#memory g.cell[data-address]",
        """cells => cells
            .sort((a, b) => a.dataset.address.localeCompare(b.dataset.address))
            .map(c => c.querySelector('.value').textContent)""",
    )


def wait_text(page, selector: str, text: str) -> None:
    page.wait_for_function(
        "([s, t]) => (document.querySelector(s)?.textContent ?? '').includes(t)",
        arg=[selector, text],
        timeout=20_000,
    )


def open_memory(page, base: str, number: str, key: bool) -> None:
    """메모리를 연다. key면 가짜 키를 넣고, 아니면 키 없이 본다."""
    page.goto(f"{base}memory.html?memory={number}")
    page.wait_for_selector("#need-key", state="visible", timeout=20_000)
    if key:
        # 입력칸 자리의 `AI 등록하기`로 넣고, `AI 고르기`의 창에서 불러온 모델을 고르고 선택한다.
        page.click("#get-key")
        page.click("#provider [data-provider=anthropic]")
        page.fill("#key", FAKE_KEY)
        page.fill("#key-name", "확인용")
        page.click("#save-key")
        page.wait_for_selector("#settings", state="hidden", timeout=10_000)
        page.click("#get-key:has-text('AI 고르기')")
        field = "#pick-list li:first-child select.card-model"
        page.wait_for_selector(f"{field} option[value='{fake_ai.MODEL}']", state="attached")
        page.eval_on_selector(field, "f => { f.dataset.old = '1'; }")
        page.select_option(field, fake_ai.MODEL)
        page.wait_for_selector("#pick-list .card-model[data-old]", state="detached")
        page.click("#pick-list li:first-child .card-top button")
    wait_text(page, "#count", "스텝")


def forward(page, times: int) -> None:
    """▶ 옆의 한 스텝 앞으로를 여러 번 한꺼번에 누른다."""
    page.evaluate(
        "n => { for (let i = 0; i < n; i++) document.querySelector('#forward').click(); }", times
    )


def talk(page) -> None:
    """대화창에 부탁을 쓰고, 가짜 AI가 적은 로직이 끝까지 재생되기를 기다린다."""
    if page.is_visible("#tab-chat"):  # PC 화면에는 탭이 없고 대화창이 늘 보인다
        page.click("#tab-chat")
    page.fill("#message", ASK)
    page.click("#send")
    wait_text(page, "#log", "move 01")
    wait_text(page, "#verdict", "통과")


def expect(failures: list[str], name: str, ok: bool, seen) -> None:
    if not ok:
        failures.append(f"{name}: {seen}")


def check(page, base: str, name: str, failures: list[str]) -> None:
    """단계 하나를 연 뒤, 그 단계에서 생기는 것을 본다."""
    if name == "step0_ready":
        open_memory(page, base, "00", key=False)
        expect(failures, name, cells(page) == [], cells(page))
    elif name == "step1_memory":
        open_memory(page, base, "00", key=False)
        expect(failures, name, cells(page) == ["7", "0"], cells(page))
    elif name == "step2_cursor":
        open_memory(page, base, "00", key=False)
        wait_text(page, "#logic", "move 01")
    elif name == "step3_read_write":
        open_memory(page, base, "00", key=False)
        expect(failures, name, cells(page) == ["7", "7"], cells(page))
        wait_text(page, "#regline", "7")
    elif name == "step4_frames":
        open_memory(page, base, "00", key=False)
        wait_text(page, "#count", "스텝 0 / 4")
        forward(page, 2)
        wait_text(page, "#count", "스텝 2 / 4")
        expect(failures, name, cells(page) == ["7", "0"], cells(page))
        wait_text(page, "#regline", "7")
    elif name == "step5_play":
        open_memory(page, base, "00", key=False)
        wait_text(page, "#count", "스텝 0 / 4")
        page.click("#run")
        wait_text(page, "#count", "스텝 4 / 4")
        expect(failures, name, cells(page) == ["7", "7"], cells(page))
    elif name == "step6_clear":
        open_memory(page, base, "00", key=False)
        forward(page, 4)
        wait_text(page, "#verdict", "통과")
    elif name == "step7_commands":
        open_memory(page, base, "08", key=False)
        forward(page, 6)
        wait_text(page, "#verdict", "통과")
        expect(failures, name, cells(page)[:3] == ["3", "4", "7"], cells(page))
    elif name == "step8_ai":
        open_memory(page, base, "00", key=True)
        talk(page)
    elif name == "more_python_code":
        open_memory(page, base, "00", key=True)
        talk(page)
        if page.is_visible("#tab-logic"):
            page.click("#tab-logic")
        page.click("#real-run")
        wait_text(page, "#real-time", "ns")
        expect(failures, name, not page.locator("#real-code").count(), "real code shown")


def main(args: list[str]) -> int:
    shots = Path(args[0]) if args else None
    if shots:
        shots.mkdir(parents=True, exist_ok=True)
    failures = []
    steps = sorted((ROOT / "make" / "steps").glob("*.py"))
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for path in steps:
            name = path.stem
            server, base = start(f"steps/{path.name}")
            context = browser.new_context(viewport=PC, device_scale_factor=2 if shots else 1)
            context.route(API + "**", answer_ai)
            # 처음 안내를 본 것으로 둔다. 안내 창이 떠 있으면 단계의 화면을 누르지 못한다.
            context.add_init_script("localStorage.setItem('aipygame-guide', '1')")
            page = context.new_page()
            page.on("pageerror", lambda err, name=name: failures.append(f"{name}: {err}"))
            try:
                check(page, base, name, failures)
                notice = page.inner_text("#notice")
                expect(failures, f"{name} 알림", notice == "", notice)
                if shots:
                    page.wait_for_timeout(600)  # 값이 칸에 닿는 움직임이 끝나기를 기다린다
                    page.wait_for_selector("#stamp", state="detached", timeout=10_000)
                    page.screenshot(path=str(shots / f"make-web-{name}.png"))
            except Exception as err:
                # 첫 두 줄에 무엇을 기다리다 멈췄는지가 있다.
                reason = " ".join(str(err).splitlines()[:3])
                failures.append(f"{name}: {type(err).__name__}: {reason}")
            finally:
                context.close()
                server.terminate()
                server.wait()
            print(f"{'FAIL' if any(f.startswith(name) for f in failures) else 'ok'} {name}")
        browser.close()
    for failure in failures:
        print(f"FAIL {failure}")
    if failures:
        return 1
    print("ok")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
