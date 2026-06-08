from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


VALID_WORKER_MODES = {"stub", "llm"}


def _int_from_env(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        value = int(raw)
    except ValueError:
        return default
    return value if value > 0 else default


@dataclass(frozen=True)
class ClocklessConfig:
    root: Path
    inbox_dir: Path
    customer_inbox_dir: Path
    feedback_dir: Path
    company_dir: Path
    mission_path: Path
    tasks_dir: Path
    artifacts_dir: Path
    logs_dir: Path
    processed_inbox_log: Path
    worker_mode: str = "stub"
    watch_interval_seconds: int = 60
    bezos_scan_interval_seconds: int = 14_400
    linus_max_claude_windows: int = 8
    llm_base_url: str | None = None
    llm_api_key: str | None = None
    llm_model: str | None = None

    @classmethod
    def from_root(
        cls,
        root: str | Path,
        *,
        worker_mode: str = "stub",
        watch_interval_seconds: int = 60,
        bezos_scan_interval_seconds: int = 14_400,
        linus_max_claude_windows: int = 8,
        llm_base_url: str | None = None,
        llm_api_key: str | None = None,
        llm_model: str | None = None,
    ) -> "ClocklessConfig":
        root_path = Path(root).resolve()
        company_dir = root_path / "company"
        mode = worker_mode if worker_mode in VALID_WORKER_MODES else "stub"
        return cls(
            root=root_path,
            inbox_dir=root_path / "inbox",
            customer_inbox_dir=root_path / "inbox" / "customer",
            feedback_dir=root_path / "feedback",
            company_dir=company_dir,
            mission_path=company_dir / "mission.md",
            tasks_dir=company_dir / "tasks",
            artifacts_dir=company_dir / "artifacts",
            logs_dir=company_dir / "logs",
            processed_inbox_log=company_dir / "logs" / "processed-inbox.jsonl",
            worker_mode=mode,
            watch_interval_seconds=watch_interval_seconds,
            bezos_scan_interval_seconds=bezos_scan_interval_seconds,
            linus_max_claude_windows=linus_max_claude_windows,
            llm_base_url=llm_base_url,
            llm_api_key=llm_api_key,
            llm_model=llm_model,
        )

    @classmethod
    def from_env(cls, root: str | Path | None = None) -> "ClocklessConfig":
        selected_root = root if root is not None else os.getenv("CLOCKLESS_ROOT", ".")
        return cls.from_root(
            selected_root,
            worker_mode=os.getenv("CLOCKLESS_WORKER_MODE", "stub"),
            watch_interval_seconds=_int_from_env("CLOCKLESS_WATCH_INTERVAL_SECONDS", 60),
            bezos_scan_interval_seconds=_int_from_env(
                "CLOCKLESS_BEZOS_SCAN_INTERVAL_SECONDS", 14_400
            ),
            linus_max_claude_windows=_int_from_env("CLOCKLESS_LINUS_MAX_CLAUDE_WINDOWS", 8),
            llm_base_url=os.getenv("CLOCKLESS_LLM_BASE_URL"),
            llm_api_key=os.getenv("CLOCKLESS_LLM_API_KEY"),
            llm_model=os.getenv("CLOCKLESS_LLM_MODEL"),
        )

    def ensure_workspace(self) -> None:
        for path in (
            self.inbox_dir,
            self.customer_inbox_dir,
            self.feedback_dir,
            self.company_dir,
            self.tasks_dir,
            self.artifacts_dir,
            self.logs_dir,
        ):
            path.mkdir(parents=True, exist_ok=True)
