import json
import os

import pytest

from tzacol import host
from tzacol.cli import main

DOCKERFILE = ".devcontainer/Dockerfile"
COMPOSE = ".devcontainer/docker-compose.yml"


def snapshot(folder):
    return {str(p.relative_to(folder)): p.read_bytes() for p in folder.rglob("*") if p.is_file()}


def test_check_writes_nothing(declare):
    folder = declare(languages={"python": "3.14"})
    before = snapshot(folder)
    assert main(["check"]) == 0
    assert snapshot(folder) == before


def test_generating_twice_changes_nothing(declare, capsys):
    folder = declare(databases={"postgresql": "18"}, team={"coordinator": "claude"})
    assert main(["generate"]) == 0
    before = snapshot(folder)
    capsys.readouterr()
    assert main(["generate"]) == 0
    assert snapshot(folder) == before
    assert "up to date" in capsys.readouterr().out


def test_no_database_means_no_database(declare):
    folder = declare()
    main(["generate"])
    text = (folder / COMPOSE).read_text()
    assert "depends_on" not in text and "postgres" not in text and "ports:" not in text


def test_no_agent_means_no_agent(declare):
    folder = declare(languages={"python": "3.14"})
    main(["generate"])
    assert "claude" not in (folder / DOCKERFILE).read_text()
    assert not (folder / "AGENTS.md").exists()


def test_a_piece_brings_what_it_requires(declare):
    folder = declare(team={"coordinator": "codex"})
    main(["generate"])
    assert "COPY --from=node:24" in (folder / DOCKERFILE).read_text()


def test_removing_a_piece_removes_its_files(declare):
    folder = declare(team={"coordinator": "claude"})
    main(["generate"])
    policy = folder / ".devcontainer/claude/managed-settings.json"
    assert policy.exists()
    declare()
    main(["generate"])
    assert not policy.exists()


def test_a_file_edited_by_hand_stops_everything(declare, capsys):
    folder = declare()
    main(["generate"])
    (folder / DOCKERFILE).write_text("FROM mine\n")
    declare(languages={"python": "3.14"})
    before = snapshot(folder)
    assert main(["generate"]) == 3
    assert snapshot(folder) == before
    assert "-FROM mine" in capsys.readouterr().err
    assert main(["generate", "--overwrite"]) == 0
    assert "FROM python:3.14" in (folder / DOCKERFILE).read_text()


def test_windows_line_endings_are_not_an_edit(declare):
    folder = declare()
    main(["generate"])
    path = folder / COMPOSE
    path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
    assert main(["generate"]) == 0


def test_the_project_files_are_never_replaced(declare, capsys):
    folder = declare(method="idd", team={"coordinator": "claude"})
    (folder / "AGENTS.md").write_text("mine\n")
    main(["generate"])
    assert (folder / "AGENTS.md").read_text() == "mine\n"
    assert "RULES.md" in capsys.readouterr().out
    (folder / "intent/INTENT.md").write_text("our intent\n")
    main(["generate", "--overwrite"])
    assert (folder / "intent/INTENT.md").read_text() == "our intent\n"


def test_ports_avoid_the_ones_in_use_and_then_stay(declare, monkeypatch):
    folder = declare(databases={"postgresql": "18", "redis": "8"})
    monkeypatch.setenv("TZACOL_USED_PORTS", "5432,5433,22")
    main(["generate"])
    env = host.read(folder / ".devcontainer/.env")
    assert (env["POSTGRESQL_PORT"], env["REDIS_PORT"]) == ("5434", "6379")
    monkeypatch.setenv("TZACOL_USED_PORTS", "5434,6379")  # now it is the environment itself
    main(["generate"])
    assert host.read(folder / ".devcontainer/.env") == env


def test_values_of_this_computer_survive_odd_characters(tmp_path):
    values = {"TZACOL_GIT_NAME": 'Ana "Nita" $HOME \\ Ñ', "TZACOL_BRIDGE": "C:/Users/a b/bridge"}
    host.write(tmp_path, values)
    assert host.read(tmp_path / ".devcontainer/.env") == values


def test_the_bridge_is_read_only_only_on_the_way_in(declare):
    folder = declare()
    main(["generate"])
    text = (folder / COMPOSE).read_text()
    assert text.count("read_only: true") == 1
    assert text.index("target: /state/in\n") < text.index("read_only: true") < text.index("target: /state/out\n")


def test_the_generated_utilities_can_run(declare):
    folder = declare()
    main(["generate"])
    assert os.access(folder / ".devcontainer/bin/tz-bridge", os.X_OK)


def test_a_missing_manifest_says_what_to_do(project, capsys):
    assert main(["check"]) == 2
    assert "tzacol init" in capsys.readouterr().err


def test_broken_json_says_the_line(project, capsys):
    (project / "tzacol.json").write_text('{\n "name": \n}')
    assert main(["check"]) == 2
    assert "line 3" in capsys.readouterr().err


@pytest.mark.parametrize("lang", ["en", "es"])
def test_init_without_questions(project, monkeypatch, lang):
    monkeypatch.setenv("TZACOL_LANG", lang)
    (project / "package.json").write_text('{"dependencies": {"pg": "8"}}')
    assert main(["init", "--yes"]) == 0
    data = json.loads((project / "tzacol.json").read_text())
    assert data["languages"] == {"node": "24"} and data["databases"] == {"postgresql": "18"}
    assert data["architecture"]["structure"] == "existing"
    assert main(["init", "--yes"]) == 1


def test_nothing_from_the_ssh_folder_is_mounted(declare):
    folder = declare(team={"coordinator": "claude"})
    main(["generate"])
    text = (folder / COMPOSE).read_text()
    assert ".ssh" not in text and "SSH_AUTH_SOCK" not in text
    assert "gh auth setup-git" not in (folder / ".devcontainer/bin/tz-setup").read_text()
