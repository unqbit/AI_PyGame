"""메모리 페이지의 Python이 고른 브라우저에서 켜지고 도는지 본다. 진짜 AI에는 보내지 않는다.

PC 크기와 폰 크기에서 보드 1을 깬 것으로 두고 메모리 08(2-1 더하기)을 가짜 키로 열어,
가짜 AI가 적은 로직을 끝까지 재생하고 통과가 나오는지, `칩에서 실행`의 웹어셈블리가 돌아
걸린 시간이 보이는지 본다. check_web.py는 Chromium으로 화면 전체를 보고, 이 파일은 다른
브라우저(WebKit 등)에서 Python과 칩이 도는지만 본다.

    python checks/check_engine.py http://127.0.0.1:8090/ webkit
"""

import json
import re
import sys
from pathlib import Path

import fake_ai
from playwright.sync_api import sync_playwright
from web_common import REAL_TIME

ROOT = Path(__file__).resolve().parent.parent
PROVIDERS = json.loads(
    (ROOT / "python" / "aipygame" / "providers.json").read_text(encoding="utf-8")
)
AI = PROVIDERS["anthropic"]["url"] + "/"
ADD_RIGHT = ["move 00", "read", "move 01", "add", "move 02", "write"]  # 메모리 08을 푼다
SIZES = {"pc": {"width": 1280, "height": 800}, "phone": {"width": 390, "height": 844}}
# 메모리는 차례대로 열린다. 보드 1의 여덟(메모리 00~07)을 깬 것으로 두면 08이 다음 차례다.
BOARD_1 = [
    json.loads(path.read_text(encoding="utf-8"))["id"]
    for path in sorted((ROOT / "memories").glob("*/*.json"))[:8]
]
CLEARED = f"localStorage.setItem('guest-cleared', '{json.dumps(BOARD_1)}')"


def answer_logic(route) -> None:
    """가짜 AI. 검사의 부탁에 메모리 08을 푸는 로직을 적는다."""
    if route.request.method == "OPTIONS":
        route.fulfill(status=204, headers=fake_ai.CORS)
        return
    if fake_ai.is_models(route.request.url):
        status, body = fake_ai.models_answer(route.request.url)
        route.fulfill(status=status, headers=fake_ai.HEADERS, body=body)
        return
    body = fake_ai.answer(route.request.post_data, ADD_RIGHT)
    route.fulfill(status=200, headers=fake_ai.HEADERS, body=body)


def check(browser, base: str, size: str) -> list[str]:
    failures = []
    page = browser.new_page(viewport=SIZES[size])
    page.add_init_script(CLEARED)
    page.on("pageerror", lambda e: failures.append(f"{size}: page error {e}"))
    page.route(AI + "**", answer_logic)
    page.goto(base + "memory.html?memory=08")
    # 이 브라우저는 처음이라 처음 안내가 먼저 뜬다. 건너뛰면 다시 뜨지 않는다.
    page.click("#guide-skip", timeout=30_000)
    page.wait_for_selector("#guide", state="hidden")
    # 키가 없으니 입력칸 자리의 `AI 등록하기`로 넣는다. 모델은 저절로 정하지 않으므로
    # `AI 고르기`의 창에서 불러온 모델을 고르고 선택한다.
    page.click("#get-key", timeout=120_000)
    page.fill("#key", "sk-ant-fake-key-for-checking-0000")
    page.fill("#key-name", "검사")
    page.click("#save-key")
    page.wait_for_selector("#settings", state="hidden", timeout=10_000)
    page.click("#get-key:has-text('AI 고르기')")
    field = "#pick-list li:first-child select.card-model"
    page.wait_for_selector(f"{field} option[value='{fake_ai.MODEL}']", state="attached")
    page.eval_on_selector(field, "f => { f.dataset.old = '1'; }")
    page.select_option(field, fake_ai.MODEL)
    page.wait_for_selector("#pick-list .card-model[data-old]", state="detached")
    page.click("#pick-list li:first-child .card-top button")
    page.wait_for_selector(".msg.hint", state="attached", timeout=120_000)
    page.fill("#message", fake_ai.ASK)
    page.click("#send")
    page.wait_for_selector("#logic li >> nth=5", state="attached", timeout=30_000)
    page.wait_for_selector(f".msg.ai:has-text('{fake_ai.WROTE}')", timeout=30_000)
    # 폰에서는 입력칸에 커서가 있는 동안 재생 막대가 접힌다.
    page.evaluate("document.activeElement.blur()")
    if page.is_visible("#python-note"):
        failures.append(f"{size}: a note is shown: {page.inner_text('#python-text')!r}")
    page.click("#run")
    page.wait_for_selector("#verdict.match", timeout=30_000)
    # 통과하면 `칩에서 실행`이 나온다. 누르면 이 엔진에서 웹어셈블리 칩이 돌고, Python이 칸 값을
    # 재생과 맞춰 본 뒤에만 걸린 시간이 보인다.
    if page.is_visible("#tab-logic"):  # 폰에서는 버튼이 로직 탭에 있다
        page.click("#tab-logic")
    page.click("#real-run", timeout=30_000)
    page.wait_for_selector("#real-time:not([hidden])", timeout=30_000)
    text = " ".join(page.inner_text("#real-time").split())
    if not re.match(REAL_TIME, text):
        failures.append(f"{size}: the chip time reads {text!r}")
    page.close()
    return failures


def main(base: str, name: str) -> int:
    with sync_playwright() as p:
        browser = getattr(p, name).launch()
        failures = []
        for size in SIZES:
            try:
                failures += check(browser, base, size)
            except Exception as err:  # 멈춘 크기도 실패로 보인다
                failures.append(f"{size}: the check stopped: {err}")
        browser.close()
    for failure in failures:
        print("FAIL", failure)
    print(f"{name}: {'ok' if not failures else f'{len(failures)} failure(s)'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
