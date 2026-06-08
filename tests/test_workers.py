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
