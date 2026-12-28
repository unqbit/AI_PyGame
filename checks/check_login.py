"""로그인 판을 headless Chromium에서 PC와 휴대폰 크기로 검사한다.

로그인 판(python tools/build_web.py --login)만 검사한다. 진짜 서버와 로그인 회사 대신
이 파일의 가짜 API(FakeServer)가 /api/를 받는다. 가짜 API는 ONLINE의 API 목록과 같은
모양으로 답하고, 쓰기 요청에 Origin이 있는지 본다.

- 서버에 닿지 않으면 로그인 버튼이 꺼지고 로그인 없이 시작은 그대로다. 시작 화면은 통계를
  못 불러와도 Guest로 시작되고, 보드와 설정(Guest와 기억한 키)도 돈다.
- 시작 화면의 세 모습: 처음 온 사람의 버튼 둘, 로그인 없이 시작한 사람의 Guest, 로그인한
  사람의 닉네임과 설정. 아래의 전체 통계와 메모리 차례 바꾸기.
- 시작 → 로그인 → 첫 로그인 → 시작. 로그인한 사람은 로그인 화면을 건너뛴다. 회사에서
  실패하고 돌아오면 알린다. 보드에 공지가 글로 보인다.
- 첫 로그인의 동의 줄은 서버의 약관 목록으로 만들고, 닉네임과 필수가 다 있어야 가입하기가
  켜진다. 서버가 거절하면 까닭을 보인다.
- 약관 페이지는 본문을 서버에서 받는다. 설정에서 오면 내가 동의한 때를 보인다.
- 설정: 로그인한 사람은 계정, 내 기록, 기억한 키, 약관, 탈퇴 차례이고 닉네임(바꾼 뒤
  24시간 잠김), 로그아웃, 탈퇴와 탈퇴 취소가 된다. Guest는 Guest와 로그인하기, 기억한 키만
  본다. 바뀐 약관 동의.
- 로그인한 사람의 페이지만 서버에 신호를 보내고, 신호에는 아무것도 담지 않는다.
- 메모리 페이지: 클리어하면 기록을 내고 결과를 보이며, 실제 코드로 돌려 볼 수 있다.
  다시 열면 내 최고 기록의 로직이 들어 있다.
- 우리 주소 밖으로 연결하지 않고, 옆으로 넘치는 화면이 없고, 버튼의 둥글기는 높이의 6/64다.

    python checks/check_login.py http://127.0.0.1:8091/ [화면을 저장할 폴더]
"""

import asyncio
import contextlib
import hashlib
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

import fake_ai
from playwright.async_api import Error as PlaywrightError
from playwright.async_api import async_playwright, expect

ROOT = Path(__file__).resolve().parent.parent
SIZES = {"pc": (1280, 800), "phone": (390, 844), "small": (320, 568)}
VERSION = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
# 보드 번호 04의 메모리: 가짜 AI가 적는 ADD_RIGHT가 클리어한다.
MEMORY_04 = sorted((ROOT / "memories").glob("*/*.json"))[4]
VERSION_04 = json.loads(MEMORY_04.read_text(encoding="utf-8"))["version"]  # 메모리 04의 지금 버전
ADD_RIGHT = ["move 00", "read", "move 01", "add", "move 02", "write"]
PROVIDERS = json.loads(
    (ROOT / "python" / "aipygame" / "providers.json").read_text(encoding="utf-8")
)
AI = PROVIDERS["anthropic"]["url"] + "/"  # 가짜 AI가 받는 주소
FAKE_KEY = "sk-ant-fake-key-for-checking-0000"


def need(right: bool, problem: str) -> None:
    if not right:
        raise AssertionError(problem)


# 약관의 옛 판이나 이력을 가리키는 말. "국외 이전"이나 메모리의 "옛 버전"은 약관의 판이 아니다.
OLD_EDITION = re.compile(r"(이전|지난|옛) ?(판|약관|처리방침)|이력|버전 ?\d")


def terms_content(kind: str) -> list:
    return json.loads((ROOT / "online" / "terms" / f"{kind}.json").read_text())["content"]


# 정지되었거나 닉네임 바꾸기를 요구받아도 되는 API
STOPPED_OK = {
    ("GET", "/api/me"),
    ("POST", "/api/me/agree"),
    ("POST", "/api/me/leave"),
    ("DELETE", "/api/me/leave"),
    ("GET", "/api/stats/me"),
}

# 가짜 전체 통계. 메모리 둘이고, 깬 사람이 많은 쪽이 번호가 뒤다.
STATS = {
    "online": {"now": 3, "today_peak": 5},
    "logins": {"today": {"google": 2}, "days7": {"google": 4}, "days30": {"google": 9}},
    "visitors": {"today": 7, "days7": 12, "days30": 20, "hours": [0] * 24},
    "members": 1234,
    "memories": [
        {"memory": 1, "number": "00", "title": "한 칸 옮기기", "clearers": 2, "today": 1},
        {"memory": 5, "number": "04", "title": "두 수 더하기", "clearers": 9, "today": 2},
    ],
    "total": {"clearers": 9, "today": 3},
}


