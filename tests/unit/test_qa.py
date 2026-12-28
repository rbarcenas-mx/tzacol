"""tz-qa with a stand-in for the other model, and the real test runner of Node or pytest."""

import json
import os
import pty
import re
import subprocess
import sys

import pytest
from conftest import ROOT

SCRIPT = ROOT / "template" / "bin" / "tz-qa"
MODEL = """
import json, pathlib, sys
here = pathlib.Path.cwd()
prompt = sys.stdin.read()
files = sorted(str(p.relative_to(here)) for p in here.rglob("*") if p.is_file())
pathlib.Path(sys.argv[1]).write_text(json.dumps({"prompt": prompt, "files": files}))
mark = prompt.split("DONE ")[1].split("`")[0] if "DONE " in prompt else ""
print(pathlib.Path(sys.argv[2]).read_text().replace("MARK", mark))
"""
SCENARIOS = """Here they are.

## S01 · Adds two numbers
- Who and with what: Ana, with 2 and 3
- Expected: 5
- Source: I-01

## S02 · Refuses a letter
- Expected: an error
- Source: I-01, limits

## Questions
- What is the largest number?
"""
TESTS = """<<<<< FILE acceptance_sum.py MARK
import app_outside

def test_s01_adds():
    assert app_outside.value == 5

def test_s02_refuses():
    assert False, "HIDDEN DETAIL"
>>>>> END MARK
Question: which address?
DONE MARK"""


@pytest.fixture
def repo(tmp_path):
    folder = tmp_path / "repo"
    folder.mkdir()
    agents = tmp_path / "agents"
    agents.mkdir()
    for text in (ROOT / "template" / "agents").glob("*.md"):
        (agents / text.name).write_text(text.read_text())
    (tmp_path / "model.py").write_text(MODEL)
    subprocess.run(["git", "init", "-q", str(folder)], check=True)
    language = json.loads((ROOT / "catalog/languages/python/module.json").read_text())["acceptance"]
    language["run"] = [sys.executable, "-m", *language["run"][language["run"].index("pytest") + 1 :]]
    method = json.loads((ROOT / "catalog/methods/idd/module.json").read_text())["qa"]
    command = [sys.executable, str(tmp_path / "model.py"), str(tmp_path / "seen.json"), str(tmp_path / "answer.txt")]
    engine = {"title": "Other", "login": "x", "efforts": ["low"], "command": command, "model": [], "effort": []}
    role = {"engine": "other", "model": "", "effort": "", **method, "language": language}
    (agents / "agents.json").write_text(json.dumps({"engines": {"other": engine}, "roles": {"qa": role}}))
    env = {**os.environ, "TZ_AGENTS_DIR": str(agents), "PYTHONPATH": str(folder / "outside")}

    class Repo:
        path, scenarios = folder, folder / "acceptance/i-01/scenarios.md"

        def write(self, name, text):
            (folder / name).parent.mkdir(parents=True, exist_ok=True)
            (folder / name).write_text(text)

        def qa(self, *args, answer="", code=0):
            (tmp_path / "answer.txt").write_text(answer)
            (tmp_path / "seen.json").unlink(missing_ok=True)
            command = [sys.executable, str(SCRIPT), *args]
            done = subprocess.run(
                command, cwd=folder, env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL
            )
            assert done.returncode == code, done.stdout + done.stderr
            self.said = done.stdout + done.stderr
            seen = tmp_path / "seen.json"
            return json.loads(seen.read_text()) if seen.exists() else None

        def person(self, *args, types=""):
            """The same, in a terminal."""
            here, there = pty.openpty()
            command = [sys.executable, str(SCRIPT), *args]
            process = subprocess.Popen(command, cwd=folder, env=env, stdin=there, stdout=there, stderr=there)
            os.close(there)
            os.write(here, types.encode())
            said = b""
            while True:
                try:
                    part = os.read(here, 4096)
                except OSError:
                    break
                if not part:
                    break
                said += part
            os.close(here)
            return process.wait(), said.decode()

    made = Repo()
    made.write("intent/INTENT.md", "# Intent\n<!-- ### I-02 · An example -->\n### I-01 · Sums\nIt adds numbers.\n")
    made.write("src/app.py", "SECRET CODE\n")
    made.write("outside/app_outside.py", "value = 5\n")
    return made


def test_the_whole_path(repo):
    seen = repo.qa("scenarios", "I-01", answer=SCENARIOS)
    assert seen["files"] == ["intent/INTENT.md"] and "SECRET CODE" not in seen["prompt"]
    assert "2 scenarios" in repo.said and "What is the largest number?" in repo.said
    assert "Refuses a letter" not in repo.said and "Here they are" not in repo.scenarios.read_text()

    repo.qa("tests", "I-01", code=2)
    assert "a person has to approve" in repo.said
    code, said = repo.person("approve", "I-01", types="I-01\n")
    assert code == 0 and "Refuses a letter" in said

    seen = repo.qa("tests", "I-01", answer=TESTS)
    assert "acceptance/i-01/scenarios.md" in seen["files"] and "src/app.py" not in seen["files"]
    assert "Question: which address?" in repo.said

    repo.qa("run", code=1)
    assert re.search(r"PASS +S01 +\(I-01\)", repo.said) and re.search(r"FAIL +S02 +\(I-01, limits\)", repo.said)
    assert "HIDDEN DETAIL" not in repo.said and "Refuses" not in repo.said
    code, said = repo.person("show", "I-01")
    assert code == 1 and "HIDDEN DETAIL" in said
    repo.qa("list")
    assert "I-01: 2 scenarios, ready to run" in repo.said


