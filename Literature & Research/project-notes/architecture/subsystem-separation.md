# Subsystem separation (ADR-6)

*2026-11-18, status: active*

Rendering, rigid-body/collision, biomechanics, haptics, procedure logic and recording are separate subsystems behind
interfaces, so e.g. PhysX collision now / SOFA soft tissue later can swap without touching procedure logic.

| Subsystem | Rate (targets, to benchmark) | Thread |
|---|---|---|
| Rendering | 60-90 Hz | Main |
| Rigid-body / collision | fixed step | Physics |
| Biomechanics | own fixed step, ~100-500 Hz | Worker/native |
| Haptics | ~1 kHz | Dedicated real-time, never main |
| Procedure logic (twin) | event-driven, 10-60 Hz | Main |
| Recording | events + checkpoint <= every 5 s | Background |

Rules: the twin is plain C# with no rendering/UI/input dependency; only the session writes to it. Slow producers hand
fast consumers latest-state snapshots; no locks/allocations on the haptic thread. Unity physics is not a tissue model.

See [sofa-evaluation-first](../decisions/sofa-evaluation-first.md), [no-sim-algorithms-until-specified](../decisions/no-sim-algorithms-until-specified.md).