class FakeServer:
    """가짜 API. 회원 하나와 그 세션 하나만 기억한다."""

    def __init__(self, base: str):
        self.base = base
        self.origin = base.rstrip("/")
        self.terms = {"terms": 1, "privacy": 1}  # 종류마다 지금 판
        self.changes = {"terms": [], "privacy": []}  # 종류마다 지금 판의 바뀐 점 요약
        self.member = None  # 가입한 회원의 정보
        self.session = False
        self.joining = False
        self.records = []  # 받은 기록
        self.ban = None  # 본인의 영구 정지
        self.stopped = False  # 이용이 정지되었는가
        self.rename = None  # 운영자의 닉네임 바꾸기 요구
        self.down = False  # 서버에 닿지 않는 흉내
        self.pings = []  # 받은 신호의 본문
        self.problems = []

    def me(self) -> dict:
        member = self.member
        return {
            "nickname": member["nickname"],
            "company": member["company"],
            "joined": "2026-12-25",
            "nickname_change": member["change"],
            "agreed": {
                kind: {
                    "version": version,
                    "effective": "2027-01-01",
                    "at": "2026-12-25T10:00:00+09:00",
                }
                for kind, version in member["agreed"].items()
            },
            "terms_ok": member["agreed"] == self.terms,
            "leaving": "2027-01-09" if member["leaving"] else None,
            "stopped": self.stopped,
            "ban": self.ban,
            "rename": self.rename,
        }

    def my_stats(self) -> dict:
        mine = 5 if self.records and not self.records[0].get("hidden") else None
        memories = [
            {"memory": 1, "number": "00", "title": "한 칸 옮기기", "steps": None,
             "average": 4.5, "fewest": 4},
            {"memory": 5, "number": "04", "title": "두 수 더하기", "steps": mine,
             "average": 6.2, "fewest": 5},
        ]  # fmt: skip
        last = "2026-12-25" if mine else None
        return {"cleared": 1 if mine else 0, "total": 2, "last_cleared": last, "memories": memories}

    def terms_list(self) -> list:
        names = {"terms": "이용약관", "privacy": "개인정보 처리방침"}
        return [
            {
                "kind": kind,
                "name": names[kind],
                "version": version,
                "effective": "2027-01-01",
                "changes": self.changes[kind],
            }
            for kind, version in self.terms.items()
        ]

    async def handle(self, route) -> None:
        if self.down:
            await route.abort()
            return
        request = route.request
        path = urlsplit(request.url).path
        method = request.method
        if method != "GET":
            headers = await request.all_headers()
            if headers.get("origin") != self.origin:
                self.problems.append(f"{method} {path} without our Origin")
        # 로그인하지 않은 사람의 이름과 표시는 서버로 가지 않는다.
        if "Guest" in request.url + (request.post_data or ""):
            self.problems.append(f"{method} {path} carried the guest name")
        body = json.loads(request.post_data or "{}") if method in ("POST", "PATCH") else {}
        status, answer, go = self.answer(method, path, body)
        if go is not None:
            await route.fulfill(status=302, headers={"Location": self.base + go})
        elif status == 204:
            await route.fulfill(status=204)
        else:
            await route.fulfill(
                status=status, content_type="application/json", body=json.dumps(answer)
            )

    def answer(self, method: str, path: str, body: dict):  # API 하나에 갈래 하나
        """(상태, 답, 보낼 페이지)."""
        login = (401, {"error": "login"}, None)
        if method == "GET" and path.startswith("/api/auth/"):
            company = path.split("/")[3]
            if company not in ("google", "github", "discord"):
                return 404, {"error": "company"}, None
            if self.member is None:
                self.joining = True
                return 302, None, "welcome.html"
            self.session = True
            ok = not self.member["leaving"] and self.member["agreed"] == self.terms
            return 302, None, "" if ok else "login.html"  # ""는 시작 화면이다
        if method == "GET" and path == "/api/terms":
            return 200, {"terms": self.terms_list()}, None
        if method == "GET" and path.startswith("/api/terms/"):
            kind = path.split("/")[3]
            if kind not in self.terms:
                return 404, {"error": "terms"}, None
            text = {"kind": kind, "version": self.terms[kind], "effective": "2027-01-01"}
            return 200, text | {"content": terms_content(kind)}, None
        if method == "GET" and path == "/api/stats":
            return 200, STATS, None
        if method == "POST" and path == "/api/stats/ping":
            if not self.session:
                return login
            self.pings.append(body)
            return 204, None, None
        if method == "GET" and path == "/api/notices":
            notices = [
                {
                    "id": 2,
                    "kind": "maintenance",
                    "title": "점검 안내",
                    "body": "<b>새벽</b>에 잠시 멈춰요.",
                },
                {"id": 1, "kind": "notice", "title": "새 메모리", "body": "메모리가 늘었어요."},
            ]
            return 200, {"notices": notices}, None
        if method == "POST" and path == "/api/signup":
            if not self.joining:
                return 401, {"error": "signup"}, None
            if body.get("nickname") == "운영자":
                return 400, {"error": "nickname_reserved"}, None
            agree = body.get("agree", {})
            if agree.get("age") is not True:
                return 400, {"error": "agree"}, None
            if {kind: agree.get(kind) for kind in self.terms} != self.terms:
                return 409, {"error": "terms_old"}, None
            change = {"after": "2099-01-01T00:00:00+09:00", "tries_left": 3}
            agreed = dict(self.terms)
            self.member = {"nickname": body["nickname"], "company": "google", "change": change,
                           "agreed": agreed, "leaving": False}  # fmt: skip
            self.joining = False
            self.session = True
            return 201, self.me(), None
        if method == "POST" and path == "/api/logout":
            self.session = False
            return 204, None, None
        if not self.session:
            return login
        return self.member_answer(method, path, body)

    def member_answer(self, method: str, path: str, body: dict):  # API 하나에 갈래 하나
        allowed = (method, path) in STOPPED_OK
        if self.stopped and not allowed:
            return 403, {"error": "stopped"}, None
        if self.rename and not allowed and (method, path) != ("PATCH", "/api/me"):
            return 409, {"error": "rename"}, None
        if method == "GET" and path == "/api/me":
            return 200, self.me(), None
        if method == "GET" and path == "/api/stats/me":
            return 200, self.my_stats(), None
        if method == "POST" and path == "/api/me/agree":
            if body != self.terms:
                return 409, {"error": "terms_old"}, None
            self.member["agreed"] = dict(self.terms)
            return 200, self.me(), None
        if method == "PATCH" and path == "/api/me":
            if body.get("nickname") == "남의이름":
                self.member["change"]["tries_left"] -= 1
                return 409, {"error": "nickname_taken"}, None
            self.member["nickname"] = body["nickname"]
            self.rename = None
            self.member["change"] = {"after": "2099-01-01T00:00:00+09:00", "tries_left": 2}
            return 200, self.me(), None
        if method == "POST" and path == "/api/me/leave":
            self.member["leaving"] = True
            self.session = False
            return 200, {"leaving": "2027-01-09"}, None
        if method == "DELETE" and path == "/api/me/leave":
            self.member["leaving"] = False
            return 200, self.me(), None
        if method == "GET" and path == "/api/records/me":
            return 200, {"records": self.records}, None
        if method == "POST" and path == "/api/records":
            return self.take_record(body)
        return 404, {"error": "Not Found"}, None

    def take_record(self, body: dict):
        hash_04 = "sha256:" + hashlib.sha256(MEMORY_04.read_bytes()).hexdigest()
        sent = (
            body.get("memory"),
            body.get("memory_version"),
            body.get("memory_hash"),
            body.get("game_version"),
        )
        if sent != (5, VERSION_04, hash_04, VERSION) or body.get("questions") != 1:
            self.problems.append(f"record sent with wrong memory or version: {sent}")
        logic = body.get("logic")
        record = {
            "memory": 5,
            "memory_version": VERSION_04,
            "current": True,
            "steps": 6,
            "logic": logic,
        }
        self.records = [record]
        answer = {
            "cleared": True,
            "steps": 6,
            "best": 6,
            "new_best": True,
            "fewest_questions": 0,
        }
        return 200, answer, None


