# Reference analysis

The reference directory is read-only material, excluded by the existing gitignore.

- `legacy_cx/task_planner.py`: Ollama `/api/chat`, JSON schema format, `done`/length checks and usage timing are relevant; its profile schema, project-specific instructions and keyword fallback are not.
- `legacy_cx/codex_router.py`: sequential execution and model arguments are useful examples; its keyword classifier, profiles and CLI execution are excluded.
- `legacy_cx/codex_app_server.py`: JSON-RPC request IDs, thread/turn lifecycle, approval requests and cumulative token events inform the implemented worker. It assumes a previous session in some modes; the new design requires a new thread per task.
- `legacy_cx/codex_usage.py`: distinguishes cached and total tokens; rollout-file assumptions should not replace confirmed protocol data.
- `task_queue.py`, `task_status.py`, `interactive_cli.py`: queue editing, cancellation and prompt-toolkit interaction informed the current TUI; regex-based state inference, retry and prefetch are excluded.
- `chat/tui.py` and `chat/interactive.py`: the current TUI adapts its layout, scrolling, selection and input conventions, replacing subprocess output parsing with typed application events. Mouse-drag support uses a guarded renderer compatibility path and still requires real-terminal validation. The actual reference image is `reference/ui-reference.png`: dark header, log, task rows, approval menu, queue, input and status bar.
- `explicit_routing.py` and `export_sim_format.py` are excluded.

No reference source is copied or modified. The system must not treat context files as authority to override harness policy or file access limits.
