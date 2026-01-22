# Deep Research Agent - System Architecture

This document explains the internal working of the Deep Research Agent, a system designed to synthesize information from both the live web and local documents into a cited report.

## High-Level Overview

The system operates as a **Retrieval-Augmented Generation (RAG)** pipeline. It takes a user query, gathers evidence from multiple sources (Web + Local), and uses a Large Language Model (LLM) to synthesize a final answer.

### System Data Flow

```mermaid
graph TD
    User[User] -->|Query| UI[Web UI / CLI]
    UI -->|HTTP POST /api/chat| Server[FastAPI Server]
    Server -->|Run| Agent[DeepResearchAgent]
    
    subgraph "Phase 1: Information Gathering"
        Agent -->|Search| WebTool[Web Search Tool]
        WebTool -->|API Call| Tavily[Tavily API]
        Tavily -->|Results| WebTool
        
        Agent -->|Search| FileTool[File Retrieval Tool]
        FileTool -->|Read| LocalDocs[./research_docs/]
        LocalDocs -->|Content| FileTool
    end
    
    subgraph "Phase 2: Processing"
        Agent -->|Raw Text| Summarizer[Summarizer]
        Summarizer -->|Snippets| Agent
    end
    
    subgraph "Phase 3: Synthesis"
        Agent -->|Prompt + Evidence| LLM[OpenAI / DeepSeek API]
        LLM -->|Final Report| Agent
    end
    
    Agent -->|Response| Server
    Server -->|JSON| UI
    UI -->|Render| User
```

## Component Breakdown

### 1. The Core Agent (`deep_research_agent/agent.py`)
This is the "brain" of the application.
-   **Responsibility:** Orchestrates the entire research process.
-   **Workflow:**
    1.  **Plan:** (Currently deterministic) Decides to search web and local files.
    2.  **Retrieve Web:** Calls `tools.web_search` to get live data.
    3.  **Retrieve Local:** Calls `tools.file_retrieval` to find relevant local PDFs/Text files.
    4.  **Summarize:** Extracts relevant snippets from the raw data.
    5.  **Synthesize:** Constructs a prompt containing all evidence and sends it to the LLM (DeepSeek/OpenAI) to generate the final report.

### 2. Tools (`deep_research_agent/tools/`)
Helper modules that perform specific actions.
-   **`web_search.py`**: Connects to the **Tavily API**. If no API key is found, it falls back to "mock" data for testing.
-   **`file_retrieval.py`**: Scans the `research_docs/` folder. It reads `.txt` and `.pdf` files, tokenizes them, and performs a simple keyword search to find relevant excerpts.
-   **`summarize.py`**: A utility to shorten long text blocks into manageable snippets for the LLM context window.

### 3. The Server (`deep_research_agent/server.py`)
The bridge between the frontend and the Python code.
-   **Technology:** FastAPI.
-   **Endpoints:**
    -   `POST /api/chat`: Receives the user's message, runs the Agent, and returns the answer.
    -   `POST /api/upload`: Allows users to upload new documents to `research_docs/`.
    -   `GET /`: Serves the frontend.

### 4. The Frontend (`deep_research_agent/ui/`)
A simple web interface.
-   **`index.html`**: The layout.
-   **`app.js`**: Handles sending messages to the server and rendering the Markdown response.
-   **`styles.css`**: Styling.

### 5. External Services
-   **Tavily API**: Used for "Deep Research" web searching (optimized for LLM agents).
-   **OpenAI/DeepSeek API**: The LLM used to write the final report based on the gathered evidence.

## Directory Structure

-   **`deep_research_agent/`**: Source code.
-   **`research_docs/`**: The "Knowledge Base". Any file put here becomes part of the agent's memory.
-   **`.env`**: Configuration file for API keys.
