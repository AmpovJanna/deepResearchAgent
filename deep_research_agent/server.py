from __future__ import annotations

import os
import traceback
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, request, jsonify, send_from_directory, Response

from .agent import AgentConfig, DeepResearchAgent
from .thread import Thread


def create_app() -> Flask:
    load_dotenv(override=False)

    # Serve the Next.js build ("next-frontend/out") at "/".
    # This avoids 404s on GET / when running the Flask backend standalone.
    project_root = Path(__file__).resolve().parents[1]
    next_out_dir = project_root / "next-frontend" / "out"

    static_folder = str(next_out_dir) if next_out_dir.exists() else "ui"
    static_url_path = ""  # mount static at root so / serves index.html

    app = Flask(__name__, static_folder=static_folder, static_url_path=static_url_path)

    agent = DeepResearchAgent(
        AgentConfig(
            docs_folder="research_docs",
            max_web_results=5,
            max_local_hits=5,
            max_words_per_summary=55,
            debug=False,
        )
    )

    @app.route("/")
    def index():
        # If Next.js export exists, serve it; otherwise fall back to legacy UI.
        if next_out_dir.exists():
            return send_from_directory(next_out_dir, "index.html")
        return send_from_directory(app.static_folder, "index.html")

    @app.route("/static/<path:path>")
    def serve_static(path):
        return send_from_directory(app.static_folder, path)

    @app.route("/api/chat", methods=["POST"])
    def chat():
        payload = request.get_json(silent=True) or {}
        message = (payload.get("message") or "").strip()
        selected_files = payload.get("selected_files")

        if not message:
            return jsonify({"answer": "Please enter a question."})

        thread = Thread()
        thread.add_user_message(message)

        def generate():
            try:
                for chunk in agent.run(thread, selected_files=selected_files):
                    # Ensure we only yield strings to the WSGI server.
                    yield str(chunk)
            except Exception as e:
                # If streaming has already started we can't return JSON.
                # Emit an error sentinel so the frontend can show something useful,
                # and keep a full traceback in server logs.
                tb = traceback.format_exc()
                print(tb)
                yield f"\n\n[ERROR] {type(e).__name__}: {e}\n"

        return Response(generate(), mimetype="text/plain")

    @app.route("/api/upload", methods=["POST"])
    def upload():
        if "file" not in request.files:
            return jsonify({"error": "No file part"}), 400

        file = request.files["file"]
        if file.filename == "":
            return jsonify({"error": "No selected file"}), 400

        docs_dir = Path("research_docs")
        docs_dir.mkdir(parents=True, exist_ok=True)

        filename = Path(file.filename or "upload").name
        dest = docs_dir / filename

        file.save(dest)

        # Invalidate doc cache so newly uploaded files are searchable.
        agent._docs_cache = None  # noqa: SLF001 (demo simplicity)

        return jsonify({"stored_as": str(dest).replace("\\", "/"), "bytes": dest.stat().st_size})

    @app.route("/api/files", methods=["GET"])
    def list_files():
        docs_dir = Path("research_docs")
        if not docs_dir.exists():
            return jsonify({"files": []})

        files = []
        for p in sorted(docs_dir.rglob("*")):
            if p.is_file() and p.suffix.lower() in (".txt", ".pdf"):
                files.append(p.name)

        return jsonify({"files": files})

    @app.route("/api/health", methods=["GET"])
    def health():
        # Helps quickly diagnose 500s behind Next rewrites/proxies.
        return jsonify({"ok": True})

    return app


def main() -> None:
    load_dotenv(override=False)
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "8000"))

    app = create_app()
    app.run(host=host, port=port, debug=False)


if __name__ == "__main__":
    main()
