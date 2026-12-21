from __future__ import annotations
import json
from pathlib import Path
from pydantic import TypeAdapter
from app.discovery.models import Employer
from app.discovery.identity import normalized

ROOT = Path(__file__).resolve().parents[2]


def load_registry(path: str | Path | None = None) -> list[Employer]:
    if path is None:
        from app.core.config import get_settings
        path = get_settings().company_registry_path
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("schema_version", 1) != 1:
        raise ValueError("Unsupported employer registry schema")
    employers = TypeAdapter(list[Employer]).validate_python(data["employers"])
    identifiers = [e.id for e in employers]
    if len(identifiers) != len(set(identifiers)):
        raise ValueError("Duplicate employer ID")
    aliases = {}
    boards = set()
    for employer in employers:
        if employer.enabled:
            key = (employer.provider, employer.region, employer.board_id)
            if key in boards:
                raise ValueError("An enabled board may belong to only one employer")
            boards.add(key)
        for alias in [employer.name, *employer.aliases]:
            key = normalized(alias)
            if not key:
                raise ValueError("Employer names and aliases must contain letters or numbers")
            if key in aliases and aliases[key] != employer.id:
                raise ValueError("Ambiguous employer alias")
            aliases[key] = employer.id
    return employers
