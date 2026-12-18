"use client";

import React, { useState } from "react";
import {
  Bot,
  Brain,
  ChevronDown,
  ChevronUp,
  MessageSquareCode,
  Send,
  ShieldBan,
  ShieldCheck,
  Sparkles,
  User,
} from "lucide-react";
import { useAegis } from "@/context/AegisContext";
import { api, MemoryRecord } from "@/lib/api";

interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  citedMemories?: MemoryRecord[];
  modelUsed?: string;
  tierUsed?: number;
  reflection?: string;
}

const DIAGNOSTIC_PROMPTS = [
  "Why shouldn't I restart Redis?",
  "What failed during last month's checkout-api outage?",
  "Generate safe rollback plan",
];

export default function CopilotPage() {
  const { simulateOutage } = useAegis();
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: "welcome",
      role: "assistant",
      content:
        "I am AEGIS SRE Co-Pilot, grounded in Hindsight Post-Mortem Memory (incident-postmortem-bank). Every diagnostic answer cites retained incidents ([Memory #ID]) so you never repeat a blame-loop trap.",
      citedMemories: [],
    },
  ]);
  const [input, setInput] = useState<string>("");
  const [sending, setSending] = useState<boolean>(false);
  const [expandedMemoryKey, setExpandedMemoryKey] = useState<string | null>(
    null
  );

  const sendMessage = async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed || sending) return;

    const userMsg: ChatMessage = {
      id: `u-${Date.now()}`,
      role: "user",
      content: trimmed,
    };
    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setSending(true);

    try {
      const res = await api.copilotChat(trimmed, simulateOutage);
      const assistantMsg: ChatMessage = {
        id: `a-${Date.now()}`,
        role: "assistant",
        content: res.reply,
        citedMemories: res.cited_memories,
        modelUsed: res.model_used,
        tierUsed: res.tier_used,
        reflection: res.reflection,
      };
      setMessages((prev) => [...prev, assistantMsg]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          id: `err-${Date.now()}`,
          role: "assistant",
          content: `Unable to reach AEGIS backend: ${
            err instanceof Error ? err.message : "Unknown error"
          }`,
        },
      ]);
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="space-y-6 max-w-5xl mx-auto">
      {/* Page Header */}
      <div>
        <div className="inline-flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-indigo-300 bg-indigo-500/15 border border-indigo-400/30 px-3 py-1 rounded-full mb-3">
          <MessageSquareCode className="h-3.5 w-3.5" />
          <span>Memory-Grounded Incident Conversation</span>
        </div>
        <h1 className="font-display text-3xl font-bold tracking-tight text-slate-50">
          Memory-Grounded SRE Co-Pilot
        </h1>
        <p className="text-base text-slate-300 mt-1.5">
          Ask incident questions and inspect cited Hindsight post-mortem memories before executing any production command.
        </p>
      </div>

      {/* 1-Click Diagnostic Prompts */}
      <div className="enterprise-card p-5 flex flex-wrap items-center gap-3">
        <span className="text-xs font-bold uppercase tracking-wider text-slate-400 mr-1 inline-flex items-center gap-1.5">
          <Sparkles className="h-4 w-4 text-cyan-300" />
          1-Click Diagnostics:
        </span>
        {DIAGNOSTIC_PROMPTS.map((prompt) => (
          <button
            key={prompt}
            onClick={() => sendMessage(prompt)}
            disabled={sending}
            className="px-4 py-2 rounded-full text-sm font-semibold bg-white/5 hover:bg-indigo-500/20 text-slate-200 hover:text-indigo-200 border border-white/10 hover:border-indigo-400/40 transition-all disabled:opacity-50"
          >
            {prompt}
          </button>
        ))}
      </div>

      {/* Conversation Thread */}
      <div className="enterprise-card flex flex-col min-h-[520px]">
        <div className="flex-1 p-6 space-y-6 overflow-y-auto max-h-[640px]">
          {messages.map((msg) => {
            const isUser = msg.role === "user";
            return (
              <div
                key={msg.id}
                className={`flex gap-3.5 ${
                  isUser ? "justify-end" : "justify-start"
                }`}
              >
                {!isUser && (
                  <div className="h-9 w-9 rounded-xl bg-cyan-500/15 border border-cyan-400/30 text-cyan-300 flex items-center justify-center shrink-0 mt-1">
                    <Bot className="h-5 w-5" />
                  </div>
                )}

                <div
                  className={`max-w-[82%] rounded-2xl p-5 space-y-3.5 ${
                    isUser
                      ? "bg-gradient-to-br from-indigo-500 to-indigo-600 text-white shadow-[0_8px_24px_rgba(99,102,241,0.35)] border border-indigo-400/40"
                      : "bg-black/35 border border-white/10 text-slate-200"
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-4">
                    <span
                      className={`text-xs font-bold uppercase tracking-wider ${
                        isUser ? "text-indigo-100" : "text-cyan-300"
                      }`}
                    >
                      {isUser
                        ? "On-Call SRE"
                        : "AEGIS Co-Pilot • Hindsight Grounded"}
                    </span>
                    {!isUser && msg.modelUsed && (
                      <span className="font-mono text-xs px-2.5 py-0.5 rounded-md bg-white/5 border border-white/10 text-slate-300">
                        {msg.modelUsed} (T{msg.tierUsed})
                      </span>
                    )}
                  </div>

                  <div className="text-[15px] leading-relaxed whitespace-pre-wrap">
                    {msg.content}
                  </div>

                  {/* Cited Memories Accordion Cards */}
                  {!isUser &&
                    msg.citedMemories &&
                    msg.citedMemories.length > 0 && (
                      <div className="pt-3 border-t border-white/10 space-y-2.5">
                        <div className="text-xs font-bold uppercase tracking-wider text-slate-400 flex items-center gap-1.5">
                          <Brain className="h-3.5 w-3.5 text-cyan-300" />
                          <span>
                            Retrieved Hindsight Citations (click to inspect)
                          </span>
                        </div>

                        <div className="flex flex-wrap gap-2">
                          {msg.citedMemories.map((mem) => {
                            const key = `${msg.id}-${mem.memory_id}`;
                            const isOpen = expandedMemoryKey === key;
                            return (
                              <button
                                key={key}
                                onClick={() =>
                                  setExpandedMemoryKey(isOpen ? null : key)
                                }
                                className="inline-flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs font-mono font-semibold bg-cyan-500/15 text-cyan-300 border border-cyan-400/30 hover:bg-cyan-500/25 transition-colors"
                              >
                                <span>[Memory #{mem.memory_id}]</span>
                                <span className="text-slate-400">
                                  {(mem.similarity_score ?? 0).toFixed(2)}
                                </span>
                                {isOpen ? (
                                  <ChevronUp className="h-3.5 w-3.5" />
                                ) : (
                                  <ChevronDown className="h-3.5 w-3.5" />
                                )}
                              </button>
                            );
                          })}
                        </div>

                        {msg.citedMemories.map((mem) => {
                          const key = `${msg.id}-${mem.memory_id}`;
                          if (expandedMemoryKey !== key) return null;
                          return (
                            <div
                              key={`${key}-detail`}
                              className="rounded-xl bg-slate-900/90 border border-cyan-400/30 p-4 text-sm space-y-2.5"
                            >
                              <div className="flex items-center justify-between">
                                <span className="font-display font-bold text-slate-50">
                                  {mem.memory_id}: {mem.title}
                                </span>
                                <span className="font-mono text-xs font-semibold text-cyan-300">
                                  {mem.service}
                                </span>
                              </div>
                              <div className="flex items-start gap-2 text-rose-200 bg-rose-500/15 p-3 rounded-lg border border-rose-400/30 text-xs leading-relaxed">
                                <ShieldBan className="h-4 w-4 text-rose-300 shrink-0 mt-0.5" />
                                <span>
                                  <strong>Trap:</strong>{" "}
                                  {mem.failed_trap?.action} —{" "}
                                  {mem.failed_trap?.outcome}
                                </span>
                              </div>
                              <div className="flex items-start gap-2 text-emerald-200 bg-emerald-500/15 p-3 rounded-lg border border-emerald-400/30 text-xs leading-relaxed">
                                <ShieldCheck className="h-4 w-4 text-emerald-300 shrink-0 mt-0.5" />
                                <span>
                                  <strong>Verified Fix:</strong>{" "}
                                  {mem.verified_fix}
                                </span>
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    )}
                </div>

                {isUser && (
                  <div className="h-9 w-9 rounded-xl bg-indigo-500/20 border border-indigo-400/40 text-indigo-300 flex items-center justify-center shrink-0 mt-1">
                    <User className="h-5 w-5" />
                  </div>
                )}
              </div>
            );
          })}

          {sending && (
            <div className="flex justify-start">
              <div className="rounded-xl bg-white/5 border border-white/10 px-4 py-3 text-sm font-medium text-cyan-300 animate-pulse">
                Recalling Hindsight memories & synthesizing grounded response...
              </div>
            </div>
          )}
        </div>

        {/* Input Bar */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            sendMessage(input);
          }}
          className="p-4 border-t border-white/10 bg-black/30 rounded-b-2xl flex items-center gap-3"
        >
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask about past outages, decoy alerts, blame-loop traps, or rollback runbooks..."
            className="flex-1 px-4 py-3 text-sm rounded-xl border border-white/15 bg-slate-900/80 text-slate-100 placeholder:text-slate-500 focus:outline-none focus:ring-2 focus:ring-indigo-400/60"
          />
          <button
            type="submit"
            disabled={sending || !input.trim()}
            className="inline-flex items-center gap-2 px-5 py-3 rounded-xl text-sm font-semibold bg-gradient-to-r from-indigo-500 to-cyan-500 text-white hover:from-indigo-400 hover:to-cyan-400 disabled:opacity-50 transition-all shadow-[0_8px_20px_rgba(99,102,241,0.3)]"
          >
            <Send className="h-4 w-4" />
            <span>Ask Co-Pilot</span>
          </button>
        </form>
      </div>
    </div>
  );
}
