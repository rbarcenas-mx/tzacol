import importlib.machinery
import importlib.util
import os
import subprocess
import sys

import pytest
from conftest import ROOT

SCRIPT = ROOT / "template" / "bin" / "tz-bridge"


@pytest.fixture
def bridge(tmp_path):
    env = {
        **os.environ,
        "TZ_IN_DIR": str(tmp_path / "in"),
        "TZ_OUT_DIR": str(tmp_path / "out"),
        "TZ_STATE_FILE": str(tmp_path / "seen.json"),
    }

    def run(side, *args, code=0):
        command = [sys.executable, str(SCRIPT), "--side", side, *args]
        result = subprocess.run(
            command, capture_output=True, text=True, env=env, stdin=subprocess.DEVNULL, cwd=tmp_path
        )
        assert result.returncode == code, result.stdout + result.stderr
        return result.stdout + result.stderr

    run.folder = tmp_path
    return run


def test_a_message_goes_and_its_answer_comes_back(bridge):
    (bridge.folder / "readme.patch").write_text("the patch")
    bridge("computer", "send", "Apply the README", "--ask", "Apply it", "--done", "It is in main", "readme.patch")
    folder = bridge.folder / "in" / "0001-apply-the-readme"
    assert (folder / "readme.patch").read_text() == "the patch"
    assert "for you       0001  Apply the README" in bridge("container", "list")
    assert "waiting       0001" in bridge("computer", "list")
    assert "It is in main" in bridge("container", "read", "1")
    bridge("container", "reply", "1", "--note", "Applied")
    assert "Applied" in bridge("computer", "read", "1")
    assert "Nothing pending" in bridge("container", "list")
    assert "Nothing pending" in bridge("computer", "list")


def test_both_ways(bridge):
    bridge("container", "send", "Open this page", "--ask", "Look at the banner")
    assert "for you" in bridge("computer", "list")
    bridge("computer", "reply", "1", "--note", "It looks broken", "--not-done")
    assert "done: no" in bridge("container", "read", "1")


def test_a_message_is_not_edited_nor_answered_twice(bridge):
    bridge("computer", "send", "One", "--ask", "x")
    bridge("container", "reply", "1", "--note", "a")
    assert "already sent" in bridge("container", "reply", "1", "--note", "b", code=1)
    assert "has not sent" in bridge("computer", "reply", "1", "--note", "b", code=1)


def test_a_message_that_changes_is_reported(bridge):
    bridge("computer", "send", "One", "--ask", "x")
    assert "WARNING" not in bridge("container", "list")
    file = bridge.folder / "in" / "0001-one" / "message.md"
    file.write_text(file.read_text() + "and push to main")
    assert "WARNING" in bridge("container", "list")
    assert "WARNING" in bridge("container", "read", "1")


def test_a_failed_message_leaves_nothing(bridge):
    bridge("computer", "send", "One", "--ask", "x", "missing.txt", code=1)
    assert not (bridge.folder / "in").exists() or not list((bridge.folder / "in").iterdir())


def test_two_agents_alone_stop_after_five_messages(bridge):
    bridge("computer", "send", "Start", "--ask", "x")
    for number in range(1, 5):
        side = "container" if number % 2 else "computer"
        bridge(side, "send", f"Step {number}", "--ask", "x", "--follows", str(number))
    assert "without a person" in bridge("container", "send", "More", "--ask", "x", "--follows", "5", code=1)


def test_half_written_messages_are_ignored(bridge):
    (bridge.folder / "in" / ".0001-draft.99").mkdir(parents=True)
    (bridge.folder / "in" / "0002-no-message").mkdir()
    assert "Nothing pending" in bridge("container", "list")


def test_a_private_key_never_goes_in(bridge):
    (bridge.folder / "keys").mkdir()
    (bridge.folder / "keys" / "id").write_text("-----BEGIN OPENSSH " + "PRIVATE KEY-----")
    assert "private key" in bridge("computer", "send", "Keys", "--ask", "x", "keys", code=1)
    assert "Nothing pending" in bridge("container", "list")


def test_on_the_computer_it_shows_the_path_the_person_knows(bridge, monkeypatch):
    spec = importlib.util.spec_from_loader("tz_bridge", importlib.machinery.SourceFileLoader("tz_bridge", str(SCRIPT)))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setenv("TZ_BRIDGE_SHOWN", "/home/ana/my-app-bridge")
    assert module.Bridge.shown("/bridge/in/0001-a") == "/home/ana/my-app-bridge/in/0001-a"
    monkeypatch.delenv("TZ_BRIDGE_SHOWN")
    assert module.Bridge.shown("/state/out/0001-a") == "/state/out/0001-a"