async def look(page, name: str, shots: Path | None) -> None:
    """화면 하나를 본다: 옆으로 넘치지 않고, 48px 버튼의 둥글기가 규칙과 같다."""
    await page.evaluate("document.fonts.ready")
    wide = await page.evaluate("""() => [...document.querySelectorAll("body, .page, dialog[open]")]
        .filter((e) => e.scrollWidth > e.clientWidth).map((e) => e.className || e.tagName)""")
    need(not wide, f"{name}: wider than the screen: {wide}")
    corners = await page.evaluate("""() => [...document.querySelectorAll(
        ".narrow button, .ask[open] button")].map((e) => [e.offsetHeight,
        parseFloat(getComputedStyle(e).borderRadius)])""")
    for height, corner in corners:
        need(abs(corner - height * 6 / 64) < 0.1, f"{name}: corner {corner} of {height}")
    if shots:
        await page.screenshot(path=shots / f"{name}.png")


async def check_google_button(page) -> None:
    """Google 버튼은 Google이 정한 색과 글꼴이다."""
    style = await page.eval_on_selector(
        "#google",
        """(e) => { const s = getComputedStyle(e); return [s.backgroundColor, s.borderTopColor,
            s.borderTopWidth, s.color, s.fontFamily, s.fontWeight]; }""",
    )
    want = ["rgb(255, 255, 255)", "rgb(116, 119, 117)", "1px", "rgb(31, 31, 31)"]
    need(style[:4] == want, f"Google button colors are {style[:4]}")
    need(
        style[4].startswith('"Google Sans"') and style[5] == "500",
        f"Google button font is {style[4:]}",
    )
    loaded = await page.evaluate("document.fonts.check('500 14px \"Google Sans\"', 'Google')")
    need(loaded, "Google Sans is not loaded")


async def check_offline(context, base: str, size: str, shots: Path | None) -> None:
    """서버에 닿지 않을 때: 로그인만 꺼지고 나머지는 로그인 없이 돈다."""
    await context.route("**/api/**", lambda route: route.abort())
    page = await context.new_page()
    await page.goto(base + "login.html")
    await expect(page.locator("#login-error")).to_contain_text("서버에 닿지 않아")
    for company in ("google", "github", "discord"):
        await expect(page.locator(f"#{company}")).to_be_disabled()
    await look(page, f"{size}-offline", shots)
    # 로그인 없이 시작은 서버 없이도 시작 화면의 Guest 모습으로 간다.
    await page.click("#as-guest")
    await page.wait_for_url(base)
    await expect(page.locator("#player-name")).to_have_text("Guest")
    await expect(page.locator("#stats-error")).to_be_visible()
    await page.click("#to-board")
    await page.wait_for_url("**/board.html")
    await expect(page.locator(".chip").first).to_be_visible()
    await expect(page.locator("#notices")).to_be_hidden()
    # 처음 온 사람의 `로그인 없이 시작`도 서버 없이 된다.
    await page.evaluate("localStorage.removeItem('guest')")
    await page.goto(base)
    await page.click("#start-guest")
    await expect(page.locator("#player-name")).to_have_text("Guest")
    # 설정은 Guest 모습으로 열려 서버에 닿지 않는다고 알리고, 기억한 키는 그대로 보인다.
    await page.goto(base + "settings.html")
    await expect(page.locator("#guest-name")).to_have_text("Guest")
    await expect(page.locator("#guest-error")).to_contain_text("서버에 닿지 않아요")
    await expect(page.locator("#saved")).to_be_visible()
    need(page.url.endswith("settings.html"), "the offline settings went somewhere else")
    await page.goto(base + "terms.html")
    await expect(page.locator("#paper-error")).to_contain_text("서버에 닿지 않아")
    await page.close()
    await context.unroute("**/api/**")


async def answer_logic(route) -> None:
    """가짜 AI. 검사의 부탁에 메모리 04를 푸는 로직을 적는다."""
    if route.request.method == "OPTIONS":
        await route.fulfill(status=204, headers=fake_ai.CORS)
        return
    body = fake_ai.answer(route.request.post_data, ADD_RIGHT)
    await route.fulfill(status=200, headers=fake_ai.HEADERS, body=body)


