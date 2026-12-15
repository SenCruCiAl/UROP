# How a simulation is structured and made realistic

*2026-11-19, status: proposed*

One simulation = one signed package ([package-format-and-signing](package-format-and-signing.md)) holding anatomy `.glb`, cited tissue parameters,
instruments, procedure steps and metric definitions as data, run by the shared Unity runtime through the
[subsystem-separation](subsystem-separation.md) interfaces. **Procedures are data, the engine is code.**

Realism layers, each checked separately: anatomy (CT/micro-CT, mm), appearance (PBR vs clinician photos), rigid
interaction (Unity physics OK), soft tissue (SOFA or XPBD after the spike, FEBio reference; see [sofa-evaluation-first](../decisions/sofa-evaluation-first.md)),
haptics (own ~1 kHz thread), procedure (clinician-written steps), measurement (named metrics with units; see
[never-fabricate-competence-scores](../decisions/never-fabricate-competence-scores.md)). Validation path: face -> content -> construct validity.

Still blocked by [no-sim-algorithms-until-specified](../decisions/no-sim-algorithms-until-specified.md): a clinician must fill the procedure spec template in doc 10.
