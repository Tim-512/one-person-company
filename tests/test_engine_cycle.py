import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from clockless.config import ClocklessConfig
from clockless.engine import run_cycle, should_run_bezos_scan
from clockless.task_format import read_task


def test_run_cycle_processes_inbox_into_tasks_and_artifacts(tmp_path: Path):
    config = ClocklessConfig.from_root(tmp_path)
    config.ensure_workspace()
    (config.inbox_dir / "kelvin.md").write_text(
        "Build a customer onboarding agent.",
        encoding="utf-8",
    )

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