async def clear_memory_04(page, base: str) -> None:
    """메모리 04에서 가짜 AI에게 로직을 받아 4배속에 클리어한다. 메시지는 하나 쓴다.
    키는 처음 한 번 저장하고, 그 뒤로는 기억한 키로 들어간다."""
    await page.goto(base + "memory.html?memory=04")
    await page.wait_for_selector("#login[open]")
    if not await page.locator("#saved-list li").count():
        await page.click("#add-key")
        await page.fill("#key", FAKE_KEY)
        await page.fill("#key-name", "검사")
        await page.click("#save-key")
        await page.wait_for_selector("#new-key", state="hidden", timeout=10_000)
    await page.click("#start")
    await page.wait_for_selector("#login", state="hidden", timeout=10_000)
    await page.wait_for_selector(".msg.hint", state="attached", timeout=60_000)
    await page.fill("#message", fake_ai.ASK)
    await page.click("#send")
    await page.wait_for_selector("#logic li >> nth=5", state="attached", timeout=20_000)
    await page.wait_for_selector(f".msg.ai:has-text('{fake_ai.WROTE}')", timeout=30_000)
    need(not await page.is_visible("#real-run"), "the real run shows before a clear")
    while await page.eval_on_selector("#speed", "e => e.textContent") != "4×":
        await page.eval_on_selector("#speed", "e => e.click()")
        await page.wait_for_timeout(100)
    await page.click("#run")
    await page.wait_for_selector("#verdict.match", timeout=15_000)


async def cleared_lines(page, base: str) -> list[int]:
    """보드에서 클리어 표시가 채워진 칩의 차례(0부터). 칩마다 화면 읽기용 `클리어`도 있다."""
    await page.goto(base + "board.html")
    await expect(page.locator(".chip").first).to_be_visible()
    await page.wait_for_timeout(300)
    return await page.eval_on_selector_all(
        ".chip",
        "cs => cs.flatMap((c, i) => c.classList.contains('cleared')"
        " && c.querySelector('.reader')?.textContent === '클리어' ? [i] : [])",
    )


async def check_start_stats(page, size: str, shots: Path | None) -> None:
    """시작 화면 아래의 전체 통계. 메모리는 많이 깬 순이 처음이고 차례를 바꿀 수 있다."""
    await expect(page.locator("#stat-online")).to_have_text("3")
    await expect(page.locator("#stat-visitors")).to_have_text("7")
    await expect(page.locator("#stat-members")).to_have_text("1,234")
    await expect(page.locator("#stat-today")).to_have_text("3")
    rows = page.locator("#memory-clearers li")
    await expect(rows).to_have_count(2)
    # 메모리는 보드와 같은 번호("2-1")로 적는다.
    await expect(rows.first).to_contain_text("2-1 두 수 더하기")
    await page.click("#memory-sort [data-sort=least]")
    await expect(rows.first).to_contain_text("1-1 한 칸 옮기기")
    await page.click("#memory-sort [data-sort=number]")
    await expect(rows.first).to_contain_text("1-1")
    await expect(page.locator("#memory-sort [data-sort=number]")).to_have_attribute(
        "aria-pressed", "true"
    )
    await page.click("#memory-sort [data-sort=most]")
    need(await page.locator("#action-counts").count() == 0, "the start screen still shows actions")
    await page.locator("#memory-clearers").scroll_into_view_if_needed()
    await look(page, f"{size}-start-stats", shots)
    await page.evaluate("document.getElementById('start').scrollTo(0, 0)")


async def check_guest(page, server: FakeServer, base: str, size: str, shots: Path | None) -> None:
    """시작 화면의 세 모습 가운데 처음 온 사람과 로그인 없이 시작한 사람, 아래의 통계, 깬 표시."""
    await page.goto(base)
    await page.evaluate("localStorage.removeItem('guest')")
    await page.reload()
    # 처음 온 사람: 버튼 둘과 작은 글. 오른쪽 위 링크와 안내 창은 없다.
    await expect(page.locator("#choose")).to_be_visible()
    await expect(page.locator("#start-login")).to_have_text("로그인하고 시작")
    need(
        await page.get_attribute("#start-login", "href") == "login.html",
        "로그인하고 시작 does not go to login",
    )
    await expect(page.locator("#start-guest")).to_have_text("로그인 없이 시작")
    await expect(page.locator(".start-note")).to_have_text(
        "로그인하지 않으면 기록이 이 브라우저에만 남아요"
    )
    await expect(page.locator("#player")).to_be_hidden()
    gone = await page.locator("#start-game, #top-account, #guest-ask").count()
    need(gone == 0, "the old start button, top link or guest dialog stays")
    await expect(page.locator("#stat-online")).to_have_text("3")
    await look(page, f"{size}-start", shots)
    await check_start_stats(page, size, shots)
    # 로그인 없이 시작: 페이지를 옮기지 않고 그 자리에 Guest가 보인다. 표시만 남는다.
    await page.click("#start-guest")
    await expect(page.locator("#player-name")).to_have_text("Guest")
    await expect(page.locator("#choose")).to_be_hidden()
    await expect(page.locator("#to-board")).to_have_text("보드로 가기")
    await expect(page.locator("#side-link")).to_have_text("로그인하기")
    need(page.url == base, "로그인 없이 시작 left the start page")
    need(
        await page.get_attribute("#side-link", "href") == "login.html",
        "로그인하기 does not go to login",
    )
    mark = await page.evaluate("localStorage.getItem('guest')")
    named = await page.evaluate("Object.values(localStorage).some((v) => v.includes('Guest'))")
    need(mark == "1" and not named, f"the guest keeps more than one mark: {mark}, {named}")
    await look(page, f"{size}-start-guest", shots)
    # 다음에 와도 바로 이 모습이다.
    await page.reload()
    await expect(page.locator("#player-name")).to_have_text("Guest")
    await page.click("#to-board")
    await page.wait_for_url("**/board.html")
    # Guest의 설정: 로그인 페이지로 보내지 않고 맨 위에 Guest와 로그인하기, 그 아래 키만 보인다.
    await page.goto(base + "settings.html")
    await expect(page.locator("#guest-name")).to_have_text("Guest")
    await expect(page.locator("#guest-login")).to_have_text("로그인하기")
    need(
        await page.get_attribute("#guest-login", "href") == "login.html",
        "로그인하기 in settings does not go to login",
    )
    await expect(page.locator("#guest-error")).to_be_hidden()
    await expect(page.locator("#saved")).to_be_visible()
    for part in ("#member", "#member-end"):
        await expect(page.locator(part)).to_be_hidden()
    need(page.url.endswith("settings.html"), "a guest is sent away from the settings")
    await look(page, f"{size}-settings-guest", shots)
    if size == "pc":
        # 깨면 기록이 서버에 남는다고 알린다. 서버에는 보내지 않고 보드에 클리어가 붙는다.
        await clear_memory_04(page, base)
        await expect(page.locator("#record-note")).to_have_text(
            "로그인하면 이런 기록이 서버에 남아요"
        )
        need(not server.records, "a guest record went to the server")
        need(await cleared_lines(page, base) == [4], "the board does not mark the guest clear")
        stored = await page.evaluate("localStorage.getItem('guest-cleared')")
        need(stored == "[5]", f"the guest keeps more than the cleared ids: {stored}")
    need(not server.pings, "a guest page sent a ping")


