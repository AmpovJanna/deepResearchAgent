from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader


@dataclass(frozen=True)
class DocHit:
    source_id: str  # filename
    path: str
    score: float
    excerpt: str


def _read_txt(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def _read_pdf(path: Path) -> str:
    reader = PdfReader(str(path))
    parts: list[str] = []
    for page in reader.pages:
        text = page.extract_text() or ""
        parts.append(text)
    return "\n".join(parts)


def load_documents(folder: str) -> dict[str, str]:
    """Load .txt and .pdf docs from folder into memory.

    Returns mapping: source_id (filename) -> full text.
    """

    base = Path(folder)
    if not base.exists() or not base.is_dir():
        raise FileNotFoundError(f"Docs folder not found: {folder}")

    docs: dict[str, str] = {}

    for p in sorted(base.rglob("*")):
        if not p.is_file():
            continue

        print(f"Loading {p.name}...")
        if p.suffix.lower() == ".txt":
            docs[p.name] = _read_txt(p)
        elif p.suffix.lower() == ".pdf":
            docs[p.name] = _read_pdf(p)

    return docs


def _normalize(text: str) -> list[str]:
    # Tokenize to words; keep it very simple.
    return re.findall(r"[a-z0-9]+", text.lower())


def search_local_documents(query: str, docs: dict[str, str], *, max_hits: int = 5, selected_files: list[str] | None = None) -> list[DocHit]:
    """Very simple keyword-overlap retrieval against loaded documents."""

    q_terms = set(_normalize(query))
    if not q_terms:
        return []

    hits: list[DocHit] = []

    for source_id, full_text in docs.items():
        if selected_files is not None and source_id not in selected_files:
            continue

        terms = _normalize(full_text)
        if not terms:
            continue

        term_set = set(terms)
        overlap = q_terms.intersection(term_set)
        if not overlap:
            continue

        # Score: overlap fraction of query terms.
        score = len(overlap) / max(1, len(q_terms))

        excerpt = _best_excerpt(full_text, overlap)
        hits.append(
            DocHit(
                source_id=source_id,
                path=os.fspath(source_id),
                score=score,
                excerpt=excerpt,
            )
        )

    hits.sort(key=lambda h: h.score, reverse=True)
    return hits[:max_hits]


def _best_excerpt(text: str, overlap_terms: set[str], *, window_chars: int = 600) -> str:
    cleaned = re.sub(r"\s+", " ", text).strip()
    if not cleaned:
        return ""

    lower = cleaned.lower()

    # Find earliest occurrence of any overlap term.
    idxs = [lower.find(t) for t in overlap_terms if lower.find(t) != -1]
    if not idxs:
        return cleaned[:window_chars]

    start = max(0, min(idxs) - 120)
    end = min(len(cleaned), start + window_chars)
    return cleaned[start:end].strip()
