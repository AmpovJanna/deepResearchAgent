from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Summary:
    text: str
    word_count: int


def summarize_text(text: str, max_words: int, client: Any = None, model_name: str = "deepseek-chat") -> Summary:
    """Condense text using an LLM if a client is provided, otherwise fallback to truncation."""
    
    cleaned = " ".join(text.split())
    if not cleaned:
        return Summary(text="", word_count=0)

    # Fallback if no client
    if not client:
        words = cleaned.split()
        truncated = " ".join(words[:max_words])
        return Summary(text=truncated, word_count=len(truncated.split()))

    # LLM Summarization
    prompt = (
        f"Summarize the following text into a concise snippet of approximately {max_words} words. "
        "Focus on factual details relevant to a research report. Do not add introductory phrases.\n\n"
        f"Text:\n{cleaned}"
    )

    try:
        response = client.chat.completions.create(
            model=model_name,
            messages=[
                {"role": "system", "content": "You are a helpful research assistant."},
                {"role": "user", "content": prompt},
            ],
            temperature=0.2,
            max_tokens=max_words * 2,
        )
        content = response.choices[0].message.content
        summary_text = content.strip() if content else ""
        return Summary(text=summary_text, word_count=len(summary_text.split()))
    except Exception as e:
        print(f"Summarization error: {e}")
        # Fallback on error
        words = cleaned.split()
        truncated = " ".join(words[:max_words])
        return Summary(text=truncated, word_count=len(truncated.split()))
