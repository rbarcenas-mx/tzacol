"""What an existing repository already uses, to propose it in the wizard."""

import json
import re
from pathlib import Path

from tzacol.catalog import Catalog

MANIFESTS = ("pyproject.toml", "requirements.txt", "package.json", "docker-compose.yml", "compose.yaml", "compose.yml")
OTHER = {"go.mod": "Go", "pom.xml": "Java", "build.gradle": "Java", "build.gradle.kts": "Java", "Cargo.toml": "Rust"}


def _text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _version(root: Path, language: str, versions: list[str]) -> str | None:
    if language == "python":
        text = _text(root / ".python-version") or "".join(
            re.findall(r"requires-python\s*=\s*[\"']([^\"']+)", _text(root / "pyproject.toml"))
        )
        found = re.search(r"3\.\d+", text)
        exact = found[0] if found and not re.search(r"[<>~]", text) else None
        return exact if exact in versions else None
    if language == "node":
        text = _text(root / ".nvmrc") or _text(root / ".node-version")
        found = re.search(r"\d+", text)
        return found[0] if found and found[0] in versions else None
    return None


def detect(root: Path, catalog: Catalog) -> dict:
    """{"languages": {...}, "databases": {...}, "unsupported": [...], "code": bool}"""
    languages = {}
    for name, module in catalog.of("language").items():
        if any((root / file).is_file() for file in module.get("detect", [])):
            languages[name] = _version(root, name, module.versions) or module.get("default")
    texts = "\n".join(_text(root / file) for file in MANIFESTS).lower()
    databases = {
        name: module.get("default")
        for name, module in catalog.of("database").items()
        if any(word in texts for word in module.get("detect_words", []))
    }
    unsupported = sorted({title for file, title in OTHER.items() if (root / file).is_file()})
    code = bool(languages or unsupported) or any((root / d).is_dir() for d in ("src", "app", "lib"))
    return {"languages": languages, "databases": databases, "unsupported": unsupported, "code": code}


def existing_manifest(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}
