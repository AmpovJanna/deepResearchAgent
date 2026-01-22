"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import FileModal from "../components/FileModal";

type Role = "user" | "assistant";

type Message = {
  id: string;
  role: Role;
  content: string;
};

function uid() {
  return `${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

function classNames(...xs: Array<string | false | null | undefined>) {
  return xs.filter(Boolean).join(" ");
}

export default function ChatPage() {
  const [messages, setMessages] = useState<Message[]>([
    {
      id: uid(),
      role: "assistant",
      content: "How can I help you today?",
    },
  ]);
  const [input, setInput] = useState<string>("");
  const [isSending, setIsSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [selectedFiles, setSelectedFiles] = useState<Set<string>>(new Set());
  const [isFileModalOpen, setIsFileModalOpen] = useState(false);

  const abortRef = useRef<AbortController | null>(null);
  const scrollRef = useRef<HTMLDivElement | null>(null);

  const canSend = useMemo(() => input.trim().length > 0 && !isSending, [input, isSending]);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, isSending]);

  async function sendMessage() {
    const text = input.trim();
    if (!text || isSending) return;

    setError(null);
    setIsSending(true);

    const userMsg: Message = { id: uid(), role: "user", content: text };
    const assistantMsgId = uid();
    const assistantMsg: Message = { id: assistantMsgId, role: "assistant", content: "" };

    setMessages((prev) => [...prev, userMsg, assistantMsg]);
    setInput("");

    const ac = new AbortController();
    abortRef.current = ac;

    try {
      // Proxy via Next rewrites() -> Flask backend
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: text, selected_files: Array.from(selectedFiles) }),
        signal: ac.signal,
      });

      if (!res.ok) throw new Error(`HTTP ${res.status}`);

      const contentType = res.headers.get("content-type") || "";

      // If backend is non-streaming JSON: { answer: "..." }
      if (contentType.includes("application/json")) {
        const data = (await res.json()) as { answer?: string };
        const answer = data.answer ?? "(no response)";
        setMessages((prev) => prev.map((m) => (m.id === assistantMsgId ? { ...m, content: answer } : m)));
        return;
      }

      // Streaming plain text (Flask response_class + generator)
      const reader = res.body?.getReader();
      if (!reader) {
        setMessages((prev) => prev.map((m) => (m.id === assistantMsgId ? { ...m, content: "(empty response)" } : m)));
        return;
      }

      const decoder = new TextDecoder();
      let full = "";

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        full += decoder.decode(value, { stream: true });
        setMessages((prev) => prev.map((m) => (m.id === assistantMsgId ? { ...m, content: full } : m)));
      }
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : "Request failed";
      setError(msg);
      setMessages((prev) =>
        prev.map((m) => (m.id === assistantMsgId ? { ...m, content: "Sorry — something went wrong." } : m))
      );
    } finally {
      setIsSending(false);
      abortRef.current = null;
    }
  }

  function stop() {
    abortRef.current?.abort();
  }

  return (
    <div className="h-screen w-full">
      <FileModal
        isOpen={isFileModalOpen}
        onClose={() => setIsFileModalOpen(false)}
        selectedFiles={selectedFiles}
        setSelectedFiles={setSelectedFiles}
      />
      <div className="mx-auto flex h-full max-w-3xl flex-col px-3 sm:px-6">
        {/* Header */}
        <header className="sticky top-0 z-10 border-b border-[var(--border)] bg-[color:var(--bg)]/60 backdrop-blur">
          <div className="flex items-center justify-between py-4">
            <div className="flex items-center gap-3">
              <div className="h-8 w-8 rounded-lg bg-white/10 ring-1 ring-white/10" />
              <div>
                <div className="text-sm font-semibold">Deep Research</div>
                <div className="text-xs text-[color:var(--muted)]">Local agent UI</div>
              </div>
            </div>

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setIsFileModalOpen(true)}
                className="rounded-xl border border-[var(--border)] bg-white/5 px-3 py-2 text-xs text-[color:var(--muted)] hover:bg-white/10"
                title="Select local documents"
              >
                Files ({selectedFiles.size})
              </button>

              <button
                type="button"
                onClick={() => setMessages([{ id: uid(), role: "assistant", content: "How can I help you today?" }])}
                className="rounded-xl border border-[var(--border)] bg-white/5 px-3 py-2 text-xs text-[color:var(--muted)] hover:bg-white/10"
              >
                New chat
              </button>
            </div>
          </div>
        </header>

        {/* Chat thread */}
        <main ref={scrollRef} className="flex-1 overflow-y-auto py-6">
          <div className="space-y-6">
            {messages.map((m) => (
              <div
                key={m.id}
                className={classNames(
                  "flex",
                  m.role === "user" ? "justify-end" : "justify-start"
                )}
              >
                <div
                  className={classNames(
                    "dr-msg max-w-[90%] whitespace-pre-wrap rounded-2xl px-4 py-3 text-sm leading-6 shadow-sm ring-1",
                    m.role === "user"
                      ? "bg-[color:var(--panel)] ring-white/10"
                      : "bg-[color:var(--panel-2)] ring-white/10"
                  )}
                >
                  {m.content || (m.role === "assistant" && isSending ? "" : "")}

                  {/* Spinner on the last assistant message while sending */}
                  {m.role === "assistant" && isSending && m.content.length === 0 ? (
                    <div className="mt-2 flex items-center gap-2 text-xs text-[color:var(--muted)]">
                      <div className="dr-spinner" />
                      <span>Thinking…</span>
                    </div>
                  ) : null}
                </div>
              </div>
            ))}

            {error ? (
              <div className="text-center text-xs text-red-300">{error}</div>
            ) : null}
          </div>
        </main>

        {/* Input */}
        <footer className="sticky bottom-0 border-t border-[var(--border)] bg-[color:var(--bg)]/70 pb-4 pt-4 backdrop-blur">
          <div className="rounded-2xl border border-[var(--border)] bg-white/5 p-3 shadow-[var(--shadow)]">
            <div className="flex items-end gap-2">
              <textarea
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    void sendMessage();
                  }
                }}
                placeholder="Message Deep Research…"
                rows={1}
                className="max-h-40 min-h-[44px] flex-1 resize-none bg-transparent px-2 py-2 text-sm text-[color:var(--text)] outline-none placeholder:text-[color:var(--muted-2)]"
              />

              {isSending ? (
                <button
                  type="button"
                  onClick={stop}
                  className="flex h-11 items-center justify-center rounded-xl bg-red-500/90 px-4 text-sm font-medium text-white hover:bg-red-500"
                >
                  Stop
                </button>
              ) : (
                <button
                  type="button"
                  disabled={!canSend}
                  onClick={() => void sendMessage()}
                  className="flex h-11 items-center justify-center rounded-xl bg-white/90 px-4 text-sm font-medium text-black hover:bg-white disabled:cursor-not-allowed disabled:opacity-40"
                >
                  Send
                </button>
              )}
            </div>

            <div className="mt-2 text-center text-[11px] text-[color:var(--muted-2)]">
              Deep Research can make mistakes. Check important info.
            </div>
          </div>
        </footer>
      </div>
    </div>
  );
}