def test_only_a_person_approves_and_shows(repo):
    repo.qa("scenarios", "I-01", answer=SCENARIOS)
    repo.qa("approve", "I-01", code=2)
    assert "in a terminal" in repo.said
    repo.qa("show", "I-01", code=2)
    assert repo.person("approve", "I-01", types="yes\n")[0] == 2
    assert not (repo.path / "acceptance/i-01/approved.json").exists()


def test_a_change_in_the_scenarios_needs_a_new_approval(repo):
    repo.qa("scenarios", "I-01", answer=SCENARIOS)
    repo.person("approve", "I-01", types="I-01\n")
    repo.scenarios.write_text(repo.scenarios.read_text().replace("Expected: 5", "Expected: 6"))
    repo.qa("tests", "I-01", answer=TESTS, code=2)
    assert "as they are now" in repo.said
    repo.qa("scenarios", "I-01", code=2)
    assert "--again" in repo.said


def test_an_answer_that_is_not_right_writes_nothing(repo):
    repo.qa("scenarios", "I-01", answer="I cannot do it", code=2)
    assert not repo.scenarios.exists()
    repo.qa("scenarios", "I-01", answer=SCENARIOS)
    repo.person("approve", "I-01", types="I-01\n")
    before = sorted((repo.path / "acceptance").rglob("*"))
    repo.qa("tests", "I-01", answer=TESTS.replace("DONE MARK", ""), code=2)
    assert "not complete" in repo.said
    for name in ("../../src/app.py", "test_sum.py", "conftest.py"):
        repo.qa("tests", "I-01", answer=TESTS.replace("acceptance_sum.py", name), code=2)
        assert "not allowed" in repo.said
    assert sorted((repo.path / "acceptance").rglob("*")) == before


def test_a_scenario_without_a_test_does_not_pass(repo):
    repo.qa("scenarios", "I-01", answer=SCENARIOS)
    repo.person("approve", "I-01", types="I-01\n")
    repo.qa("tests", "I-01", answer=TESTS.replace("test_s02_refuses", "test_other"))
    repo.qa("run", "I-01", code=1)
    assert re.search(r"NO TEST +S02", repo.said)


def test_the_feature_must_exist(repo):
    for name in ("I-02", "I-03"):  # I-02 is only an example inside a comment
        repo.qa("scenarios", name, answer=SCENARIOS, code=2)
        assert "there is nothing about" in repo.said and "an entry of" in repo.said
    repo.qa("scenarios", "../src", code=2)


def test_the_usual_test_commands_do_not_find_them(repo):
    repo.write("acceptance/i-01/acceptance_sum.py", "def test_s01_x():\n    assert False, 'HIDDEN DETAIL'\n")
    done = subprocess.run([sys.executable, "-m", "pytest", "-q"], cwd=repo.path, capture_output=True, text=True)
    assert "no tests ran" in done.stdout and "HIDDEN" not in done.stdout


def test_node_runs_and_reports_by_scenario(repo, tmp_path):
    node = json.loads((ROOT / "catalog/languages/node/module.json").read_text())["acceptance"]
    settings = tmp_path / "agents/agents.json"
    data = json.loads(settings.read_text())
    data["roles"]["qa"]["language"] = node
    settings.write_text(json.dumps(data))
    repo.qa("scenarios", "I-01", answer=SCENARIOS)
    repo.person("approve", "I-01", types="I-01\n")
    code = "import test from 'node:test';\ntest('S01 adds', () => {});\n"
    code += "test('S02 no', () => { throw Error('HIDDEN DETAIL'); });"
    repo.qa("tests", "I-01", answer=f"<<<<< FILE sum.acceptance.mjs MARK\n{code}\n>>>>> END MARK\nDONE MARK")
    repo.qa("run", code=1)
    assert re.search(r"PASS +S01", repo.said) and re.search(r"FAIL +S02", repo.said) and "HIDDEN" not in repo.said
    plain = subprocess.run(["node", "--test"], cwd=repo.path, capture_output=True, text=True, check=False)
    assert "HIDDEN" not in plain.stdout


def test_a_project_in_any_language_has_a_runner(repo, tmp_path, monkeypatch):
    generic = json.loads((ROOT / "template/acceptance.json").read_text())
    generic["run"][0] = str(ROOT / "template/bin/tz-unittest")
    settings = tmp_path / "agents/agents.json"
    data = json.loads(settings.read_text())
    data["roles"]["qa"]["language"] = generic
    settings.write_text(json.dumps(data))
    repo.qa("scenarios", "I-01", answer=SCENARIOS)
    repo.person("approve", "I-01", types="I-01\n")
    code = """import unittest

class Sums(unittest.TestCase):
    def test_s01_adds(self):
        pass

    def test_s02_refuses(self):
        self.fail("HIDDEN DETAIL")
"""
    repo.qa("tests", "I-01", answer=f"<<<<< FILE acceptance_sum.py MARK\n{code}>>>>> END MARK\nDONE MARK")
    repo.qa("run", code=1)
    assert re.search(r"PASS +S01", repo.said) and re.search(r"FAIL +S02", repo.said) and "HIDDEN" not in repo.said
    assert "HIDDEN DETAIL" in repo.person("show", "I-01")[1]
    assert not list((repo.path / "acceptance").rglob("__pycache__"))
    repo.write("acceptance/i-01/acceptance_sum.py", "import nothing_like_this\n")
    repo.qa("run", code=2)
    assert "could not run" in repo.said
