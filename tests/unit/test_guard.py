import json
import os
import subprocess
import sys

import pytest
from conftest import ROOT

from tzacol.cli import main

SCRIPT = ROOT / "template/bin/tz-guard"
OUTSIDE = ["git push *", "gh *", "tz-qa *", "make *"]


@pytest.fixture
def guard(tmp_path):
    policy, repo = tmp_path / "policy", tmp_path / "repo"
    policy.mkdir()
    repo.mkdir()

    def git(*args):
        identity = ("-c", "user.name=a", "-c", "user.email=a@b")
        subprocess.run(["git", *identity, *args], cwd=repo, check=True, capture_output=True)

    def ask(command):
        call = json.dumps({"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(repo)})
        env = {**os.environ, "TZ_POLICY_DIR": str(policy)}
        done = subprocess.run([sys.executable, str(SCRIPT)], input=call, env=env, capture_output=True, text=True)
        assert done.returncode in (0, 2), done.stderr
        return done.stderr if done.returncode else ""

    ask.policy, ask.repo, ask.git = policy, repo, git
    return ask


@pytest.fixture
def boxed(guard):
    (guard.policy / "sandbox.json").write_text(json.dumps({"sandbox": {"excludedCommands": OUTSIDE}}))
    return guard


@pytest.mark.parametrize(
    "command",
    [
        "git push",
        "git push origin main 2>&1",
        "cd /workspace && git push",
        "FOO=1 make test",
        "timeout 60 make test",
        "make test && make lint",
        "make test\nmake lint",
        "git status | head",
        'git commit -m "gh and git push; later | maybe"',
        "git commit -m \"$(cat <<'EOF'\ngit push it; now | then\nEOF\n)\"",
        "for f in *; do echo $f; done",
        "gh pr list --jq '.[] | .title'",
        "echo 'unclosed",
    ],
)
def test_what_goes_where_it_should_passes(boxed, command):
    assert boxed(command) == ""


@pytest.mark.parametrize(
    "command",
    [
        "git push | tail -1",
        "git push; ls",
        "npm test && git push",
        "git push || true",
        "for i in 1 2; do git push; done",
        "(git push)",
        "bash -c 'git push'",
        "git -C /workspace push",
        "echo $(gh pr view)",
        "gh pr create --title a --body \"$(cat <<'EOF'\ntext\nEOF\n)\"",
        "git push &",
    ],
)
def test_what_would_stay_inside_is_refused(boxed, command):
    assert "command of its own" in boxed(command)


def test_without_sandbox_nothing_of_that_matters(guard):
    assert guard("git push | tail -1") == ""


@pytest.fixture
def hidden(guard):
    (guard.policy / "qa.json").write_text("{}")
    (guard.repo / "acceptance/i-01").mkdir(parents=True)
    (guard.repo / "acceptance/i-01/acceptance_x.py").write_text("SECRET\n")
    (guard.repo / "app.py").write_text("one\n")
    guard.git("init", "-q")
    guard.git("add", "-A")
    guard.git("commit", "-qm", "all")
    return guard


@pytest.mark.parametrize(
    "command",
    [
        "cat acceptance/i-01/acceptance_x.py",
        "ls acceptance",
        "python3 -c \"print(open('acceptance/i-01/acceptance_x.py').read())\"",
        "git show",
        "git show HEAD:acceptance/i-01/acceptance_x.py",
        "git log -p",
        "git diff $(git hash-object -t tree /dev/null) HEAD -- acceptance",
        "cd . && git show HEAD | head",
        "git -C . show",
    ],
)
def test_what_would_show_the_tests_is_refused(hidden, command):
    assert "only QA and the person" in hidden(command)


@pytest.mark.parametrize(
    "command",
    [
        "git add acceptance",
        "git commit -m 'acceptance/ from QA'",
        "git show -- . ':!acceptance'",
        "git show --stat",
        "git log --oneline",
        "git diff",
        "echo 'the acceptance tests pass'",
        "tz-qa run I-01",
        "pytest tests",
    ],
)
def test_the_rest_of_the_work_goes_on(hidden, command):
    assert hidden(command) == ""


def test_a_change_only_in_the_tests_is_seen_as_it_is(hidden):
    (hidden.repo / "app.py").write_text("two\n")
    assert hidden("git diff") == ""
    (hidden.repo / "acceptance/i-01/acceptance_x.py").write_text("OTHER\n")
    assert "acceptance" in hidden("git diff")


def test_the_manifest_decides(declare, capsys):
    folder = declare(team={"coordinator": "claude"}, languages=["python"], tools=["gh"])
    main(["generate"])
    policy = folder / ".devcontainer/claude/managed-settings.d"
    assert not list(policy.glob("*")) or not (policy / "sandbox.json").exists()
    assert "security_opt" not in (folder / ".devcontainer/docker-compose.yml").read_text()

    declare(
        team={"coordinator": "claude"},
        languages=["python"],
        tools=["gh"],
        sandbox={"domains": ["maps.example.com"], "outside": ["make *"]},
    )
    assert main(["check"]) == 0
    assert "maps.example.com" in capsys.readouterr().out
    main(["generate"])
    box = json.loads((policy / "sandbox.json").read_text())["sandbox"]
    assert box["enabled"] and box["failIfUnavailable"] and not box["allowUnsandboxedCommands"]
    assert {"gh *", "git push *", "make *"} <= set(box["excludedCommands"])
    assert {"pypi.org", "maps.example.com"} <= set(box["network"]["allowedDomains"])
    assert "~/.config/gh" in box["filesystem"]["denyRead"]
    assert (policy / "guard.json").exists() and (folder / ".devcontainer/bin/tz-guard").exists()
    text = (folder / ".devcontainer/docker-compose.yml").read_text()
    assert "seccomp:./sandbox-seccomp.json" in text and "unconfined" not in text and "privileged" not in text
    assert "bubblewrap" in (folder / ".devcontainer/Dockerfile").read_text()
    assert "## Sandbox" in (folder / ".devcontainer/RULES.md").read_text()

    declare(team={"coordinator": "codex"}, sandbox=True)
    main(["generate"])
    assert "Without it: Codex" in capsys.readouterr().out
    assert "security_opt" not in (folder / ".devcontainer/docker-compose.yml").read_text()


@pytest.mark.parametrize(
    "sandbox",
    ["yes", {"domains": ["*"]}, {"domains": ["https://a.com"]}, {"outside": ["*"]}, {"outside": "make"}, {"x": 1}],
)
def test_a_sandbox_that_opens_everything_is_not_valid(declare, sandbox, capsys):
    declare(team={"coordinator": "claude"}, sandbox=sandbox)
    assert main(["check"]) == 2 and "sandbox" in capsys.readouterr().err


def test_the_profile_only_adds_what_the_sandbox_needs():
    profile = json.loads((ROOT / "template/sandbox-seccomp.json").read_text())
    ours = [rule for rule in profile["syscalls"] if "Tzacol" in rule.get("comment", "")]
    assert profile["defaultAction"] == "SCMP_ACT_ERRNO" and len(ours) == 1
    assert ours[0]["names"] == ["clone", "mount", "pivot_root", "umount2", "unshare"]
