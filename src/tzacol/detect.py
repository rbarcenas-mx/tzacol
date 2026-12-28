"""What an existing repository already uses, to propose it in the wizard."""

import re
from pathlib import Path

from tzacol.catalog import Catalog, Module

COMPOSE = ("docker-compose.yml", "docker-compose.yaml", "compose.yaml", "compose.yml")
OTHER = {"Cargo.toml": "Rust", "composer.json": "PHP", "Gemfile": "Ruby"}


def _texts(root: Path, patterns) -> list[str]:
    files = [path for pattern in patterns for path in sorted(root.glob(pattern)) if path.is_file()]
    return [path.read_text(encoding="utf-8", errors="replace") for path in files]


def _version(root: Path, module: Module) -> str | None:
    """The version the repository asks for, when the catalog has it."""
    for pattern, expression in module.get("version_from", []):
        for text in _texts(root, [pattern]):
            found = re.search(expression, text)
            if found and found[1] in module.versions:
                return found[1]
    return None


def detect(root: Path, catalog: Catalog) -> dict:
    """{"languages": {...}, "databases": {...}, "unsupported": [...], "code": bool}"""
    languages = {}
    manifests = list(COMPOSE)
    for name, module in catalog.of("language").items():
        if any(path.is_file() for pattern in module.get("detect", []) for path in root.glob(pattern)):
            languages[name] = _version(root, module) or module.get("default")
            manifests += module.get("manifests", [])
    texts = "\n".join(_texts(root, manifests)).lower()
    databases = {
        name: module.get("default")
        for name, module in catalog.of("database").items()
        if any(word in texts for word in module.get("detect_words", []))
    }
    unsupported = sorted({title for file, title in OTHER.items() if (root / file).is_file()})
    code = bool(languages or unsupported) or any((root / d).is_dir() for d in ("src", "app", "lib"))
    return {"languages": languages, "databases": databases, "unsupported": unsupported, "code": code}
