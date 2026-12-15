# SOFA evaluation first, no custom physics yet

*2026-11-18, status: active*

- Unity physics (PhysX) cannot model soft tissue: fine for rigid anatomy (teeth, bone) and instrument contacts only.
- Soft tissue: evaluate **SOFA** first (LGPL-2.1, via SofaUnity; Unity 6 support unverified), **iMSTK** second
  (Apache 2.0). FEBio as offline reference; avoid NVIDIA FleX/PhysX GPU dependence.
- Process: fixed benchmark (tet block retraction/probe + rigid tooth collision); measure frame budget, stability,
  fidelity vs FEBio, determinism, haptics path, licence, maintenance. **Custom XPBD only if all candidates fail.**
- Tissue parameters are never invented; placeholders are labelled `UNVERIFIED`.

See [subsystem-separation](../architecture/subsystem-separation.md), [no-sim-algorithms-until-specified](no-sim-algorithms-until-specified.md).
