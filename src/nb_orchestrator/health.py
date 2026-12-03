"""Non-executable health observations. A successful probe is not authorization."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

STATUSES = {"response_ok", "blocked", "not_tested"}


@dataclass(frozen=True)
class HealthObservation:
    provider: str
    status: str
    probe: str | None
    detail: str


@dataclass(frozen=True)
class HealthSnapshot:
    date: str
    entries: tuple[HealthObservation, ...]

    @classmethod
    def from_file(cls, path: str | Path) -> "HealthSnapshot":
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(raw, dict) or not isinstance(raw.get("items"), list):
            raise ValueError("health snapshot must contain items")
        entries = []
        seen = set()
        for item in raw["items"]:
            if not isinstance(item, dict):
                raise ValueError("health record must be an object")
            name = item.get("plugin")
            status = item.get("status")
            if not isinstance(name, str) or not name or name in seen or not isinstance(status, str) or status not in STATUSES:
                raise ValueError("duplicate or invalid health record")
            if (item.get("test") is not None and not isinstance(item["test"], str)) or not isinstance(item.get("details", ""), str):
                raise ValueError("invalid health observation metadata")
            seen.add(name)
            entries.append(HealthObservation(name,status,item.get("test"),item.get("details", "")))
        summary = raw.get("summary")
        if not isinstance(summary, dict):
            raise ValueError("health summary must be an object")
        expected = {s: sum(e.status == s for e in entries) for s in STATUSES}
        expected.update(exposed=len(entries), tested=len(entries)-expected["not_tested"])
        if any(type(summary.get(k)) is not int or summary[k] != v for k, v in expected.items()):
            raise ValueError("health inventory count mismatch")
        return cls(str(raw.get("date", "unknown")), tuple(entries))

    def counts(self) -> dict[str, int]:
        return {s: sum(e.status == s for e in self.entries) for s in ("response_ok","blocked","not_tested")}

    def blocked(self) -> tuple[str, ...]:
        return tuple(e.provider for e in self.entries if e.status == "blocked")
