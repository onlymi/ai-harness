# AI Harness

AI Harness is a work-in-progress shared planning and execution harness for separately configured projects. Its current flow is project context → one structured Ollama planner request → validation → explicit plan approval → sequential Codex app-server tasks. The CLI and prompt-toolkit TUI share the same application service. This implementation is not yet fully verified for production use; see [implementation status](docs/implementation-status.md) for missing features and test results.

## Installation and configuration

Python 3.12 and an installed Codex CLI are required. Install from this checkout with `python -m pip install -e '.[dev]'`. Configuration is in `config/settings.toml`, model candidates are in `config/models.json`, and the planner prompt is in `prompts/planner.md`. Paths in the default settings are resolved relative to this checkout. Wheel resources are installed under the environment’s `share/ai-harness` directory; a separate temporary wheel environment was verified using locally available dependencies.

All example model candidates are disabled and their IDs are unverified. Before enabling a model, confirm its actual ID and effort against the installed app-server's `model/list`. The harness intersects enabled configuration with the server's advertised combinations; it does not invent or automatically enable a model. Configure an installed local Ollama model in settings. No model inference is performed by the test suite.

## Project setup

Each project opts in with `.harness.toml` at its root. Targets must exist and resolve inside the project. The harness does not create files in external projects automatically.

```toml
[project]
name = "Example"
[targets.frontend]
path = "frontend"
description = "Frontend application"
[targets.backend]
path = "backend"
description = "Backend application"
[targets.shared]
path = "."
description = "Project-wide tasks"
```

The current context collector includes scoped `AGENTS.md` instructions, limited project structure and recognized manifest names; it does not send entire source trees. It is not a sandbox, and the actual Codex permission policy remains authoritative.

## Usage

- `cx` starts the full-screen TUI. `cx --mock` starts a clearly labelled simulation that does not call models or modify projects; `--mock` is only available for the TUI.
- `cx plan "request" --project PATH` creates a validated plan without executing tasks.
- `cx run "request" --project PATH` displays the plan and requires an explicit `run` response before execution. `--target`, `--model` and `--effort` can constrain selection.
- `cx models` shows configured candidates and cached confirmation status; `cx models --refresh` queries the app-server. The TUI supports `/models` and `/models refresh`. Confirmation is rechecked live before execution, and only explicitly enabled entries matching server IDs and efforts become routing candidates. `cx config` and `cx stats` show settings and recorded task usage.

Codex permission approvals are separate from plan approval. Noninteractive CLI execution is refused. Current TUI command and input coverage is incomplete; see the status document before relying on it. Mock integration tests are distinct from actual Codex or Ollama use.

Run records are written under the configured storage path, default `.runs/`. They store limited plan/result metadata, events without payloads, and available token snapshots; prompts, worker output and command details are omitted. Cached and reasoning tokens are not added to their parent categories. Costs and unknown token counts are not estimated.

## Testing and limitations

Run `pytest` and `pyright` in the project environment. The suite uses a mock planner and mock app-server process and makes no model inference calls. Actual Ollama inference, app-server execution, model/effort application and interactive approval have not been verified in this environment. TUI mouse selection, several requested commands, comprehensive cancellation handling, complete statistics remain unfinished.

See [architecture](docs/architecture.md), [reference analysis](docs/reference-analysis.md), [app-server investigation](docs/app-server.md), and the authoritative [implementation plan](docs/implementation-plan.md).
