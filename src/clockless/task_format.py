from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any


REQUIRED_FIELDS = {
    "id",
    "owner",
    "status",
    "priority",
    "source",
    "updated_at",
    "depends_on",
    "revision",
}
VALID_OWNERS = {"jobs", "linus", "turing", "bezos"}
VALID_STATUSES = {
    "ready",
    "in_progress",
    "review",
    "done",
    "blocked",
    "needs_revision",
    "cancelled",
}
VALID_PRIORITIES = {"low", "normal", "high", "urgent"}


class TaskFormatError(ValueError):
    pass


@dataclass(frozen=True)
class Task:
    metadata: dict[str, Any]
    body: str
    path: Path | None = None

    @property
    def id(self) -> str:
        return str(self.metadata["id"])

    @property
    def owner(self) -> str:
        return str(self.metadata["owner"])

    @property
    def status(self) -> str:
        return str(self.metadata["status"])

    @property
    def depends_on(self) -> list[str]:
        value = self.metadata.get("depends_on", [])
        return list(value) if isinstance(value, list) else []

    def with_metadata(self, **changes: Any) -> "Task":
        updated = dict(self.metadata)
        updated.update(changes)
        return replace(self, metadata=updated)

    def append_work_log(self, entry: str) -> "Task":
        body = self.body.rstrip()
        line = f"- {entry}"
        if "# Work Log" in body:
            body = f"{body}\n{line}\n"
        else:
            body = f"{body}\n\n# Work Log\n{line}\n"
        return replace(self, body=body)


def _parse_scalar(raw: str) -> Any:
    value = raw.strip()
    if value == "[]":
        return []
    if value.startswith("[") and value.endswith("]"):
        inner = value[1:-1].strip()
        if not inner:
            return []
        return [part.strip().strip('"').strip("'") for part in inner.split(",")]
    if value.isdigit():
        return int(value)
    return value.strip('"').strip("'")


def _format_scalar(value: Any) -> str:
    if isinstance(value, list):
        return "[" + ", ".join(str(item) for item in value) + "]"
    return str(value)


def _parse_front_matter(text: str, path: Path) -> tuple[dict[str, Any], str]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise TaskFormatError(f"{path}: missing front matter opening delimiter")
    try:
        end_index = next(
            index for index, line in enumerate(lines[1:], start=1) if line.strip() == "---"
        )
    except StopIteration as exc:
        raise TaskFormatError(f"{path}: missing front matter closing delimiter") from exc

    metadata: dict[str, Any] = {}
    for line in lines[1:end_index]:
        if not line.strip():
            continue
        if ":" not in line:
            raise TaskFormatError(f"{path}: invalid front matter line {line!r}")
        key, raw_value = line.split(":", 1)
        metadata[key.strip()] = _parse_scalar(raw_value)
    body = "\n".join(lines[end_index + 1 :]).lstrip("\n")
    if body and not body.endswith("\n"):
        body += "\n"
    return metadata, body


def validate_task(task: Task) -> None:
    missing = sorted(REQUIRED_FIELDS - set(task.metadata))
    if missing:
        raise TaskFormatError(
            f"{task.path or '<memory>'}: missing required field(s): {', '.join(missing)}"
        )
    if task.owner not in VALID_OWNERS:
        raise TaskFormatError(f"{task.path or '<memory>'}: invalid owner {task.owner!r}")
    if task.status not in VALID_STATUSES:
        raise TaskFormatError(f"{task.path or '<memory>'}: invalid status {task.status!r}")
    if str(task.metadata["priority"]) not in VALID_PRIORITIES:
        raise TaskFormatError(
            f"{task.path or '<memory>'}: invalid priority {task.metadata['priority']!r}"
        )
    if not isinstance(task.metadata["depends_on"], list):
        raise TaskFormatError(f"{task.path or '<memory>'}: depends_on must be a list")
    if not isinstance(task.metadata["revision"], int) or task.metadata["revision"] < 1:
        raise TaskFormatError(f"{task.path or '<memory>'}: revision must be a positive integer")


def read_task(path: str | Path) -> Task:
    task_path = Path(path)
    metadata, body = _parse_front_matter(task_path.read_text(encoding="utf-8"), task_path)
    task = Task(metadata=metadata, body=body, path=task_path)
    validate_task(task)
    return task


def write_task(task: Task, path: str | Path | None = None) -> None:
    target = Path(path) if path is not None else task.path
    if target is None:
        raise TaskFormatError("cannot write task without a target path")
    validate_task(task)
    target.parent.mkdir(parents=True, exist_ok=True)
    keys = [
        "id",
        "owner",
        "status",
        "priority",
        "source",
        "updated_at",
        "depends_on",
        "revision",
    ]
    extra_keys = sorted(key for key in task.metadata if key not in keys)
    front_matter = ["---"]
    for key in [*keys, *extra_keys]:
        front_matter.append(f"{key}: {_format_scalar(task.metadata[key])}")
    front_matter.append("---")
    target.write_text(
        "\n".join(front_matter) + "\n\n" + task.body.lstrip("\n"),
        encoding="utf-8",
    )
