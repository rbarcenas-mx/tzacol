import json

import pytest

from tzacol.catalog import KINDS, Catalog, home

MODULES = [module for kind in KINDS for module in Catalog().of(kind).values()]


@pytest.mark.parametrize("module", MODULES, ids=lambda m: m.name)
def test_every_piece_is_complete(module):
    assert {"linux/amd64", "linux/arm64"} <= set(module.get("platforms"))
    if module.versions:
        assert module.get("default") in module.versions
    for source in [*module.get("files", {}), *module.get("seeds", {})]:
        assert (module.folder / source).is_file()
    for files in module.get("role_files", {}).values():
        assert all((module.folder / source).is_file() for source in files)
    if {"adversary", "qa"} & set(module.get("roles", [])):
        assert {"command", "model", "effort"} == module.get("reader").keys() and module.get("efforts")
    if module.data["kind"] == "method":
        assert module.get("qa")["reads"] and module.get("qa")["hint"]
    assert all((module.folder / source).is_file() for source in module.get("qa_files", {}))
    for version in module.versions or [""]:
        text = module.part("Dockerfile.part", version) + module.part("service.yml", version)
        assert "{version}" not in text and "{data}" not in text
    if module.data["kind"] == "database":
        assert module.part("service.yml", module.get("default")) and module.get("port")
        assert "127.0.0.1:" in module.part("service.yml", module.get("default"))


def test_the_messages_match_in_both_languages():
    folder = home() / "src" / "tzacol" / "messages"
    english, spanish = (json.loads((folder / f"{lang}.json").read_text()) for lang in ("en", "es"))
    assert english.keys() == spanish.keys()
    for key in english:
        fields = [sorted(part.split("}")[0] for part in text.split("{")[1:]) for text in (english[key], spanish[key])]
        assert fields[0] == fields[1], key


def test_every_database_can_be_with_any_other():
    """None takes the variable, the volume or the port of another, and the port that each one opens can be changed."""
    databases = Catalog().of("database").values()
    for key in ("env", "volumes"):
        used = [name for module in databases for name in module.get(key, [])]
        assert len(used) == len(set(used))
    for module in databases:
        for version in module.versions:
            assert f"${{{module.name.upper()}_PORT:-{module.get('port')}}}:" in module.part("service.yml", version)
