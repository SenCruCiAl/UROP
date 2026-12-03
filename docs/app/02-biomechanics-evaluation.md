# 02 Biomechanics and haptics evaluation

Status: proposed, 2026-11-18. Purpose: decide what to evaluate before writing any custom physics. No algorithms are specified here.

## Plain statement

**Unity's built-in physics (PhysX rigid bodies, colliders, joints, cloth) cannot model soft tissue.** It has no volumetric finite-element, no tissue constitutive models, and no validated deformation. It is fine for rigid anatomy (bone, teeth) collision and for triggers. Anything that deforms and is meant to be clinically plausible needs a dedicated solver. (General Unity knowledge; confirm against the Unity Physics manual for the version in use: https://docs.unity3d.com/Manual/PhysicsSection.html.)

Also: a visually convincing deformation is not a validated one. Parameters (stiffness, Poisson ratio, etc.) must come from cited literature or measurement and go to clinician/biomechanics review. Mark all as unverified until then.

## Candidate matrix

| Candidate | What it is | Licence (checked) | Unity path | Haptics | Fit | Source |
|---|---|---|---|---|---|---|
| SOFA | Open real-time physics framework, FEM, collision, many plugins | LGPL-2.1; applications/ and tutorials are GPL; per-directory exceptions | SofaUnity (InfinyTech3D) | Plugins: Geomagic, SofaHapticAvatar (LGPL-2.1 per code metadata) | Strongest for soft tissue; heaviest integration | https://github.com/sofa-framework/sofa ; https://www.sofa-framework.org/applications/plugins/sofa-unity3d-full-integration/ |
| SofaUnity | C# Unity asset binding SOFA's API | Standard Asset Store EULA; "other license formats ... for commercial use" via InfinyTech3D | Windows only (README "only tested on Windows"); tested Unity 2020.3 / 2021.3; needs SOFA 23.06+ | Used with Haply Inverse3 in a 2024 catheter project (needed fixes) | Risk: version lag vs Unity 6, unclear maintenance | https://github.com/InfinyTech3D/SofaUnity ; https://projectweek.na-mic.org/PW41_2024_MIT/Projects/SOFAUnityHapticModel/ |
| iMSTK (Kitware) | Open toolkit for surgical simulation: PBD, FEM-type, collision, haptics | Apache 2.0 | Asset Store package "iMSTK-Unity" 1.0; announcement says OpenHaptics support not included, needs source build | Integrated haptics in core | Surgical-sim specific; Unity asset maturity and currency unknown | https://kitware.com/imstk-is-now-available-on-the-unity-asset-store ; https://doi.org/10.3389/frvir.2023.1130156 |
| Vega FEM | C/C++ FEM library (Barbic, USC) | BSD (3-clause) per author page; TetGen dependency is copyleft-ish, check | None; own native plugin | None | Good research core; old; DIY integration | https://viterbi-web.usc.edu/~jbarbic/code/index.html |
| NVIDIA PhysX 5 / FleX | GPU soft body/particles | PhysX is open source (BSD-3); FleX licence not verified here | Unity does not expose PhysX 5 soft bodies (unverified); would be a native plugin | None | NVIDIA-GPU dependence, poor fit for varied clinic PCs | FleX and PhysX licences: VERIFY |
| NVIDIA Warp | Python/CUDA differentiable simulation kernels | Apache 2.0 since v1.6.2 (2025-03-07); older terms were proprietary | Not for runtime in Unity; useful for offline research/calibration | None | Offline tooling, not shipped sim | https://github.com/Nvidia/warp ; https://heise.de/-10381872 |
| Obi (Virtual Method, Asset Store) | XPBD-based ropes, cloth, softbody for Unity | Asset Store EULA, per-seat; $55 listing seen (price may change) | Native Unity | None | Visual soft bodies, sutures/thread; not a validated tissue model; review needs prior physics knowledge | https://assetstore.unity.com/packages/tools/physics/obi-softbody-130029 ; https://unity.com/legal/as-terms |
| Custom XPBD | Our own position-based solver | Ours | Native C#/Burst | Ours | Cheapest to start, highest validation burden. **Only after the evaluation below** | n/a |
| FEBio | Nonlinear FE solver for biomechanics, offline | MIT as of v2.9 (older: non-commercial); FEBio Studio licence not confirmed | None, offline | None | **Reference/validation only**: compute "ground truth" deformation to compare real-time solvers against | https://en.wikipedia.org/wiki/FEBio (secondary); confirm at febio.org |

