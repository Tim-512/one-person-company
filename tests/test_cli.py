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
