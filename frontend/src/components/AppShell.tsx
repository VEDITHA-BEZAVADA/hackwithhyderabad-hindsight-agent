"use client";

import React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity,
  Brain,
  Database,
  FileWarning,
  GitCompareArrows,
  MessageSquareCode,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Zap,
} from "lucide-react";
import { useAegis } from "@/context/AegisContext";

const NAV_ITEMS = [
  {
    href: "/",
    label: "Command Center",
    sub: "Topology & Autonomous Patrol",
    icon: Activity,
  },
  {
    href: "/triage",
    label: "Before vs. After Lab",
    sub: "Cold-Start vs. Hindsight",
    icon: GitCompareArrows,
  },
  {
    href: "/copilot",
    label: "SRE Co-Pilot",
    sub: "Memory-Grounded Citations",
    icon: MessageSquareCode,
  },
  {
    href: "/postmortems",
    label: "Ingest & Failover",
    sub: "Post-Mortems & 4-Tier Chaos",
    icon: FileWarning,
  },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { health, loadingHealth, backendError, simulateOutage, refreshHealth } =
    useAegis();

  const bankId = health?.hindsight?.bank_id || "incident-postmortem-bank";
  const totalMemories = health?.hindsight?.total_memories ?? 4;
  const cloudConnected = health?.hindsight?.connected ?? false;
  const activeModel = simulateOutage
    ? "qwen/qwen3-32b (Failover Tier 2)"
    : health?.groq?.active_model || "openai/gpt-oss-120b";

  const statusText = cloudConnected ? "Connected" : "Local Mirror Active";

  return (
    <div className="min-h-screen flex bg-transparent text-slate-50">
      {/* Persistent Left Navigation Sidebar */}
      <aside className="w-72 shrink-0 bg-slate-950/80 backdrop-blur-2xl border-r border-white/10 flex flex-col justify-between sticky top-0 h-screen overflow-y-auto z-30">
        <div>
          {/* Brand Header */}
          <div className="px-5 py-4 border-b border-white/10">
            <div className="flex items-center gap-3">
              <div className="h-10 w-10 rounded-xl bg-gradient-to-br from-indigo-500 via-indigo-600 to-cyan-500 flex items-center justify-center text-white shadow-[0_0_25px_rgba(99,102,241,0.45)] ring-1 ring-white/20">
                <ShieldCheck className="h-5 w-5" />
              </div>
              <div>
                <div className="font-display text-lg font-bold tracking-tight text-slate-50 leading-none">
                  AEGIS SRE
                </div>
                <div className="text-xs font-medium text-slate-400 mt-1">
                  Blame-Loop Breaker
                </div>
              </div>
            </div>

            <div className="mt-3 flex items-center justify-between px-3 py-1.5 rounded-lg bg-white/5 border border-white/10 text-xs font-semibold text-slate-300">
              <span className="text-indigo-300">Team Bitstrom</span>
              <span className="text-white/20">|</span>
              <span className="text-slate-400">HackwithHyderabad 4.0</span>
            </div>
          </div>

          {/* Route Links */}
          <nav className="p-3.5 space-y-1.5">
            <div className="px-3 py-1 text-xs font-bold uppercase tracking-wider text-slate-500">
              Console Modules
            </div>
            {NAV_ITEMS.map((item) => {
              const isActive =
                item.href === "/"
                  ? pathname === "/"
                  : pathname.startsWith(item.href);
              const Icon = item.icon;
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={`group relative flex items-center gap-3 px-3 py-2.5 rounded-xl transition-all duration-200 ${
                    isActive
                      ? "bg-indigo-500/15 text-slate-50 border border-indigo-400/35 shadow-[0_8px_24px_rgba(99,102,241,0.18)]"
                      : "text-slate-400 hover:bg-white/5 hover:text-slate-100 border border-transparent"
                  }`}
                >
                  {isActive && (
                    <span className="absolute left-0 top-2.5 bottom-2.5 w-1 rounded-r-full bg-gradient-to-b from-indigo-400 to-cyan-400" />
                  )}
                  <div
                    className={`h-9 w-9 rounded-lg flex items-center justify-center shrink-0 transition-colors ${
                      isActive
                        ? "bg-indigo-500 text-white shadow-[0_0_16px_rgba(99,102,241,0.5)]"
                        : "bg-white/5 text-slate-400 group-hover:bg-white/10 group-hover:text-slate-200 border border-white/5"
                    }`}
                  >
                    <Icon className="h-5 w-5" />
                  </div>
                  <div className="min-w-0">
                    <div className="font-display text-sm font-bold leading-snug truncate">
                      {item.label}
                    </div>
                    <div className="text-xs text-slate-400 truncate mt-0.5">
                      {item.sub}
                    </div>
                  </div>
                </Link>
              );
            })}
          </nav>
        </div>

        {/* Bottom Hindsight Memory Bank Card */}
        <div className="p-3.5 border-t border-white/10 bg-slate-950/60">
          <div className="rounded-xl bg-slate-900/80 border border-white/10 p-3.5 space-y-2.5 shadow-[inset_0_1px_0_rgba(255,255,255,0.06)]">
            <div className="flex items-center justify-between">
              <span className="inline-flex items-center gap-2 text-xs font-bold text-cyan-300">
                <Brain className="h-4 w-4 text-cyan-400" />
                Hindsight Memory
              </span>
              <span
                className={`inline-flex items-center gap-1.5 text-xs font-semibold px-2.5 py-0.5 rounded-full border ${
                  cloudConnected
                    ? "bg-emerald-500/15 text-emerald-300 border-emerald-400/30"
                    : "bg-cyan-500/15 text-cyan-300 border-cyan-400/30"
                }`}
              >
                <span
                  className={`h-2 w-2 rounded-full ${
                    cloudConnected
                      ? "bg-emerald-400 shadow-[0_0_8px_#34d399]"
                      : "bg-cyan-400 shadow-[0_0_8px_#22d3ee]"
                  }`}
                />
                {cloudConnected ? "Cloud" : "Mirror"}
              </span>
            </div>

            <div className="font-mono text-xs text-slate-300 bg-black/30 px-2.5 py-1.5 rounded-md border border-white/10 truncate">
              {bankId}
            </div>

            <div className="flex items-center justify-between pt-2 border-t border-white/10">
              <span className="text-xs font-medium text-slate-400">
                Retained Incidents
              </span>
              <span className="font-display text-lg font-bold text-slate-50 tabular-nums">
                {totalMemories}
              </span>
            </div>

            <div className="flex items-center justify-between text-xs text-slate-500">
              <span className="inline-flex items-center gap-1">
                <Sparkles className="h-3.5 w-3.5 text-cyan-400" />
                Experiential Loop
              </span>
              <span className="font-mono text-slate-300 font-medium">
                retain · recall · reflect
              </span>
            </div>
          </div>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top Live Status Header */}
        <header className="sticky top-0 z-20 bg-[#060913]/80 backdrop-blur-xl border-b border-white/10 px-8 py-4 flex flex-wrap items-center justify-between gap-4">
          <div className="flex flex-wrap items-center gap-3">
            {/* Hindsight Status Pill (synced with sidebar state, never stuck on Checking...) */}
            <div
              className={`inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full text-xs font-semibold border ${
                cloudConnected
                  ? "bg-emerald-500/15 text-emerald-300 border-emerald-400/30 shadow-[0_0_16px_rgba(16,185,129,0.16)]"
                  : "bg-cyan-500/15 text-cyan-300 border-cyan-400/30 shadow-[0_0_16px_rgba(6,182,212,0.16)]"
              }`}
            >
              <Database className="h-3.5 w-3.5" />
              <span>
                Hindsight ({bankId}): {statusText}
              </span>
            </div>

            {/* Retained Count Badge */}
            <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full text-xs font-semibold bg-emerald-500/15 text-emerald-300 border border-emerald-400/30">
              <Brain className="h-3.5 w-3.5" />
              <span>{totalMemories} Retained Post-Mortems</span>
            </div>

            {/* Active Groq Model Badge */}
            <div
              className={`inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full text-xs font-semibold border ${
                simulateOutage
                  ? "bg-rose-500/15 text-rose-300 border-rose-400/30"
                  : "bg-indigo-500/15 text-indigo-300 border-indigo-400/30"
              }`}
            >
              {simulateOutage ? (
                <ShieldAlert className="h-3.5 w-3.5" />
              ) : (
                <Zap className="h-3.5 w-3.5" />
              )}
              <span>Groq Agent: {activeModel}</span>
            </div>
          </div>

          <div className="flex items-center gap-3">
            {backendError && !loadingHealth && (
              <span className="text-xs font-semibold text-amber-300 bg-amber-500/15 px-3 py-1.5 rounded-lg border border-amber-400/30">
                Offline Fallback Mode (Start FastAPI on :8000)
              </span>
            )}
            <button
              onClick={() => refreshHealth(true)}
              className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg text-xs font-semibold text-slate-200 bg-white/5 border border-white/10 hover:bg-white/10 hover:border-indigo-400/40 transition-all"
              title="Refresh Hindsight & Groq status"
            >
              <RefreshCw
                className={`h-3.5 w-3.5 ${loadingHealth ? "animate-spin" : ""}`}
              />
              <span>Sync Status</span>
            </button>
          </div>
        </header>

        {/* Spacious Page Body */}
        <main className="flex-1 px-8 py-8 max-w-[1440px] w-full mx-auto">
          {children}
        </main>
      </div>
    </div>
  );
}
