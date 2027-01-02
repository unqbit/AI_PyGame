"""메모리 페이지와 게임을 잇는다: 고른 메모리 하나를 받아 열고, 부를 때마다 한 프레임을 돌린다.

화면의 버튼(동작)을 받아 플레이(play.py)와 재생기(debugger.py), AI 대화(chat.py)에 넘기고,
화면에 보일 값을 모아 페이지에 보낸다. 이 파일은 화면도 브라우저도 모른다.
페이지와는 Page가 받은 page 객체의 함수로만 이야기한다.
페이지는 1초에 30번쯤 Game.update를 부른다. 재생 속도는 이 횟수로 센다.

화면은 셋이다.

    loading  페이지가 메모리를 보내기를 기다린다. 플레이도 대화도 없다
    state    메모리를 하는 중이다. 플레이와 대화가 돈다
    done     메모리를 나갔거나 열지 못했다. 아무것도 하지 않는다
"""

import json

from aipygame import demos, earned, lang, rules
from aipygame.chat import Chat
from aipygame.debugger import SPEEDS, Debugger
from aipygame.memories import memory_from_raw
from aipygame.play import Play

UPDATES_PER_SECOND = 30  # 페이지가 1초에 Game.update를 부르는 횟수


def cycle_ms(debugger: Debugger) -> int:
    """재생기의 지금 속도에서 한 사이클의 길이(ms). 화면과 설명의 움직임은 이것의 80%다."""
    return round(debugger.cycle_length() * 1000 / UPDATES_PER_SECOND)


def play_clock(cycles: int) -> str:
    """1배속으로 그 사이클까지 재생하는 데 드는 시간. 동영상처럼 "1:26" 꼴이다.
    속도를 바꿔도 같다. 재생 막대의 시간 글이 쓴다."""
    seconds = cycles * Debugger().cycle_length() // UPDATES_PER_SECOND
    return f"{seconds // 60}:{seconds % 60:02d}"


def play_time(play: Play) -> str:
    """재생 막대의 시간 글: 지금 자리와 전체("0:12 / 1:26").
    끝나지 않는 로직은 전체가 "끝 없음"이다."""
    debugger = play.debugger
    whole = lang.text("game.play.endless_time") if play.endless() else play_clock(debugger.last())
    return f"{play_clock(debugger.position)} / {whole}"


def memory_from_page(raw: dict) -> dict:
    """페이지가 보낸 메모리 하나(웹 빌드가 만든 memories/NN.json)를 다시 검사해 읽는다.
    빌드가 더한 메모리 번호(number), 화면에 보이는 번호(place)와 페이지가 더한 얻은 명령의
    몸통(earned)도 붙인다."""
    number = raw["number"]
    place = raw["place"]
    if not isinstance(number, int) or not isinstance(place, str):
        raise ValueError("memory file: number or place is wrong")
    memory = memory_from_raw(raw, f"memory {number}")
    memory["number"] = number
    memory["place"] = place
    memory["earned"] = earned.read_bodies(raw.get("earned"))
    return memory


def to_page(value) -> str:
    """값을 ASCII 글자만 쓴 JSON으로 바꿔 페이지에 넘긴다. 한글 같은 글자는 \\uXXXX가 된다."""
    return json.dumps(value, ensure_ascii=True)


def from_page(raw):
    """페이지가 준 JSON 글을 값으로 바꾼다. 페이지가 준 것이 없으면 None이다."""
    return json.loads(raw) if raw else None


