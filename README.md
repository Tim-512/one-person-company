# One Person Company

Clockless Engine is a local coordination kernel for Kelvin's one-person AI company.
Kelvin writes messages to an inbox, Elon converts them into mission and task files,
and Jobs, Linus, Turing, and Bezos process role-owned tasks into artifacts.

## Quick Start

```powershell
D:\anaconda\python.exe -m pip install -e .[dev]
D:\anaconda\python.exe -m clockless.cli init --root .
Copy-Item examples/inbox/kelvin-request.md inbox/kelvin-request.md
D:\anaconda\python.exe -m clockless.cli run-once --root .
```

After `run-once`, inspect:

```text
company/mission.md
company/tasks/
company/artifacts/
company/logs/
```

## Watch Mode

```powershell
D:\anaconda\python.exe -m clockless.cli watch --root . --interval 60
```

`watch` runs the same engine core as `run-once`. It repeats on the configured
interval and keeps Bezos feedback scans on a four-hour cadence.

## Runtime Layout

```text
inbox/
feedback/
company/
  mission.md
  tasks/
  artifacts/
  logs/
```

## Task Format

Tasks are Markdown files with YAML-like front matter:

```md
---
id: task-demo-linus
owner: linus
status: ready
priority: normal
source: inbox/demo.md
updated_at: 2026-06-08T12:00:00+00:00
depends_on: []
revision: 1
---

# Goal
Plan the implementation.
```

## Worker Modes

Default mode is `stub`, which is deterministic and requires no model credentials.

Optional LLM mode uses an OpenAI-compatible endpoint:

```powershell
$env:CLOCKLESS_WORKER_MODE = "llm"
$env:CLOCKLESS_LLM_BASE_URL = "https://api.example.com/v1"
$env:CLOCKLESS_LLM_API_KEY = "..."
$env:CLOCKLESS_LLM_MODEL = "model-name"
D:\anaconda\python.exe -m clockless.cli run-once --root .
```

If credentials are absent, the engine falls back to stub workers.

## Roles

- Elon maintains `company/mission.md` and creates or revises tasks.
- Jobs creates product and design artifacts.
- Linus creates engineering artifacts. The future Claude Code concurrency limit defaults to 8.
- Turing creates verification artifacts.
- Bezos creates customer-success artifacts and scans feedback on a four-hour cadence in watch mode.

## Safety

The MVP does not contact customers, push to GitHub, execute arbitrary shell commands,
or launch Claude Code, Codex, Stitch, WeChat, or Feishu integrations. Those
capabilities are future adapters.
