from __future__ import annotations

from .agent import AgentConfig, DeepResearchAgent
from .thread import Thread


def main() -> None:
    agent = DeepResearchAgent(
        AgentConfig(
            docs_folder="research_docs",
            max_web_results=5,
            max_local_hits=5,
            max_words_per_summary=55,
            debug=True,
        )
    )

    thread = Thread()
    thread.add_user_message(
        "What are the current trends in sustainable packaging for e-commerce in 2025? Please cite your sources."
    )

    answer = agent.run(thread)
    print("\n=== FINAL ANSWER ===\n")
    print(answer)


if __name__ == "__main__":
    main()
