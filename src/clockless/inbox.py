from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from clockless.config import ClocklessConfig
from clockless.logs import append_jsonl, read_jsonl


@dataclass(frozen=True)
class InboxMessage:
    path: Path
    content: str


def _processed_paths(config: ClocklessConfig) -> set[str]:
    return {str(entry["path"]) for entry in read_jsonl(config.processed_inbox_log) if "path" in entry}


def read_unprocessed_messages(config: ClocklessConfig) -> list[InboxMessage]:
    processed = _processed_paths(config)
    messages: list[InboxMessage] = []
    for path in sorted(config.inbox_dir.glob("*")):
        if path.is_dir() or path.parent == config.customer_inbox_dir:
            continue
        if path.suffix.lower() not in {".md", ".txt"}:
            continue
        resolved = str(path.resolve())
        if resolved in processed:
            continue
        messages.append(InboxMessage(path=path, content=path.read_text(encoding="utf-8").strip()))
    return messages


def mark_messages_processed(
    config: ClocklessConfig,
    messages: list[InboxMessage],
    now: datetime,
) -> None:
    for message in messages:
        append_jsonl(
            config.processed_inbox_log,
            {
                "path": str(message.path.resolve()),
                "processed_at": now.isoformat(),
            },
        )
