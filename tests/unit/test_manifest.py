import json

import jsonschema
import pytest
from conftest import ROOT

from tzacol.manifest import ManifestError, notes, resolve, schema, slug


def problems(data, catalog):
    with pytest.raises(ManifestError) as error:
        resolve(data, catalog)
    return "\n".join(error.value.problems)


def test_only_the_name_is_required(catalog):
    manifest = resolve({"name": "my-app"}, catalog)
    assert manifest["languages"] == {} and manifest["databases"] == {}
    assert manifest["team"] is None
    assert manifest["tdd"] == "guided"


@pytest.mark.parametrize(
    ("project", "tdd", "structure", "qa"),
    [
        ("prototype", "off", "simple", None),
        ("product", "guided", "simple", "protected"),
        ("complex-domain", "strict", "hexagonal", "isolated"),
    ],
)
def test_the_project_type_sets_the_rest(catalog, project, tdd, structure, qa):
    team = {"mode": "team", "coordinator": "claude"}
    manifest = resolve({"name": "a", "project": project, "team": team}, catalog)
    assert (manifest["tdd"], manifest["architecture"]["structure"]) == (tdd, structure)
    assert manifest["team"].get("qa", {}).get("tests") == qa


def test_a_list_takes_the_default_versions(catalog):
    assert resolve({"name": "a", "languages": ["python"]}, catalog)["languages"] == {"python": "3.14"}


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        ({}, "name"),
        ({"name": "My App"}, "lowercase"),
        ({"name": "a", "langauges": {}}, "langauges is not a known key"),
        ({"name": "a", "languages": {"python": "2.7"}}, "3.14, 3.13, 3.12"),
        ({"name": "a", "databases": {"oracle": "1"}}, "postgresql, redis"),
        ({"name": "a", "databases": "postgresql"}, "databases has the wrong type"),
        ({"name": "a", "project": []}, "project"),
        ({"name": "a", "method": "waterfall"}, "idd, none, sdd"),
        ({"name": "a", "team": {"mode": "solo"}}, "team.coordinator is missing"),
        ({"name": "a", "team": {"coordinator": "hal"}}, "team.coordinator.engine"),
        ({"name": "a", "architecture": {"principles": ["dry"]}}, "architecture.principles"),
    ],
)
def test_a_mistake_names_the_key_and_the_options(catalog, data, expected):
    assert expected in problems(data, catalog)


def test_every_problem_is_reported_at_once(catalog):
    text = problems({"name": "A", "tdd": "maybe", "method": "x"}, catalog)
    assert "name" in text and "tdd" in text and "method" in text


def test_a_secret_is_refused_and_not_repeated(catalog):
    key = "sk-" + "a1B2c3D4" * 4
    text = problems({"name": "a", "team": {"coordinator": {"engine": "claude", "model": key}}}, catalog)
    assert "Secrets do not go in this file" in text and key not in text


def test_what_has_no_effect_yet_is_said(catalog):
    team = {"mode": "team-review", "coordinator": "claude", "adversary": "claude"}
    text = "\n".join(notes(resolve({"name": "a", "project": "complex-domain", "team": team}, catalog), catalog))
    assert "team-review" in text and "QA" in text and "same vendor" in text
    assert notes(resolve({"name": "a", "team": {"coordinator": "claude"}}, catalog), catalog) == []


@pytest.mark.parametrize(
    ("folder", "name"), [("My App", "my-app"), ("café", "caf"), ("___", "project"), ("a.b", "a-b")]
)
def test_a_folder_name_becomes_a_valid_project_name(folder, name):
    assert slug(folder) == name


def test_the_schema_file_is_up_to_date(catalog):
    saved = json.loads((ROOT / "schema" / "tzacol.schema.json").read_text())
    assert saved == schema(catalog), "run: make schema"


def test_the_schema_accepts_the_examples_and_refuses_mistakes(catalog):
    validator = jsonschema.Draft202012Validator(schema(catalog))
    for example in sorted((ROOT / "examples").glob("*/tzacol.json")):
        validator.validate(json.loads(example.read_text()))
    assert not validator.is_valid({"name": "a", "languages": {"python": "2.7"}})
    assert not validator.is_valid({"name": "a", "other": 1})
