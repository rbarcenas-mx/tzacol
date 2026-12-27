"""What depends on one computer: ports, ids, Git identity. It goes to .devcontainer/.env, which Git ignores."""

import os
import re
from pathlib import Path

from tzacol.render import ENV, Selection

LINE = re.compile(r'^([A-Z][A-Z0-9_]*)="((?:[^"\\]|\\.)*)"$')


def read(path: Path) -> dict[str, str]:
    values = {}
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            if found := LINE.match(line.strip()):
                values[found[1]] = re.sub(r"\\(.)", r"\1", found[2])
    return values


def quote(value: str) -> str:
    return '"' + re.sub(r'(["\\$])', r"\\\1", value.replace("\n", " ")) + '"'


def values(root: Path, selection: Selection, env=os.environ) -> dict[str, str]:
    """Ports already chosen stay as they are; new ones avoid what the launcher says is in use."""
    current = read(root / ENV)
    used = {int(p) for p in env.get("TZACOL_USED_PORTS", "").split(",") if p.strip().isdigit()}
    result = {}
    for key in ("TZACOL_UID", "TZACOL_GID", "TZACOL_GIT_NAME", "TZACOL_GIT_EMAIL", "TZACOL_BRIDGE"):
        if value := env.get(key) or current.get(key):
            result[key] = value
    for module, _ in selection.all("database"):
        key = f"{module.name.upper()}_PORT"
        port = current.get(key)
        if not port:
            free = module.get("port")
            while free in used:
                free += 1
            used.add(free)
            port = str(free)
        result[key] = port
    return result


def write(root: Path, wanted: dict[str, str]) -> bool:
    text = "# This computer only. Git ignores this file.\n" + "".join(f"{k}={quote(v)}\n" for k, v in wanted.items())
    path = root / ENV
    if path.is_file() and path.read_text(encoding="utf-8") == text:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    return True
