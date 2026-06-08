from __future__ import annotations

from pathlib import Path

from clockless.config import ClocklessConfig


class ArtifactWriter:
    def __init__(self, config: ClocklessConfig) -> None:
        self.config = config

    def write(self, task_id: str, artifacts: dict[str, str]) -> list[Path]:
        task_dir = self.config.artifacts_dir / task_id
        task_dir.mkdir(parents=True, exist_ok=True)
        written: list[Path] = []
        for filename, content in artifacts.items():
            path = task_dir / filename
            path.write_text(content, encoding="utf-8")
            written.append(path)
        return written
