"""Demo simulations: catalogue entries for the five draft Blender packages in content/ (data only, no imports).

Used by scripts/seed_dev.py (backend catalogue) and Code/tools/gen_demo_catalogue.py (web mock catalogue). Packages are
published separately with Code/tools/e2e/publish_package.py. Levels order the demos by complexity (1-2 foundation,
3 and 5 intermediate, 4 advanced); they are not a clinical grading. No clinical claims.
"""

_COMMON_LIMITS = [
    "Demo, draft: not clinically reviewed.",
    "Illustrative geometry, not imaging-derived; unverified values are listed in the package provenance.json.",
    "Rigid models only; no tissue mechanics or force feedback.",
    "Metrics are descriptive and do not assess clinical competence.",
]

DEMOS = [
    dict(
        id="vasc.iv-cannulation-forearm",
        title="Demo: peripheral IV cannulation (forearm)",
        description="Insert a 20G cannula into the cephalic vein of a layered, draped forearm. "
                    "Demo 1 of 5: one needle, one target. Draft content: not clinically reviewed.",
        anatomical_region="Upper limb / forearm",
        procedure_category="Vascular access",
        level="foundation",
        hardware=["desktop"],
        interaction_modes=["Mouse and keyboard"],
        limitations=_COMMON_LIMITS,
    ),
    dict(
        id="skin.laceration-suturing",
        title="Demo: simple interrupted suturing (skin laceration)",
        description="Close a 30 mm laceration with four simple interrupted sutures at marked bite sites. "
                    "Demo 2 of 5: repeated two-sided needle passes. Draft content: not clinically reviewed.",
        anatomical_region="Skin / soft tissue",
        procedure_category="Wound closure",
        level="foundation",
        hardware=["desktop"],
        interaction_modes=["Mouse and keyboard"],
        limitations=_COMMON_LIMITS,
    ),
    dict(
        id="neuro.lumbar-puncture",
        title="Demo: lumbar puncture (L3-L4)",
        description="Midline lumbar puncture through skin, ligaments, ligamentum flavum and dura to the CSF, avoiding "
                    "bone and nerve roots. Demo 3 of 5: deep layered passage. Draft content: not clinically reviewed.",
        anatomical_region="Lumbar spine",
        procedure_category="Neuraxial procedures",
        level="intermediate",
        hardware=["desktop"],
        interaction_modes=["Mouse and keyboard"],
        limitations=_COMMON_LIMITS,
    ),
    dict(
        id="gi.lap-cholecystectomy",
        title="Demo: laparoscopic cholecystectomy",
        description="Four-port laparoscopic cholecystectomy: retract the fundus, dissect the hepatocystic triangle, "
                    "confirm the critical view of safety, clip the cystic artery and duct. Demo 4 of 5: multi-port, "
                    "multi-instrument. Draft content: not clinically reviewed.",
        anatomical_region="Abdomen / hepatobiliary",
        procedure_category="General surgery (laparoscopic)",
        level="advanced",
        hardware=["desktop"],
        interaction_modes=["Mouse and keyboard"],
        limitations=_COMMON_LIMITS,
    ),
    dict(
        id="endo.mandibular-molar-rct",
        title="Demo: root canal, mandibular first molar",
        description="Access, locate and shape the three canals (MB, ML, D) of a lower first molar, keeping clear of the "
                    "thin furcal wall of the mesial root. Demo 5 of 5: root canal track. Draft content: not clinically reviewed.",
        anatomical_region="Oral cavity / tooth",
        procedure_category="Endodontics",
        level="intermediate",
        hardware=["desktop", "AR (phone)"],
        interaction_modes=["Mouse and keyboard", "AR (phone)"],
        limitations=_COMMON_LIMITS,
    ),
]
