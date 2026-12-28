import json
from pathlib import Path

import pytest

from tzacol.catalog import Catalog

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def catalog():
    return Catalog()


@pytest.fixture
def project(tmp_path, monkeypatch):
    """An empty project the commands work on, with nothing taken from this computer."""
    for key in (
        "TZACOL_UID",
        "TZACOL_GID",
        "TZACOL_BRIDGE",
        "TZACOL_USED_PORTS",
        "TZACOL_VOLUMES",
        "TZACOL_COPIES",
        "TZACOL_GIT_NAME",
        "TZACOL_GIT_EMAIL",
    ):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("TZACOL_LANG", "en")
    folder = tmp_path / "my-app"
    folder.mkdir()
    monkeypatch.setenv("TZACOL_PROJECT", str(folder))
    monkeypatch.setenv("TZACOL_PROJECT_NAME", "my-app")
    return folder


@pytest.fixture
def declare(project):
    def write(**data):
        (project / "tzacol.json").write_text(json.dumps({"name": "my-app", **data}))
        return project

    return write
