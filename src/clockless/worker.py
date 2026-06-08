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
            "A future executor adapter can replace this stub while keeping the same artifact "
            "contract.\n"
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


def build_worker_registry(
    config: ClocklessConfig,
    client: LLMClient | None = None,
) -> dict[str, StubWorker | LLMWorker]:
    registry: dict[str, StubWorker | LLMWorker] = {}
    for owner in ROLE_LABELS:
        if config.worker_mode == "llm" and client is not None:
            registry[owner] = LLMWorker(owner, client)
        else:
            registry[owner] = StubWorker(owner)
    return registry
