"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  Brain,
  CheckCircle2,
  Clock,
  Cpu,
  GitCompareArrows,
  Network,
  Play,
  Radio,
  ShieldAlert,
  ShieldBan,
  Sparkles,
} from "lucide-react";
import { useAegis } from "@/context/AegisContext";
import {
  api,
  PatrolStepResponse,
  TopologyNode,
  TopologyResponse,
} from "@/lib/api";

const FALLBACK_TOPOLOGY: TopologyResponse = {
  incident_title: "Active Topology: checkout-api Cascade & Decoy Isolation",
  total_memories: 4,
  nodes: [
    {
      id: "api-gateway",
      label: "api-gateway",
      role: "Edge Ingress",
      status: "degraded",
      alert_type: "downstream_symptom",
      metric: "504 Rate: 38.4%",
      detail:
        "Returning 504 timeouts only because upstream checkout-api workers are blocked waiting on database locks.",
      x: 20,
      y: 136,
    },
    {
      id: "auth-service",
      label: "auth-service",
      role: "Identity / OIDC",
      status: "healthy",
      alert_type: "normal",
      metric: "p99: 24ms",
      detail:
        "Token verification healthy; historical OIDC trap mitigated via dual-key lease [INC-2026-089].",
      x: 265,
      y: 22,
    },
    {
      id: "checkout-api",
      label: "checkout-api",
      role: "Core Order Service",
      status: "critical",
      alert_type: "blast_radius",
      metric: "Threads Blocked: 94%",
      detail:
        "Thread pool saturated waiting on PgBouncer connection checkout from checkout-db-primary.",
      x: 265,
      y: 136,
    },
    {
      id: "payments-worker",
      label: "payments-worker",
      role: "Async Settlement",
      status: "healthy",
      alert_type: "normal",
      metric: "Lag: 120 msgs",
      detail:
        "Settlement queue operating smoothly after deterministic lock ordering patch [INC-2026-072].",
      x: 265,
      y: 252,
    },
    {
      id: "redis-session-cache",
      label: "redis-session-cache",
      role: "Ephemeral Cache",
      status: "decoy",
      alert_type: "decoy_trap",
      metric: "p99: 430ms (DECOY)",
      detail:
        "NOISY DECOY: Latency caused by client socket starvation on checkout-api. Restarting Redis triggers a cold-cache stampede [INC-2026-104].",
      x: 520,
      y: 22,
    },
    {
      id: "pgbouncer-pool",
      label: "pgbouncer-pool",
      role: "Connection Multiplexer",
      status: "critical",
      alert_type: "root_cause_path",
      metric: "Wait Queue: 1,180",
      detail:
        "Transaction pool exhausted because idle-in-transaction PIDs hold advisory locks on checkout-db-primary.",
      x: 520,
      y: 136,
    },
    {
      id: "checkout-db-primary",
      label: "checkout-db-primary",
      role: "PostgreSQL Primary",
      status: "root_cause",
      alert_type: "upstream_root_cause",
      metric: "Blocked Locks: 47 PIDs",
      detail:
        "TRUE UPSTREAM ROOT CAUSE: Stalled reconciliation batch holding row locks on orders_tx.",
      x: 750,
      y: 136,
    },
  ],
  edges: [],
};

// Fixed architectural positions so SVG Bezier pulses and glassmorphic nodes align cleanly
const NODE_POSITIONS: Record<string, { x: number; y: number }> = {
  "api-gateway": { x: 20, y: 136 },
  "auth-service": { x: 265, y: 22 },
  "checkout-api": { x: 265, y: 136 },
  "payments-worker": { x: 265, y: 252 },
  "redis-session-cache": { x: 520, y: 22 },
  "pgbouncer-pool": { x: 520, y: 136 },
  "checkout-db-primary": { x: 750, y: 136 },
};

