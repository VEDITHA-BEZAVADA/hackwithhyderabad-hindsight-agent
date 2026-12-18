"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  AlertOctagon,
  Brain,
  CheckCircle2,
  Clock,
  GitCompareArrows,
  Play,
  ShieldAlert,
  ShieldBan,
  ShieldCheck,
  Sparkles,
  TrendingDown,
} from "lucide-react";
import { useAegis } from "@/context/AegisContext";
import { api, ScenarioSummary, TriageCompareResponse } from "@/lib/api";

export default function TriageLabPage() {
  const { simulateOutage, setTotalMemories } = useAegis();
  const [scenarios, setScenarios] = useState<ScenarioSummary[]>([]);
  const [selectedId, setSelectedId] = useState<string>("checkout-api");
  const [comparison, setComparison] = useState<TriageCompareResponse | null>(
    null
  );
  const [loading, setLoading] = useState<boolean>(false);
  const [retaining, setRetaining] = useState<boolean>(false);
  const [retainPayload, setRetainPayload] = useState<Record<
    string,
    unknown
  > | null>(null);

  const runComparison = useCallback(
    async (id: string) => {
      setLoading(true);
      setRetainPayload(null);
      try {
        const res = await api.compareTriage(id, simulateOutage);
        setComparison(res);
      } catch {
        // Ignore if backend unavailable
      } finally {
        setLoading(false);
      }
    },
    [simulateOutage]
  );

  useEffect(() => {
    api
      .getScenarios()
      .then((res) => {
        setScenarios(res.scenarios);
        if (res.scenarios.length > 0) {
          setSelectedId(res.scenarios[0].id);
        }
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    runComparison(selectedId);
  }, [selectedId, runComparison]);

  const handleApproveAndRetain = async () => {
    if (!comparison) return;
    setRetaining(true);
    try {
      const baseRecord = comparison.scenario.suggested_retain_record || {};
      const payloadToSave = {
        ...baseRecord,
        memory_id: `${
          (baseRecord.memory_id as string) || "INC-2026-NEW"
        }-${Math.floor(10 + Math.random() * 89)}`,
        verified_fix: comparison.aegis_with_memory.recommended_action,
        root_cause: comparison.aegis_with_memory.root_cause,
        source: "Closed-Loop Triage Lab Approval",
      };
      const res = await api.retainMemory(payloadToSave);
      setRetainPayload(res);
      if (typeof res.total_memories === "number") {
        setTotalMemories(res.total_memories);
      }
    } finally {
      setRetaining(false);
    }
  };

  return (
    <div className="space-y-8">
      {/* Header */}
      <div className="flex flex-wrap items-end justify-between gap-5">
        <div>
          <div className="inline-flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-cyan-300 bg-cyan-500/15 border border-cyan-400/30 px-3 py-1 rounded-full mb-3">
            <GitCompareArrows className="h-3.5 w-3.5" />
            <span>Core Judging Demo • Experiential Learning Proof</span>
          </div>
          <h1 className="font-display text-3xl font-bold tracking-tight text-slate-50">
            Before vs. After Learning Lab
          </h1>
          <p className="text-base text-slate-300 mt-1.5 max-w-2xl">
            Side-by-side proof comparing a stateless Cold-Start LLM against AEGIS powered by Hindsight Memory and TF-IDF Trap Penalty Scoring.
          </p>
        </div>

        <button
          onClick={() => runComparison(selectedId)}
          disabled={loading}
          className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl text-sm font-semibold bg-gradient-to-r from-indigo-500 to-cyan-500 text-white hover:from-indigo-400 hover:to-cyan-400 disabled:opacity-60 transition-all shadow-[0_8px_24px_rgba(99,102,241,0.35)]"
        >
          <Play className="h-4 w-4" />
          <span>{loading ? "Evaluating..." : "Re-Run Comparative Triage"}</span>
        </button>
      </div>

      {/* Incident Scenario Selector */}
      <div className="enterprise-card p-6 space-y-5">
        <div className="text-xs font-bold uppercase tracking-wider text-slate-400">
          1. Select Production Incident Scenario
        </div>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {(scenarios.length > 0
            ? scenarios
            : [
                {
                  id: "checkout-api",
                  name: "checkout-api Friday Night 504 + Redis Latency Decoy",
                  service: "checkout-api",
                  severity: "SEV-1",
                  alert_summary: "",
                  noisy_symptoms: [],
                },
                {
                  id: "auth-service",
                  name: "auth-service Token Refresh Storm & JWKS Decoy",
                  service: "auth-service",
                  severity: "SEV-1",
                  alert_summary: "",
                  noisy_symptoms: [],
                },
                {
                  id: "payments-worker",
                  name: "payments-worker DB Deadlock & Kafka Lag Decoy",
                  service: "payments-worker",
                  severity: "SEV-2",
                  alert_summary: "",
                  noisy_symptoms: [],
                },
              ]
          ).map((sc) => {
            const active = selectedId === sc.id;
            return (
              <button
                key={sc.id}
                onClick={() => setSelectedId(sc.id)}
                className={`text-left rounded-xl border p-5 transition-all duration-200 ${
                  active
                    ? "border-indigo-400/60 bg-indigo-500/15 ring-1 ring-indigo-400/40 shadow-[0_12px_30px_rgba(99,102,241,0.20)] -translate-y-0.5"
                    : "border-white/10 bg-white/5 hover:bg-white/10 hover:border-white/20"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-xs font-bold text-indigo-300 bg-indigo-500/20 px-2.5 py-0.5 rounded-md border border-indigo-400/30">
                    {sc.service}
                  </span>
                  <span className="text-xs font-bold px-2.5 py-0.5 rounded-md bg-rose-500/20 text-rose-300 border border-rose-400/30">
                    {sc.severity}
                  </span>
                </div>
                <div className="mt-3 font-display text-base font-bold text-slate-50 leading-snug">
                  {sc.name}
                </div>
              </button>
            );
          })}
        </div>

        {comparison && (
          <div className="rounded-xl bg-black/35 border border-white/10 p-4">
            <div className="text-xs font-bold uppercase tracking-wider text-slate-400 mb-1.5">
              Incoming Alert Telemetry
            </div>
            <p className="text-sm text-cyan-200 font-mono leading-relaxed">
              {comparison.scenario.alert_summary}
            </p>
          </div>
        )}
      </div>

      {/* Side-by-Side Comparison Cards */}
      {comparison && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* LEFT CARD: Stateless Cold-Start LLM */}
          <div className="enterprise-card enterprise-card-interactive border-rose-400/30 border-t-4 border-t-rose-500 overflow-hidden flex flex-col justify-between">
            <div>
              <div className="bg-rose-500/10 border-b border-rose-400/20 px-6 py-5 flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-3">
                  <div className="h-10 w-10 rounded-xl bg-rose-500/20 border border-rose-400/40 text-rose-300 flex items-center justify-center shrink-0">
                    <AlertOctagon className="h-5 w-5" />
                  </div>
                  <div>
                    <h2 className="font-display text-lg font-bold text-slate-50">
                      {comparison.cold_start.title}
                    </h2>
                    <div className="text-xs text-rose-300 font-semibold">
                      Zero experiential memory • Reacts to noisy decoy
                    </div>
                  </div>
                </div>
                <span className="text-sm font-bold px-3.5 py-1 rounded-full bg-rose-500/20 text-rose-200 border border-rose-400/40 tabular-nums">
                  MTTR ~{comparison.cold_start.projected_mttr_mins} mins
                </span>
              </div>

              <div className="p-6 space-y-5">
                <div className="rounded-xl bg-rose-500/15 border border-rose-400/30 p-4 flex items-start gap-3">
                  <ShieldAlert className="h-5 w-5 text-rose-300 shrink-0 mt-0.5" />
                  <div className="text-sm text-rose-100 leading-relaxed font-medium">
                    {comparison.cold_start.trap_warning}
                  </div>
                </div>

                <div>
                  <div className="text-xs font-bold uppercase tracking-wider text-slate-400">
                    Mistaken Suspected Cause
                  </div>
                  <p className="mt-1.5 text-sm text-slate-200 leading-relaxed">
                    {comparison.cold_start.suspected_cause}
                  </p>
                </div>

                <div className="rounded-xl border border-rose-400/30 bg-rose-500/10 p-4">
                  <div className="text-xs font-bold uppercase tracking-wider text-rose-300">
                    Unsafe Cold-Start Recommendation
                  </div>
                  <p className="mt-1.5 text-base font-bold text-slate-50">
                    {comparison.cold_start.recommended_action}
                  </p>
                </div>

                <div>
                  <div className="text-xs font-bold uppercase tracking-wider text-slate-400">
                    Stateless Reasoning
                  </div>
                  <p className="mt-1.5 text-sm text-slate-300 leading-relaxed">
                    {comparison.cold_start.reasoning}
                  </p>
                </div>
              </div>
            </div>

            <div className="px-6 py-4 bg-black/30 border-t border-white/10 flex items-center justify-between text-xs text-slate-400">
              <span className="font-mono">
                Model: {comparison.cold_start.model_used}
              </span>
              <span className="font-bold text-rose-300">
                Blame-Loop Trap: TRIGGERED
              </span>
            </div>
          </div>

          {/* RIGHT CARD: AEGIS Autonomous Agent With Hindsight Memory */}
          <div className="enterprise-card enterprise-card-interactive border-emerald-400/30 border-t-4 border-t-emerald-400 overflow-hidden flex flex-col justify-between">
            <div>
              <div className="bg-cyan-500/10 border-b border-cyan-400/20 px-6 py-5 flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-3">
                  <div className="h-10 w-10 rounded-xl bg-cyan-500/20 border border-cyan-400/40 text-cyan-300 flex items-center justify-center shrink-0">
                    <Brain className="h-5 w-5" />
                  </div>
                  <div>
                    <h2 className="font-display text-lg font-bold text-slate-50">
                      {comparison.aegis_with_memory.title}
                    </h2>
                    <div className="text-xs text-cyan-300 font-semibold">
                      Hindsight Recall + Reflect + TF-IDF Trap Penalty
                    </div>
                  </div>
                </div>
                <span className="inline-flex items-center gap-1.5 text-sm font-bold px-3.5 py-1 rounded-full bg-emerald-500/20 text-emerald-200 border border-emerald-400/40 tabular-nums">
                  <TrendingDown className="h-4 w-4" />
                  MTTR ~{comparison.aegis_with_memory.projected_mttr_mins} mins
                </span>
              </div>

              <div className="p-6 space-y-5">
                {/* Recalled Memory Pills */}
                <div>
                  <div className="text-xs font-bold uppercase tracking-wider text-slate-400 mb-2">
                    Recalled Hindsight Post-Mortems
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {comparison.aegis_with_memory.recalled_memories.map((m) => (
                      <span
                        key={m.memory_id}
                        className="inline-flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs font-mono font-semibold bg-cyan-500/15 text-cyan-300 border border-cyan-400/30"
                      >
                        <span>[{m.memory_id}]</span>
                        <span className="text-slate-400">
                          sim {(m.similarity_score ?? 0).toFixed(2)}
                        </span>
                      </span>
                    ))}
                  </div>
                </div>

                {/* TF-IDF Similarity Penalty Scoring */}
                <div className="space-y-2.5">
                  <div className="text-xs font-bold uppercase tracking-wider text-slate-400">
                    TF-IDF Similarity Penalty Scoring
                  </div>
                  <div className="space-y-2.5">
                    {comparison.aegis_with_memory.action_scores.map((act) => {
                      const isBlocked = act.status === "BLOCKED_TRAP";
                      return (
                        <div
                          key={act.action}
                          className={`rounded-xl border p-4 text-sm ${
                            isBlocked
                              ? "border-rose-400/30 bg-rose-500/10"
                              : "border-emerald-400/30 bg-emerald-500/10"
                          }`}
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <span
                              className={`inline-flex items-center gap-1.5 text-xs font-bold ${
                                isBlocked
                                  ? "text-rose-300"
                                  : "text-emerald-300"
                              }`}
                            >
                              {isBlocked ? (
                                <ShieldBan className="h-4 w-4" />
                              ) : (
                                <ShieldCheck className="h-4 w-4" />
                              )}
                              {isBlocked ? "BLOCKED TRAP" : "VERIFIED SAFE"}
                            </span>
                            <span
                              className={`font-mono text-xs font-bold px-2.5 py-1 rounded-md border ${
                                isBlocked
                                  ? "bg-rose-500/20 text-rose-200 border-rose-400/30"
                                  : "bg-emerald-500/20 text-emerald-200 border-emerald-400/30"
                              }`}
                            >
                              Score:{" "}
                              {act.penalty_score > 0
                                ? `+${act.penalty_score}`
                                : act.penalty_score}{" "}
                              (TF-IDF {act.tfidf_similarity})
                            </span>
                          </div>
                          <div className="mt-2 font-medium text-slate-100">
                            {act.action}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>

                {/* True Root Cause + Verified Fix */}
                <div>
                  <div className="text-xs font-bold uppercase tracking-wider text-slate-400">
                    Pinpointed Upstream Root Cause
                  </div>
                  <p className="mt-1.5 text-sm text-slate-200 leading-relaxed">
                    {comparison.aegis_with_memory.root_cause}
                  </p>
                </div>

                <div className="rounded-xl border border-emerald-400/35 bg-emerald-500/10 p-4">
                  <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-emerald-300">
                    <CheckCircle2 className="h-4 w-4" />
                    <span>Verified Safe Runbook</span>
                  </div>
                  <p className="mt-1.5 text-base font-bold text-slate-50">
                    {comparison.aegis_with_memory.recommended_action}
                  </p>
                </div>
              </div>
            </div>

            <div className="px-6 py-4 bg-black/30 border-t border-white/10 flex items-center justify-between text-xs text-slate-400">
              <span className="font-mono">
                Model: {comparison.aegis_with_memory.model_used} (Tier{" "}
                {comparison.aegis_with_memory.tier_used})
              </span>
              <span className="font-bold text-emerald-300 inline-flex items-center gap-1.5 text-sm">
                <Clock className="h-4 w-4" />
                Saved ~{comparison.aegis_with_memory.mttr_saved_mins} mins MTTR
              </span>
            </div>
          </div>
        </div>
      )}

      {/* Closed-Loop Learning Action */}
      {comparison && (
        <div className="enterprise-card p-6 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <div className="flex items-center gap-2">
                <Sparkles className="h-5 w-5 text-cyan-300" />
                <h3 className="font-display text-lg font-bold text-slate-50">
                  Closed-Loop Experiential Retention (Hindsight Retain)
                </h3>
              </div>
              <p className="text-sm text-slate-300 mt-1">
                Approve this verified mitigation to write the outcome back into Hindsight Cloud (
                <code className="font-mono text-xs bg-white/10 text-cyan-200 px-1.5 py-0.5 rounded border border-white/10">
                  incident-postmortem-bank
                </code>
                ) and increment the live memory counter.
              </p>
            </div>

            <button
              onClick={handleApproveAndRetain}
              disabled={retaining}
              className="inline-flex items-center gap-2 px-5 py-3 rounded-xl text-sm font-semibold bg-gradient-to-r from-emerald-500 to-teal-500 text-white hover:from-emerald-400 hover:to-teal-400 disabled:opacity-60 transition-all shadow-[0_8px_24px_rgba(16,185,129,0.3)]"
            >
              <CheckCircle2 className="h-4 w-4" />
              <span>
                {retaining
                  ? "Retaining to Hindsight..."
                  : "Approve & Retain Verified Runbook"}
              </span>
            </button>
          </div>

          {retainPayload && (
            <div className="rounded-xl border border-emerald-400/35 bg-emerald-500/10 p-4 space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-emerald-300 uppercase tracking-wider">
                  Retained Successfully into Hindsight Memory Bank
                </span>
                <span className="text-xs font-mono font-semibold text-slate-200">
                  Total Memories: {String(retainPayload.total_memories ?? "")}
                </span>
              </div>
              <pre className="text-xs font-mono bg-black/50 border border-white/10 rounded-lg p-4 overflow-x-auto text-emerald-200 max-h-64">
                {JSON.stringify(retainPayload, null, 2)}
              </pre>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
