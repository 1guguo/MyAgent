"""Memory store: manages markdown-based persistent memory."""

import json
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

from server.memory.models import MemoryEntry, MemoryType

BASE_DIR = Path(__file__).resolve().parent.parent.parent
MEMORY_DIR = BASE_DIR / "memory"
INDEX_PATH = MEMORY_DIR / "index.json"


def _parse_frontmatter(text: str) -> dict:
    """Parse a markdown file with YAML-like frontmatter."""
    if not text.startswith("---"):
        return {"content": text.strip(), "frontmatter": {}}
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {"content": text.strip(), "frontmatter": {}}
    fm = {}
    for line in parts[1].strip().split("\n"):
        if ":" not in line:
            continue
        key, _, val = line.partition(":")
        val = val.strip()
        if val.startswith("[") and val.endswith("]"):
            inner = val[1:-1].strip()
            fm[key.strip()] = [v.strip().strip('"').strip("'") for v in inner.split(",") if v.strip()] if inner else []
        else:
            try:
                fm[key.strip()] = float(val)
            except ValueError:
                fm[key.strip()] = val
    fm["content"] = parts[2].strip()
    return fm


def _build_frontmatter(entry: MemoryEntry) -> str:
    """Build frontmatter string from a MemoryEntry."""
    kw = ", ".join(f'"{k}"' for k in entry.keywords)
    lines = [
        "---",
        f"id: {entry.id}",
        f"importance: {entry.importance}",
        f"created_at: {entry.created_at}",
        f"updated_at: {entry.updated_at}",
        f"keywords: [{kw}]",
        "---",
    ]
    return "\n".join(lines)


