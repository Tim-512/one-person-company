from __future__ import annotations

import argparse
from pathlib import Path

from clockless.config import ClocklessConfig
from clockless.engine import run_cycle, watch_loop


def _config_from_args(args: argparse.Namespace) -> ClocklessConfig:
    root = Path(args.root)
    return ClocklessConfig.from_env(root=root)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="clockless")
    subparsers = parser.add_subparsers(dest="command", required=True)

    init_parser = subparsers.add_parser("init", help="Create Clockless Engine runtime directories")
    init_parser.add_argument("--root", default=".", help="Workspace root")

    run_parser = subparsers.add_parser("run-once", help="Run one Clockless Engine cycle")
    run_parser.add_argument("--root", default=".", help="Workspace root")

    watch_parser = subparsers.add_parser("watch", help="Run Clockless Engine repeatedly")
    watch_parser.add_argument("--root", default=".", help="Workspace root")
    watch_parser.add_argument("--interval", type=int, default=None, help="Override watch interval in seconds")
    return parser


def _with_interval(config: ClocklessConfig, interval: int | None) -> ClocklessConfig:
    if interval is None:
        return config
    return ClocklessConfig.from_root(
        config.root,
        worker_mode=config.worker_mode,
        watch_interval_seconds=interval,
        bezos_scan_interval_seconds=config.bezos_scan_interval_seconds,
        linus_max_claude_windows=config.linus_max_claude_windows,
        llm_base_url=config.llm_base_url,
        llm_api_key=config.llm_api_key,
        llm_model=config.llm_model,
    )


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    config = _with_interval(_config_from_args(args), getattr(args, "interval", None))

    if args.command == "init":
        config.ensure_workspace()
        print(f"Initialized Clockless workspace at {config.root}")
        return 0
    if args.command == "run-once":
        result = run_cycle(config)
        print(
            "Processed "
            f"{result.processed_messages} message(s), "
            f"{result.created_tasks} new task(s), "
            f"{result.processed_tasks} task(s), "
            f"{result.errors} error(s)."
        )
        return 0
    if args.command == "watch":
        config.ensure_workspace()
        print(f"Watching {config.root} every {config.watch_interval_seconds} second(s).")
        watch_loop(config)
        return 0
    parser.error(f"Unsupported command: {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
