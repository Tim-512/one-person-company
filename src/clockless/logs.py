from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from clockless.config import ClocklessConfig


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def append_jsonl(path: str | Path, payload: dict[str, Any]) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False, sort_keys=True) + "\n")


def read_jsonl(path: str | Path) -> list[dict[str, Any]]:
    target = Path(path)
    if not target.exists():
        return []
    return [
        json.loads(line)
        for line in target.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def log_error(
    config: ClocklessConfig,
    *,
    kind: str,
    message: str,
    path: str | Path | None = None,
    now: datetime | None = None,
) -> None:
    timestamp = (now or datetime.now(timezone.utc)).isoformat()
    append_jsonl(
        config.logs_dir / "errors.jsonl",
        {
            "timestamp": timestamp,
            "kind": kind,
            "message": message,
            "path": str(path) if path is not None else None,
        },
    )
