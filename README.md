# Deep Research Agent

A local, pure-Python “Deep Research Agent” that researches a complex query by:

- planning what to look for
- searching the web via **Tavily** (with a fallback to mock results if no API key is configured)
- retrieving evidence from a local **`./research_docs/`** corpus (**.txt + .pdf**)
- summarizing snippets with a custom **`summarize_text(text, max_words)`** function
- synthesizing an answer with **inline citations** and a sources list
- printing a **debug trace** of the agent’s steps

## Project layout

- [`deep_research_agent/agent.py`](deep_research_agent/agent.py) — orchestration: plan → retrieve → summarize → synthesize
- [`deep_research_agent/tools/web_search.py`](deep_research_agent/tools/web_search.py) — `search_web(query)` via Tavily (fallback to mock if no key)
- [`deep_research_agent/tools/file_retrieval.py`](deep_research_agent/tools/file_retrieval.py) — local corpus search + PDF extraction
- [`deep_research_agent/tools/summarize.py`](deep_research_agent/tools/summarize.py) — `summarize_text(text, max_words)`
- [`deep_research_agent/thread.py`](deep_research_agent/thread.py) — minimal “Thread” abstraction
- [`deep_research_agent/demo.py`](deep_research_agent/demo.py) — runnable demo for the 2025 sustainable packaging query
- [`research_docs/`](research_docs/) — local evidence documents (txt+pdf)

## Setup

Create and activate a virtual environment (recommended), then install dependencies.

### Windows (cmd.exe)

```bat
python -m venv .venv
.venv\Scripts\activate
python -m pip install -U pip
pip install -r requirements.txt
```

## Configure API Keys

A starter [`.env`](.env) file is included. You need to configure both Tavily (for web search) and an OpenAI-compatible LLM provider (like DeepSeek) for the report synthesis.

```env
# Tavily API key for real web search
TAVILY_API_KEY=your_tavily_key_here

# OpenAI/DeepSeek API Configuration
OPENAI_API_KEY=your_llm_api_key_here
OPENAI_BASE_URL=https://api.deepseek.com
OPENAI_MODEL_NAME=deepseek-chat
```

## Run the CLI demo

```bat
python -m deep_research_agent.demo
```

## Run the web UI

Install deps:

```bat
pip install -r requirements.txt
```

Start the server:

```bat
python -m deep_research_agent.server
```

Open: `http://127.0.0.1:8000/`

The UI provides:
- a chat box connected to the backend (`/api/chat`)
- a file upload panel (`/api/upload`) that stores files into [`research_docs/`](research_docs/) so they become searchable

You should see:

- a debug plan
- retrieved web results + local doc hits
- short summaries with citations
- a final synthesized answer with a numbered Sources section

## Notes

- Web search uses Tavily when `TAVILY_API_KEY` is set in `.env`; otherwise it falls back to deterministic mock results.
- PDF text extraction uses `pypdf`.
