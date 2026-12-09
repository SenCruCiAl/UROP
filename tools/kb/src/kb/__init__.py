"""Local semantic search over the Claude-KB Obsidian folder.

fastembed (ONNX, CPU) embeddings + SQLite storage + numpy cosine search. Notes are chunked by heading.
Indexing is incremental: only notes whose content hash changed are re-embedded; deleted notes are dropped.
"""
from __future__ import annotations

import argparse
import hashlib
import re
import sqlite3
import sys
import time
import tomllib
from pathlib import Path

import numpy as np

HOME = Path(__file__).resolve().parents[2]  # tools/kb
BGE_QUERY_PREFIX = "Represent this sentence for searching relevant passages: "

_FRONTMATTER = re.compile(r"\A---\n(.*?)\n---\n?", re.S)
_HEADING = re.compile(r"^(#{1,6})[ \t]+(.+?)[ \t]*#*$", re.M)
_TITLE = re.compile(r"^title:\s*(.+)$", re.M)


def load_config(path: Path = HOME / "kb.toml") -> tuple[Path, Path, str]:
    cfg = tomllib.loads(path.read_text(encoding="utf-8"))
    kb_dir = Path(cfg["vault"]).expanduser() / cfg.get("kb_folder", "Claude-KB")
    if not kb_dir.is_dir():
        sys.exit(f"KB folder not found: {kb_dir} (check {path})")
    db_path = HOME / cfg.get("index_dir", ".index") / "kb.sqlite"
    return kb_dir, db_path, cfg.get("model", "BAAI/bge-small-en-v1.5")


def chunk(text: str) -> list[tuple[str, str]]:
    """Split a markdown note into (heading, chunk_text) by headings.

    Frontmatter is dropped except the title, which prefixes every chunk so each chunk is self-describing.
    """
    text = text.replace("\r\n", "\n")
    title = ""
    m = _FRONTMATTER.match(text)
    if m:
        t = _TITLE.search(m.group(1))
        title = t.group(1).strip().strip("'\"") if t else ""
        text = text[m.end():]
    cuts = [(h.start(), h.group(2)) for h in _HEADING.finditer(text)]
    sections = []
    if not cuts or cuts[0][0] > 0:
        sections.append(("", text[: cuts[0][0] if cuts else len(text)]))
    for i, (start, heading) in enumerate(cuts):
        end = cuts[i + 1][0] if i + 1 < len(cuts) else len(text)
        sections.append((heading, text[start:end]))
    out = []
    for heading, body in sections:
        body = body.strip()
        if body:
            prefix = " > ".join(dict.fromkeys(p for p in (title, heading) if p))  # dedupe when H1 == title
            out.append((heading, f"{prefix}\n{body}" if prefix else body))
    return out


def connect(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db_path)
    con.executescript(
        """
        CREATE TABLE IF NOT EXISTS notes (path TEXT PRIMARY KEY, hash TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS chunks (
            id INTEGER PRIMARY KEY, path TEXT NOT NULL, heading TEXT NOT NULL, text TEXT NOT NULL,
            hash TEXT NOT NULL, embedding BLOB NOT NULL);
        CREATE INDEX IF NOT EXISTS chunks_path ON chunks(path);
        """
    )
    return con


class Embedder:
    """Lazy fastembed wrapper; the model is loaded (and downloaded once) only when something must be embedded."""

    def __init__(self, model: str):
        self.model_name, self._model = model, None

    def __call__(self, texts: list[str]) -> np.ndarray:
        if self._model is None:
            from fastembed import TextEmbedding

            self._model = TextEmbedding(self.model_name, cache_dir=str(HOME / ".index" / "models"))
        vecs = np.array(list(self._model.embed(texts)), dtype=np.float32)
        return vecs / np.linalg.norm(vecs, axis=1, keepdims=True)


def index(kb_dir: Path, con: sqlite3.Connection, embed) -> tuple[int, int]:
    """Incremental index. Returns (notes re-embedded, notes dropped).

    shortcut: changing the model in kb.toml does not trigger a rebuild; delete .index/kb.sqlite by hand when you do.
    """
    files = {p.relative_to(kb_dir).as_posix(): p for p in kb_dir.rglob("*.md")}
    known = dict(con.execute("SELECT path, hash FROM notes"))
    gone = [p for p in known if p not in files]
    for p in gone:
        con.execute("DELETE FROM chunks WHERE path = ?", (p,))
        con.execute("DELETE FROM notes WHERE path = ?", (p,))
    changed = 0
    for rel, path in sorted(files.items()):
        raw = path.read_text(encoding="utf-8", errors="replace")
        h = hashlib.sha256(raw.encode("utf-8")).hexdigest()
        if known.get(rel) == h:
            continue
        parts = chunk(raw)
        vecs = embed([t for _, t in parts]) if parts else []
        con.execute("DELETE FROM chunks WHERE path = ?", (rel,))
        con.executemany(
            "INSERT INTO chunks (path, heading, text, hash, embedding) VALUES (?, ?, ?, ?, ?)",
            [
                (rel, hd, t, hashlib.sha256(t.encode("utf-8")).hexdigest(), np.asarray(v, np.float32).tobytes())
                for (hd, t), v in zip(parts, vecs)
            ],
        )
        con.execute("INSERT OR REPLACE INTO notes (path, hash) VALUES (?, ?)", (rel, h))
        changed += 1
    con.commit()
    return changed, len(gone)


def search(con: sqlite3.Connection, embed, query: str, k: int = 5) -> list[tuple[float, str, str, str]]:
    rows = con.execute("SELECT path, heading, text, embedding FROM chunks").fetchall()
    if not rows:
        return []
    mat = np.frombuffer(b"".join(r[3] for r in rows), dtype=np.float32).reshape(len(rows), -1)
    q = embed([BGE_QUERY_PREFIX + query])[0]
    scores = mat @ q
    top = np.argsort(-scores)[:k]
    return [(float(scores[i]), rows[i][0], rows[i][1], rows[i][2]) for i in top]


def main(argv: list[str] | None = None) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="kb", description="Semantic search over Claude-KB")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("index", help="incremental re-index")
    s = sub.add_parser("search", help="re-index changed notes, then search")
    s.add_argument("query")
    s.add_argument("-k", type=int, default=5)
    w = sub.add_parser("watch", help="poll the KB folder and re-index on change")
    w.add_argument("--interval", type=float, default=2.0)
    args = ap.parse_args(argv)

    kb_dir, db_path, model = load_config()
    con, embed = connect(db_path), Embedder(model)

    if args.cmd == "index":
        changed, dropped = index(kb_dir, con, embed)
        total = con.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
        print(f"re-embedded {changed} note(s), dropped {dropped}; {total} chunks in index")
    elif args.cmd == "search":
        index(kb_dir, con, embed)  # never search a stale index
        for score, path, heading, text in search(con, embed, args.query, args.k):
            snippet = " ".join(text.split("\n", 1)[-1].split())[:160]
            print(f"{score:.3f}  {path}  # {heading or '(top)'}\n       {snippet}")
    else:
        print(f"watching {kb_dir} every {args.interval}s (Ctrl+C to stop)")
        try:
            while True:
                changed, dropped = index(kb_dir, con, embed)
                if changed or dropped:
                    print(f"{time.strftime('%H:%M:%S')} re-embedded {changed}, dropped {dropped}", flush=True)
                time.sleep(args.interval)
        except KeyboardInterrupt:
            pass
