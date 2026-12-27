"""Each example must generate exactly the files saved here. To update them: make golden."""

import json
import os
import shutil
from pathlib import Path

import pytest
from conftest import ROOT

from tzacol.manifest import load
from tzacol.render import render

HERE = Path(__file__).parent
EXAMPLES = sorted(p.parent.name for p in (ROOT / "examples").glob("*/tzacol.json"))


@pytest.mark.parametrize("example", EXAMPLES)
def test_golden(example, catalog):
    owned, seeds = render(load(ROOT / "examples" / example / "tzacol.json", catalog), catalog)
    files = {path: text for path, text in {**owned, **seeds}.items() if "/bin/" not in path}
    folder = HERE / example
    if os.environ.get("UPDATE_GOLDEN"):
        shutil.rmtree(folder, ignore_errors=True)
        for path, text in files.items():
            target = folder / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text)
    saved = {str(p.relative_to(folder)): p.read_text() for p in folder.rglob("*") if p.is_file()}
    assert saved.keys() == files.keys()
    for path, text in files.items():
        assert saved[path] == text, f"{example}/{path}"


def test_every_devcontainer_is_valid_json():
    for file in HERE.glob("*/.devcontainer/devcontainer.json"):
        json.loads(file.read_text())
