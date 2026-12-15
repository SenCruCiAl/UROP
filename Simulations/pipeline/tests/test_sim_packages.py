"""Realistic packages: schema, glb nodes (including the helper nodes Unity reads by name), size, package verify."""
import json

import pytest

import verify_package
from test_endo_package import ROOT, SCHEMA, glb_node_names

HELPERS = {
    "skin.laceration-suturing": {"instrument_suture_needle_3_8_pivot"},
    "vasc.iv-cannulation-forearm": {"instrument_iv_needle_20g_axis", "instrument_iv_catheter_20g_axis"},
    "neuro.lumbar-puncture": {"instrument_spinal_needle_22g_axis"},
    "gi.lap-cholecystectomy": {"instrument_dissector_5mm_axis", "instrument_dissector_5mm_shaft", "instrument_clip_applier_10mm_axis"},
    "endo.mandibular-molar-rct": {"instrument_access_bur_axis", "instrument_handpiece", "instrument_kfile_15_axis"},
    "endo.root-canal-access": {"instrument_access_bur_axis", "instrument_handpiece", "instrument_kfile_15_axis"},
}


@pytest.mark.parametrize("pkg_id", HELPERS)
def test_package(pkg_id):
    pkg = ROOT / "Simulations" / "packages" / pkg_id
    proc = json.loads((pkg / "procedure.json").read_text(encoding="utf-8"))
    jsonschema = pytest.importorskip("jsonschema")
    jsonschema.Draft202012Validator(json.loads(SCHEMA.read_text(encoding="utf-8"))).validate(proc)

    glb = pkg / f"{pkg_id}.glb"
    wanted = {x["node"] for x in proc["anatomy"] + proc["instruments"]} | HELPERS[pkg_id]
    assert wanted <= glb_node_names(glb), wanted - glb_node_names(glb)
    assert glb.stat().st_size < 12_000_000  # baked textures must stay downloadable
    assert all(b"\r" not in f.read_bytes() for f in pkg.glob("*.json"))  # line endings are part of the manifest hashes
    assert verify_package.verify(pkg) == []
