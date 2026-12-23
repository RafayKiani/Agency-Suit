"""CLI behaviour: no-command, chat commands, missing files, setup."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import main as cli
from app.config import Settings
from app.storage import RunStore


def settings(tmp_path):
    return Settings(database_path=tmp_path / "runs.db")


def test_no_command_does_not_error(capsys):
    assert cli.main([]) == 0
    out = capsys.readouterr().out
    assert "python3 main.py chat" in out or "chat mode" in out
    assert "error" not in out.lower()


def test_meet_without_subcommand_does_not_error(capsys):
    assert cli.main(["meet"]) == 0
    assert "meet transcript examples/meeting_transcript.txt" in capsys.readouterr().out


def test_terminal_commands_are_detected():
    assert cli.parse_terminal_command("python3 main.py doctor") == ["doctor"]
    assert cli.parse_terminal_command("python main.py agents") == ["agents"]
    assert cli.parse_terminal_command("./main.py history") == ["history"]
    assert cli.parse_terminal_command("doctor") == ["doctor"]
    assert cli.parse_terminal_command("approve 3") == ["approve", "3"]


def test_normal_tasks_are_not_commands():
    assert cli.parse_terminal_command("Tailor my resume for a role in Dubai") is None
    assert cli.parse_terminal_command("Build a clinic booking app for a doctor") is None
    assert cli.parse_terminal_command("Check the history of my applications") is None


def test_chat_doctor_runs_doctor_not_a_task(tmp_path, capsys):
    s = settings(tmp_path)
    argv = cli.parse_terminal_command("python3 main.py doctor")
    assert cli.handle_chat_command(argv, s) == "handled"
    out = capsys.readouterr().out
    assert "doctor" in out
    assert "Goal:" not in out
    assert RunStore(s.database_path).history() == []


def test_chat_serve_is_redirected_not_a_task(tmp_path, capsys):
    s = settings(tmp_path)
    argv = cli.parse_terminal_command("python3 main.py serve")
    assert cli.handle_chat_command(argv, s) == "handled"
    out = capsys.readouterr().out
    assert "terminal command" in out
    assert RunStore(s.database_path).history() == []


def test_missing_transcript_gives_clear_message(tmp_path, capsys):
    code = cli.cmd_transcript(settings(tmp_path), str(tmp_path / "transcript.txt"))
    out = capsys.readouterr().out
    assert code == 1
    assert "not found" in out
    assert "examples/meeting_transcript.txt" in out
    assert "Traceback" not in out


def test_empty_transcript_gives_clear_message(tmp_path, capsys):
    empty = tmp_path / "transcript.txt"
    empty.write_text("   \n", encoding="utf-8")
    code = cli.cmd_transcript(settings(tmp_path), str(empty))
    assert code == 1
    assert "empty" in capsys.readouterr().out


def test_core_requirements_have_no_cryptography():
    root = Path(__file__).resolve().parent.parent
    core = (root / "requirements.txt").read_text(encoding="utf-8").lower()
    assert "google-auth" not in core
    assert "cryptography" not in [
        line.split("#")[0].strip() for line in core.splitlines()
    ]
    assert (root / "requirements-google.txt").exists()
