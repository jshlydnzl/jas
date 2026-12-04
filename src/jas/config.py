"""Local configuration, including compatibility with the former app name."""

import os
from pathlib import Path


def setting(name: str) -> str | None:
    return os.environ.get(f"JAS_{name}") or os.environ.get(f"JASID_{name}")


def default_database() -> Path:
    if path := setting("DB_PATH"):
        return Path(path).expanduser()
    home = Path.home()
    database = home / ".jas" / "applications.sqlite3"
    legacy = home / ".jasid" / database.name
    return legacy if not database.exists() and legacy.is_file() else database
