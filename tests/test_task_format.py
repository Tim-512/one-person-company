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
