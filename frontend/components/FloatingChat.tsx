"use client";

import { useEffect, useState } from "react";
import { MessageSquare, Send, Sparkles, X } from "lucide-react";
import {
  formatDuration,
  formatLocalTime,
  formatPrice,
  sendChatMessage,
} from "@/lib/api";
import type { ChatResultItem } from "@/lib/types";

interface ChatMessage {
  role: "user" | "assistant";
  content: string;
  toolsUsed?: string[];
  results?: ChatResultItem[];
}

function MiniResultCard({ item }: { item: ChatResultItem }) {
  if (item.mode === "hotels") {
    return (
      <div className="rounded-lg border border-slate-200 bg-slate-50 p-2.5 text-xs">
        <div className="flex items-center justify-between gap-2 font-bold text-slate-800">
          <span className="truncate">{item.name || "Hotel"}</span>
          <span className="shrink-0 text-blue-900">
            {formatPrice(item.price_per_night_inr, "INR")}/night
          </span>
        </div>
        <div className="mt-1 flex items-center justify-between text-slate-600">
          <span>
            {item.area || ""} • {item.stars || 3}★ ({item.rating || "-"})
          </span>
          {item.total_price_inr ? (
            <span>Total: {formatPrice(item.total_price_inr, "INR")}</span>
          ) : null}
        </div>
      </div>
    );
  }

  const title =
    item.mode === "flights"
      ? item.airline || "Flight"
      : item.mode === "trains"
      ? `${item.train_name || "Train"} (${item.train_no || ""})`
      : `${item.operator || "Bus"} (${item.bus_type || ""})`;

  const price =
    item.mode === "flights"
      ? formatPrice(item.price, item.currency || "USD")
      : formatPrice(item.price_inr, "INR");

  return (
    <div className="rounded-lg border border-slate-200 bg-slate-50 p-2.5 text-xs">
      <div className="flex items-center justify-between gap-2 font-bold text-slate-800">
        <span className="truncate">{title}</span>
        <span className="shrink-0 text-blue-900">{price}</span>
      </div>
      <div className="mt-1 flex items-center justify-between text-slate-600">
        <span>
          {formatLocalTime(item.departs)} → {formatLocalTime(item.arrives)}
        </span>
        <span>{formatDuration(item.duration)}</span>
      </div>
      {item.book_url && (
        <a
          href={item.book_url}
          target="_blank"
          rel="noopener noreferrer"
          className="mt-1.5 inline-block font-bold text-orange-600 hover:underline"
        >
          {item.mode === "trains" ? "Book on IRCTC ↗" : "Book on redBus ↗"}
        </a>
      )}
    </div>
  );
}

export function FloatingChat() {
  const [open, setOpen] = useState(false);
  const [sessionId, setSessionId] = useState("");
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      role: "assistant",
      content:
        "Namaste! Main Safar AI hoon. Flight, train, bus ya city guide ke baare me poochho.",
    },
  ]);

  useEffect(() => {
    const existing = localStorage.getItem("safar_ai_session_id");
    if (existing) {
      setSessionId(existing);
    } else {
      const created = `web-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
      localStorage.setItem("safar_ai_session_id", created);
      setSessionId(created);
    }
  }, []);

  const handleSend = async (event: React.FormEvent) => {
    event.preventDefault();
    const trimmed = input.trim();
    if (!trimmed || loading || !sessionId) return;

    setMessages((prev) => [...prev, { role: "user", content: trimmed }]);
    setInput("");
    setLoading(true);
    try {
      const response = await sendChatMessage(sessionId, trimmed);
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: response.answer,
          toolsUsed: response.tools_used,
          results: response.results,
        },
      ]);
    } catch (err) {
      const detail =
        process.env.NODE_ENV === "development" && err instanceof Error
          ? ` (${err.message})`
          : "";
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: `Backend se connect nahi ho pa raha. Check karo ki FastAPI chal raha hai.${detail}`,
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed bottom-5 right-5 z-40">
      {open && (
        <section
          aria-label="Safar AI Assistant"
          className="mb-3 flex h-[480px] w-[340px] flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-2xl sm:w-[380px]"
        >
          <div className="flex items-center justify-between bg-blue-900 px-4 py-3 text-white">
            <div className="flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-orange-400" aria-hidden="true" />
              <div>
                <h2 className="text-sm font-bold">Safar AI Assistant</h2>
                <p className="text-xs text-blue-100">Hinglish travel helper</p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => setOpen(false)}
              aria-label="Close AI chat"
              className="rounded-lg p-1 text-white hover:bg-blue-800"
            >
              <X className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>

          <div className="flex-1 space-y-3 overflow-y-auto p-3">
            {messages.map((msg, idx) => (
              <div
                key={idx}
                className={`flex flex-col ${
                  msg.role === "user" ? "items-end" : "items-start"
                }`}
              >
                <div
                  className={`max-w-[85%] rounded-2xl px-3.5 py-2 text-sm whitespace-pre-wrap ${
                    msg.role === "user"
                      ? "bg-blue-900 text-white"
                      : "bg-slate-100 text-slate-800"
                  }`}
                >
                  {msg.content}
                </div>

                {msg.results && msg.results.length > 0 && (
                  <div className="mt-2 w-[85%] space-y-1.5">
                    {msg.results.slice(0, 4).map((item, rIdx) => (
                      <MiniResultCard key={rIdx} item={item} />
                    ))}
                  </div>
                )}

                {msg.toolsUsed && msg.toolsUsed.length > 0 && (
                  <span className="mt-1 text-[11px] text-slate-400">
                    Tools used: {Array.from(new Set(msg.toolsUsed)).join(", ")}
                  </span>
                )}
              </div>
            ))}
            {loading && (
              <div className="text-xs text-slate-500">
                Safar AI soch raha hai...
              </div>
            )}
          </div>

          <form
            onSubmit={handleSend}
            className="flex gap-2 border-t border-slate-200 bg-white p-3"
          >
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Kal Bhopal se Delhi flight..."
              aria-label="Ask Safar AI"
              className="flex-1 rounded-xl border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-blue-800 focus:outline-none"
            />
            <button
              type="submit"
              disabled={loading}
              aria-label="Send message"
              className="flex items-center justify-center rounded-xl bg-orange-500 px-4 py-2 text-sm font-bold text-white transition hover:bg-orange-600 disabled:opacity-50"
            >
              <Send className="h-4 w-4" aria-hidden="true" />
            </button>
          </form>
        </section>
      )}

      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        aria-label="Toggle Safar AI Assistant"
        className="flex items-center gap-2 rounded-full bg-blue-900 px-5 py-3 text-sm font-bold text-white shadow-lg transition hover:bg-blue-800"
      >
        <MessageSquare className="h-4 w-4 text-orange-400" aria-hidden="true" />
        <span>AI Assistant</span>
      </button>
    </div>
  );
}
