# Architecture

The implemented path is CLI or TUI → `ApplicationService` → project resolver and bounded context → prompt builder → one Ollama provider call → Pydantic plan and deterministic validation → explicit plan approval → sequential task execution → Codex app-server worker → limited run metadata and token snapshots. The same plan is revalidated before execution without calling the planner again. See [implementation status](implementation-status.md) for incomplete integration and verification.

`workspace` identifies projects only by `.harness.toml` and resolves target directories inside the project. `context` collects scoped instruction files and bounded metadata. `routing` intersects enabled model candidates with app-server capabilities. `planner` and `providers` generate a plan without running tasks. `validation` checks references, targets, routing constraints and dependencies. `application` coordinates approval, events, and sequential execution; `execution` owns the request queue. `workers` handles JSON-RPC, separate task threads and user permission requests. `tracking` stores snapshots and limited metadata without raw prompts or tool output. `cli` and `chat` consume the service.

Project context is untrusted data, not planner policy. A working directory is not a security sandbox. Permissions remain enforced by Codex and its environment. The implementation deliberately excludes automatic retries, escalation, replanning, checkpointing and parallel workers.

Current verification is primarily Mock based. Actual Ollama inference, Codex execution, model and effort application, interactive approval and the full TUI workflow remain unverified. No claim of completed Phase 6–10 follows from passing Mock tests.
