"""The catalog: one folder per piece. Adding a piece never needs a change here."""

import json
import os
from dataclasses import dataclass
from pathlib import Path

KINDS = {
    "language": "languages",
    "database": "databases",
    "tool": "tools",
    "agent": "agents",
    "method": "methods",
}


def home() -> Path:
    """The folder that holds catalog/, template/ and VERSION."""
    return Path(os.environ.get("TZACOL_HOME") or Path(__file__).resolve().parents[2])


def tzacol_version() -> str:
    return (home() / "VERSION").read_text(encoding="utf-8").strip()


@dataclass(frozen=True)
class Module:
    folder: Path
    data: dict

    @property
    def name(self) -> str:
        return self.data["name"]

    @property
    def title(self) -> str:
        return self.data["title"]

    @property
    def versions(self) -> list[str]:
        return self.data.get("versions", [])

    def get(self, key: str, default=None):
        return self.data.get(key, default)

    def part(self, filename: str, version: str = "") -> str:
        """A file of the piece with {version} and its per-version values filled in, or an empty text."""
        path = self.folder / filename
        if not path.is_file():
            return ""
        text = path.read_text(encoding="utf-8")
        for key, value in {"version": version, **self.data.get("vars", {}).get(version, {})}.items():
            text = text.replace("{" + key + "}", value)
        return text.strip("\n")


class Catalog:
    def __init__(self, root: Path | None = None):
        self.root = root or home() / "catalog"
        self.pieces: dict[str, dict[str, Module]] = {}
        for kind, folder in KINDS.items():
            found = {}
            for file in sorted((self.root / folder).glob("*/module.json")):
                data = json.loads(file.read_text(encoding="utf-8"))
                if data["name"] != file.parent.name or data["kind"] != kind:
                    raise ValueError(f"{file}: name and kind must match the folder")
                found[data["name"]] = Module(file.parent, data)
            self.pieces[kind] = found
        rules = self.root / "architectures"
        self.principles: dict[str, str] = json.loads((rules / "principles.json").read_text(encoding="utf-8"))
        # From the inside out, the folder names of each layer
        self.layers: dict[str, list[list[str]]] = json.loads((rules / "layers.json").read_text(encoding="utf-8"))

    def of(self, kind: str) -> dict[str, Module]:
        return self.pieces[kind]

    def architecture(self, name: str) -> str:
        return (self.root / "architectures" / f"{name}.md").read_text(encoding="utf-8").strip()
