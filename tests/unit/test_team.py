import json

from tzacol.cli import main

ROLE = ".devcontainer/claude/agents/implementer.md"
MODEL = ".devcontainer/claude/managed-settings.d/model.json"
AGENTS = ".devcontainer/agents/agents.json"
RULES = ".devcontainer/RULES.md"
SCRIPT = ".devcontainer/bin/tz-adversary"


def team(mode, coordinator="claude", **roles):
    return {"mode": mode, "coordinator": coordinator, "qa": None, **roles}


def test_solo_has_no_other_roles(declare):
    folder = declare(team=team("solo"))
    main(["generate"])
    assert not any((folder / path).exists() for path in (ROLE, AGENTS, SCRIPT))
    assert "## Team" not in (folder / RULES).read_text()


def test_a_team_has_an_implementer_with_its_model(declare):
    folder = declare(team=team("team", implementer={"engine": "claude", "model": "sonnet"}))
    main(["generate"])
    assert "\nmodel: sonnet\n" in (folder / ROLE).read_text()
    assert "`implementer` agent" in (folder / RULES).read_text()
    assert not (folder / AGENTS).exists()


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
    data = json.loads((folder / AGENTS).read_text())
    role = data["roles"]["adversary"]
    assert (role["engine"], role["model"], role["effort"]) == ("codex", "a-model", "high")
    assert list(data["engines"]) == ["claude", "codex"]
    command = " ".join(data["engines"]["codex"]["command"])
    assert "--sandbox read-only" in command and "--disable shell_tool" in command
    command = data["engines"]["claude"]["command"]
    assert command[command.index("--tools") + 1] == "Read,Grep,Glob" and "--restricted" in command
    assert "COPY agents/ /etc/tzacol/agents/" in (folder / ".devcontainer/Dockerfile").read_text()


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
    assert not any((folder / path).exists() for path in (ROLE, AGENTS, SCRIPT))


def test_what_an_engine_cannot_do_yet_is_said_and_not_generated(declare, capsys):
    folder = declare(team=team("team-review", {"engine": "codex", "model": "x"}, adversary="claude"))
    main(["generate"])
    said = capsys.readouterr().out
    assert "Codex cannot hand work to Codex yet" in said and "cannot set the model or the effort of Codex" in said
    assert not (folder / ROLE).exists() and (folder / AGENTS).exists()
    folder = declare(team=team("team", implementer="codex"))
    main(["generate"])
    assert "Claude Code cannot hand work to Codex yet" in capsys.readouterr().out
    assert not (folder / ROLE).exists()


def test_a_model_cannot_carry_anything_else(declare, capsys):
    for model in ("sonnet\ntools: Bash", "", "a b", 5, "--dangerous"):
        declare(team=team("team", implementer={"engine": "claude", "model": model}))
        assert main(["check"]) == 2
        assert "team.implementer.model must be the name of a model" in capsys.readouterr().err


def test_qa_keeps_the_other_agents_out_of_its_tests(declare):
    folder = declare(method="idd", languages={"node": "24", "python": "3.14"}, team=team("team", qa="claude"))
    main(["generate"])
    policy = json.loads((folder / ".devcontainer/claude/managed-settings.d/qa.json").read_text())
    denied = policy["permissions"]["deny"]
    assert "Read(//workspace/acceptance/**)" in denied and "Bash(tz-qa approve:*)" in denied
    qa = json.loads((folder / AGENTS).read_text())["roles"]["qa"]
    assert qa["entry"] == "intent/INTENT.md" and qa["language"]["run"][0] == "node"
    assert "tz-qa scenarios FEATURE" in (folder / RULES).read_text()
    assert (folder / ".devcontainer/bin/tz-qa").exists() and (folder / "docs/interface.md").exists()
    assert not (folder / SCRIPT).exists()


def test_what_qa_cannot_do_yet_is_said(declare, capsys):
    declare(team=team("team", qa={"engine": "claude", "tests": "isolated"}))
    main(["generate"])
    said = capsys.readouterr().out
    assert "`isolated` arrives in a later version" in said and "needs a language" in said
