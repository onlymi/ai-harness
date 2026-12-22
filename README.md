# AI Harness

A shared harness under development for planning and executing tasks across independently configured projects. The intended architecture uses a single structured Ollama planning call, explicit plan approval, and sequential Codex app-server workers. See [architecture](docs/architecture.md), [reference analysis](docs/reference-analysis.md), and [app-server investigation](docs/app-server.md).

This repository is at an early foundation stage. Initial plan models, validation and an Ollama request function are present. There is currently no `cx` command, integrated planner, execution worker, TUI, approval flow, or usage tracking. Do not use it for actual project execution yet.

Python 3.12 is required. Once dependencies are available, install with `python -m pip install -e '.[dev]'` and run `pytest` and `pyright`. Workspace tests can also run without external dependencies: `PYTHONPATH=src python -m unittest discover -s tests/unit`.

Each project is intended to opt in with its own `.harness.toml`, for example:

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

Target paths must exist and resolve within the project. No external project configuration is created by this repository.
