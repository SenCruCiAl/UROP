# Clinician review queue

Everything below is **unverified game tuning or secondary-source data**, tagged `// CLINICIAN-REVIEW` in code.
Nothing here is a clinical rule. The simulation is a research/teaching prototype, not for patient use.

| # | Where | Item | Status |
|---|---|---|---|
| 1 | `ToothData.cs` `ToothSpec.Library` | Canal length/curvature/crown means+SDs (from project CSV, secondary sources) | Unreviewed |
| 2 | `ToothData.cs` `ApicalOffsetMm` = 0.5 | Target WL offset; AAE range is 0.5-1.0 mm short of the apex | Unreviewed |
| 3 | `ToothData.cs` chamber roof/floor, chamber half-width, enamel thickness | Illustrative geometry | Unreviewed |
| 4 | `EndoTwin.cs` stress/debris gains, decay, block thresholds | Instrument fatigue/torsion is one linear scalar; real limits are file-specific | Unreviewed |
| 5 | `EndoTwin.cs` `FloorFailMargin`, `BurRadiusMm`, straight-line drilling | Perforation rule + bur size | Unreviewed |
| 6 | `EndoTwin.cs` WL tolerance (<=0.5 excellent, <=1.0 acceptable) and scoring penalties | Scoring design | Unreviewed |
| 7 | `EndoTwin.cs` master apical file policy (curve > 20 deg => #30 else #40), ISO sequence 15-40 | Instrumentation sequence | Unreviewed |
| 8 | `ARLayer.cs` `ConfidenceGateMm` = 0.5, tracker bias/latency | Registration gate (literature suggests ~1-2.6 mm for HMD AR) | Unreviewed |
| 9 | `InstrumentRig.cs` `IsoColors` (moved from `EndoSession.cs`) | ISO 3630-1 handle colours | Confirm |
| 10 | Not modelled | Isolation (rubber dam), NaOCl extrusion/needle setback, ledge/transportation, fatigue vs torsion split, canal location (MB2), neighbouring structures, coronal seal | Needs research + clinician |
| 11 | `EndoBriefing.cs` `EndoBriefing.Create` | All briefing text: patient situation (irreversible pulpitis/necrosis, spread to bone, extraction as alternative), each step's "why it matters for the patient". Qualitative teaching summaries, no statistics. Source needed: AAE Guide to Clinical Endodontics / ESE quality guidelines | Unreviewed |
| 12 | `EndoBriefing.cs` `EndoOutcome.Evaluate` | Patient-impact wording per outcome (perforation, file separation, over-instrumentation, short/long WL, skipped irrigation, voids) and the prognosis tiers (score >= 85 + cleanliness >= 85% = "favourable", >= 60 = "guarded"). Tier cut-offs are game tuning, NOT a validated prognosis model | Unreviewed |
| 13 | `EndoBriefing.cs` success criteria | Restates game constants (0.5 mm WL tolerance, 85% cleanliness) as "success". Need clinician agreement on what counts as an acceptable case | Unreviewed |
| 14 | `RadiographView.cs` | Radiodensity constants (`Mu*`), constant 6 mm bone path, PDL radiolucency factor. Visual contrast only, not calibrated attenuation | Unreviewed |
| 15 | `InstrumentRig.cs` | K-file tip = ISO/100 mm, 0.02 taper over 16 mm fluted part; bur head shape; instruments drawn at least 0.3 mm wide (deliberate visual exaggeration, shown in the HUD) | Confirm |
| 16 | `EndoHud.cs` apex-locator display | Generic bar display (3.0 mm to APEX, 0.5 mark, OVER). Not modelled on a specific device; real EAL scales are device-specific | Unreviewed |
| 17 | `ToothModel.cs`, `TissueRealistic.shader` | Shade gradients (incisal translucency, cervical warmth), per-tissue gloss/translucency, dentin "tubule" relief. Visual approximations, not measured tissue optics | Unreviewed |
| 18 | `EndoHud.cs` anatomy labels | Label anchor points are placed on the procedural geometry (enamel, dentin, pulp chamber, canal, PDL, alveolar bone, apex). Check that each points at the right structure | Unreviewed |

See the build-plan research notes, section 8.2, for the sourced hazard table.

### endo.root-canal-access package (Blender asset, draft 0.1.0)

| # | Where | Item | Status |
|---|---|---|---|
| 19 | `Simulations/packages/endo.root-canal-access/procedure.json`, `Simulations/pipeline/blender/assets/build_endo_root_canal.py` | Tooth geometry is ILLUSTRATIVE (solid of revolution, round cross-section, labio-lingual shape and side not modelled), from the #1 dataset means and the #2/#3 prototype values (chamber roof 0.55 x crown, floor crown + 1.5 mm, chamber half-width 1.7 mm, canal radius 0.55 mm at floor, enamel 1.0 -> 0.15 mm, root tip 0.5 mm past canal end). Needs CT/micro-CT-derived model | Unreviewed |
| 20 | same, `instrument_kfile_15` | K-file ISO 15: tip 0.15 mm, taper 0.02 mm/mm, cutting part 16 mm, 25 mm tip-to-handle. ISO 3630-1 convention, standard text not consulted (unverified). Handle 10 x 3.2 mm and 1.6 mm twist pitch are visual only | Unverified |
| 21 | same, `instrument_access_bur` | Access bur head 1.6 mm dia (EndoTwin.BurRadiusMm, game value) x 4.0 mm, shank 1.6 mm (believed ISO 1797 FG, not checked), overall 21 mm. Needs a manufacturer datasheet | Unverified |
| 22 | same, `instrument_gutta_percha_30` | Gutta-percha point ISO 30: tip 0.30 mm, taper 0.02 mm/mm, length 28 mm (believed ISO 6877, not checked) | Unverified |
| 23 | `Simulations/packages/endo.root-canal-access/provenance.json` materials | Base colours (from ToothModel.cs) and dry/wet roughness per tissue are visual choices, not measured optics (see #17) | Unreviewed |
| 24 | `Simulations/packages/endo.root-canal-access/procedure.json` errors/steps | Error definitions (perforation = tip crosses the dentin outer surface; over-instrumentation = tip past the modelled canal end) and step goal wording. Names only, no thresholds; needs clinician wording review | Unreviewed |

### Blender simulation packages, draft 0.1.0 (2026-12-09)

All five: geometry ILLUSTRATIVE (parametric/block models), not imaging-derived; key sizes sourced, the rest visual. Sources and every value are in each package's `provenance.json`; builders in `Simulations/pipeline/blender/assets/build_sim_*.py`. Several sources are search summaries, not read in full.

| # | Where | Item | Status |
|---|---|---|---|
| 25 | `vasc.iv-cannulation-forearm` | Skin 1.70 mm (forearm VHF ultrasound), subcutaneous 10.77 mm (ARM, pooled review), cephalic vein 3.7 mm dia at 1.9 mm depth (mapping study, age range not stated; 'depth' assumed to the superficial wall). Vein wall 0.3 mm, muscle base, insertion angle 20 deg: unverified | Unreviewed |
| 26 | same | 20G catheter OD 1.1 mm x 32 mm pink (manufacturer pages, not ISO 10555-5 text); needle bevel 1.5 mm beyond catheter, hub size: visual | Unverified |
| 27 | `skin.laceration-suturing` | Epidermis 0.10 mm, dermis 1.60 mm (forearm), subcutaneous 10.77 mm (arm); laceration 30 x 4 x 4.7 mm is a scenario choice; bite 4 mm / spacing 7 mm chosen inside the Queensland Ambulance CPP and MSD Manual ranges | Unreviewed |
| 28 | same, instruments | 3/8-circle needle 19 mm along the arc (was modelled as chord before v0.2.0), 0.6 mm wire; thread 0.18 mm (4-0 class); needle holder is a generic shape | Unverified |
| 29 | `neuro.lumbar-puncture` | Skin to ligamentum flavum 44 mm (ultrasound, non-obese, review summary); LF 3.1 mm (MRI); L3/L4 body width/depth and L3/4 disc 11.6 mm (CT morphometry, search summary). L2 and L5 reuse L3/L4 values. Body height 27 mm, skin 2 mm, subcutaneous 10 mm, epidural 4 mm, thecal sac 15 mm, dura 0.3 mm, posterior-element shapes: unverified | Unreviewed |
| 30 | same | Conus medullaris drawn ending at upper L2 (commonly taught L1-L2; no source retrieved). Cauda equina layout is visual | Unverified |
| 31 | same, needle | BD Quincke 22G 0.70 x 90 mm (product page). MSF catalogue lists 22G as 0.7 x 40 mm paediatric: confirm local convention | Confirm |
| 32 | `gi.lap-cholecystectomy` | Gallbladder 85 x 40 mm, cystic duct 25 mm long (older description cited in a 2025 review), CBD 6 mm x 70 mm, cystic artery 1.6 mm x 15.9 mm (cadaveric). Cystic duct diameter 3 mm, CHD 5 mm, right hepatic artery 3 mm and course, liver shape/size, abdominal wall 20 mm, organ layout: unverified | Unreviewed |
| 33 | same | Port layout 12/12/5/5 mm (protocol, search summary); insufflation 12 mmHg recorded in provenance only; instrument shaft 330 mm and 10 mm scope/clip applier: unverified. Steps/CVS wording from Strasberg 1995 summary; needs surgeon review | Unreviewed |
| 34 | `endo.mandibular-molar-rct` | Crown height 6.75 mm and mesial root 12.69 mm (John 2025 CBCT, Malay group); MD 11.13 mm (Taiwanese casts); BL = MD - 1.0 (textbook statement); distal root set equal to mesial (no source); root trunk 2.75 mm DERIVED from two studies with different landmarks | Unreviewed |
| 35 | same | Mesial canal curvature 25.3 deg (micro-CT), distal 13.8 deg (taken from three-rooted molars), apical diameters MB 0.40 / ML 0.38 / D 0.46 mm (secondary citation of Wu et al.), mesial-root furcal wall tuned to 1.21 mm vs 1.18 mm source. Canal configuration fixed at 2 mesial + 1 distal (Vertucci type IV mesial); MB2/middle mesial and distolingual root not modelled | Unreviewed |
| 36 | same | Cusp layout/height 2.2 mm, CEJ outline, chamber roof/floor/size, orifice radius 0.45 mm, root cross-sections, enamel as a surface material (no thickness): visual. Instruments reuse #20-22 | Unverified |
| 37 | all five `procedure.json` | Step lists, goals, error definitions (zone-contact events only, no force/tissue model) and guide-target radii are teaching drafts; need clinician wording and sequence review per procedure | Unreviewed |
| 38 | `vasc.iv-cannulation-forearm` v0.2.0 | Forearm outline (half-width 44 to 33 mm, half-height 33 to 26 mm, elliptical, tapering to the wrist), tourniquet position 62 mm proximal to the site, its width and clip, drape and underpad layout, skin colour/texture, vein bulge and blue tint: visual only, no source | Unverified |
| 39 | `skin.laceration-suturing` v0.2.0 | Limb radius 60 mm, ragged wound edge, fat lobules and blood, drape opening, needle-holder shape and its grip about 2/3 along the needle from the tip, needle rolled about its own arc centre: visual or teaching choices, no source | Unverified |
| 40 | same, `procedure.json` | Each suture is now two steps (enter at the near dot, exit at the far dot), so 10 steps instead of 6. Wording needs clinician review | Unreviewed |
| 41 | `neuro.lumbar-puncture` v0.2.0 | Back outline, furrow and muscle columns; vertebra process shapes, angles and sizes; rootlet count (18); needle hub; drape: visual only, no source | Unverified |
| 42 | `gi.lap-cholecystectomy` v0.2.0 | Layout redrawn with the liver lifted: liver shape, position of gallbladder, ducts, arteries and duodenum relative to each other, course of the right hepatic and cystic arteries, bowel loops, omentum, wall layers, instrument handles: visual only, no source. Sourced calibres and lengths unchanged | Unverified |
| 43 | `endo.mandibular-molar-rct` v0.2.0 | Occlusal grooves, gum ridge and papillae, neighbouring teeth (scaled copies), handpiece, silicone stop position: visual only, no source | Unverified |
| 44 | `endo.root-canal-access` v0.2.0 | Labio-lingual crown shape (thin edge, lingual hollow, cingulum), gum ridge, neighbouring teeth, handpiece: visual only, no source | Unverified |
