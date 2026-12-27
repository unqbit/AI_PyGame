"""터미널에서 하는 Explain It to Me. web.py가 웹 화면을 잇듯이 이 파일은 터미널을 잇는다.
게임의 규칙, 진행, 대화는 웹과 같은 파일(play.py, chat.py와 그 아래 층)을 그대로 쓴다.

    cd python
    python -m aipygame.cli

AI를 고르고, 메모리를 고르고, 명령을 직접 쓰거나 AI에게 말해서 로직을 만든다.
명령은 AI가 쓰는 것과 같이 영어 id로 쓰고("move 00", "read"), 화면에는 "이동 00"처럼 보인다.
Enter를 누를 때마다 명령 하나씩 실행하고, 끝에서 기대값과 같으면 클리어다.
"""

import getpass

from aipygame import rules, terminal_ai
from aipygame.ai_chat import MODELS
from aipygame.ai_prompt import HOW_TO
from aipygame.chat import Chat
from aipygame.memlang.language import form_of
from aipygame.memlang.parse import hex_address, shown_line
from aipygame.memories import load_memories
from aipygame.play import Play

AIS = [
    ("연습용 AI (키 없음)", {"provider": "fake", "api_format": "anthropic", "model": MODELS[-1]}),
    ("Anthropic", {"provider": "anthropic", "api_format": "anthropic"}),
    ("OpenAI", {"provider": "openai", "api_format": "openai"}),
    ("내 컴퓨터의 AI (키 없음, 이 컴퓨터의 주소만)", {"provider": "local", "api_format": "openai"}),
]
LOCAL_PORT = 11434  # 내 컴퓨터의 AI가 흔히 쓰는 포트(Ollama)
SPEAKERS = {"ai": "AI", "system": "알림", "hint": "도움말"}
HOW_TO_HERE = "하는 법: 명령을 쓰거나 AI에게 어떻게 풀지 말해요. Enter마다 명령 하나씩 실행돼요."
MENU = (
    "[Enter] 한 단계  1 명령 쓰기  2 AI에게 말하기  3 처음부터 보기  4 다시 하기  0 메모리 고르기"
)


# ---- 묻기 ----


def ask_number(question: str, numbers: list[int]) -> int:
    """목록에 있는 번호를 받을 때까지 묻는다."""
    while True:
        text = input(question).strip()
        if text.isdigit() and int(text) in numbers:
            return int(text)
        print("목록에 있는 번호를 넣어 주세요.")


def choose(title: str, names: list[str]) -> int:
    """이름 목록을 번호와 함께 보이고 하나를 고르게 한다. 고른 것의 차례(0부터)를 돌려준다."""
    print(title)
    for number, name in enumerate(names, start=1):
        print(f"  {number} {name}")
    return ask_number("번호: ", list(range(1, len(names) + 1))) - 1


# ---- 시작 화면: AI와 키와 모델 ----


def choose_ai() -> tuple[dict, str]:
    """쓸 AI를 고른다. 고른 AI(chat.py가 읽는 모양)와 키를 돌려준다. 키가 없으면 빈 글이다."""
    chosen = dict(AIS[choose("어떤 AI와 할까요?", [name for name, _ in AIS])][1])
    if chosen["provider"] == "fake":
        return chosen, ""
    while True:
        key = ""
        if chosen["provider"] == "local":
            ask_port(chosen)
        else:
            key = ask_key()
        try:
            models = terminal_ai.list_models(chosen, key)
        except ValueError as err:
            print(err)
            continue
        if not models:
            print("쓸 수 있는 모델이 없어요.")
            continue
        chosen["model"] = models[choose("어떤 모델을 쓸까요?", models)]
        return chosen, key


def ask_port(chosen: dict) -> None:
    """내 컴퓨터의 AI가 듣는 포트를 묻는다. 주소는 늘 이 컴퓨터(127.0.0.1)다."""
    text = input(f"내 컴퓨터의 AI 포트 (Enter면 {LOCAL_PORT}): ").strip()
    chosen["port"] = int(text) if text.isdigit() else LOCAL_PORT


def ask_key() -> str:
    """키를 화면에 보이지 않게 받는다. 키는 이 변수에만 있고 어디에도 적지 않는다."""
    while True:
        key = getpass.getpass("API 키 (입력해도 보이지 않아요): ").strip()
        if key:
            return key
        print("키를 넣어 주세요.")


def choose_memory(memories: list[dict]) -> dict:
    """메모리를 번호(16진수 두 자리)로 고른다. 00은 0으로 넣어도 된다."""
    print()
    print("메모리를 골라 주세요.")
    by_number = {}
    for memory in memories:
        number = hex_address(memory["number"])
        by_number[number] = memory
        print(f"  {number} {memory['title']}")
    while True:
        text = input("번호: ").strip().upper().zfill(2)
        if text in by_number:
            return by_number[text]
        print("목록에 있는 번호를 넣어 주세요.")


# ---- 대화창 ----