async def check_blocked(page, base: str, size: str, shots: Path | None) -> None:
    """영구 정지로 다시 가입을 막은 계정이 돌아오면 안내와 문의 번호를 보인다."""
    await page.goto(base + "login.html?blocked=12")
    await expect(page.locator("#blocked")).to_be_visible()
    await expect(page.locator("#blocked")).to_contain_text("다시 가입할 수 없어요")
    await expect(page.locator("#blocked-number")).to_have_text("12")
    await expect(page.locator("#blocked")).to_contain_text("닉네임 대신 문의 번호")
    await expect(page.locator("#blocked a")).to_have_text("GitHub 이슈")
    need(
        await page.get_attribute("#blocked a", "href")
        == "https://github.com/unqbit/AI_PyGame/issues",
        "the blocked note does not link the issues",
    )
    await look(page, f"{size}-blocked", shots)
    await page.goto(base + "login.html?blocked=%3Cb%3E1")
    await expect(page.locator("#google")).to_be_enabled()
    need(await page.is_hidden("#blocked"), "the blocked note shows for a wrong number")


async def check_first_login(page, base: str, size: str, shots: Path | None) -> None:
    await page.goto(base)
    await page.click("#side-link")
    await page.wait_for_url("**/login.html")
    await expect(page.locator("h1")).to_have_text("로그인")
    await expect(page.locator("#providers button")).to_have_count(3)
    await expect(page.locator("#google")).to_be_enabled()
    await check_google_button(page)
    await look(page, f"{size}-login", shots)

    # 회사에서 실패하고 돌아오면 알린다.
    await page.goto(base + "login.html?error=login")
    await expect(page.locator("#login-error")).to_have_text("로그인하지 못했어요. 다시 해 주세요.")

    # 같은 계정이 이미 로그인되어 있어 모두 로그아웃했으면 그렇게 알린다.
    await page.goto(base + "login.html?error=both")
    await expect(page.locator("#login-error")).to_have_text(
        "이미 로그인되어 있어서 모두 로그아웃했어요. 다시 로그인해 주세요."
    )

    # 로그인 없이 시작하면 시작 화면의 Guest로 가고, 보드에는 공지가 글로만 보인다.
    await page.click("#as-guest")
    await page.wait_for_url(base)
    await expect(page.locator("#player-name")).to_have_text("Guest")
    await page.click("#to-board")
    await page.wait_for_url("**/board.html")
    await expect(page.locator("#notices .notice")).to_have_count(2)
    await expect(page.locator("#notices .maintenance p")).to_have_text("<b>새벽</b>에 잠시 멈춰요.")
    await look(page, f"{size}-board-notices", shots)

    # 회사를 고르지 않고 첫 로그인 주소를 열면 서버가 가입을 받지 않는다.
    await page.goto(base + "welcome.html")
    await page.fill("#nickname", "포인터")
    await page.check("#agree-all")
    await page.click("#join")
    await expect(page.locator("#join-error")).to_contain_text("가입할 시간이 지났어요")

    await page.goto(base + "login.html")
    await page.click("#google")
    await page.wait_for_url("**/welcome.html")
    join, required = page.locator("#join"), page.locator(".required")
    await expect(required).to_have_count(3)
    await expect(page.locator("#agree-list")).to_contain_text("(필수) 개인정보 수집·이용")
    await look(page, f"{size}-welcome", shots)
    await page.check("#agree-all")
    await expect(page.locator(".required:checked")).to_have_count(3)
    await expect(join).to_be_disabled()  # 닉네임이 없다
    for bad in [" 가 ", "포 인터", "포인터!", "😀😀", "가" * 13]:
        await page.fill("#nickname", bad)
        await expect(join).to_be_disabled()
    await page.fill("#nickname", "포인터")
    await expect(join).to_be_enabled()
    for number in range(3):
        await required.nth(number).uncheck()
        await expect(join).to_be_disabled()
        await expect(page.locator("#agree-all")).not_to_be_checked()
        await required.nth(number).check()
    await expect(page.locator("#agree-all")).to_be_checked()
    await look(page, f"{size}-welcome-ready", shots)

    # 서버가 거절하면 까닭을 보이고 그대로 머문다.
    await page.fill("#nickname", "운영자")
    await join.click()
    await expect(page.locator("#join-error")).to_contain_text("쓸 수 없는 닉네임")
    await page.fill("#nickname", "포인터")

    # 전문은 새 탭으로 열리고, 뒤로를 누르면 그 탭이 닫힌다. 적던 것은 그대로다.
    async with page.context.expect_page() as opened:
        await page.click("text=보기 >> nth=0")
    terms = await opened.value
    await expect(terms.locator("h1")).to_have_text("이용약관")
    await expect(terms.locator("#clauses li").first).to_be_visible()
    # 탭이 닫히면서 누르기가 끝나기 전에 페이지가 사라질 수 있다. 닫히기만 하면 된다.
    async with terms.expect_event("close"):
        with contextlib.suppress(PlaywrightError):
            await terms.click("#back")
    await expect(join).to_be_enabled()
    await join.click()
    # 가입하면 시작 화면으로 돌아와 내 닉네임과 설정이 보인다. 비로그인 표시는 지운다.
    await page.wait_for_url(base)
    await expect(page.locator("#player-name")).to_have_text("포인터")
    await expect(page.locator("#side-link")).to_have_text("설정")
    need(
        await page.get_attribute("#side-link", "href") == "settings.html",
        "설정 does not go to the settings",
    )
    need(await page.locator("#my-summary").count() == 0, "my records are on the dashboard")
    need(await page.evaluate("localStorage.getItem('guest')") is None, "the guest mark stays")
    await look(page, f"{size}-start-member", shots)
    # 로그인한 사람은 로그인 화면을 건너뛴다.
    await page.goto(base + "login.html")
    await page.wait_for_url(base)
    await page.click("#to-board")
    await page.wait_for_url("**/board.html")


