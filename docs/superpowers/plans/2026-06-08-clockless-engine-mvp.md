# Clockless Engine MVP Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the Python-first Clockless Engine MVP so a local Kelvin inbox message can become a mission, role-owned tasks, worker artifacts, task status updates, and structured logs.

**Architecture:** A single Python engine cycle coordinates local file state: `inbox/` messages feed an Elon planner, the planner updates `company/mission.md` and `company/tasks/*.md`, and a worker registry processes role-owned tasks into `company/artifacts/<task-id>/`. `run-once` and `watch` share the same engine core; external chat and tool integrations remain adapter boundaries only.

**Tech Stack:** Python 3.11+, standard library, Markdown files with a small YAML-front-matter subset parser, pytest for tests, argparse CLI, JSONL logs.

---

## Repository Root

All paths are relative to:

```text
D:\一人公司（中小企业智能体）
```

## File Structure

- Create `pyproject.toml`: package metadata, pytest config, CLI entry point.
- Create `src/clockless/__init__.py`: package version.
- Create `src/clockless/config.py`: runtime paths, environment config, workspace directory creation.
- Create `src/clockless/task_format.py`: task dataclass, front matter parser/writer, validation.
- Create `src/clockless/inbox.py`: inbox message discovery and processed-message tracking.
- Create `src/clockless/logs.py`: JSONL run and error log helpers.
- Create `src/clockless/planner.py`: deterministic Elon planner.
- Create `src/clockless/artifacts.py`: artifact writer.
- Create `src/clockless/llm.py`: LLM interface, environment-backed optional client, safe fallback.
- Create `src/clockless/worker.py`: worker result model, stub workers, optional LLM worker, registry.
- Create `src/clockless/engine.py`: shared engine cycle and watch loop.
- Create `src/clockless/cli.py`: `init`, `run-once`, and `watch` commands.
- Create `tests/test_config.py`: config and workspace tests.
- Create `tests/test_task_format.py`: task parser/writer tests.
- Create `tests/test_inbox_logs.py`: inbox and JSONL logging tests.
- Create `tests/test_planner.py`: Elon planner tests.
- Create `tests/test_workers.py`: worker behavior tests.
- Create `tests/test_engine_cycle.py`: core end-to-end cycle and error tests.
- Create `tests/test_cli.py`: CLI and watch-loop tests.
- Create `examples/inbox/kelvin-request.md`: sample Kelvin message.
- Create `README.md`: quick start, model modes, file protocol, safety boundaries.

---

### Task 1: Project Scaffold And Config

**Files:**
- Create: `pyproject.toml`
- Create: `src/clockless/__init__.py`
- Create: `src/clockless/config.py`
- Create: `tests/test_config.py`

- [ ] **Step 1: Write the failing config tests**

Create `tests/test_config.py`:

