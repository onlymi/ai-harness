# Architecture and implementation status

The intended flow is TUI/CLI → application service → project resolution and scoped context → prompt builder → one structured Ollama planning call → validation → explicit plan approval → sequential scheduler → Codex app-server worker → results and usage. App-server permission approvals are separate from plan approval. Worker and planner use replaceable interfaces. Planning never executes tools. No retry, escalation, replanning or parallel workers are in scope.

Phase status (2026-12-23):

1. Repository, reference and UI analysis: in progress; initial package and analysis recorded.
2. Workspace and context: initial implementation; broader context and integration remain.
3–5. Initial Pydantic plan schema, validator and Ollama request function exist; model registry, planner integration and comprehensive validation remain.
6–10. Not yet implemented or verified. In particular there is no executable worker, user approval flow, TUI, CLI, model registry or token accounting yet.

Contexts are untrusted project data, not planner policy. Target paths resolve inside the selected project; a working directory alone is not a security sandbox. Run records, once implemented, must be scoped per project and must not include credentials.
