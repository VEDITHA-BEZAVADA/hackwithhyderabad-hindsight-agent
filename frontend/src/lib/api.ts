const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export interface HealthResponse {
  status: string;
  project: string;
  team: string;
  hindsight: {
    connected: boolean;
    bank_id: string;
    base_url: string;
    total_memories: number;
    mode?: string;
    latency_ms?: number | null;
    detail?: string;
  };
  groq: {
    configured: boolean;
    active_tier: number;
    active_model: string;
    tiers: Array<{ tier: number; model: string; label: string }>;
  };
}

export interface TopologyNode {
  id: string;
  label: string;
  role: string;
  status: "healthy" | "degraded" | "critical" | "decoy" | "root_cause";
  alert_type: string;
  metric: string;
  detail: string;
  x: number;
  y: number;
}

export interface TopologyEdge {
  from: string;
  to: string;
  type: "normal" | "impacted" | "decoy" | "root_cause";
  label: string;
}

export interface TopologyResponse {
  incident_title: string;
  nodes: TopologyNode[];
  edges: TopologyEdge[];
  total_memories: number;
}

export interface MemoryRecord {
  memory_id: string;
  title: string;
  service: string;
  severity: string;
  occurred_at: string;
  symptoms: string[];
  decoy_alert: string;
  failed_trap: {
    action: string;
    outcome: string;
    mttr_impact_minutes?: number;
    keywords?: string[];
  };
  root_cause: string;
  verified_fix: string;
  mttr_without_memory_mins: number;
  mttr_with_memory_mins: number;
  similarity_score?: number;
  source?: string;
  tags?: string[];
}

export interface ScenarioSummary {
  id: string;
  name: string;
  service: string;
  severity: string;
  alert_summary: string;
  noisy_symptoms: string[];
}

export interface ActionScore {
  action: string;
  status: "BLOCKED_TRAP" | "VERIFIED_SAFE";
  tfidf_similarity: number;
  penalty_score: number;
  matched_memory_id: string | null;
  reason: string;
}

export interface FailoverTraceItem {
  tier: number;
  model: string;
  label: string;
  status: string;
  http_status: number;
  latency_ms: number;
  note: string;
}

export interface TriageCompareResponse {
  scenario: ScenarioSummary & {
    candidate_actions: string[];
    suggested_retain_record: Record<string, unknown>;
  };
  cold_start: {
    title: string;
    suspected_cause: string;
    recommended_action: string;
    reasoning: string;
    falls_for_trap: boolean;
    trap_warning: string;
    projected_mttr_mins: number;
    confidence: number;
    model_used: string;
    tier_used: number;
  };
  aegis_with_memory: {
    title: string;
    root_cause: string;
    recommended_action: string;
    reasoning: string;
    blocked_traps: ActionScore[];
    verified_actions: ActionScore[];
    action_scores: ActionScore[];
    recalled_memories: MemoryRecord[];
    reflection: string;
    hindsight_cloud_recall: Record<string, unknown>;
    hindsight_cloud_reflect: Record<string, unknown>;
    projected_mttr_mins: number;
    mttr_saved_mins: number;
    confidence: number;
    model_used: string;
    tier_used: number;
    failover_trace: FailoverTraceItem[];
  };
}

export interface PatrolStepItem {
  stage: string;
  status: string;
  timestamp: string;
  summary: string;
}

export interface PatrolStepResponse {
  cycle_id: string;
  service: string;
  alert: string;
  matched_memory: MemoryRecord | null;
  trap_blocked: ActionScore;
  model_used: string;
  tier_used: number;
  steps: PatrolStepItem[];
}

export interface CopilotChatResponse {
  reply: string;
  cited_memories: MemoryRecord[];
  reflection: string;
  model_used: string;
  tier_used: number;
  failover_trace: FailoverTraceItem[];
  hindsight_cloud_recall: Record<string, unknown>;
}

export interface IngestResponse {
  extracted: MemoryRecord;
  retain_result: {
    status: string;
    bank_id?: string;
    memory: MemoryRecord;
    hindsight_cloud?: Record<string, unknown>;
    total_memories?: number;
  };
  model_used: string;
  tier_used: number;
  failover_triggered: boolean;
  failover_trace: FailoverTraceItem[];
}

export interface ChaosProbeResponse {
  content: string;
  tier_used: number;
  model_used: string;
  failover_triggered: boolean;
  trace: FailoverTraceItem[];
}

async function request<T>(
  path: string,
  options?: RequestInit,
  timeoutMs = 15000
): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const res = await fetch(`${API_BASE}${path}`, {
      ...options,
      signal: controller.signal,
      headers: {
        "Content-Type": "application/json",
        ...(options?.headers || {}),
      },
      cache: "no-store",
    });
    if (!res.ok) {
      const text = await res.text();
      throw new Error(`API ${res.status}: ${text || res.statusText}`);
    }
    return (await res.json()) as T;
  } finally {
    clearTimeout(timer);
  }
}

export const api = {
  getHealth: (force = false) =>
    request<HealthResponse>(
      `/api/health${force ? "?force=true" : ""}`,
      undefined,
      4500
    ),
  getTopology: () => request<TopologyResponse>("/api/topology"),
  getScenarios: () =>
    request<{ scenarios: ScenarioSummary[] }>("/api/scenarios"),
  compareTriage: (scenarioId: string, simulatePrimaryOutage: boolean) =>
    request<TriageCompareResponse>("/api/triage/compare", {
      method: "POST",
      body: JSON.stringify({
        scenario_id: scenarioId,
        simulate_primary_outage: simulatePrimaryOutage,
      }),
    }),
  getMemories: (q?: string) =>
    request<{ bank_id: string; total: number; memories: MemoryRecord[] }>(
      `/api/memories${q ? `?q=${encodeURIComponent(q)}` : ""}`
    ),
  retainMemory: (memory: Record<string, unknown>) =>
    request<{
      status: string;
      bank_id: string;
      memory: MemoryRecord;
      hindsight_cloud: Record<string, unknown>;
      total_memories: number;
    }>("/api/memories/retain", {
      method: "POST",
      body: JSON.stringify({ memory }),
    }),
  runPatrolStep: (
    simulatePrimaryOutage: boolean,
    alertText?: string,
    service?: string
  ) =>
    request<PatrolStepResponse>("/api/patrol/step", {
      method: "POST",
      body: JSON.stringify({
        alert_text: alertText,
        service,
        simulate_primary_outage: simulatePrimaryOutage,
      }),
    }),
  copilotChat: (message: string, simulatePrimaryOutage: boolean) =>
    request<CopilotChatResponse>("/api/copilot/chat", {
      method: "POST",
      body: JSON.stringify({
        message,
        simulate_primary_outage: simulatePrimaryOutage,
      }),
    }),
  ingestPostmortem: (
    rawText: string,
    autoRetain: boolean,
    simulatePrimaryOutage: boolean
  ) =>
    request<IngestResponse>("/api/postmortems/ingest", {
      method: "POST",
      body: JSON.stringify({
        raw_text: rawText,
        auto_retain: autoRetain,
        simulate_primary_outage: simulatePrimaryOutage,
      }),
    }),
  runChaosTest: (simulatePrimaryOutage: boolean, prompt?: string) =>
    request<ChaosProbeResponse>("/api/chaos/test", {
      method: "POST",
      body: JSON.stringify({
        simulate_primary_outage: simulatePrimaryOutage,
        prompt:
          prompt ||
          "Summarize the verified mitigation for checkout-api 504 with Redis latency decoy.",
      }),
    }),
};