const SVG_CONNECTIONS = [
  {
    id: "gw-auth",
    d: "M 220 168 C 245 168, 240 66, 265 66",
    color: "#10B981",
    label: "JWT Verify",
    lx: 228,
    ly: 105,
    kind: "normal",
  },
  {
    id: "gw-checkout",
    d: "M 220 180 L 265 180",
    color: "#818CF8",
    label: "504 Cascade",
    lx: 242,
    ly: 168,
    kind: "impacted",
  },
  {
    id: "checkout-redis",
    d: "M 465 168 C 495 168, 490 66, 520 66",
    color: "#F59E0B",
    label: "Decoy Alert",
    lx: 492,
    ly: 104,
    kind: "decoy",
  },
  {
    id: "checkout-pgbouncer",
    d: "M 465 180 L 520 180",
    color: "#F43F5E",
    label: "Pool Wait",
    lx: 492,
    ly: 168,
    kind: "root_cause",
  },
  {
    id: "checkout-payments",
    d: "M 365 224 L 365 252",
    color: "#10B981",
    label: "Kafka",
    lx: 392,
    ly: 242,
    kind: "normal",
  },
  {
    id: "pgbouncer-db",
    d: "M 720 180 L 750 180",
    color: "#F43F5E",
    label: "Row Locks",
    lx: 735,
    ly: 168,
    kind: "root_cause",
  },
];

const STATUS_STYLES: Record<
  TopologyNode["status"],
  {
    card: string;
    badge: string;
    label: string;
    dot: string;
    metricText: string;
  }
> = {
  root_cause: {
    card: "border-rose-400/50 bg-slate-900/90 shadow-[0_0_28px_rgba(244,63,94,0.28)]",
    badge: "bg-rose-500/20 text-rose-300 border border-rose-400/40",
    label: "ROOT CAUSE",
    dot: "bg-rose-400 shadow-[0_0_10px_#fb7185]",
    metricText: "text-rose-300",
  },
  decoy: {
    card: "border-amber-400/50 bg-slate-900/90 shadow-[0_0_24px_rgba(245,158,11,0.22)]",
    badge: "bg-amber-500/20 text-amber-300 border border-amber-400/40",
    label: "DECOY TRAP",
    dot: "bg-amber-400 shadow-[0_0_10px_#fbbf24]",
    metricText: "text-amber-300",
  },
  critical: {
    card: "border-rose-400/35 bg-slate-900/85 shadow-[0_0_20px_rgba(244,63,94,0.15)]",
    badge: "bg-rose-500/15 text-rose-300 border border-rose-400/30",
    label: "BLAST RADIUS",
    dot: "bg-rose-400",
    metricText: "text-rose-300",
  },
  degraded: {
    card: "border-amber-400/35 bg-slate-900/85",
    badge: "bg-amber-500/15 text-amber-300 border border-amber-400/30",
    label: "SYMPTOM",
    dot: "bg-amber-400",
    metricText: "text-amber-300",
  },
  healthy: {
    card: "border-emerald-400/30 bg-slate-900/85",
    badge: "bg-emerald-500/15 text-emerald-300 border border-emerald-400/30",
    label: "HEALTHY",
    dot: "bg-emerald-400 shadow-[0_0_8px_#34d399]",
    metricText: "text-emerald-300",
  },
};