async def check_settings(page, base: str, size: str, shots: Path | None) -> None:
    """로그인한 사람의 설정: 위에서부터 계정, 내 기록, 기억한 키, 약관, 탈퇴."""
    await page.goto(base + "settings.html")
    await expect(page.locator("#to-terms")).to_be_visible()
    await expect(page.locator("#guest")).to_be_hidden()
    order = await page.evaluate("""() => ["#account-title", "#records-title", "#saved",
        "#terms-title", "#quit"].map((s) => document.querySelector(s))
        .map((e) => e.getBoundingClientRect().top)""")
    need(order == sorted(order), f"the settings parts are out of order: {order}")
    await expect(page.locator("#nickname")).to_have_text("포인터")
    await expect(page.locator("#my-cleared")).to_have_text("0 / 2")
    await expect(page.locator("#my-last")).to_have_text("아직 없어요")
    rows = page.locator("#my-memories tr")
    await expect(rows).to_have_count(2)
    await expect(rows.nth(1)).to_contain_text("2-1 두 수 더하기")
    await expect(rows.nth(1).locator("td").first).to_have_text("아직")
    await expect(rows.nth(1).locator("td").nth(1)).to_have_text("6.2")
    await look(page, f"{size}-settings", shots)

    # 가입한 뒤 24시간은 바꿀 수 없다고 알린다. 가짜 서버가 잠금을 풀어 준다.
    await page.click("#change-nickname")
    await expect(page.locator("#rename-note")).to_contain_text("부터 바꿀 수 있어요")
    await expect(page.locator("#new-nickname")).to_be_disabled()
    await page.click("#rename-no")


async def check_rename(page, server: FakeServer, base: str, size: str, shots: Path | None) -> None:
    server.member["change"] = {"after": "2000-01-01T00:00:00+09:00", "tries_left": 3}
    await page.goto(base + "settings.html")
    await page.click("#change-nickname")
    await expect(page.locator("#rename-note")).to_contain_text("3번 남았어요")
    await page.fill("#new-nickname", "x")
    await expect(page.locator("#rename-yes")).to_be_disabled()
    await page.fill("#new-nickname", "남의이름")
    await page.click("#rename-yes")
    await expect(page.locator("#rename-note")).to_have_text("다른 사람이 쓰는 닉네임이에요.")
    await page.fill("#new-nickname", "새포인터")
    await look(page, f"{size}-rename", shots)
    await page.click("#rename-yes")
    await expect(page.locator("#nickname")).to_have_text("새포인터")

    await page.goto(base + "settings.html")
    for link, title in [("#to-terms", "이용약관"), ("#to-privacy", "개인정보 처리방침")]:
        await page.click(link)
        await expect(page.locator("h1")).to_have_text(title)
        await expect(page.locator("#mine")).to_have_text("2026년 12월 25일에 동의했어요.")
        await expect(page.locator("#effective")).to_have_text("시행일 2027년 1월 1일")
        await expect(page.locator("#clauses li").first).to_be_visible()
        await expect(page.locator("main")).not_to_contain_text(OLD_EDITION)
        await look(page, f"{size}-{link[4:]}", shots)
        await page.click("#back")
        await page.wait_for_url("**/settings.html")

    # 로그아웃하면 시작 화면으로 간다. 다시 로그인하면 첫 로그인 화면은 나오지 않는다.
    await page.goto(base + "settings.html")
    await page.click("#logout")
    await page.wait_for_url("**/index.html")
    await expect(page.locator("#choose")).to_be_visible()
    await page.click("#start-login")
    await page.click("#github")
    await page.wait_for_url(base)
    await expect(page.locator("#player-name")).to_have_text("새포인터")


async def check_changed_terms(
    page, server: FakeServer, base: str, size: str, shots: Path | None
) -> None:
    server.terms["terms"] = 2
    changed = page.locator("#changed")
    # 바뀐 약관에 동의하기 전에는 다른 페이지도 로그인 페이지로 보낸다.
    await page.goto(base + "settings.html")
    await page.wait_for_url("**/login.html")
    await expect(changed).to_be_visible()
    await expect(page.locator("#changed-list > li")).to_have_count(1)
    await expect(page.locator("#changed-list > li")).to_contain_text(
        "이용약관 · 시행일 2027년 1월 1일"
    )
    # 바뀐 점 요약이 비어 있으면 아무것도 보이지 않는다.
    need(await page.locator("#changed-list .changes").count() == 0, "empty changes are shown")
    await page.keyboard.press("Escape")
    await expect(changed).to_be_visible()
    await page.click("#changed-no")
    await expect(changed).to_be_hidden()
    # 동의하지 않으면 로그인되지 않는다. 설정은 Guest 모습이다.
    await page.goto(base + "settings.html")
    await expect(page.locator("#guest-name")).to_have_text("Guest")

    server.changes["terms"] = ["제3조의 문의 창구를 고쳤어요.", "제9조를 더했어요."]
    await page.goto(base + "login.html")
    await page.click("#discord")
    await page.wait_for_url("**/login.html")
    await expect(page.locator("#changed-list .changes li")).to_have_text(server.changes["terms"])
    await look(page, f"{size}-changed", shots)
    await page.click("#changed-yes")
    await expect(page.locator("#agreed")).to_be_visible()
    await look(page, f"{size}-agreed", shots)
    await page.click("#agreed-close")
    await page.wait_for_url(base)
    need(server.member["agreed"]["terms"] == 2, "agreeing did not reach the server")


