"""Messages for people, in English and Spanish."""

import json
import os
from functools import lru_cache
from pathlib import Path

FOLDER = Path(__file__).parent / "messages"


def language() -> str:
    wanted = os.environ.get("TZACOL_LANG", "en")[:2].lower()
    return wanted if (FOLDER / f"{wanted}.json").is_file() else "en"


@lru_cache
def _load(lang: str) -> dict[str, str]:
    return json.loads((FOLDER / f"{lang}.json").read_text(encoding="utf-8"))


def t(key: str, /, **values: object) -> str:
    return _load(language())[key].format(**values)