class TerminalPage:
    """chat.py가 웹 페이지에 하던 일을 터미널에서 한다. 보낼 것은 바로 보내고 답을 받아 둔다."""

    def __init__(self, chosen: dict, key: str):
        self.chosen = chosen
        self.key = key
        self.message = None  # 플레이어가 AI에게 할 말. 보내면 None이 된다
        self.response = None  # AI의 답. 읽으면 None이 된다

    def settings(self) -> dict:
        return self.chosen

    def switch_ai(self) -> dict:
        self.chosen, self.key = choose_ai()
        return self.chosen

    def say(self, speaker: str, text: str) -> None:
        """대화창 대신 터미널에 쓴다. 웹의 하는 법은 터미널의 하는 법으로 바꾼다.
        플레이어의 말은 이미 화면에 있어 다시 쓰지 않는다."""
        if speaker in SPEAKERS:
            print(f"\n[{SPEAKERS[speaker]}] {text.replace(HOW_TO, HOW_TO_HERE)}")

    def clear(self) -> None:
        print()

    def offer(self, choices: list[str]) -> None:
        if "resend" in choices:
            print("5를 누르면 다시 보내요. 6을 누르면 AI를 바꿔요.")
        elif choices:
            print("6을 눌러 AI를 바꿔 주세요.")

    def take_player_message(self):
        message, self.message = self.message, None
        return message

    def give_back(self, text: str) -> None:
        print("줄여서 다시 말해 주세요.")

    def set_busy(self, busy: bool) -> None:
        if busy:
            print("AI의 답을 기다려요...")

    def send(self, body: dict) -> None:
        self.response = terminal_ai.send(self.chosen, self.key, body)

    def take_response(self):
        response, self.response = self.response, None
        return response


def talk(chat: Chat) -> None:
    """대화를 한 차례 끝까지 돌린다. 답을 기다리는 동안 계속 읽는다."""
    chat.update()
    while chat.waiting:
        chat.update()


# ---- 메모리 화면 ----


def cell_row(name: str, values: list[str]) -> str:
    """이름과 칸마다의 값 한 줄. 한글은 터미널에서 두 칸을 차지해 이름 뒤를 그만큼 덜 띄운다."""
    gap = " " * (8 - 2 * len(name))
    return name + gap + " ".join(f"{value:>3}" for value in values)


def draw_machine(machine: dict, expected: dict) -> None:
    """칸, 커서, 기대값, 레지스터, 올림을 그린다. 실행 기록의 프레임도 키가 같아 그대로 그린다."""
    size = len(machine["cells"])
    print(cell_row("주소", [hex_address(address) for address in range(size)]))
    print(cell_row("값", [str(value) for value in machine["cells"]]))
    print(
        cell_row("커서", ["^" if machine["cursor"] == address else "" for address in range(size)])
    )
    if expected:
        print(cell_row("기대값", [str(expected.get(address, "")) for address in range(size)]))
    register = "-" if machine["register"] is None else machine["register"]
    print(f"레지스터 {register}   올림 {'켜짐' if machine['carry'] else '꺼짐'}")


def draw_logic(logic: list[dict], line) -> None:
    """로직을 줄 번호와 함께 쓴다. 방금 실행한 줄(line)에 >를 붙인다."""
    print("로직")
    if not logic:
        print("  (비어 있어요)")
    for index, command in enumerate(logic):
        mark = ">" if index == line else " "
        print(f" {mark}{index + 1} {shown_line(command)}")


def draw(play: Play) -> None:
    """메모리 화면: 칸, 로직, 스텝, 판정."""
    debugger = play.debugger
    step = debugger.step_at(debugger.position)
    frame = debugger.frames[step]
    print()
    draw_machine(frame, play.test["expected"])
    draw_logic(play.logic, frame["line"])
    print(f"스텝 {step} / {debugger.steps()}")
    if frame["stop"]:
        print(f"멈췄어요: {frame['stop']}")
    if debugger.ended and debugger.at_end():
        print(verdict(play))


def verdict(play: Play) -> str:
    if play.cleared():
        return f"클리어! {play.debugger.steps()}스텝"
    if play.other_starts():
        return "화면의 값에서는 맞지만 다른 시작값에서 틀려요."
    return "기대값과 달라요."


def step_forward(play: Play) -> None:
    """명령 하나만큼 앞으로 간다."""
    debugger = play.debugger
    if debugger.at_end():
        print("끝까지 왔어요. 3을 누르면 처음부터 봐요.")
        return
    debugger.next_step()


def write_logic(play: Play) -> None:
    """명령을 한 줄씩 받아 로직으로 만든다. 빈 줄이면 끝이다."""
    print("명령을 영어로 한 줄에 하나씩 쓰세요. 다 쓰면 빈 줄에서 Enter.")
    for command in rules.commands_for(play.memory):
        print(f"  {form_of(command):<14}{command['ko']['name']}")
    lines = []
    while True:
        line = input(f"{len(lines) + 1}: ").strip()
        if not line:
            break
        lines.append(line)
    try:
        play.set_logic(rules.parse_logic(play.memory, lines))
    except ValueError as err:
        print(err)


def do_choice(choice: str, play: Play, chat: Chat) -> bool:
    """메뉴에서 고른 일을 한다. 메모리를 나가면 False다."""
    if choice == "":
        step_forward(play)
    elif choice == "1":
        write_logic(play)
    elif choice == "2":
        chat.page.message = input("AI에게: ").strip() or None
    elif choice == "3":
        play.debugger.seek(0)
    elif choice == "4":
        play.new_play()
        chat.start_play()
    elif choice == "5":
        chat.resend()
    elif choice == "6":
        chat.change_ai()
        play.new_play()
        chat.start_play()
    elif choice == "0":
        play.stop()
        chat.end()
        return False
    else:
        print("메뉴에 있는 것을 골라 주세요.")
    return True


def play_memory(memory: dict, page: TerminalPage) -> None:
    """메모리 하나를 나갈 때까지 한다."""
    play = Play(memory)
    chat = Chat(page, play)
    talk(chat)
    while True:
        draw(play)
        if not do_choice(input(f"\n{MENU}\n> ").strip(), play, chat):
            return
        talk(chat)


def main() -> None:
    memories = [memory for memory in load_memories() if rules.is_ready(memory)]
    try:
        print("Explain It to Me (터미널)")
        page = TerminalPage(*choose_ai())
        while True:
            play_memory(choose_memory(memories), page)
    except (KeyboardInterrupt, EOFError):
        print("\n끝낼게요.")


if __name__ == "__main__":
    main()