class Page:
    """웹 페이지와 주고받는 창구. 값은 늘 ASCII JSON 글로 오간다.

    page는 아래에서 부르는 함수(ready, takeMemory, show 등)를 가진 객체다. 시험에서는
    같은 이름의 함수를 가진 가짜 객체를 넣는다.
    """

    def __init__(self, page):
        self.page = page

    # ---- 화면 ----

    def ready(self) -> None:
        """게임이 돌기 시작했다고 알린다."""
        self.page.ready()

    def take_memory(self) -> dict | None:
        """페이지가 받아 온 메모리: {"ok": True, "memory": ...} 또는 {"ok": False, "error": ...}."""
        return from_page(self.page.takeMemory())

    def show_error(self, text: str) -> None:
        """메모리를 열 수 없는 이유를 보인다."""
        self.page.showError(to_page(text))

    def leave(self) -> None:
        """메모리를 다 정리했으니 페이지가 보드로 가도 된다고 알린다."""
        self.page.leave()

    # ---- 대화창 ----

    def settings(self) -> dict | None:
        """키 고르기 창에서 고른 제공사와 모델. 키를 고르기 전에는 None이다."""
        return from_page(self.page.settings())

    def switch_ai(self) -> dict | None:
        """AI 바꾸기로 새로 고른 키를 쓰기 시작하게 하고, 그 제공사와 모델을 받는다."""
        return from_page(self.page.switchAI())

    def offer(self, choices: list[str]) -> None:
        """AI에게 닿지 못했을 때 고칠 길을 보인다: "resend", "change". 빈 목록이면 숨긴다."""
        self.page.offer(to_page(choices))

    def take_player_message(self) -> str | None:
        return from_page(self.page.takePlayerMessage()) or None

    def say(self, speaker: str, text: str) -> None:
        self.page.say(to_page({"speaker": speaker, "text": text}))

    def demos(self, shown: dict) -> None:
        """설명서의 명령 이름을 누르면 뜰 움직임: {"cycle_ms", "commands": {명령 id: 데모}}."""
        self.page.demos(to_page(shown))

    def clear(self) -> None:
        self.page.clearLog()

    def give_back(self, text: str) -> None:
        """거절된 메시지를 입력 칸에 돌려놓아 플레이어가 줄여 보낼 수 있게 한다."""
        self.page.giveBack(to_page(text))

    def set_busy(self, busy: bool) -> None:
        self.page.setBusy(to_page(busy))

    def send(self, body: dict) -> None:
        """AI에게 보낼 요청을 페이지에 넘긴다. 실제로 보내는 것은 페이지다."""
        self.page.request(to_page(body))

    def take_response(self) -> dict | None:
        return from_page(self.page.takeResponse())

    # ---- 메모리 화면 ----

    def take_action(self) -> dict | None:
        """화면에서 누른 버튼 하나의 동작(재생, 일시정지, 나가기 등)."""
        return from_page(self.page.takeAction())

    def show(self, state: dict) -> None:
        self.page.show(to_page(state))

    def run_chip(self, chip: dict) -> None:
        """웹어셈블리 모듈을 페이지에 넘긴다: {"number", "code", "size"}. 페이지는 그것을 켜서
        돌리고, 걸린 시간과 끝난 칸을 {"do": "chip_done", "number", "ns", "cells"}로 돌려준다."""
        self.page.runChip(to_page(chip))


