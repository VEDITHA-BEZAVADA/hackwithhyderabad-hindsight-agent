"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  Activity,
  Brain,
  CheckCircle2,
  FileText,
  Flame,
  Search,
  ServerCrash,
  ShieldAlert,
  ShieldBan,
  ShieldCheck,
  UploadCloud,
  XCircle,
} from "lucide-react";
import { useAegis } from "@/context/AegisContext";
import {
  api,
  ChaosProbeResponse,
  IngestResponse,
  MemoryRecord,
} from "@/lib/api";

const SAMPLE_SLACK_TRANSCRIPT = `[21:44 UTC] @oncall-sre: checkout-api throwing 504s on /v2/checkout/confirm! Redis p99 jumped to 410ms.
[21:46 UTC] @dev-lead: We restarted redis-session-cache last month and it caused a massive cold-cache stampede and doubled DB load — DO NOT restart Redis!
[21:49 UTC] @dba: Found the actual root cause: idle-in-transaction PID 48192 from billing-export holding row lock on orders_tx, starving PgBouncer checkout pool.
[21:52 UTC] @dba: Terminated PID 48192 via pg_terminate_backend and raised PgBouncer max_client_conn to 450. 504 rate dropped to 0% in 90 seconds.`;

const SAMPLE_DEADLOCK_NOTES = `Incident: inventory-sync gRPC Deadline Exceeded (SEV-2)
Decoy symptom: Envoy downstream connection reset burst.
Failed Trap: Increasing gRPC client timeout from 5s to 30s caused worker thread pool starvation for 72 mins.
Root Cause: Stale Envoy outlier detection evicted healthy DB-backed shards during brief GC pause.
Verified Fix: Revert gRPC timeout to 3s with hedged retries and tune Envoy consecutive_5xx=10.`;

