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
