"use client";

import { useEffect, useRef, useState } from "react";
import { MessageSquare, Mic, MicOff, Send, Sparkles, Volume2, VolumeX, X } from "lucide-react";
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

type VoiceLang = "en-IN" | "hi-IN";

interface SpeechRecognitionAlternativeLike {
  transcript: string;
}

interface SpeechRecognitionResultLike {
  0: SpeechRecognitionAlternativeLike;
  isFinal: boolean;
}

interface SpeechRecognitionEventLike {
  results: ArrayLike<SpeechRecognitionResultLike>;
}

interface SpeechRecognitionErrorEventLike {
  error: string;
}

interface SpeechRecognitionInstance {
  lang: string;
  interimResults: boolean;
  maxAlternatives: number;
  onresult: ((event: SpeechRecognitionEventLike) => void) | null;
  onerror: ((event: SpeechRecognitionErrorEventLike) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
}

type SpeechRecognitionCtor = new () => SpeechRecognitionInstance;

function getSpeechRecognitionCtor(): SpeechRecognitionCtor | null {
  if (typeof window === "undefined") return null;
  const win = window as unknown as {
    SpeechRecognition?: SpeechRecognitionCtor;
    webkitSpeechRecognition?: SpeechRecognitionCtor;
  };
  return win.SpeechRecognition || win.webkitSpeechRecognition || null;
}

function mapSpeechError(code: string): string {
  if (code === "not-allowed" || code === "service-not-allowed") {
    return "Microphone access is blocked. Allow it in your browser settings.";
  }
  if (code === "no-speech") {
    return "I didn't catch that. Please try again.";
  }
  if (code === "network") {
    return "Network error during voice recognition. Please check your connection and try again.";
  }
  return "Voice input failed. Please try again.";
}

function extractSpeechSummary(text: string): string {
  const firstLine = text
    .split("\n")
    .map((line) => line.replace(/^[-*#\s]+/, "").trim())
    .find((line) => line.length > 0);
  const snippet = (firstLine || text).slice(0, 180).trim();
  return snippet;
}

function useVoiceRecognition(onTranscript: (text: string) => void) {
  const [supported, setSupported] = useState(true);
  const [listening, setListening] = useState(false);
  const [lang, setLang] = useState<VoiceLang>("en-IN");
  const [voiceError, setVoiceError] = useState("");
  const recognitionRef = useRef<SpeechRecognitionInstance | null>(null);

  useEffect(() => {
    const id = setTimeout(() => {
      setSupported(Boolean(getSpeechRecognitionCtor()));
    }, 0);
    return () => {
      clearTimeout(id);
      recognitionRef.current?.stop();
    };
  }, []);

  const toggleListening = () => {
    const Ctor = getSpeechRecognitionCtor();
    if (!Ctor) {
      setSupported(false);
      return;
    }
    if (listening) {
      recognitionRef.current?.stop();
      setListening(false);
      return;
    }

    setVoiceError("");
    const recognition = new Ctor();
    recognition.lang = lang;
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;

    recognition.onresult = (event) => {
      const first = event.results?.[0]?.[0]?.transcript?.trim();
      if (first) {
        onTranscript(first);
      } else {
        setVoiceError("I didn't catch that. Please try again.");
      }
    };
    recognition.onerror = (event) => {
      setVoiceError(mapSpeechError(event.error));
      setListening(false);
    };
    recognition.onend = () => {
      setListening(false);
    };

    recognitionRef.current = recognition;
    try {
      recognition.start();
      setListening(true);
    } catch {
      setVoiceError("Could not start microphone. Please try again.");
      setListening(false);
    }
  };

  return {
    supported,
    listening,
    lang,
    setLang,
    voiceError,
    toggleListening,
  };
}

export function SpeakYourTrip() {
  const { supported, listening, lang, setLang, voiceError, toggleListening } =
    useVoiceRecognition((text) => {
      window.dispatchEvent(
        new CustomEvent("safar-voice-transcript", {
          detail: { text, openChat: true },
        })
      );
    });

  const unsupportedTip =
    "Voice input is not supported in this browser. Please use Chrome or Edge.";

  return (
    <div className="rounded-2xl border border-blue-400/30 bg-blue-900/60 p-4 text-white shadow-sm">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
        <div className="min-w-0">
          <h2 className="text-sm font-black uppercase tracking-wide text-orange-300">
            Speak your trip
          </h2>
          <p className="mt-0.5 text-xs text-white">
            Try: Flights from Bhopal to Delhi tomorrow morning
          </p>
          <p className="mt-1 text-[11px] text-blue-100/90">
            Voice is processed by your browser&apos;s speech service.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <select
            aria-label="Voice input language"
            value={lang}
            onChange={(e) => setLang(e.target.value as VoiceLang)}
            disabled={!supported || listening}
            className="rounded-xl border border-blue-300/40 bg-blue-950/70 px-3 py-2 text-xs font-bold text-white focus:outline-none disabled:opacity-50"
          >
            <option value="en-IN">English (India)</option>
            <option value="hi-IN">Hindi</option>
          </select>

          <button
            type="button"
            onClick={toggleListening}
            disabled={!supported}
            title={!supported ? unsupportedTip : "Start voice search"}
            aria-label="Speak your trip"
            className={`flex items-center gap-2 rounded-full px-5 py-2.5 text-xs font-black uppercase tracking-wide shadow-md transition ${
              !supported
                ? "cursor-not-allowed bg-slate-400 text-slate-100"
                : listening
                ? "animate-pulse bg-red-600 text-white"
                : "bg-orange-500 text-white hover:bg-orange-600"
            }`}
          >
            {supported ? (
              <Mic className="h-4 w-4" aria-hidden="true" />
            ) : (
              <MicOff className="h-4 w-4" aria-hidden="true" />
            )}
            <span>{listening ? "Listening..." : "Speak"}</span>
          </button>
        </div>
      </div>
      {voiceError && (
        <p role="alert" className="mt-2 text-xs font-semibold text-amber-200">
          {voiceError}
        </p>
      )}
    </div>
  );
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
  const [wakingUp, setWakingUp] = useState(false);
  const [readAloud, setReadAloud] = useState(false);
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      role: "assistant",
      content:
        "Hello! I am Safar AI. Ask me about flights, trains, buses, hotels, or city guides.",
    },
  ]);

  const { supported, listening, lang, setLang, voiceError, toggleListening } =
    useVoiceRecognition((text) => {
      setInput((prev) => (prev ? `${prev} ${text}` : text));
    });

  useEffect(() => {
    const id = setTimeout(() => {
      try {
        const existing = localStorage.getItem("safar_ai_session_id");
        if (existing) {
          setSessionId(existing);
        } else {
          const created = `web-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
          localStorage.setItem("safar_ai_session_id", created);
          setSessionId(created);
        }
      } catch {
        setSessionId(`web-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`);
      }
    }, 0);
    return () => clearTimeout(id);
  }, []);

  useEffect(() => {
    const handler = (event: Event) => {
      const custom = event as CustomEvent<{ text?: string; openChat?: boolean }>;
      if (custom.detail?.openChat) {
        setOpen(true);
      }
      if (custom.detail?.text) {
        setInput(custom.detail.text);
      }
    };
    window.addEventListener("safar-voice-transcript", handler);
    return () => window.removeEventListener("safar-voice-transcript", handler);
  }, []);

  useEffect(() => {
    if (!readAloud && typeof window !== "undefined" && "speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
  }, [readAloud]);

  const speakReply = (answer: string) => {
    if (!readAloud || typeof window === "undefined" || !("speechSynthesis" in window)) {
      return;
    }
    const summary = extractSpeechSummary(answer);
    if (!summary) return;
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(summary);
    utterance.lang = lang;
    window.speechSynthesis.speak(utterance);
  };

  const handleSend = async (event: React.FormEvent) => {
    event.preventDefault();
    const trimmed = input.trim();
    if (!trimmed || loading || !sessionId) return;

    setMessages((prev) => [...prev, { role: "user", content: trimmed }]);
    setInput("");
    setLoading(true);
    setWakingUp(false);
    try {
      const response = await sendChatMessage(sessionId, trimmed, () =>
        setWakingUp(true)
      );
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: response.answer,
          toolsUsed: response.tools_used,
          results: response.results,
        },
      ]);
      speakReply(response.answer);
    } catch (err) {
      const msg =
        err instanceof Error && err.message.includes("Too many requests")
          ? err.message
          : `Could not connect to the backend. Please check if FastAPI is running.${
              process.env.NODE_ENV === "development" && err instanceof Error
                ? ` (${err.message})`
                : ""
            }`;
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: msg,
        },
      ]);
    } finally {
      setLoading(false);
      setWakingUp(false);
    }
  };

  const unsupportedTip =
    "Voice input is not supported in this browser. Please use Chrome or Edge.";

  return (
    <div className="fixed bottom-5 right-5 z-40">
      {open && (
        <section
          aria-label="Safar AI Assistant"
          className="mb-3 flex h-[520px] w-[340px] flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-2xl sm:w-[390px]"
        >
          <div className="flex items-center justify-between bg-blue-900 px-4 py-3 text-white">
            <div className="flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-orange-400" aria-hidden="true" />
              <div>
                <h2 className="text-sm font-bold">Safar AI Assistant</h2>
                <p className="text-xs text-blue-100">Travel search helper</p>
              </div>
            </div>
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                onClick={() => setReadAloud((prev) => !prev)}
                aria-pressed={readAloud}
                title="Read replies aloud"
                className={`flex items-center gap-1 rounded-lg px-2 py-1 text-[11px] font-semibold transition ${
                  readAloud ? "bg-orange-500 text-white" : "bg-blue-800 text-blue-100"
                }`}
              >
                {readAloud ? (
                  <Volume2 className="h-3.5 w-3.5" aria-hidden="true" />
                ) : (
                  <VolumeX className="h-3.5 w-3.5" aria-hidden="true" />
                )}
                <span>Read aloud</span>
              </button>
              <button
                type="button"
                onClick={() => setOpen(false)}
                aria-label="Close AI chat"
                className="rounded-lg p-1 text-white hover:bg-blue-800"
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </button>
            </div>
          </div>

          <div className="flex items-center justify-between border-b border-slate-100 bg-slate-50 px-3 py-1.5 text-[11px] text-slate-600">
            <span>Voice is processed by your browser&apos;s speech service.</span>
            <select
              aria-label="Voice language"
              value={lang}
              onChange={(e) => setLang(e.target.value as VoiceLang)}
              disabled={!supported || listening}
              className="rounded border border-slate-300 bg-white px-1.5 py-0.5 text-[11px] font-semibold text-slate-700"
            >
              <option value="en-IN">English (India)</option>
              <option value="hi-IN">Hindi</option>
            </select>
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
                {wakingUp
                  ? "Waking up the server, this can take up to a minute..."
                  : "Searching options..."}
              </div>
            )}
          </div>

          {listening && (
            <div className="border-t border-red-100 bg-red-50 px-3 py-1 text-xs font-bold text-red-700">
              Listening...
            </div>
          )}

          {voiceError && (
            <div
              role="alert"
              className="border-t border-amber-100 bg-amber-50 px-3 py-1 text-xs font-semibold text-amber-800"
            >
              {voiceError}
            </div>
          )}

          <form
            onSubmit={handleSend}
            className="flex items-center gap-2 border-t border-slate-200 bg-white p-3"
          >
            <button
              type="button"
              onClick={toggleListening}
              disabled={!supported}
              title={!supported ? unsupportedTip : listening ? "Stop listening" : "Voice input"}
              aria-label={listening ? "Stop voice input" : "Start voice input"}
              className={`flex items-center justify-center rounded-xl p-2 transition ${
                !supported
                  ? "cursor-not-allowed bg-slate-200 text-slate-400"
                  : listening
                  ? "animate-pulse bg-red-600 text-white"
                  : "bg-slate-100 text-slate-700 hover:bg-slate-200"
              }`}
            >
              {supported ? (
                <Mic className="h-4 w-4" aria-hidden="true" />
              ) : (
                <MicOff className="h-4 w-4" aria-hidden="true" />
              )}
            </button>

            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Flights from Bhopal to Delhi tomorrow..."
              aria-label="Ask Safar AI"
              className="flex-1 rounded-xl border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-blue-800 focus:outline-none"
            />
            <button
              type="submit"
              disabled={loading}
              aria-label="Send message"
              className="flex items-center justify-center rounded-xl bg-orange-500 px-3.5 py-2 text-sm font-bold text-white transition hover:bg-orange-600 disabled:opacity-50"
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