class MemoryStore:
    """Stores memory entries as markdown files with a JSON index."""

    def __init__(self, memory_dir: Path = MEMORY_DIR):
        self.memory_dir = memory_dir
        self.index_path = memory_dir / "index.json"
        self._index: dict[str, dict] = {}
        self._ensure_dirs()

    def _ensure_dirs(self):
        for t in ["user", "feedback", "skills", "project", "reflection"]:
            (self.memory_dir / t).mkdir(parents=True, exist_ok=True)

    def load(self):
        """Load index from disk, rebuilding from files if missing."""
        if self.index_path.exists():
            try:
                with open(self.index_path, "r", encoding="utf-8") as f:
                    self._index = json.load(f)
                return
            except (json.JSONDecodeError, IOError):
                pass
        # Rebuild index from markdown files
        self._rebuild_index()

    def _rebuild_index(self):
        """Scan all memory directories and rebuild the index."""
        self._index = {}
        for t in ["user", "feedback", "skills", "project", "reflection"]:
            dirpath = self.memory_dir / t
            if not dirpath.exists():
                continue
            for md_file in dirpath.glob("*.md"):
                parsed = self._read_md_file(md_file)
                if parsed and "id" in parsed:
                    self._index[parsed["id"]] = parsed

    def _read_md_file(self, filepath: Path) -> Optional[dict]:
        """Read and parse a single markdown file."""
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                text = f.read()
            parsed = _parse_frontmatter(text)
            fm = parsed.get("frontmatter", {})
            if "id" not in fm:
                return None
            return {
                "id": fm["id"],
                "type": filepath.parent.name,
                "title": fm.get("title", filepath.stem),
                "content": parsed.get("content", ""),
                "importance": float(fm.get("importance", 0.5)),
                "created_at": str(fm.get("created_at", "")),
                "updated_at": str(fm.get("updated_at", "")),
                "keywords": fm.get("keywords", []),
            }
        except Exception:
            return None

    def save(self):
        """Persist index to disk."""
        with open(self.index_path, "w", encoding="utf-8") as f:
            json.dump(self._index, f, ensure_ascii=False, indent=2)

    def add(self, entry: MemoryEntry) -> str:
        """Write a memory entry to disk and update index."""
        filepath = self._filepath(entry)
        frontmatter = _build_frontmatter(entry)
        # Include title in frontmatter
        frontmatter = frontmatter.replace(
            f"id: {entry.id}",
            f"id: {entry.id}\ntitle: {entry.title}"
        )
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(frontmatter)
            f.write("\n\n")
            f.write(entry.content)
        self._index[entry.id] = entry.model_dump()
        self.save()
        return entry.id

    def search(self, query: str, mem_type: Optional[MemoryType] = None,
               top_k: int = 5, min_importance: float = 0.0) -> list[MemoryEntry]:
        """Keyword search across memories."""
        query_words = set(query.lower().split())
        scored = []
        for eid, data in self._index.items():
            if mem_type and data["type"] != mem_type:
                continue
            if data["importance"] < min_importance:
                continue
            score = self._score_entry(data, query_words)
            if score > 0:
                scored.append((score, MemoryEntry(**data)))
        scored.sort(key=lambda x: (-x[0], -x[1].importance))
        return [entry for _, entry in scored[:top_k]]

    def delete(self, entry_id: str) -> bool:
        """Delete a memory entry by ID."""
        data = self._index.get(entry_id)
        if not data:
            return False
        entry = MemoryEntry(**data)
        filepath = self._filepath(entry)
        if filepath.exists():
            filepath.unlink()
        del self._index[entry_id]
        self.save()
        return True

    def get(self, entry_id: str) -> Optional[MemoryEntry]:
        """Retrieve a single entry by ID."""
        data = self._index.get(entry_id)
        return MemoryEntry(**data) if data else None

    def list_all(self, mem_type: Optional[MemoryType] = None) -> list[MemoryEntry]:
        """List all entries, optionally filtered by type."""
        entries = []
        for data in self._index.values():
            if mem_type and data["type"] != mem_type:
                continue
            entries.append(MemoryEntry(**data))
        return sorted(entries, key=lambda e: e.importance, reverse=True)

    def consolidate(self) -> dict:
        """Startup maintenance: merge duplicates, prune stale entries."""
        merged = 0
        pruned = 0

        # Prune: remove low-importance entries older than 30 days
        cutoff = datetime.now() - timedelta(days=30)
        for eid in list(self._index.keys()):
            data = self._index[eid]
            try:
                created = datetime.fromisoformat(data["created_at"])
                if created < cutoff and data["importance"] < 0.2:
                    entry = MemoryEntry(**data)
                    filepath = self._filepath(entry)
                    if filepath.exists():
                        filepath.unlink()
                    del self._index[eid]
                    pruned += 1
            except (ValueError, KeyError):
                pass

        # Merge: find entries with same type and identical title
        seen: dict[tuple, str] = {}
        for eid in list(self._index.keys()):
            data = self._index[eid]
            key = (data["type"], data["title"].lower().strip())
            if key in seen:
                existing_id = seen[key]
                existing = self._index[existing_id]
                if data["importance"] > existing["importance"]:
                    # Replace with higher importance version
                    entry_old = MemoryEntry(**existing)
                    filepath_old = self._filepath(entry_old)
                    if filepath_old.exists():
                        filepath_old.unlink()
                    self._index[existing_id] = data
                # Delete the lower-importance one
                entry_dup = MemoryEntry(**data)
                filepath_dup = self._filepath(entry_dup)
                if filepath_dup.exists():
                    filepath_dup.unlink()
                del self._index[eid]
                merged += 1
            else:
                seen[key] = eid

        self.save()
        return {"merged": merged, "pruned": pruned}

    def _filepath(self, entry: MemoryEntry) -> Path:
        return self.memory_dir / entry.type / f"{entry.id}.md"

    def _score_entry(self, data: dict, query_words: set) -> float:
        """Score an entry against query words."""
        title = data.get("title", "").lower()
        keywords = " ".join(data.get("keywords", [])).lower()
        content = data.get("content", "").lower()
        text_fields = f"{title} {keywords}"
        score = 0
        for w in query_words:
            if w in text_fields:
                score += 3
            if w in content:
                score += 1
        return score

    @staticmethod
    def generate_id() -> str:
        ts = int(datetime.now().timestamp())
        uid = uuid.uuid4().hex[:6]
        return f"mem_{ts}_{uid}"