export default function CommandCenterPage() {
  const { health, simulateOutage } = useAegis();
  const [topology, setTopology] =
    useState<TopologyResponse>(FALLBACK_TOPOLOGY);
  const [selectedNode, setSelectedNode] = useState<TopologyNode | null>(
    FALLBACK_TOPOLOGY.nodes.find((n) => n.status === "root_cause") || null
  );
  const [patrolEnabled, setPatrolEnabled] = useState<boolean>(false);
  const [runningPatrol, setRunningPatrol] = useState<boolean>(false);
  const [patrolLogs, setPatrolLogs] = useState<PatrolStepResponse[]>([]);
  const [customAlert, setCustomAlert] = useState<string>("");

  useEffect(() => {
    api
      .getTopology()
      .then((data) => {
        setTopology(data);
        const rootNode =
          data.nodes.find((n) => n.status === "root_cause") || data.nodes[0];
        setSelectedNode(rootNode || null);
      })
      .catch(() => {});
  }, []);

  const triggerPatrolCycle = useCallback(
    async (overrideAlert?: string) => {
      setRunningPatrol(true);
      try {
        const res = await api.runPatrolStep(
          simulateOutage,
          overrideAlert?.trim() ? overrideAlert.trim() : undefined
        );
        setPatrolLogs((prev) => [res, ...prev].slice(0, 5));
      } catch {
        // Ignore transient UI error when backend is offline
      } finally {
        setRunningPatrol(false);
      }
    },
    [simulateOutage]
  );

  useEffect(() => {
    if (!patrolEnabled) return;
    triggerPatrolCycle();
    const timer = setInterval(() => {
      triggerPatrolCycle();
    }, 8000);
    return () => clearInterval(timer);
  }, [patrolEnabled, triggerPatrolCycle]);

  const totalMemories =
    health?.hindsight?.total_memories ?? topology?.total_memories ?? 4;

  const activeEngineName = simulateOutage
    ? "qwen/qwen3-32b"
    : health?.groq?.active_model || "openai/gpt-oss-120b";

  return (
    <div className="space-y-8">
      {/* Page Hero Header */}
      <div className="flex flex-wrap items-end justify-between gap-5">
        <div>
          <div className="inline-flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-indigo-300 bg-indigo-500/15 border border-indigo-400/30 px-3 py-1 rounded-full mb-3">
            <Sparkles className="h-3.5 w-3.5 text-cyan-300" />
            <span>Autonomous Experiential Incident Control Plane</span>
          </div>
          <h1 className="font-display text-3xl font-bold tracking-tight text-slate-50">
            Autonomous Agent Command Center
          </h1>
          <p className="text-base text-slate-300 mt-1.5 max-w-2xl">
            Real-time blast-radius isolation, noisy decoy suppression, and Hindsight experiential patrol across production services.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <button
            onClick={() => setPatrolEnabled((v) => !v)}
            className={`inline-flex items-center gap-2.5 px-4 py-2.5 rounded-xl text-sm font-semibold border transition-all duration-300 ${
              patrolEnabled
                ? "bg-emerald-500/20 text-emerald-200 border-emerald-400/50 shadow-[0_0_24px_rgba(16,185,129,0.28)]"
                : "bg-slate-900/80 text-slate-200 border-white/15 hover:border-indigo-400/40"
            }`}
          >
            <Radio
              className={`h-4 w-4 ${patrolEnabled ? "animate-pulse text-emerald-300" : ""}`}
            />
            <span>
              Autonomous Patrol: {patrolEnabled ? "ACTIVE" : "PAUSED"}
            </span>
          </button>

          <button
            onClick={() => triggerPatrolCycle(customAlert)}
            disabled={runningPatrol}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl text-sm font-semibold bg-gradient-to-r from-indigo-500 to-cyan-500 text-white hover:from-indigo-400 hover:to-cyan-400 disabled:opacity-60 transition-all shadow-[0_8px_24px_rgba(99,102,241,0.35)]"
          >
            <Play className="h-4 w-4" />
            <span>
              {runningPatrol ? "Running Cycle..." : "Run Patrol Step"}
            </span>
          </button>
        </div>
      </div>

      {/* KPI Strip */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
        <div className="enterprise-card enterprise-card-interactive p-6">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold text-slate-400 uppercase tracking-wider">
              Hindsight Memories
            </span>
            <div className="h-9 w-9 rounded-lg bg-cyan-500/15 border border-cyan-400/30 flex items-center justify-center">
              <Brain className="h-5 w-5 text-cyan-300" />
            </div>
          </div>
          <div className="mt-3 font-display text-3xl font-bold text-slate-50 tabular-nums">
            {totalMemories}
          </div>
          <div className="mt-1.5 text-sm text-cyan-300 font-medium">
            {health?.hindsight?.connected
              ? "Synced with Hindsight Cloud"
              : "Local Mirror + Cloud Ready"}
          </div>
        </div>

        <div className="enterprise-card enterprise-card-interactive p-6">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold text-slate-400 uppercase tracking-wider">
              Blame-Loop Traps Guarded
            </span>
            <div className="h-9 w-9 rounded-lg bg-rose-500/15 border border-rose-400/30 flex items-center justify-center">
              <ShieldBan className="h-5 w-5 text-rose-300" />
            </div>
          </div>
          <div className="mt-3 font-display text-3xl font-bold text-slate-50 tabular-nums">
            {patrolLogs.length > 0 ? patrolLogs.length : totalMemories}
          </div>
          <div className="mt-1.5 text-sm text-rose-300 font-medium">
            TF-IDF Similarity Penalty Active
          </div>
        </div>

        <div className="enterprise-card enterprise-card-interactive p-6">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold text-slate-400 uppercase tracking-wider">
              Projected MTTR Gain
            </span>
            <div className="h-9 w-9 rounded-lg bg-emerald-500/15 border border-emerald-400/30 flex items-center justify-center">
              <Clock className="h-5 w-5 text-emerald-300" />
            </div>
          </div>
          <div className="mt-3 font-display text-3xl font-bold text-emerald-300 tabular-nums">
            92m → 14m
          </div>
          <div className="mt-1.5 text-sm text-slate-300 font-medium">
            84% faster root-cause isolation
          </div>
        </div>

        <div className="enterprise-card enterprise-card-interactive p-6">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold text-slate-400 uppercase tracking-wider">
              Reasoning Engine
            </span>
            <div className="h-9 w-9 rounded-lg bg-indigo-500/15 border border-indigo-400/30 flex items-center justify-center">
              <Cpu className="h-5 w-5 text-indigo-300" />
            </div>
          </div>
          <div className="mt-3 text-lg xl:text-xl font-mono font-bold text-slate-50 break-words leading-snug">
            {activeEngineName}
          </div>
          <div className="mt-2 text-sm text-indigo-300 font-medium">
            4-Tier Self-Healing Failover
          </div>
        </div>
      </div>

      {/* Topology + Node Inspector */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
        {/* Interactive Glowing SVG + 3D Glass Topology */}
        <div className="xl:col-span-8 enterprise-card p-6 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <div className="h-10 w-10 rounded-xl bg-indigo-500/15 border border-indigo-400/30 flex items-center justify-center">
                <Network className="h-5 w-5 text-indigo-300" />
              </div>
              <div>
                <h2 className="font-display text-lg font-bold text-slate-50">
                  Service Dependency & Blast-Radius Topology
                </h2>
                <p className="text-sm text-slate-400">
                  Click any glowing node to inspect upstream root cause vs. noisy downstream decoys.
                </p>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2 text-xs font-semibold">
              <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-rose-500/15 text-rose-300 border border-rose-400/30">
                <span className="h-2 w-2 rounded-full bg-rose-400 shadow-[0_0_8px_#fb7185]" />
                Root Cause
              </span>
              <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-amber-500/15 text-amber-300 border border-amber-400/30">
                <span className="h-2 w-2 rounded-full bg-amber-400 shadow-[0_0_8px_#fbbf24]" />
                Decoy Trap
              </span>
              <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-emerald-500/15 text-emerald-300 border border-emerald-400/30">
                <span className="h-2 w-2 rounded-full bg-emerald-400 shadow-[0_0_8px_#34d399]" />
                Healthy
              </span>
            </div>
          </div>

          {/* Interactive SVG + Glass Nodes Canvas */}
          <div className="dot-grid-canvas rounded-2xl border border-white/10 overflow-x-auto p-2">
            <div className="relative min-w-[955px] h-[360px]">
              <svg
                className="absolute inset-0 w-full h-full pointer-events-none"
                viewBox="0 0 960 360"
              >
                <defs>
                  <filter id="glow-line" x="-20%" y="-20%" width="140%" height="140%">
                    <feGaussianBlur stdDeviation="2.5" result="coloredBlur" />
                    <feMerge>
                      <feMergeNode in="coloredBlur" />
                      <feMergeNode in="SourceGraphic" />
                    </feMerge>
                  </filter>
                </defs>

                {SVG_CONNECTIONS.map((conn) => (
                  <g key={conn.id}>
                    {/* Base subtle track */}
                    <path
                      d={conn.d}
                      fill="none"
                      stroke={conn.color}
                      strokeOpacity={0.22}
                      strokeWidth={3}
                    />
                    {/* Animated dashed data-flow pulse */}
                    <path
                      d={conn.d}
                      fill="none"
                      stroke={conn.color}
                      strokeWidth={conn.kind === "root_cause" ? 2.5 : 2}
                      filter="url(#glow-line)"
                      className={
                        conn.kind === "normal"
                          ? "animate-flow-pulse-slow"
                          : "animate-flow-pulse"
                      }
                    />
                    {/* Edge Label */}
                    <rect
                      x={conn.lx - 38}
                      y={conn.ly - 10}
                      width={76}
                      height={18}
                      rx={6}
                      fill="#0B1120"
                      stroke="rgba(255,255,255,0.15)"
                    />
                    <text
                      x={conn.lx}
                      y={conn.ly + 2.5}
                      textAnchor="middle"
                      fontSize="10"
                      fontWeight="700"
                      fill="#E2E8F0"
                    >
                      {conn.label}
                    </text>
                  </g>
                ))}
              </svg>

              {/* Glowing Glassmorphic Interactive Nodes */}
              {topology.nodes.map((node) => {
                const pos = NODE_POSITIONS[node.id] || {
                  x: node.x,
                  y: node.y,
                };
                const st = STATUS_STYLES[node.status] || STATUS_STYLES.healthy;
                const isSelected = selectedNode?.id === node.id;
                return (
                  <button
                    key={node.id}
                    onClick={() => setSelectedNode(node)}
                    style={{ left: `${pos.x}px`, top: `${pos.y}px` }}
                    className={`absolute w-[200px] h-[88px] text-left rounded-xl border p-3 backdrop-blur-xl transition-all duration-200 hover:-translate-y-0.5 ${
                      st.card
                    } ${
                      isSelected
                        ? "ring-2 ring-cyan-400 border-cyan-300/70 shadow-[0_0_30px_rgba(6,182,212,0.32)]"
                        : "hover:border-white/30"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-xs font-bold text-slate-50 truncate">
                        {node.label}
                      </span>
                      <span
                        className={`h-2.5 w-2.5 rounded-full shrink-0 ${st.dot}`}
                      />
                    </div>
                    <div className="text-[11px] text-slate-400 mt-0.5 truncate">
                      {node.role}
                    </div>
                    <div className="mt-2 flex items-center justify-between gap-1.5">
                      <span
                        className={`text-[10px] font-bold px-2 py-0.5 rounded ${st.badge}`}
                      >
                        {st.label}
                      </span>
                      <span
                        className={`font-mono text-[11px] font-semibold truncate ${st.metricText}`}
                      >
                        {node.metric}
                      </span>
                    </div>
                  </button>
                );
              })}
            </div>
          </div>
        </div>

        {/* Selected Node Inspector */}
        <div className="xl:col-span-4 enterprise-card p-6 flex flex-col justify-between space-y-6">
          <div className="space-y-5">
            <div className="flex items-center justify-between border-b border-white/10 pb-4">
              <span className="text-xs font-bold uppercase tracking-wider text-slate-400">
                Node Telemetry Inspector
              </span>
              {selectedNode && (
                <span
                  className={`text-xs font-bold px-3 py-1 rounded-full ${
                    (
                      STATUS_STYLES[selectedNode.status] ||
                      STATUS_STYLES.healthy
                    ).badge
                  }`}
                >
                  {
                    (
                      STATUS_STYLES[selectedNode.status] ||
                      STATUS_STYLES.healthy
                    ).label
                  }
                </span>
              )}
            </div>

            {selectedNode ? (
              <div className="space-y-5">
                <div>
                  <div className="font-mono text-xl font-bold text-slate-50">
                    {selectedNode.label}
                  </div>
                  <div className="text-sm text-slate-400 mt-0.5">
                    {selectedNode.role}
                  </div>
                </div>

                <div className="rounded-xl bg-black/30 border border-white/10 p-4">
                  <div className="text-xs font-bold uppercase tracking-wider text-slate-400">
                    Observed Telemetry Signal
                  </div>
                  <div className="mt-1.5 font-mono text-base font-bold text-cyan-300">
                    {selectedNode.metric}
                  </div>
                </div>

                <div
                  className={`rounded-xl border p-4 text-sm leading-relaxed ${
                    selectedNode.status === "decoy"
                      ? "bg-amber-500/10 border-amber-400/30 text-amber-100"
                      : selectedNode.status === "root_cause"
                      ? "bg-rose-500/10 border-rose-400/30 text-rose-100"
                      : "bg-white/5 border-white/10 text-slate-200"
                  }`}
                >
                  <div className="flex items-center gap-2 font-bold text-xs uppercase tracking-wider mb-2">
                    {selectedNode.status === "decoy" ? (
                      <>
                        <AlertTriangle className="h-4 w-4 text-amber-300" />
                        <span className="text-amber-300">
                          Hindsight Decoy Warning
                        </span>
                      </>
                    ) : selectedNode.status === "root_cause" ? (
                      <>
                        <ShieldAlert className="h-4 w-4 text-rose-300" />
                        <span className="text-rose-300">
                          True Upstream Root Cause
                        </span>
                      </>
                    ) : (
                      <>
                        <Sparkles className="h-4 w-4 text-cyan-300" />
                        <span className="text-cyan-300">
                          Hindsight Assessment
                        </span>
                      </>
                    )}
                  </div>
                  <p className="text-sm leading-relaxed">
                    {selectedNode.detail}
                  </p>
                </div>
              </div>
            ) : (
              <div className="py-12 text-center text-sm text-slate-400">
                Select a topology node to inspect diagnostics.
              </div>
            )}
          </div>

          <div className="pt-4 border-t border-white/10 space-y-3">
            <p className="text-sm text-slate-300 leading-relaxed">
              Hindsight blocks restarts on{" "}
              <span className="font-mono font-semibold text-amber-300">
                redis-session-cache
              </span>{" "}
              and isolates{" "}
              <span className="font-mono font-semibold text-rose-300">
                checkout-db-primary
              </span>
              .
            </p>
            <Link
              href="/triage"
              className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl text-sm font-semibold bg-white/10 text-slate-50 border border-white/15 hover:bg-indigo-500/20 hover:border-indigo-400/40 transition-all"
            >
              <GitCompareArrows className="h-4 w-4 text-cyan-300" />
              <span>Compare Cold-Start vs. Hindsight</span>
            </Link>
          </div>
        </div>
      </div>

      {/* Autonomous Patrol Reasoning Stream */}
      <div className="enterprise-card p-6 space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="font-display text-lg font-bold text-slate-50">
              Autonomous Agent Reasoning Loop (Observe → Recall → Penalize Trap → Act → Retain)
            </h2>
            <p className="text-sm text-slate-400 mt-0.5">
              Enable Autonomous Patrol Mode or inject an alert below to watch AEGIS execute its experiential memory cycle.
            </p>
          </div>

          <div className="flex items-center gap-2.5 w-full sm:w-auto">
            <input
              type="text"
              value={customAlert}
              onChange={(e) => setCustomAlert(e.target.value)}
              placeholder="Inject custom alert (e.g. checkout-api 504 + redis latency)"
              className="w-full sm:w-80 px-4 py-2.5 text-sm rounded-xl border border-white/15 bg-black/30 text-slate-100 placeholder:text-slate-500 focus:outline-none focus:ring-2 focus:ring-indigo-400/60"
            />
            <button
              onClick={() => triggerPatrolCycle(customAlert)}
              disabled={runningPatrol}
              className="px-4 py-2.5 rounded-xl text-sm font-semibold bg-white/10 text-slate-50 border border-white/15 hover:bg-white/15 shrink-0 disabled:opacity-60 transition-colors"
            >
              Inject Alert
            </button>
          </div>
        </div>

        {patrolLogs.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-white/15 bg-black/25 p-10 text-center">
            <Radio className="h-8 w-8 text-cyan-300 mx-auto mb-3" />
            <div className="font-display text-base font-bold text-slate-100">
              Patrol stream ready
            </div>
            <p className="text-sm text-slate-400 mt-1.5 max-w-lg mx-auto">
              Click <strong className="text-slate-200">Autonomous Patrol</strong> or{" "}
              <strong className="text-slate-200">Run Patrol Step</strong> to watch AEGIS ingest telemetry, query Hindsight memory, penalize blame-loop traps, and execute verified fixes.
            </p>
          </div>
        ) : (
          <div className="space-y-4">
            {patrolLogs.map((log) => (
              <div
                key={log.cycle_id}
                className="rounded-2xl border border-white/10 bg-black/30 p-5 space-y-4"
              >
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="flex flex-wrap items-center gap-2.5">
                    <span className="font-mono text-xs font-bold px-2.5 py-1 rounded-md bg-indigo-500/20 text-indigo-300 border border-indigo-400/30">
                      {log.cycle_id}
                    </span>
                    <span className="font-mono text-sm font-bold text-slate-100">
                      {log.service}
                    </span>
                    {log.matched_memory && (
                      <span className="font-mono text-xs font-semibold px-2.5 py-1 rounded-md bg-cyan-500/15 text-cyan-300 border border-cyan-400/30">
                        Matched {log.matched_memory.memory_id}
                      </span>
                    )}
                  </div>
                  <div className="flex items-center gap-3 text-xs">
                    <span className="font-bold text-rose-300 bg-rose-500/15 px-3 py-1 rounded-md border border-rose-400/30">
                      Trap Penalty: {log.trap_blocked.penalty_score}
                    </span>
                    <span className="font-mono text-slate-400">
                      {log.model_used} (T{log.tier_used})
                    </span>
                  </div>
                </div>

                {/* 5-Stage Horizontal Pipeline */}
                <div className="grid grid-cols-1 md:grid-cols-5 gap-3">
                  {log.steps.map((step, i) => {
                    const isTrap = step.status === "blocked_trap";
                    return (
                      <div
                        key={step.stage}
                        className={`rounded-xl border p-4 flex flex-col justify-between ${
                          isTrap
                            ? "border-rose-400/40 bg-rose-500/10"
                            : "border-white/10 bg-slate-900/70"
                        }`}
                      >
                        <div className="flex items-center justify-between gap-1 mb-2">
                          <span
                            className={`text-xs font-bold uppercase tracking-wider flex items-center gap-1.5 ${
                              isTrap ? "text-rose-300" : "text-indigo-300"
                            }`}
                          >
                            {isTrap ? (
                              <ShieldBan className="h-4 w-4" />
                            ) : (
                              <CheckCircle2 className="h-4 w-4 text-emerald-300" />
                            )}
                            {i + 1}. {step.stage}
                          </span>
                        </div>
                        <p className="text-xs text-slate-300 leading-relaxed">
                          {step.summary}
                        </p>
                      </div>
                    );
                  })}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
