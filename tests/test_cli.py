import io
import json
import urllib.error

import pytest

from aipygame import cli, terminal_ai

KEY = "sk-test-not-a-real-key"


def run_cli(monkeypatch, capsys, answers, keys=()):
    """터미널 판을 이 입력들로 끝까지 돌리고 화면에 나온 글을 돌려준다.
    입력이 다 떨어지면 Ctrl+D를 누른 것처럼 끝난다."""
    answers = list(answers)
    keys = list(keys)

    def fake_input(prompt=""):
        print(prompt, end="")
        if not answers:
            raise EOFError
        return answers.pop(0)

    monkeypatch.setattr("builtins.input", fake_input)
    monkeypatch.setattr("getpass.getpass", lambda prompt="": keys.pop(0))
    cli.main()
    return capsys.readouterr().out


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def fake_network(monkeypatch, answer):
    """urlopen 대신 answer(request)를 부른다. 보낸 요청을 모두 적어 둔다."""
    sent = []

    def urlopen(request, timeout):
        sent.append(request)
        return FakeResponse(json.dumps(answer(request)).encode())

    monkeypatch.setattr("urllib.request.urlopen", urlopen)
    return sent


def test_commands_clear_the_first_memory(monkeypatch, capsys):
    out = run_cli(
        monkeypatch,
        capsys,
        ["1", "0", "1", "move 00", "read", "move 01", "write", "", "", "", "", ""],
    )
    assert "스텝 4 / 4" in out and "클리어! 4스텝" in out
    assert out.rstrip().endswith("끝낼게요.")


def test_the_practice_ai_writes_the_logic_without_a_key(monkeypatch, capsys):
    sent = fake_network(monkeypatch, lambda request: pytest.fail("보내면 안 된다"))
    out = run_cli(
        monkeypatch, capsys, ["1", "0", "2", "move 00, read, move 01, write", "", "", "", ""]
    )
    assert terminal_ai.FAKE_DONE in out and "클리어! 4스텝" in out
    assert sent == []


def test_the_practice_ai_explains_itself_when_it_cannot_read(monkeypatch, capsys):
    out = run_cli(monkeypatch, capsys, ["1", "0", "2", "01에 복사해 줘"])
    assert terminal_ai.FAKE_HELP in out


def test_wrong_numbers_ask_again_without_an_error(monkeypatch, capsys):
    out = run_cli(monkeypatch, capsys, ["9", "x", "1", "99", "0", "7", ""])
    assert out.count("목록에 있는 번호를 넣어 주세요.") == 3
    assert "메뉴에 있는 것을 골라 주세요." in out
    assert "Traceback" not in out


def test_ctrl_c_ends_quietly(monkeypatch, capsys):
    def press_ctrl_c(prompt=""):
        raise KeyboardInterrupt

    monkeypatch.setattr("builtins.input", press_ctrl_c)
    cli.main()
    assert capsys.readouterr().out.rstrip().endswith("끝낼게요.")


def test_a_wrong_number_of_lines_tells_why(monkeypatch, capsys):
    out = run_cli(monkeypatch, capsys, ["1", "0", "1", "점프", ""])
    assert "1줄: 이 메모리에서 쓸 수 없는 명령이에요: 점프" in out


def anthropic_models(request):
    return {"data": [{"id": "claude-haiku-5-5"}, {"id": "claude-opus-5-5"}]}


def test_the_anthropic_key_is_checked_by_listing_models(monkeypatch, capsys):
    calls = []

    def answer(request):
        calls.append(request)
        if len(calls) == 1:
            raise urllib.error.HTTPError(request.full_url, 401, "no", {}, None)
        return anthropic_models(request)

    def urlopen(request, timeout):
        return FakeResponse(json.dumps(answer(request)).encode())

    monkeypatch.setattr("urllib.request.urlopen", urlopen)
    out = run_cli(monkeypatch, capsys, ["2", "2"], keys=["wrong-key", KEY])
    assert "키가 맞지 않아요." in out
    assert "  1 claude-opus-5-5\n  2 claude-haiku-5-5" in out
    assert "메모리를 골라 주세요." in out
    for request in calls:
        assert request.full_url == "https://api.anthropic.com/v1/models?limit=1000"
        assert request.get_method() == "GET"
    assert calls[1].get_header("X-api-key") == KEY
    assert KEY not in out and "wrong-key" not in out


def test_the_key_goes_only_to_the_chosen_company(monkeypatch, capsys):
    def answer(request):
        if request.full_url.endswith("/messages"):
            return {"content": [{"type": "text", "text": "안녕하세요"}], "stop_reason": "end_turn"}
        return anthropic_models(request)

    sent = fake_network(monkeypatch, answer)
    out = run_cli(monkeypatch, capsys, ["2", "1", "0", "2", "안녕"], keys=[KEY])
    assert "[AI] 안녕하세요" in out
    message = sent[-1]
    assert message.full_url == "https://api.anthropic.com/v1/messages"
    assert message.get_header("Anthropic-beta") == "server-side-fallback-2026-07-01"
    body = json.loads(message.data)
    assert "betas" not in body and body["model"] == "claude-opus-5-5"
    assert all(request.full_url.startswith("https://api.anthropic.com/") for request in sent)
    assert KEY not in out and KEY not in message.data.decode()


def test_a_failed_request_says_why_without_the_key(monkeypatch, capsys):
    def answer(request):
        if request.full_url.endswith("/messages"):
            raise urllib.error.URLError("down")
        return anthropic_models(request)

    fake_network(monkeypatch, answer)
    out = run_cli(monkeypatch, capsys, ["2", "1", "0", "2", "안녕"], keys=[KEY])
    assert "AI에 닿지 못했어요." in out and "5를 누르면 다시 보내요." in out
    assert KEY not in out and "Traceback" not in out


def test_openai_keys_use_the_bearer_header(monkeypatch, capsys):
    sent = fake_network(monkeypatch, lambda request: {"data": [{"id": "gpt-b"}, {"id": "gpt-a"}]})
    out = run_cli(monkeypatch, capsys, ["3", "1"], keys=[KEY])
    assert "  1 gpt-a\n  2 gpt-b" in out
    assert sent[0].full_url == "https://api.openai.com/v1/models?limit=1000"
    assert sent[0].get_header("Authorization") == f"Bearer {KEY}"


def test_the_local_ai_needs_no_key_and_stays_on_this_computer(monkeypatch, capsys):
    sent = fake_network(monkeypatch, lambda request: {"data": [{"id": "small"}]})
    run_cli(monkeypatch, capsys, ["4", "", "1"])
    assert sent[0].full_url == "http://127.0.0.1:11434/v1/models?limit=1000"
    assert sent[0].get_header("Authorization") is None


def test_memories_are_chosen_by_their_hex_number(monkeypatch, capsys):
    memories = [{"number": 3, "title": "셋"}, {"number": 10, "title": "열"}]
    answers = ["0", "0a"]
    monkeypatch.setattr("builtins.input", lambda prompt="": answers.pop(0))
    assert cli.choose_memory(memories)["title"] == "열"
    out = capsys.readouterr().out
    assert "  03 셋\n  0A 열" in out and "목록에 있는 번호를 넣어 주세요." in out


def test_the_how_to_speaks_of_the_terminal(monkeypatch, capsys):
    out = run_cli(monkeypatch, capsys, ["1", "0"])
    assert cli.HOW_TO_HERE in out and "▶" not in out