async def check_quit(page, server: FakeServer, base: str, size: str, shots: Path | None) -> None:
    await page.goto(base + "settings.html")
    await page.click("#quit")
    await look(page, f"{size}-quit", shots)
    await page.click("#quit-no")
    await expect(page.locator("#nickname")).to_have_text("새포인터")
    await page.click("#quit")
    await expect(page.locator("#quit-yes")).to_be_disabled()
    await page.check("#quit-sure")
    await page.click("#quit-yes")
    await page.wait_for_url("**/index.html")
    need(server.member["leaving"] and not server.session, "leaving did not reach the server")

    # 15일 안에 다시 로그인하면 탈퇴 취소와 그대로 나가기만 묻는다.
    leaving = page.locator("#leaving")
    await page.goto(base + "login.html")
    await page.click("#google")
    await page.wait_for_url("**/login.html")
    await expect(leaving).to_be_visible()
    await expect(page.locator("#leaving-note")).to_contain_text("2027년 1월 9일")
    await look(page, f"{size}-leaving", shots)
    await page.keyboard.press("Escape")
    await expect(leaving).to_be_visible()
    await page.click("#leaving-out")
    await expect(leaving).to_be_hidden()
    await expect(page.locator("#google")).to_be_enabled()
    need(server.member["leaving"] and not server.session, "going out cancelled the leave")

    await page.click("#google")
    await page.wait_for_url("**/login.html")
    await page.click("#leaving-cancel")
    await page.wait_for_url(base)
    need(not server.member["leaving"], "cancelling the leave did not reach the server")


async def check_record(page, server: FakeServer, base: str, shots: Path | None) -> None:
    """메모리 04를 가짜 AI가 적은 로직으로 클리어하면 기록을 낸다. 로그인한 동안 보드에는 서버의
    기록만 붙고, 로그인하기 전에 이 브라우저에 남긴 깬 표시는 쓰지 않는다."""
    need(await cleared_lines(page, base) == [], "the board shows guest clears while logged in")
    await clear_memory_04(page, base)
    await expect(page.locator("#record-note")).to_have_text("기록을 남겼어요. 스텝 6")
    need(len(server.records) == 1, f"records sent: {len(server.records)}")
    need(
        server.records[0]["logic"] == ["move 00", "read", "move 01", "add", "move 02", "write"],
        "record logic",
    )
    await page.click("#real-run")
    real_time = re.compile(r"^\d+\.\d{5}ms \((\d+)ns\)$")
    await expect(page.locator("#real-time")).to_have_text(real_time)
    ns = real_time.match(await page.inner_text("#real-time")).group(1)
    need(int(ns) > 0, "the real run time is zero")
    code = await page.inner_text("#real-code")
    need("cursor = 0x00  # 1 이동 00" in code, "the real code does not show the logic")
    need("register = memory[cursor]" in code, "the real code has no read line")
    need(await page.is_visible("#real-code"), "the real code is not shown")
    await page.wait_for_timeout(800)
    squashed = await page.eval_on_selector(
        "#real-code", "e => e.getBoundingClientRect().height + 1 < e.scrollHeight"
    )
    need(not squashed, "the real code box is squashed")
    await look(page, "pc-record", shots)

    # 다시 열면 키를 고르기 전에도 내 최고 기록의 로직이 들어 있다.
    await page.goto(base + "memory.html?memory=04")
    await page.wait_for_selector("#logic li", state="attached", timeout=60_000)
    await expect(page.locator("#record-note")).to_have_text("내 최고 기록은 스텝 6이에요.")
    need(
        await page.locator("#logic li").count() == 6,
        "the best record logic is not on the logic tab",
    )
    need(await cleared_lines(page, base) == [4], "the board does not mark the server record")
    await check_pings(page, server, base)
    await page.goto(base + "settings.html")
    await expect(page.locator("#my-cleared")).to_have_text("1 / 2")
    await expect(page.locator("#my-last")).to_have_text("2026년 12월 25일")
    await expect(page.locator("#my-memories tr").nth(1).locator("td").first).to_have_text("5")
    await look(page, "pc-settings-record", shots)


async def check_pings(page, server: FakeServer, base: str) -> None:
    """로그인한 사람의 페이지는 열 때마다 신호를 보내고, 신호에는 아무것도 담지 않는다."""
    before = len(server.pings)
    need(before >= 1, "a member page sent no ping")
    await page.goto(base + "board.html")
    await expect(page.locator(".chip").first).to_be_visible()
    for _ in range(50):
        if len(server.pings) > before:
            break
        await page.wait_for_timeout(100)
    need(len(server.pings) > before, "the board sent no ping")
    need(all(body == {} for body in server.pings), f"a ping carried something: {server.pings}")

    # 다른 곳의 로그인으로 로그아웃되면 열려 있던 보드가 다음 신호에 알아채고 로그인 페이지로 간다.
    other = await page.context.new_page()
    await other.clock.install()
    await other.goto(base + "board.html")
    await expect(other.locator(".chip").first).to_be_visible()
    server.session = False
    await other.clock.run_for(61_000)
    await other.wait_for_url("**/login.html")
    await other.close()
    server.session = True


