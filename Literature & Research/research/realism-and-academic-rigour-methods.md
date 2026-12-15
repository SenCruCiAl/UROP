# Making Unity AR/XR Simulations Realistic and Academically Credible

Purpose: reference notes on moving a Unity AR/XR simulation (here, the SurgiFlow root canal trainer and later DST modules) away from "game" design and toward realism and academic use. Revision 2 adds licensed assets, simulation methods, regulatory framing and a readiness gate.

How to read this file:
- **[Sourced]** a finding taken from the linked source. "(search summary)" means I only saw a search-engine summary of the page, not the full text, so read the primary source before citing it.
- **[Proposal]** an engineering suggestion for this project, not a published result.
- **[Gap]** something I looked for and could not source. Do not treat it as true.
- Nothing here is clinical guidance or legal advice. Any clinical value must still go through `Project Info/review-queue.md` and `// CLINICIAN-REVIEW`.
- Search dates: revision 1 2026-10-14; revision 2 2026-12-03. Pages change; licence terms in particular must be re-read on the day an asset is downloaded.
- Domain tag: everything here is **dental-relevant now** unless marked **[banked: <domain>]**.

## Contents

1. [Principle: measurable fidelity](#1-principle-replace-game-feel-with-measurable-fidelity)
2. [Assets and visual realism](#2-assets-and-visual-realism)
   - 2.1 Geometry and data source
   - 2.2 Licensed anatomy sources (licence table)
   - 2.3 Segmentation tools
   - 2.4 Mesh cleanup, retopology, UV, scale and units
   - 2.5 Materials and lighting (PBR tissue references)
   - 2.6 LOD and polygon budgets
   - 2.7 glTF 2.0, KTX2, Draco, meshopt and glTFast
   - 2.8 Showing the data the clinician uses
3. [Simulation for AR](#3-simulation-for-ar)
   - 3.1 Occlusion and lighting
   - 3.2 Registration accuracy
   - 3.3 Rendering budgets: headset vs desktop
   - 3.4 Haptics evidence
   - 3.5 Soft tissue: FEM vs PBD/XPBD and validation against FEBio
4. [Proving the simulator is valid](#4-proving-the-simulator-is-valid)
5. ["Medical grade": standards and regulation](#5-medical-grade-standards-and-regulation)
6. [Data provenance](#6-data-provenance)
7. [Readiness gate: can we build a medical-grade simulation on paper?](#7-readiness-gate-can-we-build-a-medical-grade-simulation-on-paper)
8. [Concrete next steps for this repo](#8-concrete-next-steps-for-this-repo)
9. [Open questions and clinician-review list](#9-open-questions-and-clinician-review-list)
10. [Corrections and flags on earlier content](#10-corrections-and-flags-on-earlier-content)
11. [Source list](#11-source-list)

---

## 1. Principle: replace "game feel" with measurable fidelity

| Game design habit | Realism / academic replacement |
|---|---|
| Points, "score out of 100" | Objective, named metrics (error in mm, time, forces, % canal cleaned) with units |
| Win / lose screens | Structured debrief: what happened, why it matters, how it compares to a reference |
| Arbitrary difficulty tuning | Parameters traced to a cited dataset, with the source shown in the UI |
| Hidden rules | Every threshold visible, documented and tagged for expert review |
| Cartoon colours and HUD chrome | Colours, scale and layout that follow what the clinician sees in practice |
| No data out | Time-series log (CSV/JSON) per session for statistics |

**[Proposal]** Keep the existing session log (CSV + JSON) as the primary product and treat the on-screen score as a secondary view of it.

---

## 2. Assets and visual realism

### 2.1 Geometry and data source

- **[Sourced]** Real CT/MRI/DICOM data can be rendered in Unity with open tools. UnityVolumeRendering supports direct volume rendering, maximum intensity projection and isosurfaces, reads DICOM/NIFTI/NRRD, works in Built-in, URP and HDRP, and requires Unity 6+. It normalises imported size by default, so check scale before using it for measurements. ([UnityVolumeRendering docs](https://docsearch.algolia.com/mcp/docs/repo/mlavik1/unityvolumerendering), [Volume rendering in Unity](https://matiaslavik.codeberg.page/volume-renderer/)) *(The first link is a third-party doc-search mirror, not the repository; see section 10.)*
- **[Sourced]** The core method is a 3D texture of density values, raymarched through a bounding box with back faces. ([Volume rendering in Unity](https://matiaslavik.codeberg.page/volume-renderer/))
- **[Sourced]** A VR access-cavity simulator has been built on CBCT-segmented anatomy, motivated by the scarcity and limited variety of extracted teeth. Another used micro-CT tooth models. ([AUC thesis](https://fount.aucegypt.edu/etds/2610), [Suebnukarn et al. 2011 via interniche](https://interniche.org/es/studies/access-cavity-preparation-training-using-haptic-virtual-reality-and-microcomputed-tomography))
- **[Proposal]** Replace the procedural revolved tooth with meshes segmented from micro-CT/CBCT (for example in 3D Slicer), keep a units-in-millimetres convention at import, and store the source scan ID, voxel size and segmentation method in the asset metadata.
- **[Proposal]** Keep the procedural generator as a fallback and as a way to create parametric variants, but label it as illustrative.
- **[Sourced, repo state 2026-12-03]** No model, DICOM or NIfTI files exist under `Simulations/unity/SurgiFlowDST/Assets` (file search found none). The only anatomy in the project is procedural.

### 2.2 Licensed anatomy sources (licence table)

Question asked for each source: commercial use? attribution? redistribution inside a packaged app? "Packaged app" here means a signed SurgiFlow package (doc 07) shipped to users, so the mesh is **redistributed**, not just used internally.

| Source | What it is | Licence as found | Commercial use | Redistribution inside a package | Verdict for SurgiFlow |
|---|---|---|---|---|---|
| **TCIA** (The Cancer Imaging Archive) | Clinical CT/MRI of patients, mostly oncology; some head/neck | **[Sourced]** Most collections CC BY 3.0 or 4.0; in rare cases CC BY-NC 3.0/4.0; the dataset's own page governs. Policy snapshot seen is version 88 of 2021, so it is old ([TCIA policy](https://wiki.cancerimagingarchive.net/x/JIb7B)). Search summary also says some brain/head/neck collections moved to a limited-access licence in 2022 and that the limited-access licence was later deprecated; those pages disagree ([search summary](https://wiki.cancerimagingarchive.net/x/UoLTB)) | Allowed for CC BY; **not** for CC BY-NC collections ([TCIA policy](https://wiki.cancerimagingarchive.net/x/JIb7B)) | CC BY allows adaptation with attribution **[Proposal: confirm with legal]**. TCIA requires you to cite each collection and the Clark 2013 paper and forbids re-identification, including generating "facial images" that could identify participants ([TCIA policy](https://wiki.cancerimagingarchive.net/x/JIb7B)) | Poor first choice for dental: patient CT, wrong resolution for root canals **[Proposal]**, and a head CT surface can look like a face. Banked for CT-based modules **[banked: orthopaedic, cardiac, abdominal]** |
| **MorphoSource** | Duke repository of micro-CT/CT of animals, some human | **[Sourced]** Terms set per record by the data owner. Examples: Harvard MCZ primate scans are CC BY-NC; Florida Museum says MorphoSource data cannot be used commercially without written approval; AMNH entries may say "Commercial use not permitted" ([search summary](https://www.floridamuseum.ufl.edu/digital-lab/digital-data-policies/morphosource-digital-data-policy/), [AMNH](https://amnh.org/research/vertebrate-zoology/herpetology/3d-scanning-policy)). **[Gap]** MorphoSource's own terms page returned access-denied (403) so the repository-level terms were not read | Per record; often **no** | Per record; AMNH grants derivative works for peer-reviewed publication and classroom use, which does not obviously cover shipping in an app ([AMNH](https://amnh.org/research/vertebrate-zoology/herpetology/3d-scanning-policy)) | Search for human teeth records and read each record's permission field. Treat as non-commercial until proven otherwise |
| **BodyParts3D** (DBCLS, Japan) | Whole-body polygon models built from MRI, anatomical-concept hierarchy | **[Sourced]** Current licence page: CC BY 4.0 (page last updated 2025/02/27), attribution string "BodyParts3D, (c) The Database Center for Life Science licensed under CC Attribution 4.0 International" ([DBCLS licence](https://dbarchive.biosciencedbc.jp/en/bodyparts3d/lic.html)). Older releases say CC BY-SA 2.1 Japan ([2009 README](https://dbarchive.biosciencedbc.jp/data/bodyparts3d/20090209/README_e.html)) | The licence page does not mention commercial use; CC BY itself allows it **[Proposal: confirm]** | Sharing and adapted works are allowed with attribution ([DBCLS licence](https://dbarchive.biosciencedbc.jp/en/bodyparts3d/lic.html)). Legacy CC BY-SA text may remain inside older downloaded files, so download the current release and keep the licence page snapshot | Good for context anatomy (skull, jaw) **[Gap]**: not verified that it has root-canal-level tooth detail. Almost certainly too coarse for canals **[Proposal]** |
| **Z-Anatomy** | Blender/Unity-friendly open atlas built on BodyParts3D | **[Sourced]** Content under CC BY-SA 4.0; built from BodyParts3D (CC BY-SA 2.1 Japan as stated by Z-Anatomy), Wikipedia text (CC BY-SA 3.0), plus some included models that are **NC** (inner ear CC BY-NC-SA 4.0, kidney CC BY-NC 4.0) ([Z-Anatomy repo](https://github.com/Z-Anatomy/Models-of-human-anatomy)) | Not stated for the main content; two components are NC | **ShareAlike**: adapted models would have to be released under the same licence. Whether that reaches the surrounding app code is a legal question **[Gap]** | Use as visual reference only. Do not ship Z-Anatomy-derived meshes in a package without legal review. Note the BodyParts3D attribution conflict (CC BY 4.0 now vs BY-SA 2.1 in Z-Anatomy text) |
| **Visible Human Project** (NLM) | Cryosection + CT + MRI of two cadavers | **[Sourced, search summary]** The NLM data licence was replaced by Terms and Conditions in July 2019; no registration for FTP data; acknowledge NLM. The old agreement had stronger terms (provide NLM a copy of applications), described as no longer applying. Data.gov metadata lists ODbL, conflicting with NLM pages ([NLM](https://www.nlm.nih.gov/research/visible/getting_data.html), [Data.gov](https://catalog.data.gov/dataset/visible-human-project)). **[Gap]** current Terms and Conditions text not read | Not confirmed | Not confirmed | Valuable whole-body reference; resolution not suited to canal anatomy **[Proposal]**. Banked for general anatomy. Read the current terms before any use |
| **NIH 3D** (successor to the 3D Print Exchange) | Community 3D models, some medical | **[Sourced]** The uploader picks the licence (public domain, CC, or more restrictive); NIH does not enforce it; users must check each file's licence ([NIH 3D terms](https://3d.nih.gov/terms)) | Per file | Per file | Search for "tooth" and "mandible" and record the licence per model. Quality and anatomical accuracy are unvetted **[Proposal]** |
| **ToothFairy** (Univ. of Modena and Reggio Emilia, grand-challenge) | CBCT with tooth and inferior alveolar canal labels | **[Sourced, search summary]** ToothFairy training set listed as CC BY-SA, sign-up required, 443 CBCT scans, canal labels on 153; publications must cite the challenge papers ([ToothFairy dataset page](https://toothfairy.grand-challenge.org/dataset/) returned 403 to my fetch; terms are from the search summary of [toothfairy.grand-challenge.org](https://toothfairy.grand-challenge.org/dataset/) and [Zenodo record](https://zenodo.org/records/7835324)). **[Gap]** ToothFairy2/3 licence not read | Not confirmed; ShareAlike applies | ShareAlike applies, same legal question as Z-Anatomy | Research and training-the-segmenter use. Voxel size of CBCT likely limits fine canals **[Proposal]**; check the paper |
| **Haberthür et al. 2021** (Univ. Bern) | 104 extracted human mandibular canines, micro-CT (Bruker SkyScan 1272, about 330 GB reconstructed) | **[Sourced, search summary]** Article is open access (CC BY on the institutional repository listing) ([BMC Oral Health](https://link.springer.com/article/10.1186/s12903-021-01551-x); [BORIS](https://boris-portal.unibe.ch/entities/publication/3b84cd23-be1d-45a5-929b-68814e6eddab/full)). **[Gap]** where the raw scans are deposited and under what licence was not confirmed. Companion paper: 101 canines, canal configuration 1-1-1/1 in 74.5% ([Sci Rep 2021](https://doi.org/10.1038/s41598-021-00758-w), search summary) | Unknown for the data | Unknown | Closest dental micro-CT lead. Mandibular canines are mostly single-canal, so they are a weak teaching case for multi-canal molar cases **[Proposal]**. Email the authors for the data licence |
| **Own scans** (extracted teeth scanned in a partner lab) | New micro-CT | **[Proposal]** Written agreement with the lab and institution; ethics/donor consent for extracted teeth; release under a licence you choose | Yours to decide | Yours to decide | The only route with full control. Needs a collaborator and ethics review |

Conclusions for assets:
- **[Proposal]** The safest redistributable route is (a) an own scan with a written licence, or (b) a CC BY (not BY-SA, not NC) dataset, with an attribution file shipped in the package and listed in the manifest `source` / `source_ref` fields (doc 07).
- **[Proposal]** NC and ShareAlike items are fine for internal research and for visual reference. Keep them out of signed packages until legal reviews them.
- **[Gap]** No source found that explicitly answers whether a CC BY-SA mesh embedded in a closed app triggers ShareAlike on the app. Ask the university legal or IP office.

### 2.3 Segmentation tools

| Tool | Licence | Use restrictions | Dental relevance | Source |
|---|---|---|---|---|
| **3D Slicer** | BSD-style licence "with no restrictions on legal uses", but "NOT approved for clinical use", "intended for research use" and "NOT FDA approved"; name and logo are BWH trademarks | None on research or creation of assets; clinical use is on the user | Segment Editor, DICOM import, model export | **[Sourced]** [Slicer docs](https://slicer.readthedocs.io/en/latest/user_guide/about.html), [licence review thread](https://lists.opensource.org/pipermail/license-review_lists.opensource.org/2021-May/005156.html) (search summary) |
| **TotalSegmentator** | Code Apache-2.0. Open-for-any-usage tasks include `total`, `total_mr`, `teeth` (FDI-numbered teeth, jaw bones, canals, pulp; based on the ToothFairy3 dataset), `craniofacial_structures`, `head_muscles` and others. **Licensed** tasks (free non-commercial licence; commercial licence by contacting the authors) include `heartchambers_highres`, `appendicular_bones`, `tissue_types`, `face`, `brain_structures`, `coronary_arteries`; `brain_aneurysm` is CC BY-NC 4.0 with no commercial licence | Open tasks usable commercially per the README. Using a licensed task in a shipped product needs a commercial licence | `teeth` task is directly relevant; **[Gap]** its accuracy on micro-CT or canal-level detail is not established here, and it was trained on CBCT | **[Sourced]** [TotalSegmentator README](https://github.com/wasserth/TotalSegmentator); [paper](https://arxiv.org/abs/2405.19492) (v2 paper, not read in full). Slicer integration: [SlicerTotalSegmentator](https://github.com/lassoan/SlicerTotalSegmentator) |
| **UnityVolumeRendering** | See 2.1 | Check repo licence **[Gap]** (not read) | Visualisation, not mesh export | [Sourced, see 2.1] |

- **[Proposal]** Any automatic segmentation must be reviewed and corrected by a person and recorded as such (model name, version, task, manual edits) in the asset provenance record (section 6). A segmentation model's output is not ground truth.
- **[Proposal]** The segmentation licence does not override the licence of the scan being segmented. The input scan's licence governs the resulting mesh.

### 2.4 Mesh cleanup, retopology, UV, scale and units

Existing authoring conventions are in [doc 07](../architecture/07-blender-to-runtime-pipeline.md) (units, axes, naming, triangulation, collision proxies). Additions:

- **[Sourced]** glTF uses a right-handed coordinate system with +Y up, +Z forward, -X right ([glTF 2.0 spec section 3.4](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html)). **[Gap]** my fetch did not retrieve the units sentence of that section. It is widely stated that glTF linear units are metres (forum summary: [Cesium community](https://community.cesium.com/t/units-systems-for-vertices-in-gltf-models/4168)); confirm in the spec before relying on it.
- **[Proposal]** Pipeline for a segmented tooth: Slicer segmentation (labelmap) -> surface export at native resolution -> light smoothing -> decimation -> Blender cleanup (manifold check, remove loose parts) -> UV unwrap -> bake normal and AO from the high-resolution mesh onto the low-resolution one -> export `.glb`.
- **[Proposal]** Keep the **unsmoothed, un-decimated** surface as the measurement reference. After smoothing and decimation, report the maximum and mean surface distance between the cleaned mesh and the segmentation, and store it with the asset. Do not invent an acceptance threshold; set it with the clinician (canal diameters and wall thickness are the sensitive features).
- **[Proposal]** Smoothing and decimation shrink thin structures such as apical canals and pulp horns. Compare canal diameter before and after on a few slices and record it.
- **[Gap]** I did not source Blender's retopology (Remesh/QuadriFlow) or UV documentation in this pass. Use the Blender manual for the installed 5.2 LTS when writing the pipeline.
- **[Gap]** Blender's licence terms on output ownership were not retrieved (page returned 403). Blender is a GPL dev tool and is never bundled (CONTEXT.md); check the Blender FAQ before stating anything about asset ownership.
- **[Proposal]** Scale check at every handoff: Slicer (mm) -> Blender (metres per doc 07) -> glTF -> Unity (1 unit = 1 m). Put a 10 mm calibration cube in a test package and measure it in Unity.

### 2.5 Materials and lighting (PBR tissue references)

- **[Gap]** The searches did not return a published method for real-time tissue shading that is validated against clinical appearance. The items below are general real-time rendering practice, to be checked against an expert's reference photos.
- **[Sourced]** Teeth are translucent, and standard surface-reflection models miss their appearance; research renders enamel and dentin with subsurface scattering (volume photon mapping) ([Jung et al., "Rendering of human teeth and restorative biomaterials"](https://experts.umn.edu/en/publications/rendering-of-human-teeth-and-restorative-biomaterials/), year not confirmed; offline method, not real-time).
- **[Sourced]** Optical properties of live teeth have been captured by inverse rendering; enamel rods give strongly anisotropic light propagation ([ACM TOG 2018, article 207](https://api.crossref.org/works/10.1145%2F3272127.3275098); [Novak et al.](https://www.jannovak.info/publications/TeethAppearance/TeethAppearance.pdf), search summary). Offline path tracing, so it can serve as a reference render to compare a real-time shader against **[Proposal]**.
- **[Proposal]** Use physically based materials (albedo, smoothness, normal map, ambient occlusion) for each tissue, with a separate roughness for wet versus dry surfaces.
- **[Proposal]** Add translucency or wrapped diffuse for enamel and pulp, and baked ambient occlusion in narrow canals. Prefer baked data over realtime lights and post-processing to stay within the project's 72 fps budget.
- **[Sourced]** glTFast does not currently import `KHR_materials_volume` or `KHR_materials_sheen`, imports `KHR_materials_transmission` only as an approximation, and its own shaders support only two UV sets ([glTFast features 6.8](https://docs.unity3d.com/Packages/com.unity.cloud.gltfast@6.8/manual/features.html)). Consequence **[Proposal]**: translucency stays in the custom Unity `TissueRealistic` shader, and the package keeps to two UV sets (matches doc 07).
- **[Proposal]** Compare the render against clinical photographs and radiographs of the same view and keep the comparison images in `Project Info/images/` as evidence for face validity. Photos of patients need consent and de-identification **[Gap: not researched]**.

### 2.6 LOD and polygon budgets

- **[Sourced]** Meta documents 72 fps as the minimum for Quest apps (frame budget about 13.8-13.9 ms) ([Meta Unreal perf page, search summary](https://developers.meta.com/horizon/documentation/unreal/unreal-debug-android)). For Quest 3/3S, Meta's Unity page gives draw-call guidance by app type of 200-300 (busy simulation), 400-600 (medium), 700-1000 (light), while another Meta page recommends under 200 for Quest 3 at 72 Hz; triangle guidance is 1.3-1.8 M per frame on one page and under 1.5 M on another ([Meta Unity perf](https://developers.meta.com/vr/documentation/unity/unity-perf/?device=QUEST), [Meta device comparison](https://developers.meta.com/vr/resources/device-optimization-comparison/), search summaries). Meta itself says budgets fluctuate frame to frame. Figures conflict, so profile your own scene.
- **[Proposal]** Existing doc 07 budgets (headset/tablet scene under about 150k triangles, desktop about 300k, hero anatomy 20-60k per structure) are well below Meta's published Quest 3 figures. They are conservative starting points, which is reasonable for a stereo AR scene that also runs tracking and a physics solver. Keep them until a profile on the chosen device justifies raising them.
- **[Gap]** No source found for desktop triangle budgets or for HoloLens 2 / Apple Vision / Android AR budgets. HoloLens 2 availability should be checked before design work targets it **[Gap: I believe production ended, not sourced here]**.
- **[Proposal]** LOD0 is the hero mesh used for measurement and close-up; LOD1/LOD2 for distance. Do not decimate the canal geometry for LOD0 below the deviation limit set with the clinician (2.4).
- **[Proposal]** Drive the choice by a profile table (target device, fps, GPU ms, CPU ms, triangles, draw calls) kept in `Literature & Research/research/`, filled in on the device, not by these numbers.

### 2.7 glTF 2.0, KTX2, Draco, meshopt and glTFast

| Feature | glTFast 6.8 status | Extra package | Note |
|---|---|---|---|
| `KHR_draco_mesh_compression` | Import and export | DracoForUnity (`com.unity.cloud.draco`) | Mesh compression; decode cost at load |
| `KHR_texture_basisu` (KTX2 / Basis Universal) | Import only | KtxUnity (`com.unity.cloud.ktx`) | GPU-friendly textures; smaller downloads |
| `EXT_meshopt_compression` | Import only | `com.unity.meshopt.decompress` | Alternative to Draco, fast decode |
| `KHR_mesh_quantization` | Import | none listed | |
| `KHR_texture_transform` | Import and export | none | All pipelines |
| `KHR_materials_clearcoat` | Import (URP partial: coat mask and smoothness only; needs URP 12+) | none | Possible wet-surface layer, partial |
| `KHR_materials_transmission` | Partial (approximation) | none | Not a translucency solution |
| `KHR_materials_volume`, `KHR_materials_sheen` | Planned, not supported | none | |
| Morph targets | Partial (sparse accessors, positions only) | none | Blend shapes limited |
| Skinning | Up to 4 joints per vertex | none | Matches doc 07 limit |

**[Sourced]** all rows: [glTFast features page, version 6.8](https://docs.unity3d.com/Packages/com.unity.cloud.gltfast@6.8/manual/features.html). Support tables differ between glTFast versions; re-check the version installed. This answers open question 3 of doc 07 for the "supported" half: Draco, KTX2 and meshopt are all importable, each through a separate package. **[Gap]** whether the three packages build and run for the Windows desktop player under Unity 6000.6 was not tested (and Unity is not licensed on this machine yet).

- **[Proposal]** First choice for compression: KTX2 textures + meshopt, because decode is fast and both are import-only paths glTFast supports; add Draco only if download size demands it. Profile load time on the target device. For a small anatomy package, uncompressed `.glb` may be enough.
- **[Sourced]** Package security note in CONTEXT.md: external glTF URIs are open item S4-11; compression add-ons add native decoders to the attack surface **[Proposal: include in the security review]**.

### 2.8 Showing the data the clinician uses

- **[Proposal]** Add views the clinician already knows: a simulated periapical radiograph (projection of the model's density), an apex locator readout, and a depth ruler in millimetres. These also double as measurement tools for research.

---

## 3. Simulation for AR

### 3.1 Occlusion and lighting

- **[Sourced]** Add the AR Occlusion Manager to the same GameObject as the AR Camera and AR Background Renderer so virtual objects are hidden behind real ones using per-pixel depth. ([Unity blog](https://unity.com/blog/technology/blend-virtual-content-and-the-real-world-with-unitys-ar-foundation-now-supporting-the))
- **[Sourced]** Combining occlusion with ARCore lighting estimation is described by Unity as giving near-seamless visual quality. ([Unity blog](https://unity.com/blog/technology/blend-virtual-content-and-the-real-world-with-unitys-ar-foundation-now-supporting-the))
- **[Sourced]** Environmental HDR lighting estimation provides main light direction, intensity, ambient spherical harmonics and an HDR cubemap, and is enabled when environment probes are enabled in an `AREnvironmentProbeManager` with a compatible camera configuration. ([Google ARCore docs](https://developers.google.com/ar/develop/unity-arf/lighting-estimation/developer-guide?hl=en))
- **[Gap]** The sources did not show how to feed the HDR cubemap into reflective materials. Check the official AR Foundation pages before relying on it.
- **[Sourced]** Meta Quest 3/3S Depth API (environment depth for occlusion) works only on Quest 3 and 3S, needs passthrough enabled, Vulkan and Multiview rendering; soft occlusion looks better but costs more GPU; depth has measurement error that grows with distance ([Meta Depth API docs, search summary](https://developers.meta.com/vr/documentation/unity/unity-depthapi-overview/), [get started](https://developers.meta.com/vr/documentation/unity/unity-depthapi-occlusions-get-started/)). Setup versions in these docs disagree, so follow the current setup page.
- **[Sourced]** Occlusion on **optical see-through** headsets is a known weak point: a 2025 HoloLens 2 study found opaque targets and handling occlusion by real tools matter for arm's-length precision, and that current optical see-through displays distort distances and render semi-transparently, undermining occlusion ([arXiv 2508.18481](https://arxiv.org/abs/2508.18481), search summary). Reviews list perception and occlusion as unresolved before wide adoption ([Doughty et al. review](https://arxiv.org/abs/2202.04141); [Birlo et al. review of 91 articles](https://pmc.ncbi.nlm.nih.gov/articles/PMC9318659); authors per search summary, URL-to-author mapping not verified).
- **[Sourced]** A study with a half-silvered-mirror setup found significant depth error beneath complex occluding surfaces, reduced by showing a virtual hole in the occluding surface ([PMC10466024](https://pmc.ncbi.nlm.nih.gov/articles/PMC10466024), search summary).
- **[Proposal]** For dental AR the real occluder is the oral cavity, lips, cheek and the clinician's hands and instruments. Test occlusion with the intended instrument and a phantom in the target device, not on a desk.
- **[Gap]** No source found on latency compensation for head-mounted AR in surgery. Measure motion-to-photon latency on the target device and report it with registration error.
- **[Proposal]** Test on the final target device. Occlusion and lighting estimation depend on device support, which is still undecided for this project.

### 3.2 Registration accuracy: measure it, do not assume it

- **[Sourced]** A 2022 systematic review of head-mounted AR registration reported mean errors of about 2.6 mm (pattern markers), 3.8 mm (surface markers) and 2.2 mm (manual alignment), and suggested mean error could serve as a minimum acceptable standard. ([UCL Discovery](https://discovery-pp.ucl.ac.uk/id/eprint/10166833))
- **[Sourced]** Another review of 76 studies found that most accuracy tests used few subjects or measurements and rarely measured effects on surgery time or success. ([Pérez-Pachón et al.](https://abdn.elsevierpure.com/files/160665719/P_rezPach_n_at_al_BV_ImageOverlaySurgery_AAM.pdf))
- **[Sourced]** A HoloLens 2 femur study reported a mean target registration error of 3.61 ± 2.18 mm, with errors varying by region and axis. ([imec publications](https://imec-publications.be/handle/20.500.12860/59513)) **[banked: orthopaedic]**
- **[Sourced]** SurgNavAR compared head-mounted display error against an NDI tracker as ground truth. ([arXiv 2603.29990](https://arxiv.org/pdf/2603.29990)) A SPIE paper proposes the same co-calibration idea for built-in tracking. ([SPIE](https://biomedicaloptics.spiedigitallibrary.org/conference-proceedings-of-spie/12034/120342J/A-co-calibration-framework-for-the-accuracy-assessment-of-vision/10.1117/12.2606815.full))
- **[Sourced]** Studies distinguish registration error from target registration error (measured at points not used for registration). ([search summary of the sources above](https://arxiv.org/abs/2511.02086v1)) *(Weak citation, see section 10.)*
- **[Proposal]** The current prototype's 0.5 mm confidence gate is a game value. Literature errors are several millimetres, so the gate should be replaced with a documented, device-specific number once a headset is chosen, and registration error should be logged with every session.
- **[Proposal]** Validate on a phantom (3D-printed tooth or block with known landmarks) and report mean ± SD target registration error with sample size.
- **[Proposal]** Report per session and per phantom: fiducial registration error, target registration error at held-out points, drift over time (re-measure at start, mid, end), re-registration count, and the tracking ground truth used (optical tracker or phantom fiducials). Split error by axis, since the femur study shows axis dependence.
- **[Proposal]** For root-canal-scale work (canal diameters of well under a millimetre are typical **[Gap: dimensions not sourced here, clinician to confirm]**), several-millimetre HMD registration error is larger than the anatomy. State this limit plainly: the AR view is orientation and workflow guidance, not sub-millimetre navigation, unless a measured result shows otherwise.
- **[Gap]** Rigid vs deformable registration, and drift under patient movement: only rigid, bench-top results were found in this pass. Deformable registration for soft-tissue organs is **[banked: laparoscopic/abdominal, cardiac]**; not researched here.

### 3.3 Rendering budgets: headset vs desktop

| Aspect | Headset (Quest-class, 72 Hz) | Desktop |
|---|---|---|
| Frame budget | About 13.8-13.9 ms at 72 fps **[Sourced]** ([Meta](https://developers.meta.com/horizon/documentation/unreal/unreal-debug-android), search summary) | 16.7 ms at 60 fps; 8.3 ms at 120 Hz **[arithmetic]** |
| Triangles and draw calls | See 2.6; Meta figures conflict, profile | **[Gap]** no source; use profile |
| Solver budget | Shares the frame with two eyes' rendering and tracking **[Proposal]** | More headroom on a discrete GPU; iGPU laptops are the floor per doc 02 |
| Occlusion and lighting | Depth API on Quest 3/3S only (3.1) | Not applicable without a real camera feed |
| Practical rule | Keep solver step within a fixed ms budget, decouple physics rate from render rate **[Proposal]** | Same |

- **[Proposal]** Doc 02 states 72+ fps for headset and 60 fps minimum on desktop as pass lines; keep them, and add GPU ms and CPU ms per frame as logged metrics.
- **[Gap]** Thermal throttling on standalone headsets over a 10-30 minute session was not researched. It matters for training sessions; test a full session.

### 3.4 Haptics evidence

- **[Sourced]** A 2024 updated scoping review of 51 studies found 34 performance results favoured haptics, 3 favoured non-haptic, the rest mixed or equal; no meta-analysis was possible because of heterogeneity ([PMC11047018](https://pmc.ncbi.nlm.nih.gov/articles/PMC11047018)).
- **[Sourced]** A 2025 meta-analysis of laparoscopic haptic VR vs box trainers found no significant difference in skill transfer, with box trainers marginally better on learning curve; only four studies were in the quantitative synthesis ([PMC11908802](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC11908802/), search summary) **[banked: laparoscopic]**.
- **[Sourced]** Endodontic evidence (section 4): the 2025 RCT found no significant effect of training method; Simodont students said tactile realism did not match a real handpiece.
- **Reading:** haptics probably helps performance and early learning in many studies, but evidence that it improves transfer to real surgery is weak and mixed. **[Proposal]** Do not make haptics a requirement for the first prototype. If a haptic device is added, evaluate it as an experimental factor (with and without) rather than assume benefit. Haptics hardware is deferred per doc 02.

### 3.5 Soft tissue: FEM vs PBD/XPBD and validation against FEBio

Context: Unity physics is not a tissue model (doc 02). Dental v1 mostly needs rigid contact (tooth, instrument); soft-tissue modelling (gingiva, pulp, periodontal ligament) is **banked** until a clinician defines the need. It matters now for architecture and for later domains **[banked: laparoscopic/abdominal, cardiac, neuro, ENT]**.

| Method | What it gives | Limits | Source |
|---|---|---|---|
| **FEM** (SOFA, FEBio, Vega) | Continuum mechanics with physical material parameters; the reference for deformable-model accuracy | Cost; real-time FEM needs simplifications | **[Sourced]** FEM is commonly used to verify deformable models, and accuracy is hard to assess because model, measured tissue parameters and geometry all contribute error ([Overview of surgical simulation, arXiv 2005.03011](https://arxiv.org/pdf/2005.03011), search summary); an older benchmark paper argues FEM gives the most realistic results among available approaches ([search summary](https://arxiv.org/pdf/1903.04760)) |
| **PBD / XPBD** | Fast, stable, easy to implement; XPBD makes stiffness largely independent of iteration count and time step by using compliance (inverse stiffness) | Mapping to real material parameters is indirect; stability limits seen at small element sizes | **[Sourced]** [XPBD paper (Macklin, Müller, Chentanez)](https://matthias-research.github.io/pages/publications/XPBD.pdf); a 2025 Scientific Reports liver paper reports real-time XPBD with improved visual realism, not framed as a quantitative accuracy comparison ([doaj](https://doaj.org/article/289814713bc0446eba38a112a8470bb4), search summary); a preprint found XPBD and semi-implicit integration hit the scene velocity limit at about 1.6 mm elements in a laparoscopic tissue scenario ([arXiv 2609.25642](https://arxiv.org/pdf/2609.25642), unverified preprint) |
| **PBD with visual priority** | Plausible look | Not accuracy | **[Sourced]** a kidney PBD simulation explicitly prioritised visual fidelity over deformation accuracy ([search summary](https://link.springer.com/doi/10.1007/s11548-016-1373-8)) |

- **[Sourced, search summary]** To target Young's modulus and Poisson ratio in XPBD, compliances are chosen inversely proportional to E and bulk modulus K, with time-scaled compliance ([VoMP, arXiv 2510.22975](https://arxiv.org/pdf/2510.22975), secondary; exact constants not seen). **[Gap]** I found no paper that directly compares XPBD with FEBio on the same mesh, loads and material, so there is no published error figure to cite for XPBD tissue accuracy.
- **[Sourced, secondary]** FEBio source is MIT-licensed from v2.9 per Wikipedia and McGill; downloadable binaries may carry a more restrictive licence and registration; older versions were non-commercial ([Wikipedia](https://en.wikipedia.org/wiki/FEBio), [McGill page](https://audilab.bme.mcgill.ca/sw/febio.html)). **[Gap]** the febio.org licence/EULA was not retrievable; read it before using FEBio output in anything commercial. FEBio would be used offline as reference only (doc 02).

**[Proposal] Validation approach (verification first, then validation):**

1. **Verification (is the code right?)** Mesh convergence on a simple block under known load; compare with an analytic or FEBio solution; check energy and volume behaviour; determinism (same inputs, same outputs).
2. **Code-to-reference (vs FEBio)** Same tetrahedral mesh, same material law and parameters, same boundary conditions and contact load in FEBio and in the real-time solver. Report: nodal displacement error (RMS and maximum, normalised by maximum displacement), reaction force at the tool, and error as a function of load and of element size. Include the XPBD iteration count and time step, because they change the answer.
3. **Validation (is it the right model?)** Compare against physical measurement on a phantom or tissue (indentation force-displacement, or before/after imaging as in a CT-based protocol, [arXiv physics/0610187](https://arxiv.org/pdf/physics/0610187)). Accuracy against FEBio does not validate the tissue parameters.
4. **Context of use and credibility** Write down what the model is used for and what a wrong answer costs, then scale the evidence to it. This follows the logic of ASME V&V 40-2018 and FDA's 2023 guidance on credibility of computational modelling for device submissions, whose credibility requirements scale with model influence and decision consequence ([FDA guidance page](https://www.fda.gov/regulatory-information/search-fda-guidance-documents/assessing-credibility-computational-modeling-and-simulation-medical-device-submissions), search summary). That guidance applies to regulatory submissions; here it is borrowed as a method **[Proposal]**.
5. **Pass thresholds** **[Gap]** No threshold is invented here. Set them with a biomechanics advisor and clinician, per use.
6. **Parameters** Every stiffness, Poisson ratio and density carries a citation and uncertainty range, and an `UNVERIFIED` flag until reviewed (doc 02, doc 10). **[Gap]** No tissue-parameter source has been collected for any dental soft tissue; this is a research task, not something to fill from memory.

---

## 4. Proving the simulator is valid

(existing content kept; additions are marked)

- **[Sourced]** The common framework is: face validity (does it look and feel realistic), content validity (does it teach the right things), and construct validity (does it separate novices from experts). Face and content are usually expert Likert surveys. ([McGill NeuroSim paper](https://neurosim.mcgill.ca/wp-content/uploads/2025/03/s11517-024-03053-8.pdf), [other validation studies](https://pmc.ncbi.nlm.nih.gov/articles/PMC5434268))
- **[Sourced]** Example designs: a spine simulator study used three expertise groups and found eight metrics that differed significantly; a robotic suturing study compared 18 novices with 12 experts. ([McGill NeuroSim paper](https://neurosim.mcgill.ca/wp-content/uploads/2025/03/s11517-024-03053-8.pdf))
- **[Sourced]** Caveats from these studies: small or single-centre samples, and survey results that reflect perception more than performance. ([search summary](https://pmc.ncbi.nlm.nih.gov/articles/PMC7137498))
- **[Proposal]** Plan a study from the start: pre-register metrics, recruit novice/intermediate/expert groups, log the same metrics for each participant, and keep the Likert questionnaire in the repo.
- **[Proposal]** Log, per session: participant ID (pseudonymised), time, path of the instrument tip, depth error, errors by type, registration error and any assistance shown. The existing CSV already covers part of this.

**Validity frameworks (new)**

- **[Sourced]** Face/content/construct is the older "types of validity" vocabulary. Modern educational-assessment practice treats validation as building an argument. Messick's framework lists five sources of evidence: content, response process, internal structure, relationships with other variables, consequences. Kane's framework follows the inferences from a score to a decision: scoring, generalisation, extrapolation, implications/decision. Cook and Hatala's primer applies both to simulation and notes that simulation assessments are surrogates for real outcomes, so extrapolation to real practice must be argued, and that the evidence needed depends on the stakes of the decision ([Cook and Hatala 2016, Advances in Simulation](https://advancesinsimulation.biomedcentral.com/articles/10.1186/s41077-016-0033-y), search summary; [PMC5806296](https://pmc.ncbi.nlm.nih.gov/articles/PMC5806296)).
- **[Sourced]** A 2013 systematic review of simulation-based assessment found serious and frequent shortcomings in the validity evidence and in the studies collecting it ([Cook et al. 2013](https://pubmed.ncbi.nlm.nih.gov/23636643/), search summary).
- **[Proposal]** Map SurgiFlow metrics to the Kane chain: scoring (how a metric is computed from the log; reproducible), generalisation (how many sessions/tasks are needed for a stable result), extrapolation (does the metric correlate with a real-world measure, e.g. phantom performance), implications (what a trainer does with it). Because the project forbids competence scores (CONTEXT.md), the last step is feedback and not pass/fail.
- **[Proposal]** Keep a validity-evidence ledger (`Literature & Research/research/validity-evidence.md`, not created here) with one row per evidence type and status.

**Programme and accreditation standards (new)**

- **[Sourced]** The Society for Simulation in Healthcare (SSH) accreditation standards (2021) cover Assessment, Research and Teaching/Education, with core standards on governance, resources, ethics and programme improvement; they are explicitly not prescriptive, and they require that modalities and level of realism fit the learning objectives ([SSH 2021 standards](https://www.ssih.org/sites/default/files/2025-03/2021%20SSH%20Accreditation%20Standards.pdf), [companion document](https://www.ssih.org/sites/default/files/2025-04/2021%20SSH%20CORE%20STANDARDS%20COMPANION%20DOCUMENT.pdf), search summary).
- **[Sourced]** The American College of Surgeons Accredited Education Institutes (ACS-AEI) standards, 2021 edition, set requirements for simulation-based surgical education centres, with annual compliance documentation ([ACS standards page](https://www.facs.org/for-medical-professionals/education/programs/accredited-education-institutes/accreditation-standards-and-criteria/), [2021 manual](https://ww2.facs.org/media/13gn3iw5/aei-standards-manual.pdf)). **[Gap]** I did not read the manual's validation criterion. A 2014 ACS consortium simulation-development guide exists but disclaims being official ACS policy ([PDF](https://ww2.facs.org/media/elfhcxhx/guidelines-for-simulation-interactive.pdf)).
- **[Gap]** "ASSH" (as written in the task) was not matched to a simulation standard. The American Society for Surgery of the Hand is a possible reading, but I found no ASSH simulation standard. SSH and ACS-AEI are the standards found. Please confirm which body was meant.
- **[Proposal]** These standards govern simulation **programmes** (centres), not software products. They matter if a university simulation centre will host SurgiFlow; they are not a certification for the software itself.

### Endodontic simulation evidence worth knowing

- **[Sourced]** An RCT of VR for minimally invasive endodontics (30 fourth-year students, dual haptic devices, micro-CT volume loss as primary outcome) found both groups improved and no significant effect of training method. ([Siriwan et al. 2025](https://repository.li.mahidol.ac.th/handle/123456789/112515))
- **[Sourced]** A study of 40 students on the Simodont haptic simulator found better access cavity shape and roof removal in the simulator group, but most students said tactile realism did not match a real handpiece. ([Frontiers in Oral Health 2025](https://public-pages-files-2025.frontiersin.org/journals/oral-health/articles/10.3389/froh.2025.1673147/text))
- **[Sourced]** Suebnukarn et al. (2011) randomised 40 students to micro-CT/haptic VR or extracted teeth in phantom heads, with a blinded expert scoring errors. The outcome was not visible in the retrieved summary. ([interniche](https://interniche.org/es/studies/access-cavity-preparation-training-using-haptic-virtual-reality-and-microcomputed-tomography))
- **Implication for this project:** a keyboard-driven simulator has no haptics, so it cannot claim tactile realism. Describe it as a visual and decision-making trainer, and add haptics only if the target hardware supports it.

---

## 5. "Medical grade": standards and regulation

**Key point.** "Medical grade" is not a regulatory category. What matters is the **intended purpose** you state (and what your labelling and marketing imply), because that decides whether software is a medical device, and then the device class decides which standards apply. **[Proposal]** Avoid the phrase "medical grade" in UI and marketing; use specific, true statements ("anatomy segmented from CT scan X, reviewed by Dr Y on date Z").

### 5.1 Is a surgical training simulator a medical device?

| Jurisdiction | Answer from sources | Confidence |
|---|---|---|
| **USA (FDA)** | **[Sourced]** FDA's "Examples of Software Functions That Are NOT Medical Devices" has a category "Educational and training software": functions "intended for health care professionals to use as educational tools for medical training or to reinforce training previously received". Examples listed include interactive anatomy diagrams or videos, surgical training videos, board-prep apps, and games that simulate cardiac arrest scenarios to train health professionals in advanced CPR skills. They are not devices because they are intended generally for user education and not for diagnosing or treating, aiding a clinician's assessment of a specific patient, replacing clinical judgment, or performing a clinical assessment ([FDA examples page](https://www.fda.gov/medical-devices/device-software-functions-including-mobile-medical-applications/examples-software-functions-are-not-medical-devices), content current 09/29/2022; underlying guidance: [Policy for Device Software Functions and Mobile Medical Applications, Sept 2022](https://www.fda.gov/regulatory-information/search-fda-guidance-documents/policy-device-software-functions-and-mobile-medical-applications)) | High that a training-only simulator with a general-education intended purpose is in this category. A 3D procedural simulator is not named specifically (the nearest listed are the CPR simulation game and anatomy diagrams), so this is by analogy **[Proposal]** |
| **USA, patient-specific planning** | **[Sourced, trade press, 2010]** FDA cleared Simbionix PROcedure Rehearsal Studio via 510(k) as pre-operative software to simulate and evaluate surgical treatment options ([MassDevice](https://www.massdevice.com/simbionix-wins-fda-510k-simulator-software/)). This is a precedent that **patient-specific rehearsal/planning** software is treated as a device | Medium (secondary source, one case) |
| **EU (MDR 2017/745)** | **[Sourced, summaries]** Qualification as a medical device turns on the manufacturer's stated intended purpose, including label, instructions and promotional material; software with no medical purpose is not medical device software, and in modular systems, modules without a medical purpose are not subject to the requirements; Rev. 1 (June 2025) added Annex XVI examples and stressed precise intended-purpose wording ([MDCG 2019-11, Commission](https://health.ec.europa.eu/document/download/b45335c5-1679-4c71-a91c-fc7a4d37f12b_en); summaries: [NSF](https://www.nsf.org/au/en/life-science-news/mdcg-2019-11-rev-1-important-updates-for-medical-device-software-mdsw-manufacturers), [Emergo](https://www.emergobyul.com/news/european-revision-primary-software-guidance-mdcg-2019-11-revision-1-small-changes-meaningful)). **[Gap]** I could not read the MDCG PDF text (compressed PDF not machine-readable here) or the Article 2(1) text (fetch returned empty), and **no source I found names training simulators** | Low to medium. By the intended-purpose logic, a training-only tool with no diagnostic or treatment claim is probably not a medical device, but this is **unconfirmed** and needs regulatory advice |
| **UK (MHRA)** | **[Sourced, search summary]** Software with a medical purpose that meets the definition qualifies as a medical device; manufacturers must write an intended purpose statement ([MHRA SaMD guidance](https://www.gov.uk/government/publications/software-and-artificial-intelligence-ai-as-a-medical-device), [crafting an intended purpose](https://gov.uk/government/publications/crafting-an-intended-purpose-in-the-context-of-software-as-a-medical-device-samd)). **[Gap]** nothing found on training software specifically | Low |

**Answer.** On the sources found: a simulator whose stated purpose is **training of health professionals**, with no use on a specific patient and no claim to assess, diagnose, guide or treat, is most plausibly **not a medical device** in the US (FDA wording) and probably not in the EU (intended-purpose logic), but **only FDA's position is directly sourced**. The line is crossed by changing the intended purpose: patient-specific planning, intra-operative guidance, or "validated for clinical use" claims. SurgiFlow's long-term goal (adaptive AR guidance during surgery, patient-specific twins) is on the **device** side of that line **[Proposal]**. Keep two intended-purpose statements and two product lines: (1) training simulation, (2) any future clinical guidance. Get the intended-purpose wording reviewed by a regulatory professional before release. **[Gap]** Mechanisms to obtain a formal FDA or notified-body view on classification were not researched.

### 5.2 Standards that apply if it **is** (or becomes) a medical device

| Standard | What it is | Relevance | Source |
|---|---|---|---|
| **IEC 62304** (software life cycle) | Software life-cycle processes; safety classes A, B, C per software system, with more planning, design and testing documentation as class rises | Applies to medical device software; also a useful discipline template. Edition: 2006 + Amendment 1:2015 is the current authoritative text; a 2026 revision reportedly reduces classes from three to two (unverified) | **[Sourced, secondary]** [Johner Institute](https://blog.johner-institute.com/iec-62304-medical-software/safety-class-iec-62304/), [MathWorks](https://www.mathworks.com/discovery/iec-62304.html), [Jama](https://www.jamasoftware.com/requirements-management-guide/medical-devices/iec-62304/) (search summaries; the ANSI preview of the standard is at [webstore.ansi.org](https://webstore.ansi.org/preview-pages/IEC/preview_iec62304%7Bed1.1%7Den.pdf)) |
| **ISO 14971:2019** (risk management) | Process to identify hazards, estimate and evaluate risk, control it and monitor; manufacturer sets its own acceptability criteria; covers software as a medical device; guidance in ISO/TR 24971:2020 | Hazard analysis for any AR guidance feature (wrong overlay position, latency, occlusion error) | **[Sourced]** [ISO 14971:2019](https://www.iso.org/standard/72704.html) |
| **IEC 62366-1** (usability engineering) | Usability engineering process linked to risk management; FDA recognises ANSI/AAMI/IEC 62366-1:2015 and treats conformance as evidence the process is sound; FDA's 2016 human factors guidance describes methods | Relevant for AR UI that could cause use errors; summative usability testing | **[Sourced, search summary]** [FDA human factors](https://www.fda.gov/medical-devices/human-factors-and-medical-devices/premarket-information-device-design-and-documentation-processes), [FDA guidance 2016](https://www.fda.gov/downloads/medicaldevices/deviceregulationandguidance/guidancedocuments/UCM259760.pdf) |
| **ASME V&V 40-2018** + FDA 2023 CM&S credibility guidance | Risk-informed credibility of computational models | Method for justifying any solver used as evidence | **[Sourced, search summary]** [FDA](https://www.fda.gov/regulatory-information/search-fda-guidance-documents/assessing-credibility-computational-modeling-and-simulation-medical-device-submissions) |
| **IEC 82304-1, ISO 13485, EU MDR classification Rule 11, FDA premarket pathways, cybersecurity/PHI rules** | Product safety of health software, quality management, classification, submissions, security | **[Gap]** Not researched in this pass. Do not rely on this file for them |  n/a |

- **[Proposal]** Even if SurgiFlow is not a device, adopt the **process** now at low cost: a written intended-purpose statement, a hazard log in ISO 14971 style (what happens if the model is wrong), a software-class judgement, requirements traced to tests, and a usability test plan. This makes a later move to a device product cheaper, and gives academics something auditable.
- **[Proposal]** Keep the signed-package + `validation.status` design (doc 07): it already separates `draft`, `internal-review`, `clinician-reviewed`. A review of anatomy content is not a regulatory clearance and must never be described as one.

---

## 6. Data provenance

- **[Sourced]** TCIA requires citation of each collection and bans re-identification; mirrors must pass these terms on ([TCIA policy](https://wiki.cancerimagingarchive.net/x/JIb7B)). NIH 3D leaves licence checks to the user ([NIH 3D terms](https://3d.nih.gov/terms)). MorphoSource terms are per record. So provenance is a legal requirement as well as a scientific one.
- **[Sourced, repo]** Doc 07 already defines per-model `source_ref`, `review_status`, manifest `source` (tool, version, source file, commit), and says a missing `source_ref` is `UNVERIFIED` and blocks promotion above `draft` ([doc 07 section 6](../architecture/07-blender-to-runtime-pipeline.md)).
- **[Proposal]** Add a per-asset provenance record (a json beside the `.blend`, listed in the package `files`) with these fields:
  - dataset name, DOI/URL, access date, licence name and URL, licence text snapshot hash, required attribution string;
  - subject information that exists and is shareable (extracted tooth, tooth number, no patient identifiers), consent/ethics reference;
  - scanner, voxel size, reconstruction settings;
  - segmentation method, tool and version, whether automatic, who corrected, date;
  - mesh processing steps (smoothing, decimation) and the measured surface deviation (2.4);
  - redistribution decision (internal / package OK / not OK) and who decided it;
  - clinician reviewer and date, or `UNVERIFIED`.
- **[Proposal]** Keep an `ATTRIBUTIONS.md` generated from these records and shown in the app's About screen.
- **[Gap]** De-identification of DICOM (header and facial features), W3C PROV or FAIR formats, and data-protection law for scans of living patients were not researched. For extracted teeth the main issue is donor consent and institutional policy, not DICOM.

---

## 7. Readiness gate: can we build a medical-grade simulation on paper?

Question from the project owner: if the research is complete enough to build a medical-grade simulation on paper, begin downloading Blender and its assets. This gate answers that question. MET means evidence exists in the repo or in this file. Assessment date 2026-12-03.

| # | Requirement | Status | Evidence checked |
|---|---|---|---|
| 1 | **Procedure spec from a clinician** (doc 10 template filled for one segment) | **NOT MET** | Template exists in `Literature & Research/architecture/10-simulation-realism-starting-guide.md` section 4; no filled spec exists; CONTEXT.md says the user's procedure specs have not been provided |
| 2 | **Named clinical reviewer** | **NOT MET** | No reviewer in `Project Info/review-queue.md` (search for reviewer/status found none); no `reviewedBy` in any package; this file's open questions still ask who it is |
| 3 | **Licensed anatomy source identified** (one scan, licence read, redistribution decided) | **NOT MET** | Candidates and licences are tabulated in 2.2 but none is selected, licence-verified on the download page, or approved for redistribution; no model files exist in `Simulations/unity/.../Assets` |
| 4 | **Tissue parameters with cited sources** | **NOT MET** | Doc 02 uses placeholder `UNVERIFIED` parameters; revision 1 notes `ToothSpec.Library` values marked "secondary"/"search summary"; no soft-tissue parameter source collected (3.5 gap) |
| 5 | **Validation study design** | **NOT MET** | Only proposals (section 4); no protocol, sample size, outcome definitions, ethics route or analysis plan |
| 6 | **Regulatory classification decided** | **NOT MET** | Analysis in 5.1 gives a likely answer for a training-only product, but no decision is recorded, no intended-purpose statement is written, EU position is unconfirmed, and nobody qualified has reviewed it |
| 7 | **Target hardware chosen** | **NOT MET** | Doc 10 open question 2 unanswered; headset/phone undecided (section 9); Unity licence not activated, so no build or profile on any device is possible; Unity tier (Personal vs Industry) undecided (CONTEXT.md pending 2) |
| 8 | **Solver chosen** | **NOT MET** | Doc 02 spike (SOFA vs iMSTK vs XPBD vs FEBio reference) not run; no ADR |

Supplementary checks (not part of the eight, for honesty about what does exist):

| # | Item | Status | Evidence |
|---|---|---|---|
| 9 | Provenance and review-status mechanism designed | **MET (design only)** | Doc 07 manifest `source`, `validation.status`, `source_ref`; no real asset has used it |
| 10 | Blender available as a dev tool | **MET** | CONTEXT.md: Blender 5.2.3 LTS installed at `C:\Program Files\Blender Foundation\Blender 5.2\blender.exe` (verified 2026-11-18) |
| 11 | Unity Editor usable | **NOT MET** | CONTEXT.md: licence not activated, batchmode fails. Unity pages state Personal is for under USD 200,000 revenue/funding and Unity Industry over USD 1,000,000 ([Unity licence compliance](https://unity.com/pages/license-compliance), [support article](https://support.unity.com/hc/en-us/articles/28114350573460), search summaries); whether a university medical-training product counts as Industry is unanswered **[Gap]** |
| 12 | LGPL / third-party licence legal check (SOFA etc.) | **NOT MET** | Doc 02 "VERIFY WITH LEGAL" open |

**Overall verdict: NOT MET (0 of 8 core items).** A medical-grade simulation cannot be specified on paper yet, because the three inputs that only the user and a clinician can supply (procedure spec, reviewer, hardware choice) are absent, and the technical choices that depend on them (anatomy source, tissue parameters, solver) cannot be made responsibly without them. The research side is now in better shape: licences, tools, formats, budgets, validity frameworks and the regulatory question are mapped, so the blocking items are decisions and people, not literature. Note also that "medical grade" is a claim the project should not make until items 1-8 are met and a clinician has reviewed specific content (5, doc 07 status flow).

**What the gate does not block (proposal):** continuing placeholder work that is already labelled as such (procedural tooth, visual/decision trainer, pipeline plumbing), doing the licence verification and outreach in section 8, and writing the intended-purpose statement and hazard-log skeleton.

**Order to close the gate [Proposal]:** (1) user names a clinical reviewer and chooses the first procedure segment; (2) clinician fills the doc 10 template; (3) user chooses target hardware and activates/decides Unity licence; (4) pick the anatomy source and read its licence on the download page; (5) run the doc 02 solver spike on that model; (6) write the validation protocol and intended-purpose statement; (7) re-run this gate.

---

## 8. Concrete next steps for this repo

(Items 1-6 are from revision 1, kept; 7-12 are new.)

1. Document the exact source (paper, table, mean/SD) next to each value in `ToothSpec.Library`, and show it in the UI. Currently several are marked "secondary" or "search summary" in the code.
2. Add per-session export of registration error and instrument path alongside the existing CSV.
3. Replace game wording ("score", "fail") with metric wording ("depth error", "separated instrument event") in the debrief.
4. Plan one pilot: a clinician face/content-validity survey on the radiograph, apex locator and canal visuals before any construct-validity study.
5. Obtain at least one micro-CT or CBCT-derived tooth model under a licence that allows research use, and record its provenance. (Candidates: section 2.2. Email the Haberthür/Bern group about the micro-CT data licence; check MorphoSource human-tooth records one by one.)
6. Pick the target headset or phone, then test occlusion, lighting estimation and measured registration error on it.
7. Get a legal answer on ShareAlike (CC BY-SA) and NC assets in signed packages, and on LGPL components.
8. Write a one-page intended-purpose statement (training only) and a hazard-log skeleton; have a regulatory professional review the wording.
9. Create the per-asset provenance record template (section 6) and the `ATTRIBUTIONS.md` generator spec.
10. Build the profile table (2.6) once a device is chosen: fps, GPU/CPU ms, triangles, draw calls, load time, thermal behaviour over a full session.
11. Define the XPBD-vs-FEBio benchmark table (3.5) before any solver work; thresholds to be set with a biomechanics advisor.
12. Start the validity-evidence ledger mapped to Messick/Kane (section 4).

## 9. Open questions and clinician-review list

Open questions (carried from revision 1, plus new):
- Which device is the real target? It decides occlusion, lighting and tracking options.
- Who is the clinical reviewer for the `CLINICIAN-REVIEW` queue?
- Is the goal training, research on AR guidance, or both? Study design and regulatory status depend on it (5.1).
- Which first procedure segment, and what hardware does the clinician expect?
- Which anatomy source will be used, and may it be shipped in a package?
- Does the university allow CC BY-SA and LGPL components in distributed builds?
- Which body was meant by "ASSH"?
- Unity Personal or Industry for this product?

Items for clinician review (nothing here is clinical advice, all unverified for dental use):
- Whether the anatomy source teeth (for example mandibular canines) are an appropriate teaching case for the chosen procedure segment.
- Acceptable surface deviation after smoothing and decimation (2.4), and which canal features must not be simplified.
- Appearance of the enamel/dentin/pulp shader against reference photos (2.5).
- Whether several-millimetre AR registration error is acceptable for the intended use (3.2), and what canal dimensions matter.
- Any tissue behaviour that needs soft-tissue simulation at all in the first slice (3.5).

## 10. Corrections and flags on earlier content

I kept all revision 1 sourced content and links. Nothing was found to be wrong, but these need care:

1. The first UnityVolumeRendering link is a doc-search mirror (`docsearch.algolia.com`), not the repository. The project repository is probably `github.com/mlavik1/UnityVolumeRendering` **[unverified, not fetched]**. The claim "requires Unity 6+" was not re-checked; Unity version needs confirming against the repo's README.
2. The line "Studies distinguish registration error from target registration error" cites a "search summary" link to arXiv 2511.02086v1 (markerless HoloLens 2 registration). That is a weak citation for a general definition. Use a metrology or navigation paper for the definition before citing in a paper.
3. The SPIE co-calibration and SurgNavAR links point to titles retrieved in search; their numbers were not cross-checked in revision 1 and not in this revision either.
4. Revision 1 header said "Search summaries were not cross-checked against the full papers." That still applies to everything marked "search summary" in this revision. Several primary pages were not readable by my tools: MDCG 2019-11 PDF (compressed), MorphoSource terms (403), ToothFairy dataset pages (403), Blender licence (403), Springer article pages (redirect), febio.org (empty). Those claims are secondary or marked [Gap].
5. Doc 07 triangle budgets are conservative against Meta's published Quest 3 numbers (2.6). Not an error, a design choice; note it.
6. Doc 07 open question 3 (Draco/KTX2) is partly answered in 2.7.
7. Doc 02 says FEBio is MIT "as of v2.9", with "FEBio Studio licence not confirmed". Secondary sources agree on MIT source but warn that binaries can be more restrictive (3.5). Still unconfirmed against febio.org.
8. Conflicts between sources are kept visible, not resolved: BodyParts3D licence (CC BY 4.0 now vs CC BY-SA 2.1 Japan in older files and Z-Anatomy text); TCIA policy pages disagree about limited-access licences; Meta draw-call and triangle figures differ between pages; Data.gov lists ODbL for the Visible Human data while NLM points to its own terms.

## 11. Source list

Revision 1 sources (kept):
- [UnityVolumeRendering docs](https://docsearch.algolia.com/mcp/docs/repo/mlavik1/unityvolumerendering)
- [Volume Rendering in Unity](https://matiaslavik.codeberg.page/volume-renderer/)
- [Unity AR Foundation occlusion and ARCore Depth API](https://unity.com/blog/technology/blend-virtual-content-and-the-real-world-with-unitys-ar-foundation-now-supporting-the)
- [ARCore lighting estimation for Unity](https://developers.google.com/ar/develop/unity-arf/lighting-estimation/developer-guide?hl=en)
- [HMD AR registration validation review (UCL)](https://discovery-pp.ucl.ac.uk/id/eprint/10166833)
- [Image overlay surgery review (Pérez-Pachón et al.)](https://abdn.elsevierpure.com/files/160665719/P_rezPach_n_at_al_BV_ImageOverlaySurgery_AAM.pdf)
- [HoloLens 2 femur registration study](https://imec-publications.be/handle/20.500.12860/59513)
- [SurgNavAR](https://arxiv.org/pdf/2603.29990)
- [Markerless HoloLens 2 registration](https://arxiv.org/abs/2511.02086v1)
- [Co-calibration framework (SPIE)](https://biomedicaloptics.spiedigitallibrary.org/conference-proceedings-of-spie/12034/120342J/A-co-calibration-framework-for-the-accuracy-assessment-of-vision/10.1117/12.2606815.full)
- [VR surgical simulator validity study (McGill)](https://neurosim.mcgill.ca/wp-content/uploads/2025/03/s11517-024-03053-8.pdf)
- [Other validation studies (PMC5434268)](https://pmc.ncbi.nlm.nih.gov/articles/PMC5434268)
- [Validation caveats (PMC7137498)](https://pmc.ncbi.nlm.nih.gov/articles/PMC7137498)
- [Siriwan et al. 2025 RCT](https://repository.li.mahidol.ac.th/handle/123456789/112515)
- [Simodont study, Frontiers in Oral Health 2025](https://public-pages-files-2025.frontiersin.org/journals/oral-health/articles/10.3389/froh.2025.1673147/text)
- [Suebnukarn et al. 2011 summary](https://interniche.org/es/studies/access-cavity-preparation-training-using-haptic-virtual-reality-and-microcomputed-tomography)
- [CBCT haptic access-cavity thesis (AUC)](https://fount.aucegypt.edu/etds/2610)

Revision 2 sources, assets and tools:
- [TCIA data usage policy](https://wiki.cancerimagingarchive.net/x/JIb7B) (older snapshot, v88, 2021)
- [Florida Museum MorphoSource data policy](https://www.floridamuseum.ufl.edu/digital-lab/digital-data-policies/morphosource-digital-data-policy/)
- [AMNH 3D scanning policy](https://amnh.org/research/vertebrate-zoology/herpetology/3d-scanning-policy)
- [BodyParts3D licence (DBCLS)](https://dbarchive.biosciencedbc.jp/en/bodyparts3d/lic.html)
- [BodyParts3D 2009 README (CC BY-SA 2.1 Japan)](https://dbarchive.biosciencedbc.jp/data/bodyparts3d/20090209/README_e.html)
- [Z-Anatomy models repository](https://github.com/Z-Anatomy/Models-of-human-anatomy)
- [Visible Human Project, getting data (NLM)](https://www.nlm.nih.gov/research/visible/getting_data.html)
- [Visible Human, Data.gov entry](https://catalog.data.gov/dataset/visible-human-project)
- [NIH 3D terms](https://3d.nih.gov/terms)
- [ToothFairy dataset page](https://toothfairy.grand-challenge.org/dataset/) and [Zenodo record](https://zenodo.org/records/7835324)
- [Haberthür et al. 2021, BMC Oral Health](https://link.springer.com/article/10.1186/s12903-021-01551-x); [BORIS record](https://boris-portal.unibe.ch/entities/publication/3b84cd23-be1d-45a5-929b-68814e6eddab/full); [Sci Rep companion](https://doi.org/10.1038/s41598-021-00758-w)
- [3D Slicer about/licence](https://slicer.readthedocs.io/en/latest/user_guide/about.html); [licence review thread](https://lists.opensource.org/pipermail/license-review_lists.opensource.org/2021-May/005156.html)
- [TotalSegmentator repository](https://github.com/wasserth/TotalSegmentator); [paper](https://arxiv.org/abs/2405.19492); [SlicerTotalSegmentator](https://github.com/lassoan/SlicerTotalSegmentator)
- [glTF 2.0 specification](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html); [Cesium units thread](https://community.cesium.com/t/units-systems-for-vertices-in-gltf-models/4168)
- [glTFast features (6.8)](https://docs.unity3d.com/Packages/com.unity.cloud.gltfast@6.8/manual/features.html)
- [Jung et al., rendering of human teeth](https://experts.umn.edu/en/publications/rendering-of-human-teeth-and-restorative-biomaterials/); [ACM TOG 2018 tooth optics](https://api.crossref.org/works/10.1145%2F3272127.3275098); [Novak et al.](https://www.jannovak.info/publications/TeethAppearance/TeethAppearance.pdf)

Revision 2 sources, simulation and AR:
- [Meta Unity performance](https://developers.meta.com/vr/documentation/unity/unity-perf/?device=QUEST); [Meta device comparison](https://developers.meta.com/vr/resources/device-optimization-comparison/); [Meta Unreal debug page](https://developers.meta.com/horizon/documentation/unreal/unreal-debug-android)
- [Meta Depth API overview](https://developers.meta.com/vr/documentation/unity/unity-depthapi-overview/); [occlusions get started](https://developers.meta.com/vr/documentation/unity/unity-depthapi-occlusions-get-started/)
- [OST-AR depth perception study (arXiv 2508.18481)](https://arxiv.org/abs/2508.18481); [OST-HMD review (arXiv 2202.04141)](https://arxiv.org/abs/2202.04141); [Review of 91 OST-HMD articles (PMC9318659)](https://pmc.ncbi.nlm.nih.gov/articles/PMC9318659); [PMC10466024](https://pmc.ncbi.nlm.nih.gov/articles/PMC10466024)
- [Haptics scoping review (PMC11047018)](https://pmc.ncbi.nlm.nih.gov/articles/PMC11047018); [Laparoscopic haptic meta-analysis (PMC11908802)](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC11908802/)
- [XPBD paper](https://matthias-research.github.io/pages/publications/XPBD.pdf); [Sci Rep 2025 XPBD liver (doaj)](https://doaj.org/article/289814713bc0446eba38a112a8470bb4); [XPBD laparoscopic preprint](https://arxiv.org/pdf/2609.25642); [VoMP](https://arxiv.org/pdf/2510.22975)
- [Overview of surgical simulation](https://arxiv.org/pdf/2005.03011); [Meshless soft-tissue algorithms](https://arxiv.org/pdf/1903.04760); [CT-based soft-tissue validation protocol](https://arxiv.org/pdf/physics/0610187); [Kidney PBD study](https://link.springer.com/doi/10.1007/s11548-016-1373-8)
- [FEBio (Wikipedia, secondary)](https://en.wikipedia.org/wiki/FEBio); [McGill FEBio page](https://audilab.bme.mcgill.ca/sw/febio.html)
- [FDA credibility of computational modelling guidance (2023)](https://www.fda.gov/regulatory-information/search-fda-guidance-documents/assessing-credibility-computational-modeling-and-simulation-medical-device-submissions)

Revision 2 sources, validity and regulation:
- [Cook and Hatala 2016 primer](https://advancesinsimulation.biomedcentral.com/articles/10.1186/s41077-016-0033-y); [PMC5806296](https://pmc.ncbi.nlm.nih.gov/articles/PMC5806296); [Cook et al. 2013](https://pubmed.ncbi.nlm.nih.gov/23636643/)
- [SSH 2021 accreditation standards](https://www.ssih.org/sites/default/files/2025-03/2021%20SSH%20Accreditation%20Standards.pdf); [SSH core standards companion](https://www.ssih.org/sites/default/files/2025-04/2021%20SSH%20CORE%20STANDARDS%20COMPANION%20DOCUMENT.pdf)
- [ACS-AEI standards page](https://www.facs.org/for-medical-professionals/education/programs/accredited-education-institutes/accreditation-standards-and-criteria/); [ACS-AEI 2021 manual](https://ww2.facs.org/media/13gn3iw5/aei-standards-manual.pdf); [ACS simulation guidelines](https://ww2.facs.org/media/elfhcxhx/guidelines-for-simulation-interactive.pdf)
- [FDA: examples of software functions that are NOT medical devices](https://www.fda.gov/medical-devices/device-software-functions-including-mobile-medical-applications/examples-software-functions-are-not-medical-devices); [FDA: Policy for Device Software Functions and Mobile Medical Applications (Sept 2022)](https://www.fda.gov/regulatory-information/search-fda-guidance-documents/policy-device-software-functions-and-mobile-medical-applications)
- [Simbionix 510(k) (MassDevice, 2010)](https://www.massdevice.com/simbionix-wins-fda-510k-simulator-software/)
- [MDCG 2019-11 (Commission)](https://health.ec.europa.eu/document/download/b45335c5-1679-4c71-a91c-fc7a4d37f12b_en); [NSF summary of Rev. 1](https://www.nsf.org/au/en/life-science-news/mdcg-2019-11-rev-1-important-updates-for-medical-device-software-mdsw-manufacturers); [Emergo summary](https://www.emergobyul.com/news/european-revision-primary-software-guidance-mdcg-2019-11-revision-1-small-changes-meaningful)
- [MHRA software and AI as a medical device](https://www.gov.uk/government/publications/software-and-artificial-intelligence-ai-as-a-medical-device); [MHRA intended purpose](https://gov.uk/government/publications/crafting-an-intended-purpose-in-the-context-of-software-as-a-medical-device-samd)
- [IEC 62304 classes (Johner)](https://blog.johner-institute.com/iec-62304-medical-software/safety-class-iec-62304/); [MathWorks](https://www.mathworks.com/discovery/iec-62304.html); [Jama](https://www.jamasoftware.com/requirements-management-guide/medical-devices/iec-62304/); [ANSI preview](https://webstore.ansi.org/preview-pages/IEC/preview_iec62304%7Bed1.1%7Den.pdf)
- [ISO 14971:2019](https://www.iso.org/standard/72704.html)
- [FDA human factors premarket information](https://www.fda.gov/medical-devices/human-factors-and-medical-devices/premarket-information-device-design-and-documentation-processes); [FDA human factors guidance 2016](https://www.fda.gov/downloads/medicaldevices/deviceregulationandguidance/guidancedocuments/UCM259760.pdf)
- [Unity licence compliance](https://unity.com/pages/license-compliance); [Unity support: Personal threshold](https://support.unity.com/hc/en-us/articles/28114350573460)

Repo documents consulted: `Literature & Research/architecture/10-simulation-realism-starting-guide.md`, `Literature & Research/architecture/02-biomechanics-evaluation.md`, `Literature & Research/architecture/07-blender-to-runtime-pipeline.md`, `CONTEXT.md`, `Project Info/review-queue.md` (reviewer search only).