class Game:
    """메모리 페이지의 화면을 정하고, 그 화면이 할 일을 부를 때마다 한 번 한다."""

    def __init__(self, page):
        self.page = Page(page)
        self.screen = "loading"
        self.play = None
        self.chat = None
        self.notice = ""  # 거절된 동작의 이유. 다음 동작에서 지운다
        self.last_shown = None  # 페이지에 마지막으로 보낸 화면 값
        self.page.ready()

    def update(self) -> None:
        if self.screen == "loading":
            self.load()
        elif self.screen == "state":
            self.update_state()

    def load(self) -> None:
        """페이지가 메모리를 보냈으면 연다. 열 수 없으면 그 이유를 보인다."""
        sent = self.page.take_memory()
        if sent is None:
            return
        try:
            if not sent["ok"]:
                raise ValueError(sent["error"])
            memory = memory_from_page(sent["memory"])
        except (ValueError, KeyError, TypeError) as err:
            self.page.show_error(str(err))
            self.screen = "done"
            return
        self.play = Play(memory)
        # 설명서보다 먼저 보낸다. 페이지가 설명서의 명령 이름을 누를 수 있게 그린다.
        shown = {"cycle_ms": cycle_ms(Debugger()), "commands": demos.memory_demos(memory)}
        self.page.demos(shown)
        self.chat = Chat(self.page, self.play)
        self.screen = "state"
        self.show()

    def update_state(self) -> None:
        """한 프레임: 눌린 버튼을 모두 하고, 재생과 대화를 한 번씩 돌리고, 화면을 보낸다.
        대화가 재생을 처음으로 돌리면 그 첫 장면이 다음 재생 전에 화면에 간다."""
        action = self.page.take_action()
        while action is not None:
            if action.get("do") == "leave":
                self.leave()
                return
            self.handle(action)
            action = self.page.take_action()
        self.play.debugger.tick()
        self.chat.update()
        self.show()

    # ---- 버튼 ----

    def handle(self, action: dict) -> None:
        """동작 하나를 한다. 거절은 화면에 글로 보인다."""
        self.notice = ""
        try:
            self.do_action(action)
        except ValueError as err:
            self.notice = str(err)

    def do_action(self, action: dict) -> None:
        """페이지가 보낸 동작 하나를 맡을 곳에 넘긴다. 모르는 동작은 하지 않는다."""
        do = action.get("do")
        debugger = self.play.debugger
        if do == "retry":
            self.new_play()
        elif do == "change_ai":
            self.chat.change_ai()
            self.new_play()
        elif do == "resend":
            self.chat.resend()
        elif do == "record":
            # 이 브라우저에 남은 내 기록의 로직
            # 플래시 메모리의 카드와 다시 들어온 메모리가 보낸다
            # 로직을 읽을 수 없으면 기본 명령으로 펼친 줄(expanded)을 대신 넣는다
            lines = [str(line) for line in action["lines"]]
            expanded = [str(line) for line in action.get("expanded") or []]
            self.play.fill_logic(lines, expanded)
        elif do == "real_run":
            self.page.run_chip(self.play.real_run())
        elif do == "chip_done":
            cells = [int(value) for value in action["cells"]]
            self.play.chip_done(int(action["number"]), float(action["ns"]), cells)
        elif do == "new_values":
            self.play.new_values()
        elif do == "run":
            debugger.play()
        elif do == "stop":
            debugger.pause()
        elif do == "speed":
            debugger.set_speed(action["value"])
        elif do == "seek":
            self.seek(int(action["to"]))
        elif do == "line":
            self.go_to_line(int(action["index"]))

    def new_play(self) -> None:
        """메모리를 처음부터 하고, 대화도 새로 연다."""
        self.play.new_play()
        self.chat.start_play()

    def seek(self, position: int) -> None:
        """그 사이클로 간다. 클리어 전에는 진행한 곳보다 멀리 가지 않는다."""
        debugger = self.play.debugger
        debugger.pause()
        debugger.seek(min(position, max(self.play.limit(), debugger.position)))

    def go_to_line(self, index: int) -> None:
        """누른 줄의 첫 사이클로 간다. 클리어 전에 아직 가지 않은 줄이면 그대로다."""
        debugger = self.play.debugger
        position = debugger.first_cycle_of(index)
        if position <= self.play.limit():
            debugger.pause()
            debugger.seek(position)

    def leave(self) -> None:
        """메모리를 나간다. 재생과 대화를 멈춰서, 나간 뒤에는 AI에게 아무것도 가지 않는다."""
        self.play.stop()
        self.chat.end()
        self.screen = "done"
        self.page.leave()

    # ---- 화면 ----

    def show(self) -> None:
        """화면 값이 바뀌었으면 페이지에 보낸다. 페이지는 이것만 보고 그린다."""
        shown = self.screen_values()
        if shown != self.last_shown:
            self.page.show(shown)
            self.last_shown = shown

    def screen_values(self) -> dict:
        """화면에 보일 지금 상태를 모두 모은다."""
        play = self.play
        debugger = play.debugger
        frame = debugger.frame()
        # 판정은 실행이 마지막 사이클에 닿은 뒤, 마지막 사이클에서만 보인다.
        # 중간에 멈춘 실행은 오류이고, 끝까지 돌고 답이 다를 때만 불일치다.
        verdict = None
        if debugger.ended and debugger.at_end():
            if play.broke():
                verdict = "error"
            elif play.matched:
                verdict = "match"
            else:
                verdict = "mismatch"
        texts = [rules.shown_line(line) for line in play.logic]
        joined = [index for index, line in enumerate(play.logic) if "body" in line]
        goals = sorted(play.shown["expected"])
        return {
            "readonly": play.memory["readonly"],
            "expected_addresses": goals,
            # 정답 보기를 켜면 목적지 칸에 보일 값. 화면의 시작값의 기대값이다
            "expected_values": [play.shown["expected"][address] for address in goals],
            "new_values": play.can_change_values(),  # 새 값 버튼을 누를 수 있는가
            "limits": play.memory["limits"],
            "message_bytes": rules.MESSAGE_BYTES,  # 메시지 하나의 바이트 상한
            "left": play.messages_left(),
            "used": play.messages_used,
            "logic": debugger.line_cycles(texts),
            "chapters": debugger.chapters(texts, joined),
            "lines": [line["text"] for line in play.logic],
            "position": debugger.position,
            "total": debugger.last(),
            "marks": debugger.marks,
            "step": debugger.step_at(debugger.position),
            "steps": debugger.steps(),
            "time": play_time(play),  # 재생 막대의 시간 글
            # 오류가 나는 로직이면 재생이 닿기 전부터 판정 자리에 보일 한 줄. 닿은 뒤와 아니면 None
            "warning": play.warning() if verdict != "error" else None,
            "cells": frame["cells"],
            "cursor": frame["cursor"],
            "register": frame["register"],
            "carry": frame["carry"],
            "aim": frame["aim"],
            "move": frame["move"],
            "line": frame["line"],
            "limit": play.limit(),
            "cleared": play.cleared(),
            "playing": debugger.playing,
            "speed": debugger.speed,
            "speeds": list(SPEEDS),
            # 지금 속도의 한 사이클 길이(ms). 화면의 움직임은 이것의 80%다
            "cycle_ms": cycle_ms(debugger),
            "verdict": verdict,
            "other": verdict == "mismatch" and play.other_starts(),
            # 오류면 멈춘 줄과 그 까닭({line, text}). 아니면 None
            "error": play.error() if verdict == "error" else None,
            "notice": self.notice,
            "real_ns": play.real_ns,
            "record": play.record(),
        }


def self_check() -> bool:
    """이 기기에서 Python이 규칙대로 도는지 아주 작은 로직 하나로 본다.

    00 칸의 3을 읽어 01 칸에 쓰고, 01 칸의 값을 더해 02 칸에 쓴다. 결과가 맞으면 True다.
    """
    memory = {"size": 4, "readonly": []}
    lines = ["move 00", "read", "move 01", "write", "add", "move 02", "write"]
    test = {"start": {0: 3}, "expected": {1: 3, 2: 6}}
    return rules.judge(memory, rules.parse_logic(memory, lines), test)["matched"]