async def check_moderation(
    page, server: FakeServer, base: str, size: str, shots: Path | None
) -> None:
    """운영자의 일이 본인에게 보이는 곳: 보드의 내 알림, 정지 중의 설정, 닉네임 바꾸기 요구."""
    hidden = {"at": "2026-12-25", "reason": "남의 로직을 그대로 냈어요", "inquiry": 7,
              "appeal_by": "2027-01-24", "appeal": None}  # fmt: skip
    server.records = [{"memory": 5, "memory_version": VERSION_04, "current": True, "steps": 6,
                       "logic": ["move 00"], "hidden": hidden}]  # fmt: skip
    await page.goto(base + "board.html")
    notices = page.locator("#notices")
    await expect(notices).to_contain_text("메모리 2-1의 기록을 숨겼어요")
    await expect(notices).to_contain_text("통계에서 빠졌어요")
    await expect(notices).to_contain_text("2027년 1월 24일까지 이의가 없으면")
    await expect(notices).to_contain_text("문의 번호 7 · 문의할 때 닉네임 대신 이 번호를")
    link = notices.locator("a").first
    need(
        await link.get_attribute("href") == "https://github.com/unqbit/AI_PyGame/issues",
        "the appeal link does not go to the issues",
    )
    await look(page, f"{size}-my-notices", shots)

    # 영구 정지 중에는 보드가 까닭과 문의 번호를 보이고, 설정에 머물러 탈퇴를 쓸 수 있다.
    server.stopped = True
    server.ban = {"inquiry": 8, "reason": "부정한 기록을 냈어요", "at": "2026-12-25"}
    await page.goto(base + "board.html")
    await expect(notices).to_contain_text("이용이 영구 정지되었어요")
    await expect(notices).to_contain_text("부정한 기록을 냈어요")
    await expect(notices).to_contain_text("탈퇴는 할 수 있어요")
    await expect(notices).to_contain_text("문의 번호 8")
    need(await notices.locator(".stop a").count() == 1, "the ban notice has no contact link")
    await look(page, f"{size}-stopped", shots)
    await page.goto(base + "settings.html")
    await expect(page.locator("#quit")).to_be_visible()
    await page.wait_for_timeout(300)
    need(page.url.endswith("settings.html"), "a stopped member is sent away from the settings")
    server.stopped = False
    server.ban = None
    server.records = []

    # 닉네임 바꾸기 요구는 새 닉네임을 정해야 시작 화면으로 간다.
    server.rename = {"at": "2026-12-25", "reason": "다른 사람을 흉내 낸 이름이에요"}
    await page.goto(base + "board.html")
    await page.wait_for_url("**/login.html")
    dialog = page.locator("#must-rename")
    await expect(dialog).to_be_visible()
    await expect(page.locator("#must-rename-why")).to_contain_text("다른 사람을 흉내 낸 이름이에요")
    await page.keyboard.press("Escape")
    await expect(dialog).to_be_visible()
    await expect(page.locator("#must-rename-yes")).to_be_disabled()
    await page.fill("#must-rename-name", "새이름")
    await look(page, f"{size}-must-rename", shots)
    await page.click("#must-rename-yes")
    await page.wait_for_url(base)
    need(server.rename is None and server.member["nickname"] == "새이름", "the forced rename")


async def check_member_offline(page, server: FakeServer, base: str, shots: Path | None) -> None:
    """로그인한 사람이 서버에 닿지 않을 때: 베껴 둔 표시를 보이고, 그때 깬 것은 올리지 않으며,
    다시 닿으면 서버 기록만 보이고 다시 깨야 한다고 알린다. 로그아웃하면 표시를 지운다."""
    server.records = []
    need(await cleared_lines(page, base) == [], "the board keeps a mark the server lost")
    server.down = True
    await clear_memory_04(page, base)
    await expect(page.locator("#record-note")).to_have_text(
        "서버에 닿지 않아 이번 클리어는 기록되지 않아요"
    )
    need(await cleared_lines(page, base) == [4], "the offline clear is not marked")
    server.down = False
    need(await cleared_lines(page, base) == [], "the board shows an offline clear after reconnect")
    await expect(page.locator("#notices")).to_contain_text("않았어요: 메모리 2-1.")
    await expect(page.locator("#notices")).to_contain_text("다시 깨야 기록에 남아요")
    need(not server.records, "an offline clear went to the server")
    await look(page, "pc-lost", shots)
    await page.goto(base + "settings.html")
    await page.click("#logout")
    await page.wait_for_url("**/index.html")
    kept = await page.evaluate("localStorage.getItem('member-cleared')")
    need(kept is None, "the member marks stay after logout")


def watch_console(message, problems: list[str]) -> None:
    """우리 페이지의 콘솔 오류를 모은다. 401 같은 답은 브라우저가 적지만 페이지가 다루는
    답이라 넘어가고, 메모리 페이지는 Python 런타임이 적는 글이 섞여 보지 않는다."""
    if message.type != "error" or message.text.startswith("Failed to load resource"):
        return
    url = message.location.get("url", "")
    if "memory.html" in url or "/cdn/" in url:
        return
    problems.append(f"console: {message.text}")


async def main(base: str, shots: Path | None) -> int:
    if shots:
        shots.mkdir(parents=True, exist_ok=True)
    problems: list[str] = []
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        for size, (width, height) in SIZES.items():
            context = await browser.new_context(
                viewport={"width": width, "height": height}, device_scale_factor=2
            )

            def watch(request):
                if not request.url.startswith((base, "data:", AI)):
                    problems.append(f"request to {request.url}")

            context.on("request", watch)
            await check_offline(context, base, size, shots)
            server = FakeServer(base)
            await context.route("**/api/**", server.handle)
            await context.route(AI + "**", answer_logic)
            page = await context.new_page()
            page.on("pageerror", lambda e: problems.append(f"page error: {e}"))
            page.on("console", lambda m: watch_console(m, problems))
            await check_guest(page, server, base, size, shots)
            await check_blocked(page, base, size, shots)
            await check_first_login(page, base, size, shots)
            await check_settings(page, base, size, shots)
            await check_rename(page, server, base, size, shots)
            await check_changed_terms(page, server, base, size, shots)
            await check_quit(page, server, base, size, shots)
            if size == "pc":
                await check_record(page, server, base, shots)
            await check_moderation(page, server, base, size, shots)
            if size == "pc":
                await check_member_offline(page, server, base, shots)
            problems.extend(server.problems)
            await context.close()
        await browser.close()
    print("\n".join(problems) or "ok")
    return 1 if problems else 0


if __name__ == "__main__":
    folder = Path(sys.argv[2]) if len(sys.argv) > 2 else None
    sys.exit(asyncio.run(main(sys.argv[1], folder)))
