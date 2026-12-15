"""endo.root-canal-access content: procedure.json vs schema, glb node names vs procedure.json, package verify."""
import json
import struct
from pathlib import Path

import pytest

import verify_package

ROOT = Path(__file__).resolve().parents[3]
PKG = ROOT / "Simulations" / "packages" / "endo.root-canal-access"
SCHEMA = ROOT / "Code" / "contracts" / "procedure-definition.schema.json"
GLB = PKG / "endo.root-canal-access.glb"

pytestmark = pytest.mark.skipif(not (PKG / "procedure.json").is_file(), reason="content package not built")


def procedure():
    return json.loads((PKG / "procedure.json").read_text(encoding="utf-8"))


def glb_node_names(path: Path) -> set[str]:
    data = path.read_bytes()
    magic, version, _ = struct.unpack_from("<4sII", data, 0)
    assert magic == b"glTF" and version == 2
    length, ctype = struct.unpack_from("<I4s", data, 12)
    assert ctype == b"JSON"
    gltf = json.loads(data[20:20 + length])
    return {n.get("name") for n in gltf.get("nodes", [])}


def test_procedure_matches_schema():
    jsonschema = pytest.importorskip("jsonschema")
    jsonschema.Draft202012Validator(json.loads(SCHEMA.read_text(encoding="utf-8"))).validate(procedure())


def test_procedure_references_are_consistent():
    p = procedure()
    inst = {i["id"] for i in p["instruments"]}
    for s in p["steps"]:
        assert set(s.get("instruments", [])) <= inst, s["id"]
    for i in p["instruments"]:
        for dim in i.get("dimensions", {}).values():
            assert dim["source"]  # a citation or the literal 'unverified'


def test_glb_nodes_match_procedure():
    names = glb_node_names(GLB)
    p = procedure()
    wanted = {a["node"] for a in p.get("anatomy", [])} | {i["node"] for i in p["instruments"]}
    assert wanted <= names, wanted - names


def test_unverified_values_are_queued():
    queue = (ROOT / "Project Info" / "review-queue.md").read_text(encoding="utf-8")
    assert "Simulations/packages/endo.root-canal-access/procedure.json" in queue


def test_package_verifies():
    if not (PKG / "manifest.json").is_file():
        pytest.skip("manifest.json not built yet")
    assert verify_package.verify(PKG) == []
