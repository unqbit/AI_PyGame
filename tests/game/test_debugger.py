from aipygame.debugger import FRAMES_PER_CYCLE, SPEEDS, Debugger, cycle_frames, step_marks
from aipygame.mcu import run
from aipygame.memlang.parse import parse_logic

SOLUTION = ["move 00", "read", "move 01", "write"]
ALL = ["move", "read", "write", "add", "skip"]


def frames_of(lines, cells=(3, 0, 0, 0)):
    """메모리 없이 memlang만으로 만든 실행 기록."""
    return run(parse_logic(lines, ALL), list(cells), readonly=[], most_steps=16)


def loaded(lines):
    debugger = Debugger()
    debugger.load(frames_of(lines))
    return debugger


def test_cycles_follow_the_commands():
    frames = frames_of(SOLUTION)
    assert step_marks(frames) == [0, 2, 5, 7, 10]
    assert len(cycle_frames(frames)) == 11


def test_the_debugger_knows_no_game():
    # 게임, AI, 웹을 모른다. 실행 기록만 받는다.
    debugger = loaded(SOLUTION)
    assert debugger.last() == 10 and debugger.steps() == 4 and debugger.frame()["cursor"] is None


def test_play_moves_one_cycle_when_the_time_comes():
    debugger = loaded(SOLUTION)
    debugger.play()
    debugger.tick()
    assert debugger.position == 1
    for _ in range(FRAMES_PER_CYCLE):
        debugger.tick()
    assert debugger.position == 1
    debugger.tick()
    assert debugger.position == 2


def test_a_cycle_lasts_as_long_as_the_debugger_says():
    # 화면의 움직임이 이 길이에서 시간을 세므로, 재생이 실제로 옮겨 가는 간격과 같아야 한다.
    for speed, frames in [(0.5, 19), (1, 10), (2, 5), (4, 3)]:
        debugger = loaded(SOLUTION)
        debugger.set_speed(speed)
        debugger.play()
        debugger.tick()
        ticks = 0
        while debugger.position == 1:
            debugger.tick()
            ticks += 1
        assert debugger.cycle_length() == frames == ticks


def test_playing_to_the_end_stops_and_is_remembered():
    debugger = loaded(SOLUTION)
    debugger.play()
    for _ in range(FRAMES_PER_CYCLE * 20):
        debugger.tick()
    assert debugger.at_end() and not debugger.playing and debugger.ended
    debugger.play()  # 끝에서 누르면 처음부터 한다
    assert debugger.position == 0 and debugger.playing


def test_an_empty_run_never_ends():
    debugger = loaded([])
    debugger.play()
    debugger.tick()
    assert debugger.at_end() and not debugger.ended


def test_the_limit_is_the_last_finished_command_unless_all_is_open():
    debugger = loaded(SOLUTION)
    debugger.seek(4)  # 읽기의 주소 사이클
    assert debugger.limit(open_all=False) == 2
    assert debugger.limit(open_all=True) == 10


def test_seek_stays_inside_the_run():
    debugger = loaded(SOLUTION)
    debugger.seek(99)
    assert debugger.position == 10
    debugger.seek(-3)
    assert debugger.position == 0


def test_lines_show_their_cycles_and_where_they_start():
    debugger = loaded(SOLUTION)
    ranges = debugger.line_cycles(SOLUTION)
    assert [(line["from"], line["to"]) for line in ranges] == [(1, 2), (3, 5), (6, 7), (8, 10)]
    assert debugger.first_cycle_of(2) == 5


def test_only_known_speeds_are_kept():
    debugger = Debugger()
    debugger.set_speed(3)
    assert debugger.speed == 1
    debugger.set_speed(SPEEDS[-1])
    assert debugger.speed == 4


def test_the_speed_stays_with_a_new_run():
    debugger = loaded(SOLUTION)
    debugger.set_speed(2)
    debugger.load(frames_of(["move 01"]))
    assert debugger.speed == 2 and debugger.position == 0


def test_footprints_follow_the_cursor_up_to_the_furthest_cycle():
    debugger = loaded(["move 00", "read", "move 02", "move 01", "write"])
    debugger.seek(7)
    assert debugger.footprints() == [0, 2]
    debugger.seek(1)
    assert debugger.footprints() == [0, 2]
