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
        existing = (
            config.mission_path.read_text(encoding="utf-8")
            if config.mission_path.exists()
            else ""
        )
        entries = "\n".join(
            f"- {now.isoformat()} Kelvin via `{message.path.name}`: {message.content}"
            for message in messages
        )
        if existing:
            content = existing.rstrip() + "\n\n## New Kelvin Context\n" + entries + "\n"
        else:
            content = (
                "# Mission\n"
                "Build useful AI-agent systems for small and medium businesses through Kelvin's "
                "one-person company.\n\n"
                "## Operating Model\n"
                "Kelvin speaks to Elon. Elon maintains mission and tasks. Jobs, Linus, "
                "Turing, and Bezos execute role-owned work.\n\n"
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
