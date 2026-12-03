# kb: semantic search over Claude-KB

Local embedding search over `<vault>/Claude-KB/` (the Obsidian notes Claude agents keep about SurgiFlow).
Only that folder is read; the rest of the vault is never touched.

- Embeddings: fastembed (ONNX, CPU), `BAAI/bge-small-en-v1.5`, downloaded once to `.index/models/`.
- Storage: SQLite at `.index/kb.sqlite` (chunk text, note path, heading, content hash, embedding blob). Git-ignored.
- Search: numpy cosine similarity (vectors are normalised, so a dot product). Fine for thousands of chunks.
- Chunking: one chunk per heading section; the note `title` prefixes every chunk.
- Config: `kb.toml` (vault path, KB folder, index dir, model).

## Commands (run in `tools/kb/`)

| Command | What it does |
|---|---|
| `uv sync` | Create `.venv` and install deps (first time) |
| `uv run kb index` | Incremental index: re-embeds only notes whose content hash changed, drops deleted notes |
| `uv run kb search "query" -k 5` | Runs an incremental index first (never stale), then prints the top k chunks |
| `uv run kb watch [--interval 2]` | Polls the folder and re-indexes on change (stdlib only) |
| `uv run pytest -q` | Chunking + incremental-index tests (fake embedder) and one real-model ranking test (skips if model not downloaded) |

Changing `model` in `kb.toml` does not auto-rebuild: move `.index/kb.sqlite` aside and run `kb index`.

## Why this instead of an Obsidian MCP server

- MCP servers for Obsidian that go through the **Local REST API** plugin offer keyword/full-text search, not embeddings,
  so "why not unity personal" will not find a note titled "Unity licence risk" unless the words match.
- **Smart Connections** does embed notes, but its index is usable only inside the Obsidian app, not by agents in a terminal.
- This tool runs headless, needs no running Obsidian, works offline after the first model download, and is scoped to
  `Claude-KB/` so agents cannot read the user's other notes.

## Wrapping it as an MCP server later

The CLI is a thin layer over three functions in `src/kb/__init__.py`: `load_config()`, `index()` and `search()`.
To expose them over MCP:

1. `uv add mcp` (official Python SDK).
2. Add `src/kb/server.py` with `FastMCP("claude-kb")` and a tool `search_kb(query: str, k: int = 5)` that calls
   `index(...)` then `search(...)` and returns `[{score, path, heading, text}]`. Optionally a `reindex` tool.
3. Add a script `kb-mcp = "kb.server:main"` in `pyproject.toml`.
4. Register it with Claude Code: `claude mcp add claude-kb -- uv --directory <repo>/tools/kb run kb-mcp` (stdio).

Keep the server read-only (search and index only); notes are still written with normal file tools.