## Haptics SDKs

| SDK | Licence (checked) | Notes | Source |
|---|---|---|---|
| CHAI3D | Revised BSD (3-clause); bundled modules may differ | Cross-device abstraction, force rendering algorithms | https://chai3d.org/download/license |
| OpenHaptics (3D Systems / Geomagic) | Reported dual: academic vs commercial (secondary source, 2019) | Device-specific; commercial terms VERIFY | https://arxiv.org/pdf/1903.02691 |
| Force Dimension SDK | Not found | VERIFY terms and Windows/Unity support with vendor | n/a |
| Haply Inverse3 | Not researched | Used with SofaUnity in 2024 project | link above |

Haptics rate: about 1 kHz servo is the common target; confirm per device datasheet (not verified by a source here). Haptics needs its own thread and a local force model (ADR-6 in doc 01).

## LGPL implications (SOFA, SofaHapticAvatar; not legal advice)

| Topic | Working position |
|---|---|
| Dynamic linking to LGPL DLLs from our closed code | Generally allowed if users can replace the library |
| Obligations | Ship licence text and notices; provide LGPL library source (or written offer) for the version shipped; keep our code separated from LGPL code except via the public API |
| Modifying SOFA | Changes to LGPL code must be released under LGPL |
| GPL parts | applications/ and tutorials are GPL; do not link them |
| Interaction with an installed-app distribution | Replaceability is easy for a separate DLL folder, harder if statically bundled |
| Action | **VERIFY WITH LEGAL** before shipping; keep a third-party licence inventory file |

## Evaluation plan (before any custom physics)

Use one fixed benchmark scenario relevant to the first domain (soft tissue retraction or probing of a simple tetrahedral block, plus a rigid tooth collision case). Dental soft tissue (gingiva, pulp) is a banked scenario until clinicians define it. Do not invent tissue parameters; use placeholder parameters labelled `UNVERIFIED`.

| Criterion | Metric | Pass line (proposal, to be agreed) |
|---|---|---|
| Frame budget | ms per solver step at N tets, on target laptop iGPU and mid dGPU | Leaves render at 60 fps min, 72+ for headset |
| Stability | Divergence under fast tool motion, large strain | No NaN/explosion in a 10-minute scripted run |
| Fidelity vs reference | Displacement error vs FEBio (or SOFA reference) for same mesh/material | Quantify; threshold set with a biomechanics advisor |
| Determinism | Same seed and inputs give same result | Needed for replay and scoring audits |
| Integration cost | Person-days to get tool contact working in Unity 6 | Estimate from spike |
| Haptics path | Can contact force reach a 1 kHz thread with bounded latency | Measured round trip |
| Licence/ship | Redistribution OK, platform support (Windows now) | Legal check |
| Maintenance | Last release, issue activity, Unity 6 compat | Public evidence |
| Packaging | Added installer size, native deps | Documented |

Process: (1) spike SOFA headless on the benchmark, then SofaUnity or a native plugin; (2) spike iMSTK from source; (3) spike XPBD via Obi as a visual baseline; (4) compare to FEBio reference; (5) decision memo. Custom XPBD only if the others fail on cost or licence, and then with the same benchmark.

## Recommendation

1. Rigid anatomy and instruments: Unity physics for contact detection now (dental v1).
2. Soft tissue: evaluate SOFA first (strongest, LGPL manageable), iMSTK second (Apache, surgery-specific). Avoid FleX/PhysX GPU dependence.
3. FEBio as offline reference, Warp optional for offline calibration.
4. Haptics: defer hardware to after a solver is chosen; design the haptics interface now (doc 01 ADR-6); CHAI3D as default candidate for abstraction.
5. No custom physics until the benchmark table is filled in.

## Open questions

Which soft tissue behaviours are actually needed for the first prototype (clinician input)? Is SofaUnity maintained for Unity 6? Does iMSTK-Unity still build against current Unity? Does the university allow LGPL components in distributed builds?
