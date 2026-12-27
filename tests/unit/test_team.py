import json

from tzacol.cli import main

ROLE = ".devcontainer/claude/agents/implementer.md"
MODEL = ".devcontainer/claude/managed-settings.d/model.json"
ADVERSARY = ".devcontainer/adversary/adversary.json"
RULES = ".devcontainer/RULES.md"
SCRIPT = ".devcontainer/bin/tz-adversary"


def team(mode, coordinator="claude", **roles):
    return {"mode": mode, "coordinator": coordinator, **roles}


def test_solo_has_no_other_roles(declare):
    folder = declare(team=team("solo"))
    main(["generate"])
    assert not any((folder / path).exists() for path in (ROLE, ADVERSARY, SCRIPT))
    assert "## Team" not in (folder / RULES).read_text()


def test_a_team_has_an_implementer_with_its_model(declare):
    folder = declare(team=team("team", implementer={"engine": "claude", "model": "sonnet"}))
    main(["generate"])
    assert "\nmodel: sonnet\n" in (folder / ROLE).read_text()
    assert "`implementer` agent" in (folder / RULES).read_text()
    assert not (folder / ADVERSARY).exists()


def test_without_a_model_nothing_names_one(declare):
    folder = declare(team=team("team"))
    main(["generate"])
    assert "model" not in (folder / ROLE).read_text().split("---")[1]
    assert json.loads((folder / MODEL).read_text()) == {}


def test_the_model_of_the_coordinator_also_counts_in_solo(declare):
    folder = declare(team=team("solo", {"engine": "claude", "model": "opus"}))
    main(["generate"])
    assert json.loads((folder / MODEL).read_text()) == {"model": "opus"}


def test_the_adversary_runs_with_nothing_it_can_change(declare):
    adversary = {"engine": "codex", "model": "a-model", "effort": "high"}
    folder = declare(team=team("team-review", adversary=adversary))
    main(["generate"])
    data = json.loads((folder / ADVERSARY).read_text())
    assert data["default"] == "codex" and list(data["engines"]) == ["claude", "codex"]
    codex = data["engines"]["codex"]
    command = " ".join(codex["command"])
    assert (
        "--sandbox read-only" in command and "--disable shell_tool" in command and command.endswith("--model a-model")
    )
    assert codex["effort"] == "high"
    claude = data["engines"]["claude"]
    assert claude["command"][claude["command"].index("--tools") + 1] == "Read,Grep,Glob"
    assert "--restricted" in claude["command"] and claude["model"] == ""
    assert "COPY adversary/ /etc/tzacol/adversary/" in (folder / ".devcontainer/Dockerfile").read_text()


def test_the_effort_goes_with_the_role(declare, capsys):
    roles = {
        "coordinator": {"engine": "claude", "effort": "high"},
        "implementer": {"engine": "claude", "effort": "low"},
    }
    folder = declare(team=team("team", **roles))
    main(["generate"])
    assert "\neffort: low\n" in (folder / ROLE).read_text()
    effort = folder / ".devcontainer/claude/managed-settings.d/effort.json"
    assert json.loads(effort.read_text()) == {"effortLevel": "high"}
    declare(team=team("team-review", adversary={"engine": "codex", "effort": "max"}))
    assert main(["check"]) == 2
    assert "low, medium, high, xhigh" in capsys.readouterr().err


def test_going_back_to_solo_takes_the_roles_away(declare):
    folder = declare(team=team("team-review"))
    main(["generate"])
    declare(team=team("solo"))
    main(["generate"])
    assert not any((folder / path).exists() for path in (ROLE, ADVERSARY, SCRIPT))


def test_what_an_engine_cannot_do_yet_is_said_and_not_generated(declare, capsys):
    folder = declare(team=team("team-review", {"engine": "codex", "model": "x"}, adversary="claude"))
    main(["generate"])
    said = capsys.readouterr().out
    assert "Codex cannot hand work to Codex yet" in said and "cannot set the model or the effort of Codex" in said
    assert not (folder / ROLE).exists() and (folder / ADVERSARY).exists()
    folder = declare(team=team("team", implementer="codex"))
    main(["generate"])
    assert "Claude Code cannot hand work to Codex yet" in capsys.readouterr().out
    assert not (folder / ROLE).exists()


def test_a_model_cannot_carry_anything_else(declare, capsys):
    for model in ("sonnet\ntools: Bash", "", "a b", 5, "--dangerous"):
        declare(team=team("team", implementer={"engine": "claude", "model": model}))
        assert main(["check"]) == 2
        assert "team.implementer.model must be the name of a model" in capsys.readouterr().err
