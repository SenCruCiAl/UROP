import hashlib
from pathlib import Path

import numpy as np
import pytest

import kb

NOTE = """---
title: IPC protocol
tags: [ipc]
---
intro line

# IPC protocol
TCP on loopback.

## Crash rules
No heartbeat for 5 s -> interrupted.
"""


def fake_embed(texts):
    """Deterministic stand-in for the model so incremental logic is tested without a download."""
    calls.extend(texts)
    vecs = [np.frombuffer(hashlib.sha256(t.encode()).digest(), dtype=np.uint8).astype(np.float32) for t in texts]
    return np.array(vecs) / np.linalg.norm(vecs, axis=1, keepdims=True)


calls: list[str] = []


def test_chunk_by_heading_with_title_prefix():
    parts = kb.chunk(NOTE.replace("\n", "\r\n"))
    assert [h for h, _ in parts] == ["", "IPC protocol", "Crash rules"]
    assert parts[0][1] == "IPC protocol\nintro line"
    assert parts[2][1].startswith("IPC protocol > Crash rules\n## Crash rules")
    assert "tags:" not in "".join(t for _, t in parts)


def test_incremental_index_detects_change_and_deletion(tmp_path: Path):
    vault = tmp_path / "Claude-KB"
    (vault / "sub").mkdir(parents=True)
    (vault / "a.md").write_text(NOTE, encoding="utf-8")
    (vault / "sub" / "b.md").write_text("# B\nbody", encoding="utf-8")
    con = kb.connect(tmp_path / "idx" / "kb.sqlite")

    assert kb.index(vault, con, fake_embed) == (2, 0)
    calls.clear()
    assert kb.index(vault, con, fake_embed) == (0, 0)
    assert calls == []  # unchanged notes are not re-embedded

    (vault / "sub" / "b.md").write_text("# B\nchanged body", encoding="utf-8")
    assert kb.index(vault, con, fake_embed) == (1, 0)
    assert all("B" in c for c in calls)

    (vault / "a.md").unlink()
    assert kb.index(vault, con, fake_embed) == (0, 1)
    paths = {p for (p,) in con.execute("SELECT DISTINCT path FROM chunks")}
    assert paths == {"sub/b.md"}
    assert kb.search(con, fake_embed, "anything", k=5)[0][1] == "sub/b.md"


def test_real_model_ranks_relevant_note_first(tmp_path: Path):
    if not (kb.HOME / ".index" / "models").exists():
        pytest.skip("embedding model not downloaded yet (run `uv run kb index` once)")
    vault = tmp_path / "Claude-KB"
    vault.mkdir()
    (vault / "ipc.md").write_text(NOTE, encoding="utf-8")
    (vault / "fonts.md").write_text("# Fonts\nInter and JetBrains Mono, OFL licence.", encoding="utf-8")
    con = kb.connect(tmp_path / "kb.sqlite")
    embed = kb.Embedder("BAAI/bge-small-en-v1.5")
    kb.index(vault, con, embed)
    assert kb.search(con, embed, "what happens when unity stops sending heartbeats", k=1)[0][1] == "ipc.md"
