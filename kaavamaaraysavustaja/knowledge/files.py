"""Reading the YAML files of the knowledge base: a file is parsed again only when it has changed
(ADR-0036). Every saved answer converts the plan again, and parsing took a third of that time."""

from __future__ import annotations

import copy
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml


@lru_cache(maxsize=64)
def _parsed(path: str, _changed: int, _size: int) -> Any:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def read_yaml(path: Path) -> Any:
    """The content of ``path`` as the caller's own copy."""
    found = Path(path).stat()
    return copy.deepcopy(_parsed(str(path), found.st_mtime_ns, found.st_size))