export default function PostmortemsAndFailoverPage() {
  const { simulateOutage, setSimulateOutage, setTotalMemories } = useAegis();
  const [rawText, setRawText] = useState<string>(SAMPLE_SLACK_TRANSCRIPT);
  const [ingesting, setIngesting] = useState<boolean>(false);
  const [ingestResult, setIngestResult] = useState<IngestResponse | null>(null);

  const [probingChaos, setProbingChaos] = useState<boolean>(false);
  const [chaosResult, setChaosResult] = useState<ChaosProbeResponse | null>(
    null
  );

  const [memories, setMemories] = useState<MemoryRecord[]>([]);
  const [searchQuery, setSearchQuery] = useState<string>("");

  const loadMemories = useCallback(async (q?: string) => {
    try {
      const res = await api.getMemories(q);
      setMemories(res.memories);
    } catch {
      // Ignore if backend unavailable
    }
  }, []);

  useEffect(() => {
    loadMemories();
  }, [loadMemories]);

  const handleIngest = async () => {
    if (!rawText.trim() || ingesting) return;
    setIngesting(true);
    try {
      const res = await api.ingestPostmortem(
        rawText.trim(),
        true,
        simulateOutage
      );
      setIngestResult(res);
      if (typeof res.retain_result?.total_memories === "number") {
        setTotalMemories(res.retain_result.total_memories);
      }
      await loadMemories(searchQuery);
    } finally {
      setIngesting(false);
    }
  };

  const handleRunChaosProbe = async (overrideOutage?: boolean) => {
    const flag =
      typeof overrideOutage === "boolean" ? overrideOutage : simulateOutage;
    setProbingChaos(true);
    try {
      const res = await api.runChaosTest(flag);
      setChaosResult(res);
    } finally {
      setProbingChaos(false);
    }
  };

  const handleToggleChaos = async () => {
    const next = !simulateOutage;
    setSimulateOutage(next);
    await handleRunChaosProbe(next);
  };

  return (
    <div className="space-y-8">
      {/* Header */}
      <div>
        <div className="inline-flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-cyan-300 bg-cyan-500/15 border border-cyan-400/30 px-3 py-1 rounded-full mb-3">
          <Brain className="h-3.5 w-3.5" />
          <span>Continuous Learning & Resilience Lab</span>
        </div>
        <h1 className="font-display text-3xl font-bold tracking-tight text-slate-50">
          Post-Mortem Ingest & 4-Tier Failover Lab
        </h1>
        <p className="text-base text-slate-300 mt-1.5 max-w-2xl">
          Extract structured blame-loop traps from raw Slack war-room transcripts and chaos-test AEGIS&apos;s 4-tier self-healing LLM failover chain.
        </p>
      </div>

      {/* Top Two-Column Lab */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* LEFT: Auto-Ingest Pipeline */}
        <div className="enterprise-card enterprise-card-interactive p-6 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <div className="h-9 w-9 rounded-xl bg-indigo-500/15 border border-indigo-400/30 flex items-center justify-center">
                <UploadCloud className="h-5 w-5 text-indigo-300" />
              </div>
              <h2 className="font-display text-lg font-bold text-slate-50">
                Auto-Ingest Pipeline
              </h2>
            </div>
            <div className="flex items-center gap-2">
              <button
                onClick={() => setRawText(SAMPLE_SLACK_TRANSCRIPT)}
                className="text-xs font-semibold px-3 py-1.5 rounded-lg bg-white/5 hover:bg-white/10 text-slate-200 border border-white/10 transition-colors"
              >
                Slack War-Room Sample
              </button>
              <button
                onClick={() => setRawText(SAMPLE_DEADLOCK_NOTES)}
                className="text-xs font-semibold px-3 py-1.5 rounded-lg bg-white/5 hover:bg-white/10 text-slate-200 border border-white/10 transition-colors"
              >
                gRPC Timeout Sample
              </button>
            </div>
          </div>

          <textarea
            value={rawText}
            onChange={(e) => setRawText(e.target.value)}
            rows={8}
            placeholder="Paste raw Slack incident channel transcript or post-mortem notes..."
            className="w-full rounded-xl border border-white/15 bg-black/40 p-4 text-sm font-mono text-slate-100 placeholder:text-slate-500 focus:outline-none focus:ring-2 focus:ring-indigo-400/60 leading-relaxed"
          />

          <div className="flex flex-wrap items-center justify-between gap-3">
            <span className="text-xs text-slate-400">
              Extracts Root Cause, Failed Trap & Verified Fix → Hindsight Retain
            </span>
            <button
              onClick={handleIngest}
              disabled={ingesting || !rawText.trim()}
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl text-sm font-semibold bg-gradient-to-r from-indigo-500 to-cyan-500 text-white hover:from-indigo-400 hover:to-cyan-400 disabled:opacity-50 transition-all shrink-0 shadow-[0_8px_20px_rgba(99,102,241,0.3)]"
            >
              <FileText className="h-4 w-4" />
              <span>
                {ingesting
                  ? "Extracting & Retaining..."
                  : "Extract & Retain to Hindsight"}
              </span>
            </button>
          </div>

          {ingestResult && (
            <div className="rounded-xl border border-emerald-400/35 bg-emerald-500/10 p-4 space-y-2.5">
              <div className="flex items-center justify-between">
                <span className="inline-flex items-center gap-1.5 text-sm font-bold text-emerald-300">
                  <CheckCircle2 className="h-4 w-4" />
                  Retained [{ingestResult.retain_result.memory.memory_id}]
                </span>
                <span className="font-mono text-xs text-slate-400">
                  {ingestResult.model_used} (T{ingestResult.tier_used})
                </span>
              </div>
              <div className="text-sm space-y-1.5 text-slate-200">
                <div>
                  <strong className="text-rose-300">Trap Blocked:</strong>{" "}
                  {ingestResult.extracted.failed_trap?.action}
                </div>
                <div>
                  <strong className="text-slate-50">Root Cause:</strong>{" "}
                  {ingestResult.extracted.root_cause}
                </div>
                <div>
                  <strong className="text-emerald-300">Verified Fix:</strong>{" "}
                  {ingestResult.extracted.verified_fix}
                </div>
              </div>
            </div>
          )}
        </div>

        {/* RIGHT: Resilience & Chaos Testing (4-Tier Failover) */}
        <div className="enterprise-card enterprise-card-interactive p-6 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <div className="h-9 w-9 rounded-xl bg-amber-500/15 border border-amber-400/30 flex items-center justify-center">
                <Flame className="h-5 w-5 text-amber-300" />
              </div>
              <div>
                <h2 className="font-display text-lg font-bold text-slate-50">
                  Resilience & Chaos Testing
                </h2>
                <p className="text-xs text-slate-400">
                  4-Tier Self-Healing LLM Failover Chain
                </p>
              </div>
            </div>

            <button
              onClick={handleToggleChaos}
              className={`inline-flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-bold border transition-all ${
                simulateOutage
                  ? "bg-rose-500/25 text-rose-200 border-rose-400/50 shadow-[0_0_20px_rgba(244,63,94,0.3)]"
                  : "bg-amber-500/15 text-amber-300 border-amber-400/30 hover:bg-amber-500/25"
              }`}
            >
              <ServerCrash className="h-4 w-4" />
              <span>
                Simulate Primary LLM 503 Outage:{" "}
                {simulateOutage ? "ON" : "OFF"}
              </span>
            </button>
          </div>

          {/* 4-Tier Waterfall Display */}
          <div className="space-y-3">
            {[
              {
                tier: 1,
                model: "openai/gpt-oss-120b",
                role: "Primary Groq Reasoning",
              },
              {
                tier: 2,
                model: "qwen/qwen3-32b",
                role: "Secondary Groq Failover",
              },
              {
                tier: 3,
                model: "llama-3.3-70b-versatile",
                role: "Tertiary Groq Failover",
              },
              {
                tier: 4,
                model: "deterministic-offline-runbook-cache",
                role: "Offline Hindsight Runbook Cache",
              },
            ].map((item) => {
              const traceMatch = chaosResult?.trace.find(
                (t) => t.tier === item.tier
              );
              const isSuccess = traceMatch?.status === "SUCCEEDED";
              const isFailed =
                traceMatch && traceMatch.status.startsWith("FAILED");
              return (
                <div
                  key={item.tier}
                  className={`rounded-xl border p-4 flex items-center justify-between gap-3 ${
                    isSuccess
                      ? "border-emerald-400/40 bg-emerald-500/10"
                      : isFailed
                      ? "border-rose-400/40 bg-rose-500/10"
                      : "border-white/10 bg-black/30"
                  }`}
                >
                  <div className="flex items-center gap-3 min-w-0">
                    <span className="h-8 w-8 rounded-lg bg-white/5 border border-white/15 text-xs font-bold flex items-center justify-center text-slate-200 shrink-0">
                      T{item.tier}
                    </span>
                    <div className="min-w-0">
                      <div className="font-mono text-sm font-bold text-slate-50 truncate">
                        {item.model}
                      </div>
                      <div className="text-xs text-slate-400 mt-0.5">
                        {traceMatch ? traceMatch.note : item.role}
                      </div>
                    </div>
                  </div>

                  <div className="shrink-0 flex items-center gap-2">
                    {traceMatch ? (
                      <span
                        className={`inline-flex items-center gap-1.5 text-xs font-bold px-2.5 py-1 rounded-md border ${
                          isSuccess
                            ? "bg-emerald-500/20 text-emerald-200 border-emerald-400/40"
                            : "bg-rose-500/20 text-rose-200 border-rose-400/40"
                        }`}
                      >
                        {isSuccess ? (
                          <CheckCircle2 className="h-3.5 w-3.5" />
                        ) : (
                          <XCircle className="h-3.5 w-3.5" />
                        )}
                        {traceMatch.status} ({traceMatch.latency_ms}ms)
                      </span>
                    ) : (
                      <span className="text-xs font-semibold text-slate-500">
                        Standby
                      </span>
                    )}
                  </div>
                </div>
              );
            })}
          </div>

          <div className="flex items-center justify-between pt-1">
            <span className="text-xs font-medium text-slate-400">
              {chaosResult
                ? `Active Tier ${chaosResult.tier_used}: ${chaosResult.model_used}`
                : "Click Probe to test live failover waterfall"}
            </span>
            <button
              onClick={() => handleRunChaosProbe()}
              disabled={probingChaos}
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl text-sm font-semibold bg-white/10 text-slate-100 border border-white/15 hover:bg-white/15 disabled:opacity-50"
            >
              <Activity className="h-4 w-4 text-cyan-300" />
              <span>
                {probingChaos ? "Probing Chain..." : "Run Failover Probe"}
              </span>
            </button>
          </div>

          {chaosResult && (
            <div className="rounded-xl border border-cyan-400/30 bg-cyan-500/10 p-4 text-sm text-slate-100">
              <div className="font-bold text-cyan-300 mb-1 text-xs uppercase tracking-wider">
                Failover Response Output
              </div>
              {chaosResult.content}
            </div>
          )}
        </div>
      </div>

      {/* Searchable Retained Memory Bank */}
      <div className="enterprise-card p-6 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="font-display text-lg font-bold text-slate-50">
              Retained Hindsight Memory Bank ({memories.length} Post-Mortems)
            </h2>
            <p className="text-sm text-slate-400 mt-0.5">
              Searchable experiential memories powering TF-IDF Trap Penalty Scoring & Co-Pilot citations.
            </p>
          </div>

          <div className="relative w-full sm:w-80">
            <Search className="h-4 w-4 text-slate-400 absolute left-3.5 top-3" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => {
                setSearchQuery(e.target.value);
                loadMemories(e.target.value);
              }}
              placeholder="Search memories (e.g. redis, deadlock, auth)..."
              className="w-full pl-10 pr-4 py-2.5 text-sm rounded-xl border border-white/15 bg-black/35 text-slate-100 placeholder:text-slate-500 focus:outline-none focus:ring-2 focus:ring-indigo-400/60"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          {memories.map((mem) => (
            <div
              key={mem.memory_id}
              className="rounded-2xl border border-white/10 bg-black/30 p-5 space-y-3.5 hover:border-indigo-400/35 transition-colors"
            >
              <div className="flex items-start justify-between gap-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs font-bold px-2.5 py-0.5 rounded-md bg-cyan-500/15 text-cyan-300 border border-cyan-400/30">
                      {mem.memory_id}
                    </span>
                    <span className="font-mono text-xs font-semibold text-slate-200">
                      {mem.service}
                    </span>
                    <span className="text-xs font-bold px-2 py-0.5 rounded-md bg-rose-500/15 text-rose-300 border border-rose-400/30">
                      {mem.severity}
                    </span>
                  </div>
                  <h3 className="mt-2 font-display text-base font-bold text-slate-50">
                    {mem.title}
                  </h3>
                </div>
                <span className="text-xs font-bold text-emerald-300 bg-emerald-500/15 border border-emerald-400/30 px-2.5 py-1 rounded-md shrink-0">
                  {mem.mttr_without_memory_mins}m → {mem.mttr_with_memory_mins}m
                </span>
              </div>

              <div className="rounded-xl bg-rose-500/10 border border-rose-400/25 p-3 text-xs text-rose-100 flex items-start gap-2 leading-relaxed">
                <ShieldBan className="h-4 w-4 text-rose-300 shrink-0 mt-0.5" />
                <div>
                  <span className="font-bold text-rose-300">Blocked Trap: </span>
                  <span>{mem.failed_trap?.action}</span>
                </div>
              </div>

              <div className="rounded-xl bg-white/5 border border-white/10 p-3 text-xs text-slate-200 flex items-start gap-2 leading-relaxed">
                <ShieldAlert className="h-4 w-4 text-indigo-300 shrink-0 mt-0.5" />
                <div>
                  <span className="font-bold text-slate-50">Root Cause: </span>
                  <span>{mem.root_cause}</span>
                </div>
              </div>

              <div className="rounded-xl bg-emerald-500/10 border border-emerald-400/25 p-3 text-xs text-emerald-100 flex items-start gap-2 leading-relaxed">
                <ShieldCheck className="h-4 w-4 text-emerald-300 shrink-0 mt-0.5" />
                <div>
                  <span className="font-bold text-emerald-300">Verified Fix: </span>
                  <span>{mem.verified_fix}</span>
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
