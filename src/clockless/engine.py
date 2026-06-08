from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable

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
    return all(
        tasks_by_id.get(task_id) is not None and tasks_by_id[task_id].status == "done"
        for task_id in task.depends_on
    )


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
    planner_result = (planner or ElonPlanner()).plan(
        config=config,
        messages=messages,
        now=current_time,
    )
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
        if task.owner == "bezos" and not force_bezos_scan and not should_run_bezos_scan(
            config,
            current_time,
        ):
            continue
        if not _dependencies_done(task, tasks_by_id):
            write_task(_append_waiting_log(task, current_time), task.path)
            continue
        worker = registry[task.owner]
        in_progress = task.with_metadata(status="in_progress", updated_at=current_time.isoformat())
        write_task(in_progress, task.path)
        try:
            result = worker.run(
                task=in_progress,
                mission=mission,
                config=config,
                now=current_time,
            )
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
            blocked = in_progress.with_metadata(
                status="blocked",
                updated_at=current_time.isoformat(),
            ).append_work_log(f"Engine: Blocked after LLM failure: {exc}")
            write_task(blocked, task.path)
            log_error(config, kind="llm_error", message=str(exc), path=task.path, now=current_time)
            errors += 1
        except OSError as exc:
            blocked = in_progress.with_metadata(
                status="blocked",
                updated_at=current_time.isoformat(),
            ).append_work_log(f"Engine: Blocked after artifact write failure: {exc}")
            write_task(blocked, task.path)
            log_error(
                config,
                kind="artifact_write_error",
                message=str(exc),
                path=task.path,
                now=current_time,
            )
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


def watch_loop(
    config: ClocklessConfig,
    *,
    cycles: int | None = None,
    cycle: Callable[..., object] = run_cycle,
    sleep: Callable[[int], object] | None = None,
    clock: Callable[[], datetime] | None = None,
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
