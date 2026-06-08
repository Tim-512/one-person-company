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
    assert "Build a customer onboarding agent." in config.mission_path.read_text(
        encoding="utf-8"
    )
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
