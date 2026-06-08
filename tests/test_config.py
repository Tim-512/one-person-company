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
