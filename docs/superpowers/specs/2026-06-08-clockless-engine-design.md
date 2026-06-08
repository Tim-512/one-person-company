# Clockless Engine Design

Date: 2026-06-08
Status: Approved draft for implementation planning
Repository: Tim-512/one-person-company

## Summary

Clockless Engine is the local coordination kernel for Kelvin's one-person AI company. Kelvin talks to Elon, the CEO agent, through an inbox-like message surface. Elon converts those messages into a persistent mission and task files. Jobs, Linus, Turing, and Bezos scan their assigned tasks on a schedule, produce artifacts, and update task status. The first version prioritizes a testable local kernel over deep external integrations.

The MVP is intentionally file-first:

- `inbox/` simulates Kelvin-to-Elon chat messages.
- `company/mission.md` stores the current mission, context, and operating assumptions.
- `company/tasks/*.md` stores machine-readable task metadata plus human-readable work context.
- `company/artifacts/<task-id>/` stores outputs from agents.
- `company/logs/` stores structured run logs and errors.

The engine has two runtime modes:

- `run-once`: process one engine cycle for tests and manual debugging.
- `watch`: process one cycle every configurable interval, defaulting to 60 seconds.

## Goals

1. Let Kelvin drive delivery by writing natural-language messages to a local inbox.
2. Let Elon update mission context and task files from Kelvin's messages.
3. Let Jobs, Linus, Turing, and Bezos scan their own work and produce artifacts.
4. Make all state auditable through Markdown files and structured logs.
5. Support stub workers by default and optional LLM-backed workers through an adapter interface.
6. Keep external chat, design, coding, verification, and customer-success tools behind adapters.

## Non-Goals For The MVP

- No production WeChat or Feishu integration.
- No web dashboard.
- No automatic GitHub push.
- No automatic customer contact.
- No automatic execution of risky shell commands.
- No direct dependency on OpenClaw, LangGraph, CrewAI, OpenAI Swarm, Stitch, Claude Code, or Codex.
- No true concurrent multi-process worker execution in the first implementation.

## Open-Source Research Notes

This project should borrow patterns without binding the first version to an external orchestration framework.

