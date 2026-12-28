import pytest

from tzacol.detect import detect
from tzacol.manifest import resolve
from tzacol.wizard import Wizard

NOTHING = {"languages": {}, "databases": {}, "unsupported": [], "code": False}


def answer(catalog, answers, found=NOTHING, advanced=False):
    pending = iter(answers)
    said = []
    data = Wizard(catalog, "my-app", found, ask=lambda _: next(pending), say=said.append).run(advanced)
    assert next(pending, None) is None, "there were answers left"
    return resolve(data, catalog), "\n".join(said)


def test_enter_accepts_everything(catalog):
    manifest, _ = answer(catalog, [""] * 6)
    assert manifest["project"] == "product" and manifest["team"]["coordinator"] == {"engine": "claude"}


def test_two_vendors_give_a_reviewer_from_the_other_one(catalog):
    manifest, _ = answer(catalog, ["5", "4,5", "1,2", "1", "2", ""])
    assert manifest["languages"] == {"python": "3.14"}
    assert list(manifest["databases"]) == ["postgresql", "redis"]
    assert manifest["method"] == "idd"
    assert manifest["team"]["mode"] == "team-review"
    assert manifest["team"]["adversary"]["engine"] == "codex"


def test_the_defaults_are_roles_that_work_today(catalog):
    manifest, _ = answer(catalog, ["", "", "2,1", "", "", ""])
    assert manifest["team"]["coordinator"]["engine"] == "claude"
    assert manifest["team"]["adversary"]["engine"] == "codex"
    manifest, _ = answer(catalog, ["", "", "2", "", "", ""])
    assert manifest["team"] == {"mode": "solo", "coordinator": {"engine": "codex"}}


def test_no_ai_means_no_team(catalog):
    manifest, said = answer(catalog, ["", "", "0", "", "", ""])
    assert manifest["team"] is None and "Coordinator" not in said


def test_a_wrong_answer_is_asked_again(catalog):
    _, said = answer(catalog, ["9", "two", "5", "", "", "1,2", "1", "", ""])
    assert said.count("Type numbers from 1 to") == 3


def test_the_summary_can_be_corrected(catalog):
    manifest, _ = answer(catalog, ["", "", "", "", "", "7", "1", "99", ""])
    assert manifest["tdd"] == "strict"


def test_taking_an_agent_away_fixes_the_roles(catalog):
    manifest, _ = answer(catalog, ["", "", "1,2", "", "", "4", "2", ""])
    assert {r["engine"] for r in manifest["team"].values() if isinstance(r, dict)} == {"codex"}


def test_the_advanced_path_asks_everything(catalog):
    answers = [
        "5",
        "4",
        "1,2",
        "3",
        "3",
        "3.13",
        "17",
        "1",
        "1",
        "4",
        "3",
        "1,3",
        "3",
        "2",
        "1",
        "3",
        "2",
        "web",
        "web=5173, api=8000",
        "2",
        "2",
        "",
    ]
    manifest, _ = answer(catalog, answers, advanced=True)
    assert manifest["ports"] == {"web": 5173, "api": 8000}
    assert manifest["ci"] == "github"
    assert manifest["sandbox"] == {"domains": [], "outside": []}
    assert manifest["languages"] == {"python": "3.13"} and manifest["databases"] == {"postgresql": "17"}
    assert (
        manifest["architecture"].items()
        >= {"structure": "clean", "domain": "ddd", "principles": ["kiss", "solid"]}.items()
    )
    assert manifest["team"]["coordinator"]["engine"] == "codex" and manifest["team"]["qa"]["tests"] == "isolated"


@pytest.mark.parametrize(
    ("files", "languages", "databases"),
    [
        (
            {"pyproject.toml": '[project]\nrequires-python = ">=3.12"\ndependencies = ["psycopg"]'},
            {"python": "3.14"},
            ["postgresql"],
        ),
        ({"requirements.txt": "redis==5", ".python-version": "3.13\n"}, {"python": "3.13"}, ["redis"]),
        ({"package.json": "{}", ".nvmrc": "v26.1.0"}, {"node": "26"}, []),
        ({"package.json": "{}", ".nvmrc": "v18"}, {"node": "24"}, []),
        (
            {"pom.xml": "<java.version>21</java.version><artifactId>postgresql</artifactId>"},
            {"java": "21"},
            ["postgresql"],
        ),
        ({"go.mod": "go 1.27\nrequire github.com/go-sql-driver/mysql v1\n"}, {"go": "1.27"}, ["mysql"]),
        ({"package.json": '{"dependencies": {"mongoose": "9"}}'}, {"node": "24"}, ["mongodb"]),
        ({"build.gradle.kts": "languageVersion = JavaLanguageVersion.of(17)"}, {"java": "17"}, []),
        ({"go.mod": "module example.com/shop\n\ngo 1.26.3\n"}, {"go": "1.26"}, []),
        ({"go.mod": "module example.com/shop\n\ngo 1.22\n"}, {"go": "1.27"}, []),
        ({"Shop.sln": "", "src/Shop/Shop.csproj": "<TargetFramework>net11.0</TargetFramework>"}, {"dotnet": "11"}, []),
        ({"global.json": '{"sdk": {"version": "10.0.405"}}'}, {"dotnet": "10"}, []),
        ({}, {}, []),
    ],
)
def test_detection(tmp_path, catalog, files, languages, databases):
    for name, text in files.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text)
    found = detect(tmp_path, catalog)
    assert found["languages"] == languages and list(found["databases"]) == databases
    assert found["code"] == bool(files)


def test_what_is_not_in_the_catalog_is_named(tmp_path, catalog):
    (tmp_path / "Cargo.toml").write_text("[package]")
    assert detect(tmp_path, catalog)["unsupported"] == ["Rust"]
