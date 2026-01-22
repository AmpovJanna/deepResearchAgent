from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any

import requests
from dotenv import load_dotenv


@dataclass(frozen=True)
class WebResult:
    title: str
    url: str
    snippet: str


# ---------------------------
# Tavily (real web search)
# ---------------------------

def _tavily_search(query: str, *, max_results: int) -> list[WebResult]:
    """Search the web via Tavily.

    Reads the API key from `.env` (TAVILY_API_KEY) or process environment.
    """

    load_dotenv(override=False)
    api_key = os.getenv("TAVILY_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("Missing TAVILY_API_KEY (set it in .env)")

    # Tavily Search API
    # Docs: https://docs.tavily.com/
    url = "https://api.tavily.com/search"
    payload: dict[str, Any] = {
        "api_key": api_key,
        "query": query,
        "max_results": max_results,
        # Keep it lightweight; we only need short snippets for the demo.
        "include_answer": False,
        "include_raw_content": False,
        "search_depth": "basic",
    }

    resp = requests.post(url, json=payload, timeout=30)
    resp.raise_for_status()
    data = resp.json()

    results: list[WebResult] = []
    for r in data.get("results", [])[:max_results]:
        results.append(
            WebResult(
                title=(r.get("title") or "").strip() or "(untitled)",
                url=(r.get("url") or "").strip(),
                snippet=(r.get("content") or "").strip(),
            )
        )

    return results


# ---------------------------
# Mock fallback (offline)
# ---------------------------

def _mock_search(query: str, *, max_results: int) -> list[WebResult]:
    """Fallback deterministic results (no network calls)."""

    catalog: list[WebResult] = [
        WebResult(
            title="E-commerce packaging sustainability trends for 2025",
            url="https://example.com/insights/ecommerce-packaging-2025",
            snippet=(
                "Brands are shifting to right-sized packaging, paper-based mailers, and recycled-content corrugate. "
                "Policy pressure and EPR fees are accelerating design-for-recyclability and material reduction."
            ),
        ),
        WebResult(
            title="Designing for recyclability: guidance for packaging formats",
            url="https://example.com/guidance/design-for-recyclability",
            snippet=(
                "Guidance emphasizes mono-material structures, minimizing problematic additives, and clear consumer labeling. "
                "For e-commerce, durability requirements must be balanced with material reduction."
            ),
        ),
        WebResult(
            title="Packaging EPR and labeling rules affecting 2025 roadmaps",
            url="https://example.com/policy/epr-labeling-2025",
            snippet=(
                "Extended Producer Responsibility schemes and harmonized labeling are influencing packaging choices. "
                "Companies are modeling fee impacts and moving toward widely recyclable materials."
            ),
        ),
        WebResult(
            title="Compostable vs recyclable mailers: what changes in 2025?",
            url="https://example.com/analysis/compostable-vs-recyclable-mailers",
            snippet=(
                "Some brands trial compostable flexible packaging, but access to composting infrastructure remains uneven. "
                "Recyclable polyethylene films and paper alternatives are competing approaches."
            ),
        ),
        WebResult(
            title="Reusable packaging pilots in e-commerce: operational lessons",
            url="https://example.com/case-studies/reusable-packaging-ecommerce",
            snippet=(
                "Return logistics, cleaning, and loss rates drive economics. Hybrid approaches focus on reusable totes "
                "for closed-loop B2B and durable mailers for subscription models."
            ),
        ),
    ]

    return catalog[:max_results]


def search_web(query: str, *, max_results: int = 5) -> list[WebResult]:
    """Web search tool.

    - Uses Tavily if `TAVILY_API_KEY` is available via `.env` / env var.
    - Falls back to deterministic mock results if the key is missing.
    """

    try:
        return _tavily_search(query, max_results=max_results)
    except Exception:
        # Keep the demo usable even without credentials.
        return _mock_search(query, max_results=max_results)