- [OpenClaw docs](https://docs.openclaw.ai/) describe a self-hosted gateway that connects chat apps and channel surfaces to local AI coding agents. Clockless Engine should borrow the gateway/channel idea for future WeChat and Feishu adapters, but should not depend on OpenClaw for the MVP.
- [LangChain/LangGraph handoffs](https://docs.langchain.com/oss/python/langchain/multi-agent/handoffs) describe handoffs as state or agent transitions. Clockless Engine should borrow the idea that ownership transfer is explicit and state-driven.
- [CrewAI Flows](https://docs.crewai.com/en/concepts/flows) emphasize structured workflow control and state management, while crews represent role-based collaboration. Clockless Engine should borrow the separation between controlled flow and role-specific work.
- [OpenAI Swarm](https://github.com/openai/swarm) is an educational lightweight multi-agent framework. Clockless Engine should borrow the simplicity of agent primitives and handoffs, but avoid relying on it as a production dependency.
- [Google Stitch](https://blog.google/innovation-and-ai/models-and-research/google-labs/stitch-ai-ui-design/) is relevant as a future Jobs executor for UI design prompts and design artifacts, not as a core engine dependency.

## Architecture

The MVP uses a single Python process that runs a deterministic engine cycle.

```text
inbox/*.md
  -> Elon planner
  -> company/mission.md + company/tasks/*.md
  -> worker registry scans Jobs/Linus/Turing/Bezos tasks
  -> company/artifacts/<task-id>/ + task status updates
  -> company/logs/*.jsonl
```

The architecture is deliberately simple:

- One engine cycle handles ingest, planning, worker dispatch, and logging.
- File I/O is the source of truth for MVP state.
- Worker execution is sequential in the first version.
- Adapters are explicit seams for future chat channels and tool executors.

Proposed source layout:

```text
src/clockless/
  __init__.py
  cli.py
  config.py
  engine.py
  inbox.py
  planner.py
  task_format.py
  worker.py
  artifacts.py
  llm.py
tests/
  test_engine_cycle.py
  test_task_format.py
  test_workers.py
README.md
```

Runtime workspace layout:

```text
inbox/
feedback/
company/
  mission.md
  tasks/
  artifacts/
  logs/
```

## Engine Cycle

Each `run-once` cycle performs these steps:

1. Load configuration and ensure runtime directories exist.
2. Read unprocessed messages from `inbox/`.
3. Ask Elon planner to update `company/mission.md`.
4. Ask Elon planner to create or revise `company/tasks/*.md`.
5. Scan tasks for Jobs, Linus, Turing, and Bezos.
6. For each eligible task, run the assigned worker.
7. Write worker artifacts to `company/artifacts/<task-id>/`.
8. Update task status and append work records.
9. Append structured logs to `company/logs/runs.jsonl`.
10. Append recoverable errors to `company/logs/errors.jsonl`.

The `watch` mode wraps the same engine cycle in a loop:

- Default interval: 60 seconds.
- Configurable interval through CLI or config.
- Bezos customer-success scan interval: 4 hours.
- `watch` must call the same core function as `run-once`; there should not be two separate code paths.

## Task Format

Tasks are Markdown files with YAML front matter.

```md
---
id: task-20260608-001
owner: linus
status: ready
priority: high
source: inbox/2026-06-08-kelvin.md
updated_at: 2026-06-08T20:30:00+08:00
depends_on: []
revision: 1
---

# Goal
Implement the requested capability.

# Background
Summary of Kelvin and Elon context.

# Acceptance Criteria
- [ ] The engine can run the relevant workflow.
- [ ] The artifact explains what changed and how to verify it.

# Work Log
- Elon: Created this task from Kelvin's request.
```

Required front matter fields:

- `id`: stable task id.
- `owner`: one of `jobs`, `linus`, `turing`, `bezos`.
- `status`: task status.
- `priority`: `low`, `normal`, `high`, or `urgent`.
- `source`: path or identifier of the originating message.
- `updated_at`: ISO 8601 timestamp.
- `depends_on`: list of task ids.
- `revision`: positive integer incremented when Elon revises scope.

## Task State Machine

Primary states:

```text
ready -> in_progress -> review -> done
```

Side states:

- `blocked`: missing information, failed tool call, invalid input, or unresolved dependency.
- `needs_revision`: Kelvin or Elon changed requirements and the worker must revisit the task.
- `cancelled`: Elon cancelled the task.

Worker eligibility:

- A worker may process a task only when `owner` matches its role.
- A worker may process `ready` or `needs_revision`.
- A worker must not process tasks with incomplete `depends_on` tasks.
- A worker must not edit mission-level strategy.

Revision rules:

- Elon may create new tasks.
- Elon may revise existing tasks and increment `revision`.
- Elon may set completed or in-progress tasks to `needs_revision`.
- Old artifacts are preserved; new artifacts are written under the same task id with revision-specific filenames when needed.

## Agent Roles

### Kelvin

Kelvin is the human chairman. In the MVP, Kelvin writes messages to `inbox/` instead of using WeChat or Feishu directly.

### Elon

Elon is the CEO agent and planner. Elon is the only agent allowed to update `company/mission.md` and create or rewrite task files. Elon:

- Interprets Kelvin's messages.
- Updates mission context and assumptions.
- Creates tasks with goals, background, owners, and acceptance criteria.
- Revises tasks when Kelvin sends new direction.
- Reopens tasks by setting `needs_revision`.

Elon does not write code, create final designs, validate deliverables, or contact customers.

### Jobs

Jobs owns product and design work. Jobs produces:

- PRDs.
- User flows.
- Design briefs.
- UI copy and interaction notes.
- Future Stitch prompts and design executor instructions.

Default artifact: `prd.md` or `design-brief.md`.

### Linus

Linus owns engineering. Linus produces:

- Implementation plans.
- Code change summaries.
- Local run instructions.
- Future Claude Code executor requests.

The MVP should include a config field for Linus' future Claude Code concurrency limit. The value should default to 8, but no real Claude Code windows are launched in the MVP.

Default artifact: `implementation-plan.md`.

### Turing

Turing owns verification. Turing produces:

- Test plans.
- Acceptance reports.
- Reproduction steps.
- Failure analysis.
- Future Codex verification executor requests.

Default artifact: `verification-report.md`.

### Bezos

Bezos owns customer success. Bezos reads customer feedback from `feedback/` or `inbox/customer/` and converts it into:

- Feature requests.
- Bug reports.
- Usage insights.
- Customer value expansion notes.

In `watch` mode, Bezos should run its feedback scan every 4 hours by default. In `run-once`, Bezos may process feedback once if present.

Default artifact: `customer-insights.md`.

## Worker Execution Modes

All workers share one execution interface:

```text
worker.run(task, mission, config) -> WorkerResult
```

`WorkerResult` includes:

- desired next status,
- artifact file names and content,
- work log entry,
- optional blocked reason.

Execution modes:

- `stub`: deterministic, no API key required, used by tests and demos.
- `llm`: optional mode that calls an LLM provider through `LLMClient`.

The MVP should implement a generic `LLMClient` interface and one concrete provider only if credentials are configured. If credentials are absent, the engine must fall back to `stub`.

Workers must write outputs to artifacts and update only their assigned task's status and work log. Workers must not modify `mission.md` or create unrelated tasks.

## Safety And Permission Boundaries

The MVP must be conservative:

- No worker automatically executes arbitrary shell commands.
- No worker pushes to GitHub.
- No worker sends messages to external customers.
- No worker writes outside the configured workspace.
- No worker modifies another worker's task.
- Elon is the only mission and task-authoring role.

Future external executors must sit behind adapters:

- WeChat and Feishu become inbox adapters.
- Claude Code becomes a Linus executor adapter with an 8-window concurrency limit.
- Codex becomes a Turing verification executor adapter.
- Stitch becomes a Jobs design executor adapter.
- Customer channels become Bezos feedback adapters.

Adapters should require explicit configuration and should be easy to disable.

## Error Handling

The engine should keep running when a single file, task, or worker fails.

Recoverable errors:

- Invalid inbox file: log the parse error and skip the file.
- Invalid task front matter: log the parse error and skip that task.
- LLM failure: mark the task `blocked` with a blocked reason.
- Missing dependency: leave the task `ready` and append a work log entry.
- Artifact write failure: mark task `blocked` and log the exception.

Error output:

- `company/logs/errors.jsonl` for structured errors.
- Task work log for human-readable summaries.

## Testing Strategy

Tests should focus on the shared engine core.

Required tests:

1. Inbox message creates or updates mission content.
2. Inbox message creates tasks with valid front matter.
3. Worker processes only matching owner tasks.
4. Worker skips tasks with incomplete dependencies.
5. Stub worker writes expected artifacts.
6. Status moves from `ready` to `review` or `done` according to worker result.
7. Invalid task files are logged without stopping the engine.
8. LLM failure marks a task as `blocked`.
9. `watch` calls the same cycle function used by `run-once`.
10. Bezos feedback scan respects the 4-hour interval in watch mode.

Testing should avoid fragile real-time waits. `watch` should accept an injectable sleep function and clock so tests can simulate time.

## MVP Acceptance Criteria

The MVP is complete when:

- `python -m clockless.cli run-once` can process a sample Kelvin inbox message.
- The engine creates or updates `company/mission.md`.
- The engine creates at least one task under `company/tasks/`.
- Jobs, Linus, Turing, and Bezos can each process an assigned task in stub mode.
- Artifacts are written under `company/artifacts/<task-id>/`.
- Task status and work log are updated.
- Recoverable errors are written to `company/logs/errors.jsonl`.
- `watch` can repeatedly run the same engine cycle at a configurable interval.
- The README explains setup, `run-once`, `watch`, task format, and future adapters.
- Tests pass locally.

## First Implementation Plan Scope

The first implementation plan should build only the MVP kernel:

- Python package scaffold.
- CLI with `init`, `run-once`, and `watch`.
- Runtime directory creation.
- Inbox loader.
- Markdown/YAML task parser and writer.
- Elon planner in deterministic stub form.
- Worker registry and stub workers.
- Optional LLM interface with safe fallback.
- Structured logs.
- Tests.
- README.

Do not implement actual WeChat, Feishu, Claude Code, Codex, Stitch, or GitHub automation in the first plan.
