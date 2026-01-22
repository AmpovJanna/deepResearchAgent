from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from dotenv import load_dotenv
from openai import OpenAI

from .thread import Thread
from .tools.file_retrieval import DocHit, load_documents, search_local_documents
from .tools.summarize import summarize_text
from .tools.web_search import WebResult, search_web


@dataclass(frozen=True)
class Source:
    source_id: str
    kind: str  # "web" | "local"
    title: str
    locator: str  # url or file path


@dataclass
class AgentConfig:
    docs_folder: str = "research_docs"
    max_web_results: int = 5
    max_local_hits: int = 5
    max_words_per_summary: int = 60
    # When False, suppress any debug plan/evidence output and only stream the final answer.
    debug: bool = False


class DeepResearchAgent:
    """Local deep research agent that produces cited syntheses."""

    name: str = "Deep Research Agent"

    instructions: str = (
        "You research and synthesize information using both web and file sources. "
        "Answer with a clean summary and a list of resources as links. "
        "Do not expose planning, retrieval traces, or extracted evidence."
    )

    def __init__(self, config: AgentConfig | None = None):
        load_dotenv()
        self.config = config or AgentConfig()
        self._docs_cache: dict[str, str] | None = None
        
        # Initialize OpenAI client (compatible with DeepSeek)
        api_key = os.getenv("OPENAI_API_KEY")
        base_url = os.getenv("OPENAI_BASE_URL", "https://api.deepseek.com")
        self.model_name = os.getenv("OPENAI_MODEL_NAME", "deepseek-chat")
        
        if not api_key:
            print("Warning: OPENAI_API_KEY not found in environment.")
            self.client = None
        else:
            self.client = OpenAI(api_key=api_key, base_url=base_url)

    def run(self, thread: Thread, selected_files: list[str] | None = None) -> Iterable[str]:
        query = thread.latest_user_message()

        # Retrieval + summarization (keep internal; no debug/evidence streamed to client).
        self._plan(query)

        web_results = self._retrieve_web(query)

        # Only search local files when the user explicitly selected them.
        use_local = bool(selected_files)
        local_hits = self._retrieve_local(query, selected_files=selected_files) if use_local else []

        evidence_blocks, sources = self._summarize_evidence(web_results, local_hits)

        answer_stream = self._synthesize(query, evidence_blocks, sources)

        full_answer = ""
        for chunk in answer_stream:
            full_answer += chunk
            yield chunk
        
        thread.add_assistant_message(full_answer)

    def _plan(self, query: str) -> list[str]:
        # Deterministic plan template.
        return [
            "Identify 2025 trend themes (materials, design, operations, policy)",
            "Gather deeper excerpts from local documents (txt/pdf)",
            "Summarize each source into a short, citable snippet",
            "Synthesize trends + tradeoffs specifically for e-commerce packaging",
            "Produce an answer with inline citations and a Sources list",
        ]

    def _retrieve_web(self, query: str) -> list[WebResult]:
        # Limit to max 10 results total (5 web + 5 local is default, but ensure safety)
        limit = min(self.config.max_web_results, 10)
        results = search_web(query, max_results=limit)
        if self.config.debug:
            lines = [f"{i+1}. {r.title} ({r.url})" for i, r in enumerate(results)]
            self._debug("WEB_SEARCH", "\n".join(lines) if lines else "(no results)")
        return results

    def _retrieve_local(self, query: str, selected_files: list[str] | None = None) -> list[DocHit]:
        docs = self._ensure_docs_loaded()
        hits = search_local_documents(query, docs, max_hits=self.config.max_local_hits, selected_files=selected_files)
        if self.config.debug:
            lines = [f"{i+1}. {h.source_id} score={h.score:.2f}" for i, h in enumerate(hits)]
            self._debug("LOCAL_SEARCH", "\n".join(lines) if lines else "(no hits)")
        return hits

    def _ensure_docs_loaded(self) -> dict[str, str]:
        if self._docs_cache is None:
            folder = self.config.docs_folder
            if self.config.debug:
                self._debug("DOCS_LOAD", f"Loading docs from ./{folder}")
            self._docs_cache = load_documents(folder)
            if self.config.debug:
                self._debug("DOCS_LOAD", f"Loaded {len(self._docs_cache)} documents")
        return self._docs_cache

    def _summarize_evidence(
        self, web_results: list[WebResult], local_hits: list[DocHit]
    ) -> tuple[list[str], list[Source]]:
        sources: list[Source] = []
        evidence_blocks: list[str] = []

        # Assign stable citation ids: W1..Wn, L1..Ln
        for i, r in enumerate(web_results, start=1):
            sid = f"W{i}"
            sources.append(Source(source_id=sid, kind="web", title=r.title, locator=r.url))
            s = summarize_text(
                r.snippet,
                self.config.max_words_per_summary,
                client=self.client,
                model_name=self.model_name
            ).text
            evidence_blocks.append(f"[{sid}] {s}")

        for i, h in enumerate(local_hits, start=1):
            sid = f"L{i}"
            sources.append(Source(source_id=sid, kind="local", title=h.source_id, locator=h.source_id))
            s = summarize_text(
                h.excerpt,
                self.config.max_words_per_summary,
                client=self.client,
                model_name=self.model_name
            ).text
            evidence_blocks.append(f"[{sid}] {s}")

        if self.config.debug:
            self._debug("SUMMARIES", "\n".join(evidence_blocks) if evidence_blocks else "(none)")

        return evidence_blocks, sources

    def _synthesize(self, query: str, evidence_blocks: list[str], sources: list[Source]) -> Iterable[str]:
        if not self.client:
            yield "Error: No LLM client available. Please set OPENAI_API_KEY."
            return

        # 1. Create the lookup table
        source_map_for_llm = "\n".join([
            f"ID: {s.source_id} | Title: {s.title} | URL: {s.locator}" 
            for s in sources
        ])
        
        evidence_text = "\n".join(evidence_blocks)

        # 2. Unified System Prompt (Merged and simplified for better following)
        system_prompt = (
            "You are a Senior Research Analyst. Your goal is to synthesize evidence into a "
            "highly readable report. Use ONLY the provided evidence.\n\n"
            "MARKDOWN LINK RULES (CRITICAL):\n"
            "- You MUST cite every finding using a clickable Markdown link.\n"
            "- Link Format: [Short Source Title](URL)\n"
            "- Example: 'The M3 chip is 20% faster [TechRadar](https://techradar.com).'\n"
            "- Use the 'Source Directory' to find the URL for IDs like W1, L1.\n"
            "- Ensure NO space exists between the ] and the ( or the link will break.\n\n"
            "REPORT STRUCTURE:\n"
            "1. EXECUTIVE SUMMARY: A 2-3 sentence high-level overview.\n"
            "2. THEMATIC FINDINGS: Use H3 (###) for each item or trend.\n"
            "3. VERDICT: Start each H3 section with a blockquote (>) 'Verdict'.\n"
            "4. DETAILS: Use bullet points for 'Key Features', 'Pros', and 'Cons'.\n"
            "5. SOURCES: A final list of [Source Title](URL)."
        )

        # 3. User Prompt focusing on the data
        user_prompt = (
            f"Research Topic: {query}\n\n"
            "--- SOURCE DIRECTORY ---\n"
            f"{source_map_for_llm}\n"
            "--- END SOURCE DIRECTORY ---\n\n"
            "--- EVIDENCE ---\n"
            f"{evidence_text}\n\n"
            "Task: Create the report. Convert all IDs (W1, L1, etc.) into the [Title](URL) format. "
            "If the user asked for a specific number (e.g., 'top 5'), provide exactly that many."
        )

        try:
            stream = self.client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.2, # Lowered to 0.2 for even stricter formatting
                stream=True,
            )
            for chunk in stream:
                content = chunk.choices[0].delta.content
                if content:
                    yield content
        except Exception as e:
            yield f"Error during synthesis: {e}"