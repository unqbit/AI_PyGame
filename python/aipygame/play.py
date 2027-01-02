"""메모리 하나의 플레이: 시작값 고르기, 판정, 클리어, 다시 하기, 클리어 후 칩에서 실행, 메시지 수.

로직은 AI만 대화로 적는다(chat.py). 로그인 판에서 기록이 있으면 내 최고 기록의
로직을 비어 있을 때만 미리 넣는다.
로직이 바뀔 때마다 검증한다: 화면의 시작값 한 벌과 다른 시작값 OTHERS벌로
실행해 보고, 모두 맞아야 일치다. 화면에는 화면 시작값의 실행만 보인다(debugger.py).
실행이 마지막 사이클에 한 번 닿았고 검증이 일치면 클리어다.
빈 로직은 아무것도 실행하지 않고 판정하지도 않는다.

깬 기록은 여기서 남기지 않는다. 남길 기록(record)만 만들고, 페이지가 이 브라우저에 남기며
로그인 판은 서버에도 낸다.
"""

import math
import random

from aipygame import earned, lang, rules, wasm
from aipygame.debugger import Debugger

OTHERS = 7  # 화면의 시작값 말고 검증에 더 쓰는 시작값 수


class Play:
    """메모리 하나를 하는 동안의 로직, 판정, 메시지 수."""

    def __init__(self, memory: dict, rng=None):
        self.memory = memory
        self.rng = rng or random.Random()  # noqa: S311 - 보안이 아니라 시작값을 고르는 데 쓴다
        self.test = None  # 메모리의 첫 테스트(시작값과 기대값). 판정과 AI에게 알리는 것의 기준이다
        self.shown = None  # 화면의 테스트. 처음과 다시 하기에는 첫 테스트이고, 새 값으로 바뀐다
        self.debugger = Debugger()
        self.chips = 0  # 칩에서 실행을 누른 수. 늦게 온 결과를 가르는 번호로 쓴다
        self.new_play()

    def new_play(self) -> None:
        """메모리를 처음부터: 빈 로직, 빈 칸 이름, 메시지 수 처음대로, 새 시작값."""
        self.logic = []
        self.names = []  # 칸에 붙인 이름(names.py). 화면에만 보이고 판정과 기록에는 없다
        self.messages_used = 0  # AI에게 보낸 플레이어 메시지 수
        self.replayed = False  # 메시지를 다 쓴 뒤 실행을 처음부터 다시 보여 줬는가
        self.choose_tests()
        self.judge()

    def choose_tests(self) -> None:
        """첫 테스트와 검증에 더 쓸 다른 테스트를 고른다. 화면은 첫 테스트로 돌아온다."""
        tests = self.memory["tests"]
        self.test = tests[0]
        self.shown = self.test
        rest = tests[1:]
        self.others = self.rng.sample(rest, min(OTHERS, len(rest)))

    def can_change_values(self) -> bool:
        """새 값으로 바꿀 다른 테스트가 있는가."""
        return bool(self.others)

    def new_values(self) -> None:
        """화면의 시작값과 기대값을 검증에 쓰는 다른 테스트 하나로 바꾸고 그 값으로 다시 보인다.
        로직, 메시지 수, 판정, 기록, AI에게 알리는 것은 그대로다. 검증에 쓰는 테스트에서만 고르므로
        화면의 결과가 판정과 어긋나지 않는다."""
        choices = [test for test in [self.test, *self.others] if test is not self.shown]
        if not choices:
            return
        self.shown = self.rng.choice(choices)
        self.result = self.run_shown()
        ended = self.debugger.ended
        self.debugger.load(self.result["frames"])
        self.debugger.ended = ended  # 클리어는 새 값으로 바꿔도 그대로다
        self.chip = None
        self.real_ns = None

    def run_shown(self) -> dict:
        """화면의 테스트로 돌린 실행."""
        if self.shown is self.test:
            return self.first
        return rules.judge(self.memory, self.logic, self.shown)

    # ---- 로직과 판정 ----

    def set_logic(self, logic: list[dict]) -> None:
        """로직을 바꾸고 다시 판정한다."""
        self.logic = logic
        self.judge()

    def set_names(self, names: list[dict]) -> None:
        """칸 이름을 바꾼다. 로직, 판정, 재생 자리는 그대로다."""
        self.names = names

    def fill_logic(self, lines: list[str], expanded: list[str] | None = None) -> None:
        """로직이 비어 있을 때만 이 줄들을 넣는다. 내 기록의 로직에 쓴다.
        지금 읽을 수 없는 로직(쓸 수 없게 된 얻은 명령 등)이면 기본 명령으로 펼친 줄(expanded)을
        넣고, 그것도 읽을 수 없으면 비워 둔다."""
        if self.logic or not lines:
            return
        try:
            logic = rules.parse_logic(self.memory, lines)
        except ValueError:
            if not expanded:
                return
            try:
                logic = rules.parse_expanded(self.memory, expanded)
            except ValueError:
                return
        self.set_logic(logic)

    def judge(self) -> None:
        """지금 로직을 첫 시작값과 다른 시작값으로 검증하고, 재생을 처음으로 돌린다."""
        self.first = rules.judge(self.memory, self.logic, self.test)  # 첫 테스트로 돌린 실행
        others = [rules.judge(self.memory, self.logic, test) for test in self.others]
        self.other_matched = all(result["matched"] for result in others)
        self.matched = self.first["matched"] and self.other_matched  # 검증 결과
        self.result = self.run_shown()  # 화면에 보이는 실행
        self.debugger.load(self.result["frames"])
        self.reported = False  # 이 로직의 불일치를 AI에게 알렸는가
        self.chip = None  # 페이지에 보내고 결과를 기다리는 웹어셈블리 모듈. 없으면 None
        self.real_ns = None  # 칩에서 한 번 실행한 시간(ns)
        self.made = None  # 이 로직의 기록. 클리어한 뒤 처음 물을 때 만든다

    def cleared(self) -> bool:
        """클리어했는가: 실행이 끝까지 한 번 닿았고 검증이 일치다."""
        return self.debugger.ended and self.matched

    def limit(self) -> int:
        """앞뒤로 갈 수 있는 가장 먼 사이클. 클리어 전에는 진행한 곳까지다."""
        return self.debugger.limit(self.cleared())

    def take_mismatch(self) -> bool:
        """실행이 끝까지 닿았는데 불일치면 로직마다 한 번만 True다. AI에게 이유를 묻는 데 쓴다."""
        if self.reported or not self.debugger.ended:
            return False
        self.reported = True
        return not self.matched

    def record(self) -> dict | None:
        """클리어한 로직의 기록: 기본 명령으로 펼친 글과, 메모리의 첫 테스트로 돌린 스텝 수.
        서버가 스텝을 같은 시작값으로 센다. 클리어 전에는 None이다."""
        if not self.cleared():
            return None
        if self.made is None:
            frames = rules.judge(self.memory, self.logic, self.memory["tests"][0])["frames"]
            self.made = {"lines": rules.expanded_lines(self.logic), "steps": len(frames) - 1}
        return self.made

    def other_starts(self) -> bool:
        """화면의 시작값에서는 맞았고 다른 시작값에서만 틀렸는가."""
        return self.result["matched"] and not self.matched

    def broke(self) -> bool:
        """화면의 실행이 끝까지 돌지 못하고 중간에 멈췄는가. 그러면 불일치가 아니라 오류다."""
        return self.result["frames"][-1]["error"]

    def first_other_starts(self) -> bool:
        """첫 시작값에서는 맞았고 다른 시작값에서만 틀렸는가. AI에게 알릴 때 쓴다.
        화면이 새 값이어도 AI에게 가는 말이 바뀌지 않는다."""
        return self.first["matched"] and not self.other_matched

    def first_broke(self) -> bool:
        """첫 시작값의 실행이 중간에 멈췄는가. AI에게 알릴 때 쓴다."""
        return self.first["frames"][-1]["error"]

    def endless(self) -> bool:
        """화면의 실행이 끝나지 않고 스텝 상한에 걸려 멈췄는가."""
        last = self.result["frames"][-1]
        return last["error"] and last["stop"] == lang.text("game.mcu.step_limit")

    def error(self) -> dict | None:
        """화면의 실행이 멈춘 줄(0부터)과 화면에 보일 까닭. 멈추지 않았으면 None이다.
        끝없이 돈 실행은 줄을 말하지 않는다. 어느 한 줄이 망가진 것이 아니기 때문이다."""
        last = self.result["frames"][-1]
        if not last["error"]:
            return None
        text = last["stop"]
        if not self.endless():
            text = lang.text("game.play.broke_at", number=last["line"] + 1, reason=text)
        return {"line": last["line"], "text": text}

    def warning(self) -> str | None:
        """재생이 닿기 전에 미리 보일 오류 한 줄. 어느 줄에서 멈추는지만 말하고 까닭은 말하지
        않는다. 멈추지 않는 로직이면 None이다."""
        if not self.broke():
            return None
        if self.endless():
            return lang.text("game.play.no_end")
        return lang.text("game.play.error_at", number=self.result["frames"][-1]["line"] + 1)

    def stop(self) -> None:
        """재생을 멈추고, 아직 알리지 않은 불일치도 버린다. 메모리를 나갈 때 쓴다."""
        self.debugger.pause()
        self.reported = True

    def real_run(self) -> dict:
        """클리어한 로직을 화면의 시작값으로 도는 웹어셈블리 모듈로 옮기고, 페이지에 보낼 것을
        돌려준다: 번호, 모듈의 바이트, 칸 수. 누를 때마다 새로 만들고 남기지 않는다."""
        if not self.cleared():
            raise ValueError(lang.text("game.play.clear_first"))
        expanded, _ = earned.expand(self.logic)
        cells = rules.start_cells(self.memory, self.shown)
        self.chips += 1
        code = wasm.module(expanded, cells)
        self.chip = {"number": self.chips, "code": list(code), "size": len(cells)}
        self.real_ns = None
        return self.chip

    def chip_done(self, number: int, ns: float, cells: list[int]) -> None:
        """페이지가 모듈을 돌린 결과를 받는다. 끝난 칸이 재생의 마지막 칸과 같아야 시간을 보인다.
        기다리는 모듈의 번호가 아니면(로직이나 값이 그새 바뀌었으면) 버린다."""
        if self.chip is None or number != self.chip["number"]:
            return
        self.chip = None
        if cells != self.result["frames"][-1]["cells"]:
            raise ValueError(lang.text("game.play.code_differs"))
        if not math.isfinite(ns) or ns <= 0:
            raise ValueError(lang.text("game.play.code_differs"))
        self.real_ns = ns

    # ---- 메시지 수 ----

    def messages_left(self):
        """더 보낼 수 있는 메시지 수."""
        return rules.messages_left(self.memory, self.messages_used)

    def check_message(self, text: str) -> None:
        """제한을 넘는 메시지면 ValueError다."""
        rules.check_message(self.memory, self.messages_used, text)

    def count_message(self) -> None:
        self.messages_used += 1

    def uncount_message(self) -> None:
        """AI에게 닿지 못한 메시지를 메시지 수에서 뺀다."""
        self.messages_used -= 1

    def replay_after_last_message(self) -> None:
        """마지막 메시지를 썼으면 실행을 처음부터 한 번 보여 결과를 알린다."""
        if self.messages_left() == 0 and not self.replayed:
            self.replayed = True
            self.debugger.replay()