```python
from pathlib import Path

from clockless.config import ClocklessConfig


def test_config_defaults_point_inside_root(tmp_path: Path):
    config = ClocklessConfig.from_root(tmp_path)

    assert config.root == tmp_path
    assert config.inbox_dir == tmp_path / "inbox"
    assert config.feedback_dir == tmp_path / "feedback"
    assert config.company_dir == tmp_path / "company"
    assert config.tasks_dir == tmp_path / "company" / "tasks"
    assert config.artifacts_dir == tmp_path / "company" / "artifacts"
    assert config.logs_dir == tmp_path / "company" / "logs"
    assert config.worker_mode == "stub"
    assert config.watch_interval_seconds == 60
    assert config.bezos_scan_interval_seconds == 14_400
    assert config.linus_max_claude_windows == 8


def test_ensure_workspace_creates_runtime_directories(tmp_path: Path):
    config = ClocklessConfig.from_root(tmp_path)

    config.ensure_workspace()

    assert config.inbox_dir.is_dir()
    assert config.customer_inbox_dir.is_dir()
    assert config.feedback_dir.is_dir()
    assert config.tasks_dir.is_dir()
    assert config.artifacts_dir.is_dir()
    assert config.logs_dir.is_dir()


def test_from_env_uses_safe_worker_mode_fallback(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("CLOCKLESS_WORKER_MODE", "unsupported")

    config = ClocklessConfig.from_env(root=tmp_path)

    assert config.worker_mode == "stub"
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```powershell
python -m pytest tests/test_config.py -v
```

Expected: FAIL because `clockless.config` does not exist.

- [ ] **Step 3: Create package scaffold and config implementation**

Create `pyproject.toml`:

```toml
[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "one-person-company"
version = "0.1.0"
description = "Clockless Engine for a one-person AI company"
requires-python = ">=3.11"
dependencies = []

[project.optional-dependencies]
dev = ["pytest>=8.0"]

[project.scripts]
clockless = "clockless.cli:main"

[tool.setuptools.packages.find]
where = ["src"]

[tool.pytest.ini_options]
pythonpath = ["src"]
testpaths = ["tests"]
```

Create `src/clockless/__init__.py`:

```python
__version__ = "0.1.0"
```

Create `src/clockless/config.py`:

```python
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


VALID_WORKER_MODES = {"stub", "llm"}


def _int_from_env(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        value = int(raw)
    except ValueError:
        return default
    return value if value > 0 else default


@dataclass(frozen=True)
class ClocklessConfig:
    root: Path
    inbox_dir: Path
    customer_inbox_dir: Path
    feedback_dir: Path
    company_dir: Path
    mission_path: Path
    tasks_dir: Path
    artifacts_dir: Path
    logs_dir: Path
    processed_inbox_log: Path
    worker_mode: str = "stub"
    watch_interval_seconds: int = 60
    bezos_scan_interval_seconds: int = 14_400
    linus_max_claude_windows: int = 8
    llm_base_url: str | None = None
    llm_api_key: str | None = None
    llm_model: str | None = None

    @classmethod
    def from_root(
        cls,
        root: str | Path,
        *,
        worker_mode: str = "stub",
        watch_interval_seconds: int = 60,
        bezos_scan_interval_seconds: int = 14_400,
        linus_max_claude_windows: int = 8,
        llm_base_url: str | None = None,
        llm_api_key: str | None = None,
        llm_model: str | None = None,
    ) -> "ClocklessConfig":
        root_path = Path(root).resolve()
        company_dir = root_path / "company"
        mode = worker_mode if worker_mode in VALID_WORKER_MODES else "stub"
        return cls(
            root=root_path,
            inbox_dir=root_path / "inbox",
            customer_inbox_dir=root_path / "inbox" / "customer",
            feedback_dir=root_path / "feedback",
            company_dir=company_dir,
            mission_path=company_dir / "mission.md",
            tasks_dir=company_dir / "tasks",
            artifacts_dir=company_dir / "artifacts",
            logs_dir=company_dir / "logs",
            processed_inbox_log=company_dir / "logs" / "processed-inbox.jsonl",
            worker_mode=mode,
            watch_interval_seconds=watch_interval_seconds,
            bezos_scan_interval_seconds=bezos_scan_interval_seconds,
            linus_max_claude_windows=linus_max_claude_windows,
            llm_base_url=llm_base_url,
            llm_api_key=llm_api_key,
            llm_model=llm_model,
        )

    @classmethod
    def from_env(cls, root: str | Path | None = None) -> "ClocklessConfig":
        selected_root = root if root is not None else os.getenv("CLOCKLESS_ROOT", ".")
        return cls.from_root(
            selected_root,
            worker_mode=os.getenv("CLOCKLESS_WORKER_MODE", "stub"),
            watch_interval_seconds=_int_from_env("CLOCKLESS_WATCH_INTERVAL_SECONDS", 60),
            bezos_scan_interval_seconds=_int_from_env(
                "CLOCKLESS_BEZOS_SCAN_INTERVAL_SECONDS", 14_400
            ),
            linus_max_claude_windows=_int_from_env("CLOCKLESS_LINUS_MAX_CLAUDE_WINDOWS", 8),
            llm_base_url=os.getenv("CLOCKLESS_LLM_BASE_URL"),
            llm_api_key=os.getenv("CLOCKLESS_LLM_API_KEY"),
            llm_model=os.getenv("CLOCKLESS_LLM_MODEL"),
        )

    def ensure_workspace(self) -> None:
        for path in (
            self.inbox_dir,
            self.customer_inbox_dir,
            self.feedback_dir,
            self.company_dir,
            self.tasks_dir,
            self.artifacts_dir,
            self.logs_dir,
        ):
            path.mkdir(parents=True, exist_ok=True)
```

- [ ] **Step 4: Run config tests to verify they pass**

Run:

```powershell
python -m pytest tests/test_config.py -v
```

Expected: PASS.

- [ ] **Step 5: Commit**

Run:

```powershell
git add pyproject.toml src/clockless/__init__.py src/clockless/config.py tests/test_config.py
git commit -m "feat: add clockless project scaffold"
```

---

### Task 2: Markdown Task Format

**Files:**
- Create: `src/clockless/task_format.py`
- Create: `tests/test_task_format.py`

- [ ] **Step 1: Write failing task format tests**

Create `tests/test_task_format.py`:

```python
from pathlib import Path

import pytest

from clockless.task_format import Task, TaskFormatError, read_task, write_task


def test_read_task_parses_front_matter_and_body(tmp_path: Path):
    task_path = tmp_path / "task.md"
    task_path.write_text(
        """---
id: task-demo-linus
owner: linus
status: ready
priority: high
source: inbox/demo.md
updated_at: 2026-06-08T20:30:00+08:00
depends_on: []
revision: 1
---

# Goal
Build the engine.
""",
        encoding="utf-8",
    )

    task = read_task(task_path)

    assert task.id == "task-demo-linus"
    assert task.owner == "linus"
    assert task.status == "ready"
    assert task.metadata["depends_on"] == []
    assert "# Goal" in task.body


def test_write_task_round_trips_metadata(tmp_path: Path):
    task = Task(
        metadata={
            "id": "task-demo-jobs",
            "owner": "jobs",
            "status": "needs_revision",
            "priority": "normal",
            "source": "inbox/demo.md",
            "updated_at": "2026-06-08T20:30:00+08:00",
            "depends_on": ["task-a"],
            "revision": 2,
        },
        body="# Goal\nDesign it.\n",
    )
    task_path = tmp_path / "task.md"

    write_task(task, task_path)

    parsed = read_task(task_path)
    assert parsed.metadata == task.metadata
    assert parsed.body == task.body


def test_invalid_task_missing_required_field_raises(tmp_path: Path):
    task_path = tmp_path / "bad.md"
    task_path.write_text("---\nid: task-bad\n---\n\n# Goal\nBroken\n", encoding="utf-8")

    with pytest.raises(TaskFormatError, match="missing required field"):
        read_task(task_path)


def test_append_work_log_adds_entry():
    task = Task(
        metadata={
            "id": "task-demo-turing",
            "owner": "turing",
            "status": "ready",
            "priority": "normal",
            "source": "inbox/demo.md",
            "updated_at": "2026-06-08T20:30:00+08:00",
            "depends_on": [],
            "revision": 1,
        },
        body="# Goal\nVerify it.\n",
    )

    updated = task.append_work_log("Turing: Verification started.")

    assert "# Work Log" in updated.body
    assert "- Turing: Verification started." in updated.body
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```powershell
python -m pytest tests/test_task_format.py -v
```

Expected: FAIL because `clockless.task_format` does not exist.

- [ ] **Step 3: Implement task parser and writer**

Create `src/clockless/task_format.py`:

```python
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
VALID_STATUSES = {"ready", "in_progress", "review", "done", "blocked", "needs_revision", "cancelled"}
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
        end_index = next(index for index, line in enumerate(lines[1:], start=1) if line.strip() == "---")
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
        raise TaskFormatError(f"{task.path or '<memory>'}: missing required field(s): {', '.join(missing)}")
    if task.owner not in VALID_OWNERS:
        raise TaskFormatError(f"{task.path or '<memory>'}: invalid owner {task.owner!r}")
    if task.status not in VALID_STATUSES:
        raise TaskFormatError(f"{task.path or '<memory>'}: invalid status {task.status!r}")
    if str(task.metadata["priority"]) not in VALID_PRIORITIES:
        raise TaskFormatError(f"{task.path or '<memory>'}: invalid priority {task.metadata['priority']!r}")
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
    keys = ["id", "owner", "status", "priority", "source", "updated_at", "depends_on", "revision"]
    extra_keys = sorted(key for key in task.metadata if key not in keys)
    front_matter = ["---"]
    for key in [*keys, *extra_keys]:
        front_matter.append(f"{key}: {_format_scalar(task.metadata[key])}")
    front_matter.append("---")
    target.write_text("\n".join(front_matter) + "\n\n" + task.body.lstrip("\n"), encoding="utf-8")
```

- [ ] **Step 4: Run task format tests**

Run:

```powershell
python -m pytest tests/test_task_format.py -v
```

Expected: PASS.

- [ ] **Step 5: Commit**

Run:

```powershell
git add src/clockless/task_format.py tests/test_task_format.py
git commit -m "feat: add markdown task format"
```

---

### Task 3: Inbox And Structured Logs

**Files:**
- Create: `src/clockless/inbox.py`
- Create: `src/clockless/logs.py`
- Create: `tests/test_inbox_logs.py`

- [ ] **Step 1: Write failing inbox and log tests**

Create `tests/test_inbox_logs.py`:

```python
import json
from datetime import datetime, timezone
from pathlib import Path

from clockless.config import ClocklessConfig
from clockless.inbox import mark_messages_processed, read_unprocessed_messages
from clockless.logs import append_jsonl, log_error


def test_read_unprocessed_messages_ignores_customer_subfolder(tmp_path: Path):
    config = ClocklessConfig.from_root(tmp_path)
    config.ensure_workspace()
    (config.inbox_dir / "kelvin.md").write_text("Build the engine", encoding="utf-8")
    (config.customer_inbox_dir / "customer.md").write_text("Feedback", encoding="utf-8")

    messages = read_unprocessed_messages(config)

    assert [message.path.name for message in messages] == ["kelvin.md"]
    assert messages[0].content == "Build the engine"


def test_mark_messages_processed_hides_messages_on_next_read(tmp_path: Path):
    config = ClocklessConfig.from_root(tmp_path)
    config.ensure_workspace()
    (config.inbox_dir / "kelvin.md").write_text("Build the engine", encoding="utf-8")
    messages = read_unprocessed_messages(config)

    mark_messages_processed(config, messages, datetime(2026, 6, 8, tzinfo=timezone.utc))

    assert read_unprocessed_messages(config) == []


def test_append_jsonl_writes_one_json_object_per_line(tmp_path: Path):
    log_path = tmp_path / "events.jsonl"

    append_jsonl(log_path, {"type": "run", "ok": True})
    append_jsonl(log_path, {"type": "run", "ok": False})

    lines = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines()]
    assert lines == [{"type": "run", "ok": True}, {"type": "run", "ok": False}]


def test_log_error_writes_structured_error(tmp_path: Path):
    config = ClocklessConfig.from_root(tmp_path)
    config.ensure_workspace()

    log_error(
        config,
        kind="task_parse_error",
        message="Invalid front matter",
        path=tmp_path / "bad.md",
        now=datetime(2026, 6, 8, tzinfo=timezone.utc),
    )

    [entry] = [
        json.loads(line)
        for line in (config.logs_dir / "errors.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert entry["kind"] == "task_parse_error"
    assert entry["message"] == "Invalid front matter"
    assert entry["path"].endswith("bad.md")
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```powershell
python -m pytest tests/test_inbox_logs.py -v
```

Expected: FAIL because inbox and log modules do not exist.

- [ ] **Step 3: Implement inbox and log helpers**

Create `src/clockless/logs.py`:

```python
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
    return [json.loads(line) for line in target.read_text(encoding="utf-8").splitlines() if line.strip()]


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
```

Create `src/clockless/inbox.py`:

```python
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
```

- [ ] **Step 4: Run inbox/log tests**

Run:

```powershell
python -m pytest tests/test_inbox_logs.py -v
```

Expected: PASS.

- [ ] **Step 5: Commit**

Run:

```powershell
git add src/clockless/inbox.py src/clockless/logs.py tests/test_inbox_logs.py
git commit -m "feat: add inbox and structured logs"
```

---

### Task 4: Deterministic Elon Planner

**Files:**
- Create: `src/clockless/planner.py`
- Create: `tests/test_planner.py`

- [ ] **Step 1: Write failing planner tests**

Create `tests/test_planner.py`:

```python
from datetime import datetime, timezone
from pathlib import Path

from clockless.config import ClocklessConfig
from clockless.inbox import InboxMessage
from clockless.planner import ElonPlanner
from clockless.task_format import read_task


def test_elon_planner_updates_mission_and_creates_role_tasks(tmp_path: Path):
    config = ClocklessConfig.from_root(tmp_path)
    config.ensure_workspace()
    message_path = config.inbox_dir / "kelvin.md"
    message_path.write_text("Build a customer onboarding agent.", encoding="utf-8")
    planner = ElonPlanner()

    result = planner.plan(
        config=config,
        messages=[InboxMessage(path=message_path, content="Build a customer onboarding agent.")],
        now=datetime(2026, 6, 8, 12, 0, tzinfo=timezone.utc),
    )

    assert result.created_task_count == 4
    assert "Build a customer onboarding agent." in config.mission_path.read_text(encoding="utf-8")
    owners = {read_task(path).owner for path in config.tasks_dir.glob("*.md")}
    assert owners == {"jobs", "linus", "turing", "bezos"}


def test_elon_planner_returns_zero_when_no_messages(tmp_path: Path):
    config = ClocklessConfig.from_root(tmp_path)
    config.ensure_workspace()
    planner = ElonPlanner()

    result = planner.plan(
        config=config,
        messages=[],
        now=datetime(2026, 6, 8, 12, 0, tzinfo=timezone.utc),
    )

    assert result.created_task_count == 0
    assert not config.mission_path.exists()
```

- [ ] **Step 2: Run planner tests to verify they fail**

Run:

```powershell
python -m pytest tests/test_planner.py -v
```

Expected: FAIL because `clockless.planner` does not exist.

- [ ] **Step 3: Implement deterministic Elon planner**

Create `src/clockless/planner.py`:

```python
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime

from clockless.config import ClocklessConfig
from clockless.inbox import InboxMessage
from clockless.task_format import Task, write_task


ROLE_GOALS = {
    "jobs": "Clarify the product and design direction for Kelvin's request.",
    "linus": "Plan the engineering implementation for Kelvin's request.",
    "turing": "Define verification and acceptance checks for Kelvin's request.",
    "bezos": "Identify customer success implications and follow-up opportunities.",
}

ROLE_ARTIFACTS = {
    "jobs": "prd.md",
    "linus": "implementation-plan.md",
    "turing": "verification-report.md",
    "bezos": "customer-insights.md",
}


@dataclass(frozen=True)
class PlannerResult:
    created_task_count: int
    updated_mission: bool


def _slug(value: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "-", value.lower()).strip("-")
    return cleaned[:48] or "message"


class ElonPlanner:
    def plan(
        self,
        *,
        config: ClocklessConfig,
        messages: list[InboxMessage],
        now: datetime,
    ) -> PlannerResult:
        if not messages:
            return PlannerResult(created_task_count=0, updated_mission=False)

        config.ensure_workspace()
        self._write_mission(config, messages, now)
        created = 0
        for message in messages:
            source_slug = _slug(message.path.stem)
            for owner, goal in ROLE_GOALS.items():
                task_id = f"task-{source_slug}-{owner}"
                task_path = config.tasks_dir / f"{task_id}.md"
                if task_path.exists():
                    continue
                task = Task(
                    metadata={
                        "id": task_id,
                        "owner": owner,
                        "status": "ready",
                        "priority": "normal",
                        "source": str(message.path),
                        "updated_at": now.isoformat(),
                        "depends_on": [],
                        "revision": 1,
                    },
                    body=self._task_body(owner, goal, message.content),
                    path=task_path,
                )
                write_task(task, task_path)
                created += 1
        return PlannerResult(created_task_count=created, updated_mission=True)

    def _write_mission(
        self,
        config: ClocklessConfig,
        messages: list[InboxMessage],
        now: datetime,
    ) -> None:
        existing = config.mission_path.read_text(encoding="utf-8") if config.mission_path.exists() else ""
        entries = "\n".join(
            f"- {now.isoformat()} Kelvin via `{message.path.name}`: {message.content}"
            for message in messages
        )
        if existing:
            content = existing.rstrip() + "\n\n## New Kelvin Context\n" + entries + "\n"
        else:
            content = (
                "# Mission\n"
                "Build useful AI-agent systems for small and medium businesses through Kelvin's one-person company.\n\n"
                "## Operating Model\n"
                "Kelvin speaks to Elon. Elon maintains mission and tasks. Jobs, Linus, Turing, and Bezos execute role-owned work.\n\n"
                "## Kelvin Context\n"
                f"{entries}\n"
            )
        config.mission_path.write_text(content, encoding="utf-8")

    def _task_body(self, owner: str, goal: str, message: str) -> str:
        artifact = ROLE_ARTIFACTS[owner]
        return (
            f"# Goal\n{goal}\n\n"
            f"# Background\nKelvin asked: {message}\n\n"
            "# Acceptance Criteria\n"
            f"- [ ] Produce `{artifact}` in the task artifact directory.\n"
            "- [ ] Explain assumptions, decisions, and next verification steps.\n\n"
            "# Work Log\n"
            "- Elon: Created this task from Kelvin's inbox message.\n"
        )
```

- [ ] **Step 4: Run planner tests**

Run:

```powershell
python -m pytest tests/test_planner.py -v
```

Expected: PASS.

- [ ] **Step 5: Commit**

Run:

```powershell
git add src/clockless/planner.py tests/test_planner.py
git commit -m "feat: add deterministic elon planner"
```

---

### Task 5: Worker Registry, Artifacts, And LLM Boundary

**Files:**
- Create: `src/clockless/artifacts.py`
- Create: `src/clockless/llm.py`
- Create: `src/clockless/worker.py`
- Create: `tests/test_workers.py`

- [ ] **Step 1: Write failing worker tests**

Create `tests/test_workers.py`:

```python
from datetime import datetime, timezone
from pathlib import Path

from clockless.artifacts import ArtifactWriter
from clockless.config import ClocklessConfig
from clockless.llm import LLMError
from clockless.task_format import Task
from clockless.worker import LLMWorker, StubWorker


def _task(owner: str = "linus", status: str = "ready") -> Task:
    return Task(
        metadata={
            "id": f"task-demo-{owner}",
            "owner": owner,
            "status": status,
            "priority": "normal",
            "source": "inbox/demo.md",
            "updated_at": "2026-06-08T12:00:00+00:00",
            "depends_on": [],
            "revision": 1,
        },
        body="# Goal\nDo role work.\n",
    )


def test_stub_worker_writes_role_artifact(tmp_path: Path):
    config = ClocklessConfig.from_root(tmp_path)
    config.ensure_workspace()
    writer = ArtifactWriter(config)
    worker = StubWorker("linus")

    result = worker.run(
        task=_task("linus"),
        mission="# Mission\nBuild agents.\n",
        config=config,
        now=datetime(2026, 6, 8, tzinfo=timezone.utc),
    )
    paths = writer.write("task-demo-linus", result.artifacts)

    assert result.next_status == "review"
    assert result.work_log_entry.startswith("Linus:")
    assert [path.name for path in paths] == ["implementation-plan.md"]
    assert "Engineering Implementation" in paths[0].read_text(encoding="utf-8")


def test_stub_worker_templates_exist_for_all_roles(tmp_path: Path):
    config = ClocklessConfig.from_root(tmp_path)
    config.ensure_workspace()

    for owner, artifact in {
        "jobs": "prd.md",
        "linus": "implementation-plan.md",
        "turing": "verification-report.md",
        "bezos": "customer-insights.md",
    }.items():
        result = StubWorker(owner).run(
            task=_task(owner),
            mission="# Mission\nBuild agents.\n",
            config=config,
            now=datetime(2026, 6, 8, tzinfo=timezone.utc),
        )
        assert artifact in result.artifacts


def test_llm_worker_failure_is_exposed_as_llm_error(tmp_path: Path):
    class FailingClient:
        def generate(self, *, system_prompt: str, user_prompt: str) -> str:
            raise LLMError("model unavailable")

    config = ClocklessConfig.from_root(tmp_path, worker_mode="llm")
    worker = LLMWorker("jobs", FailingClient())

    try:
        worker.run(
            task=_task("jobs"),
            mission="# Mission\nBuild agents.\n",
            config=config,
            now=datetime(2026, 6, 8, tzinfo=timezone.utc),
        )
    except LLMError as exc:
        assert "model unavailable" in str(exc)
    else:
        raise AssertionError("LLMError was not raised")
```

- [ ] **Step 2: Run worker tests to verify they fail**

Run:

```powershell
python -m pytest tests/test_workers.py -v
```

Expected: FAIL because worker modules do not exist.

- [ ] **Step 3: Implement artifacts, LLM interface, and workers**

Create `src/clockless/artifacts.py`:

```python
from __future__ import annotations

from pathlib import Path

from clockless.config import ClocklessConfig


class ArtifactWriter:
    def __init__(self, config: ClocklessConfig) -> None:
        self.config = config

    def write(self, task_id: str, artifacts: dict[str, str]) -> list[Path]:
        task_dir = self.config.artifacts_dir / task_id
        task_dir.mkdir(parents=True, exist_ok=True)
        written: list[Path] = []
        for filename, content in artifacts.items():
            path = task_dir / filename
            path.write_text(content, encoding="utf-8")
            written.append(path)
        return written
```

Create `src/clockless/llm.py`:

```python
from __future__ import annotations

import json
import urllib.request
from typing import Protocol

from clockless.config import ClocklessConfig


class LLMError(RuntimeError):
    pass


class LLMClient(Protocol):
    def generate(self, *, system_prompt: str, user_prompt: str) -> str:
        ...


class OpenAICompatibleClient:
    def __init__(self, *, base_url: str, api_key: str, model: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model

    def generate(self, *, system_prompt: str, user_prompt: str) -> str:
        payload = json.dumps(
            {
                "model": self.model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            }
        ).encode("utf-8")
        request = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=payload,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                data = json.loads(response.read().decode("utf-8"))
        except Exception as exc:
            raise LLMError(str(exc)) from exc
        try:
            return data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMError("LLM response did not contain message content") from exc


def llm_client_from_config(config: ClocklessConfig) -> LLMClient | None:
    if not (config.llm_base_url and config.llm_api_key and config.llm_model):
        return None
    return OpenAICompatibleClient(
        base_url=config.llm_base_url,
        api_key=config.llm_api_key,
        model=config.llm_model,
    )
```

Create `src/clockless/worker.py`:

```python
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from clockless.config import ClocklessConfig
from clockless.llm import LLMClient
from clockless.task_format import Task


ROLE_LABELS = {
    "jobs": "Jobs",
    "linus": "Linus",
    "turing": "Turing",
    "bezos": "Bezos",
}

ARTIFACT_NAMES = {
    "jobs": "prd.md",
    "linus": "implementation-plan.md",
    "turing": "verification-report.md",
    "bezos": "customer-insights.md",
}

ARTIFACT_TITLES = {
    "jobs": "Product And Design Brief",
    "linus": "Engineering Implementation Plan",
    "turing": "Verification Report",
    "bezos": "Customer Success Insights",
}


@dataclass(frozen=True)
class WorkerResult:
    next_status: str
    artifacts: dict[str, str]
    work_log_entry: str
    blocked_reason: str | None = None


class StubWorker:
    def __init__(self, owner: str) -> None:
        self.owner = owner

    def run(
        self,
        *,
        task: Task,
        mission: str,
        config: ClocklessConfig,
        now: datetime,
    ) -> WorkerResult:
        label = ROLE_LABELS[self.owner]
        filename = ARTIFACT_NAMES[self.owner]
        title = ARTIFACT_TITLES[self.owner]
        content = (
            f"# {title}\n\n"
            f"Task: `{task.id}`\n\n"
            f"Generated at: {now.isoformat()}\n\n"
            "## Mission Context\n"
            f"{mission.strip() or 'No mission file exists yet.'}\n\n"
            "## Task Context\n"
            f"{task.body.strip()}\n\n"
            "## Output\n"
            f"{label} produced this deterministic MVP artifact. "
            "A future executor adapter can replace this stub while keeping the same artifact contract.\n"
        )
        return WorkerResult(
            next_status="review",
            artifacts={filename: content},
            work_log_entry=f"{label}: Produced `{filename}` in stub mode.",
        )


class LLMWorker:
    def __init__(self, owner: str, client: LLMClient) -> None:
        self.owner = owner
        self.client = client

    def run(
        self,
        *,
        task: Task,
        mission: str,
        config: ClocklessConfig,
        now: datetime,
    ) -> WorkerResult:
        label = ROLE_LABELS[self.owner]
        filename = ARTIFACT_NAMES[self.owner]
        content = self.client.generate(
            system_prompt=f"You are {label}, a role-specific agent in Kelvin's one-person company.",
            user_prompt=(
                f"Mission:\n{mission}\n\n"
                f"Task metadata:\n{task.metadata}\n\n"
                f"Task body:\n{task.body}\n\n"
                f"Write the artifact `{filename}` as Markdown."
            ),
        )
        return WorkerResult(
            next_status="review",
            artifacts={filename: content},
            work_log_entry=f"{label}: Produced `{filename}` with LLM mode.",
        )


def build_worker_registry(config: ClocklessConfig, client: LLMClient | None = None) -> dict[str, StubWorker | LLMWorker]:
    registry: dict[str, StubWorker | LLMWorker] = {}
    for owner in ROLE_LABELS:
        if config.worker_mode == "llm" and client is not None:
            registry[owner] = LLMWorker(owner, client)
        else:
            registry[owner] = StubWorker(owner)
    return registry
```

- [ ] **Step 4: Run worker tests**

Run:

```powershell
python -m pytest tests/test_workers.py -v
```

Expected: PASS.

- [ ] **Step 5: Commit**

Run:

```powershell
git add src/clockless/artifacts.py src/clockless/llm.py src/clockless/worker.py tests/test_workers.py
git commit -m "feat: add worker registry and artifacts"
```

---

### Task 6: Shared Engine Cycle

**Files:**
- Create: `src/clockless/engine.py`
- Create: `tests/test_engine_cycle.py`

- [ ] **Step 1: Write failing engine tests**

Create `tests/test_engine_cycle.py`:

```python
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from clockless.config import ClocklessConfig
from clockless.engine import run_cycle, should_run_bezos_scan
from clockless.task_format import read_task


def test_run_cycle_processes_inbox_into_tasks_and_artifacts(tmp_path: Path):
    config = ClocklessConfig.from_root(tmp_path)
    config.ensure_workspace()
    (config.inbox_dir / "kelvin.md").write_text("Build a customer onboarding agent.", encoding="utf-8")

    result = run_cycle(config, now=datetime(2026, 6, 8, 12, 0, tzinfo=timezone.utc))

    assert result.processed_messages == 1
    assert result.created_tasks == 4
    assert result.processed_tasks == 4
    assert config.mission_path.exists()
    assert len(list(config.tasks_dir.glob("*.md"))) == 4
    assert len(list(config.artifacts_dir.glob("task-*/*"))) == 4
    assert all(read_task(path).status == "review" for path in config.tasks_dir.glob("*.md"))


def test_run_cycle_logs_invalid_task_without_stopping(tmp_path: Path):
    config = ClocklessConfig.from_root(tmp_path)
    config.ensure_workspace()
    (config.tasks_dir / "bad.md").write_text("---\nid: bad\n---\n\nBroken\n", encoding="utf-8")

    result = run_cycle(config, now=datetime(2026, 6, 8, 12, 0, tzinfo=timezone.utc))

    assert result.errors == 1
    entries = [
        json.loads(line)
        for line in (config.logs_dir / "errors.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert entries[0]["kind"] == "task_parse_error"


def test_dependency_keeps_task_ready_until_dependency_done(tmp_path: Path):
    config = ClocklessConfig.from_root(tmp_path)
    config.ensure_workspace()
    dependency = config.tasks_dir / "task-dep.md"
    dependency.write_text(
        """---
id: task-dep
owner: jobs
status: review
priority: normal
source: inbox/demo.md
updated_at: 2026-06-08T12:00:00+00:00
depends_on: []
revision: 1
---

# Goal
Dependency.
""",
        encoding="utf-8",
    )
    dependent = config.tasks_dir / "task-dependent.md"
    dependent.write_text(
        """---
id: task-dependent
owner: linus
status: ready
priority: normal
source: inbox/demo.md
updated_at: 2026-06-08T12:00:00+00:00
depends_on: [task-dep]
revision: 1
---

# Goal
Wait for dependency.
""",
        encoding="utf-8",
    )

    run_cycle(config, now=datetime(2026, 6, 8, 12, 0, tzinfo=timezone.utc))

    task = read_task(dependent)
    assert task.status == "ready"
    assert "Waiting for dependencies" in task.body


def test_should_run_bezos_scan_respects_interval(tmp_path: Path):
    config = ClocklessConfig.from_root(tmp_path)
    config.ensure_workspace()
    now = datetime(2026, 6, 8, 12, 0, tzinfo=timezone.utc)

    assert should_run_bezos_scan(config, now)
    (config.logs_dir / "bezos-scan-state.json").write_text(
        json.dumps({"last_scan_at": now.isoformat()}),
        encoding="utf-8",
    )
    assert not should_run_bezos_scan(config, now + timedelta(hours=1))
    assert should_run_bezos_scan(config, now + timedelta(hours=4, seconds=1))
```

- [ ] **Step 2: Run engine tests to verify they fail**

Run:

```powershell
python -m pytest tests/test_engine_cycle.py -v
```

Expected: FAIL because `clockless.engine` does not exist.

- [ ] **Step 3: Implement shared engine cycle**

Create `src/clockless/engine.py`:

```python
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone

from clockless.artifacts import ArtifactWriter
from clockless.config import ClocklessConfig
from clockless.inbox import mark_messages_processed, read_unprocessed_messages
from clockless.llm import LLMError, llm_client_from_config
from clockless.logs import append_jsonl, log_error
from clockless.planner import ElonPlanner
from clockless.task_format import Task, TaskFormatError, read_task, write_task
from clockless.worker import build_worker_registry


@dataclass(frozen=True)
class EngineResult:
    processed_messages: int
    created_tasks: int
    processed_tasks: int
    errors: int


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _load_mission(config: ClocklessConfig) -> str:
    return config.mission_path.read_text(encoding="utf-8") if config.mission_path.exists() else ""


def _load_tasks(config: ClocklessConfig, now: datetime) -> tuple[list[Task], int]:
    tasks: list[Task] = []
    errors = 0
    for path in sorted(config.tasks_dir.glob("*.md")):
        try:
            tasks.append(read_task(path))
        except TaskFormatError as exc:
            errors += 1
            log_error(config, kind="task_parse_error", message=str(exc), path=path, now=now)
    return tasks, errors


def _dependencies_done(task: Task, tasks_by_id: dict[str, Task]) -> bool:
    return all(tasks_by_id.get(task_id) and tasks_by_id[task_id].status == "done" for task_id in task.depends_on)


def _append_waiting_log(task: Task, now: datetime) -> Task:
    waiting_for = ", ".join(task.depends_on)
    return task.append_work_log(f"Engine: Waiting for dependencies {waiting_for} at {now.isoformat()}.")


def should_run_bezos_scan(config: ClocklessConfig, now: datetime) -> bool:
    state_path = config.logs_dir / "bezos-scan-state.json"
    if not state_path.exists():
        return True
    try:
        state = json.loads(state_path.read_text(encoding="utf-8"))
        last_scan = datetime.fromisoformat(state["last_scan_at"])
    except (KeyError, ValueError, json.JSONDecodeError):
        return True
    elapsed = (now - last_scan).total_seconds()
    return elapsed >= config.bezos_scan_interval_seconds


def _mark_bezos_scan(config: ClocklessConfig, now: datetime) -> None:
    (config.logs_dir / "bezos-scan-state.json").write_text(
        json.dumps({"last_scan_at": now.isoformat()}, sort_keys=True),
        encoding="utf-8",
    )


def run_cycle(
    config: ClocklessConfig,
    *,
    now: datetime | None = None,
    planner: ElonPlanner | None = None,
    force_bezos_scan: bool = True,
) -> EngineResult:
    current_time = now or _now()
    config.ensure_workspace()
    errors = 0

    messages = read_unprocessed_messages(config)
    planner_result = (planner or ElonPlanner()).plan(config=config, messages=messages, now=current_time)
    if messages:
        mark_messages_processed(config, messages, current_time)

    tasks, parse_errors = _load_tasks(config, current_time)
    errors += parse_errors
    tasks_by_id = {task.id: task for task in tasks}
    mission = _load_mission(config)
    writer = ArtifactWriter(config)
    registry = build_worker_registry(config, llm_client_from_config(config))
    processed_tasks = 0

    for task in tasks:
        if task.status not in {"ready", "needs_revision"}:
            continue
        if task.owner == "bezos" and not force_bezos_scan and not should_run_bezos_scan(config, current_time):
            continue
        if not _dependencies_done(task, tasks_by_id):
            write_task(_append_waiting_log(task, current_time), task.path)
            continue
        worker = registry[task.owner]
        in_progress = task.with_metadata(status="in_progress", updated_at=current_time.isoformat())
        write_task(in_progress, task.path)
        try:
            result = worker.run(task=in_progress, mission=mission, config=config, now=current_time)
            writer.write(task.id, result.artifacts)
            updated = in_progress.with_metadata(
                status=result.next_status,
                updated_at=current_time.isoformat(),
            ).append_work_log(result.work_log_entry)
            write_task(updated, task.path)
            processed_tasks += 1
            if task.owner == "bezos":
                _mark_bezos_scan(config, current_time)
        except LLMError as exc:
            blocked = in_progress.with_metadata(status="blocked", updated_at=current_time.isoformat()).append_work_log(
                f"Engine: Blocked after LLM failure: {exc}"
            )
            write_task(blocked, task.path)
            log_error(config, kind="llm_error", message=str(exc), path=task.path, now=current_time)
            errors += 1
        except OSError as exc:
            blocked = in_progress.with_metadata(status="blocked", updated_at=current_time.isoformat()).append_work_log(
                f"Engine: Blocked after artifact write failure: {exc}"
            )
            write_task(blocked, task.path)
            log_error(config, kind="artifact_write_error", message=str(exc), path=task.path, now=current_time)
            errors += 1

    append_jsonl(
        config.logs_dir / "runs.jsonl",
        {
            "timestamp": current_time.isoformat(),
            "processed_messages": len(messages),
            "created_tasks": planner_result.created_task_count,
            "processed_tasks": processed_tasks,
            "errors": errors,
        },
    )
    return EngineResult(
        processed_messages=len(messages),
        created_tasks=planner_result.created_task_count,
        processed_tasks=processed_tasks,
        errors=errors,
    )
```

- [ ] **Step 4: Run engine tests**

Run:

```powershell
python -m pytest tests/test_engine_cycle.py -v
```

Expected: PASS.

- [ ] **Step 5: Commit**

Run:

```powershell
git add src/clockless/engine.py tests/test_engine_cycle.py
git commit -m "feat: add clockless engine cycle"
```

---

### Task 7: CLI And Watch Loop

**Files:**
- Create: `src/clockless/cli.py`
- Create: `tests/test_cli.py`

- [ ] **Step 1: Write failing CLI tests**

Create `tests/test_cli.py`:

```python
from datetime import datetime, timedelta, timezone
from pathlib import Path

from clockless.cli import main
from clockless.config import ClocklessConfig
from clockless.engine import watch_loop


def test_init_command_creates_workspace(tmp_path: Path):
    exit_code = main(["init", "--root", str(tmp_path)])

    assert exit_code == 0
    assert (tmp_path / "inbox").is_dir()
    assert (tmp_path / "company" / "tasks").is_dir()


def test_run_once_command_processes_message(tmp_path: Path):
    config = ClocklessConfig.from_root(tmp_path)
    config.ensure_workspace()
    (config.inbox_dir / "kelvin.md").write_text("Build onboarding.", encoding="utf-8")

    exit_code = main(["run-once", "--root", str(tmp_path)])

    assert exit_code == 0
    assert (tmp_path / "company" / "mission.md").exists()
    assert len(list((tmp_path / "company" / "artifacts").glob("task-*/*"))) == 4


def test_watch_loop_uses_injected_sleep_and_cycle_limit(tmp_path: Path):
    config = ClocklessConfig.from_root(tmp_path, watch_interval_seconds=5)
    calls: list[int] = []
    sleeps: list[int] = []
    now = datetime(2026, 6, 8, 12, 0, tzinfo=timezone.utc)

    def cycle(config, now, force_bezos_scan):
        calls.append(1)

    def sleep(seconds: int):
        sleeps.append(seconds)

    def clock():
        return now + timedelta(seconds=len(calls))

    watch_loop(config, cycles=2, cycle=cycle, sleep=sleep, clock=clock)

    assert len(calls) == 2
    assert sleeps == [5]
```

- [ ] **Step 2: Run CLI tests to verify they fail**

Run:

```powershell
python -m pytest tests/test_cli.py -v
```

Expected: FAIL because `clockless.cli` and `watch_loop` do not exist.

- [ ] **Step 3: Add watch loop to engine**

Append this function to `src/clockless/engine.py`:

```python
def watch_loop(
    config: ClocklessConfig,
    *,
    cycles: int | None = None,
    cycle=run_cycle,
    sleep=None,
    clock=None,
) -> None:
    import time

    sleep_fn = sleep or time.sleep
    clock_fn = clock or _now
    completed = 0
    while cycles is None or completed < cycles:
        cycle(config, now=clock_fn(), force_bezos_scan=False)
        completed += 1
        if cycles is not None and completed >= cycles:
            break
        sleep_fn(config.watch_interval_seconds)
```

- [ ] **Step 4: Implement CLI**

Create `src/clockless/cli.py`:

```python
from __future__ import annotations

import argparse
from pathlib import Path

from clockless.config import ClocklessConfig
from clockless.engine import run_cycle, watch_loop


def _config_from_args(args: argparse.Namespace) -> ClocklessConfig:
    root = Path(args.root)
    return ClocklessConfig.from_env(root=root)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="clockless")
    subparsers = parser.add_subparsers(dest="command", required=True)

    init_parser = subparsers.add_parser("init", help="Create Clockless Engine runtime directories")
    init_parser.add_argument("--root", default=".", help="Workspace root")

    run_parser = subparsers.add_parser("run-once", help="Run one Clockless Engine cycle")
    run_parser.add_argument("--root", default=".", help="Workspace root")

    watch_parser = subparsers.add_parser("watch", help="Run Clockless Engine repeatedly")
    watch_parser.add_argument("--root", default=".", help="Workspace root")
    watch_parser.add_argument("--interval", type=int, default=None, help="Override watch interval in seconds")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    config = _config_from_args(args)
    if getattr(args, "interval", None) is not None:
        config = ClocklessConfig.from_root(
            config.root,
            worker_mode=config.worker_mode,
            watch_interval_seconds=args.interval,
            bezos_scan_interval_seconds=config.bezos_scan_interval_seconds,
            linus_max_claude_windows=config.linus_max_claude_windows,
            llm_base_url=config.llm_base_url,
            llm_api_key=config.llm_api_key,
            llm_model=config.llm_model,
        )

    if args.command == "init":
        config.ensure_workspace()
        print(f"Initialized Clockless workspace at {config.root}")
        return 0
    if args.command == "run-once":
        result = run_cycle(config)
        print(
            "Processed "
            f"{result.processed_messages} message(s), "
            f"{result.created_tasks} new task(s), "
            f"{result.processed_tasks} task(s), "
            f"{result.errors} error(s)."
        )
        return 0
    if args.command == "watch":
        config.ensure_workspace()
        print(f"Watching {config.root} every {config.watch_interval_seconds} second(s).")
        watch_loop(config)
        return 0
    parser.error(f"Unsupported command: {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 5: Run CLI tests**

Run:

```powershell
python -m pytest tests/test_cli.py -v
```

Expected: PASS.

- [ ] **Step 6: Commit**

Run:

```powershell
git add src/clockless/engine.py src/clockless/cli.py tests/test_cli.py
git commit -m "feat: add clockless cli"
```

---

### Task 8: README, Example Inbox, And Full Verification

**Files:**
- Create: `README.md`
- Create: `examples/inbox/kelvin-request.md`
- Modify: `.gitignore` if runtime output is not already ignored.

- [ ] **Step 1: Add a sample Kelvin inbox message**

Create `examples/inbox/kelvin-request.md`:

```md
Kelvin: I want to build a customer onboarding agent for a small business.
It should collect the customer's goal, suggest the first workflow to automate,
and hand off unclear requirements back to me through Elon.
```

- [ ] **Step 2: Write README**

Create `README.md`:

````md
# One Person Company

Clockless Engine is a local coordination kernel for Kelvin's one-person AI company.
Kelvin writes messages to an inbox, Elon converts them into mission and task files,
and Jobs, Linus, Turing, and Bezos process role-owned tasks into artifacts.

## Quick Start

```powershell
python -m pip install -e .[dev]
python -m clockless.cli init --root .
Copy-Item examples/inbox/kelvin-request.md inbox/kelvin-request.md
python -m clockless.cli run-once --root .
```

After `run-once`, inspect:

```text
company/mission.md
company/tasks/
company/artifacts/
company/logs/
```

## Watch Mode

```powershell
python -m clockless.cli watch --root . --interval 60
```

`watch` runs the same engine core as `run-once`. It repeats on the configured interval and keeps Bezos feedback scans on a four-hour cadence.

## Runtime Layout

```text
inbox/
feedback/
company/
  mission.md
  tasks/
  artifacts/
  logs/
```

## Task Format

Tasks are Markdown files with YAML-like front matter:

```md
---
id: task-demo-linus
owner: linus
status: ready
priority: normal
source: inbox/demo.md
updated_at: 2026-06-08T12:00:00+00:00
depends_on: []
revision: 1
---

# Goal
Plan the implementation.
```

## Worker Modes

Default mode is `stub`, which is deterministic and requires no model credentials.

Optional LLM mode uses an OpenAI-compatible endpoint:

```powershell
$env:CLOCKLESS_WORKER_MODE = "llm"
$env:CLOCKLESS_LLM_BASE_URL = "https://api.example.com/v1"
$env:CLOCKLESS_LLM_API_KEY = "..."
$env:CLOCKLESS_LLM_MODEL = "model-name"
python -m clockless.cli run-once --root .
```

If credentials are absent, the engine falls back to stub workers.

## Roles

- Elon maintains `company/mission.md` and creates or revises tasks.
- Jobs creates product and design artifacts.
- Linus creates engineering artifacts. The future Claude Code concurrency limit defaults to 8.
- Turing creates verification artifacts.
- Bezos creates customer-success artifacts and scans feedback on a four-hour cadence in watch mode.

## Safety

The MVP does not contact customers, push to GitHub, execute arbitrary shell commands, or launch Claude Code, Codex, Stitch, WeChat, or Feishu integrations. Those capabilities are future adapters.
````

- [ ] **Step 3: Run full test suite**

Run:

```powershell
python -m pytest -v
```

Expected: all tests PASS.

- [ ] **Step 4: Run local smoke test**

Run:

```powershell
python -m clockless.cli init --root .
Copy-Item examples/inbox/kelvin-request.md inbox/kelvin-request.md
python -m clockless.cli run-once --root .
```

Expected output includes:

```text
Processed 1 message(s), 4 new task(s), 4 task(s), 0 error(s).
```

Expected files:

```text
company/mission.md
company/tasks/task-kelvin-request-jobs.md
company/tasks/task-kelvin-request-linus.md
company/tasks/task-kelvin-request-turing.md
company/tasks/task-kelvin-request-bezos.md
company/artifacts/task-kelvin-request-jobs/prd.md
company/artifacts/task-kelvin-request-linus/implementation-plan.md
company/artifacts/task-kelvin-request-turing/verification-report.md
company/artifacts/task-kelvin-request-bezos/customer-insights.md
company/logs/runs.jsonl
```

- [ ] **Step 5: Confirm ignored runtime output does not enter git**

Run:

```powershell
git status --short
```

Expected tracked changes include README and example only; `company/` and `inbox/` are ignored.

- [ ] **Step 6: Commit**

Run:

```powershell
git add README.md examples/inbox/kelvin-request.md .gitignore
git commit -m "docs: add clockless quick start"
```

---

## Plan Self-Review

- Spec coverage: The tasks cover scaffold, CLI, runtime directory creation, inbox loading, Markdown task parsing/writing, deterministic Elon planner, worker registry, stub workers, optional LLM boundary, structured logs, tests, README, and example inbox.
- Scope check: The plan excludes WeChat, Feishu, Claude Code, Codex, Stitch, GitHub automation, dashboard work, and true concurrent worker execution.
- Type consistency: `ClocklessConfig`, `Task`, `WorkerResult`, `EngineResult`, `ElonPlanner`, `ArtifactWriter`, `StubWorker`, `LLMWorker`, `run_cycle`, and `watch_loop` are consistently named across tasks.
- Verification: Each task has a failing test command, passing test command, and commit step; the final task runs the full pytest suite and a CLI smoke test.
