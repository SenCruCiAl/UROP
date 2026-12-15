# Procedure definition format (procedure.json)

*2026-12-03, status: active*

How a simulation's procedure is written as data ([simulation-structure-and-realism](simulation-structure-and-realism.md)). One file per package, schema
`Code/contracts/procedure-definition.schema.json`; the backend keeps a byte-identical copy (test enforces it), validates
at ingest and returns a summary as `versions[].procedure`. Unity's `ProcedureDefinition` parser rejects unknown keys.

- `anatomy[]` / `instruments[]`: glTF node names; instrument `tipNode` (default = node, origin at tip);
  every dimension `{value, unit, source}` with source or `unverified` (then in Project Info/review-queue.md).
- `steps[]`: `completeOn` = `"manual"` or `{event}`.
- `errors[]`: name + neutral definition + event. No thresholds in code.
- `metrics[]`: name + unit; optional `compute` = count(event) | max(event, field) | stepDuration(step). Never a score.
- `zones[]`: glTF node -> `enterEvent` / `exitEvent` (exit data has `maxDepthMm`, model mm, independent of AR scale).
- Engine events: `step_started`, `step_completed`, `error_event` (reserved names).
First user: root canal package (see 2026 12 03 root canal sim session).
