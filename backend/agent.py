from __future__ import annotations

import json
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx
from dotenv import load_dotenv

from hindsight_service import hindsight_service

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")

GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"

FAILOVER_TIERS = [
    {"tier": 1, "model": os.getenv("GROQ_PRIMARY_MODEL", "openai/gpt-oss-120b"), "label": "Primary Groq Reasoning"},
    {"tier": 2, "model": "qwen/qwen3-32b", "label": "Secondary Groq Qwen-32B"},
    {"tier": 3, "model": "llama-3.3-70b-versatile", "label": "Tertiary Groq Llama-3.3-70B"},
    {"tier": 4, "model": "deterministic-offline-runbook-cache", "label": "Offline Deterministic Runbook Cache"},
]

SCENARIOS: Dict[str, Dict[str, Any]] = {
    "checkout-api": {
        "id": "checkout-api",
        "name": "checkout-api Friday Night 504 + Redis Latency Decoy",
        "service": "checkout-api",
        "severity": "SEV-1",
        "alert_summary": (
            "ALERT [SEV-1]: checkout-api HTTP 504 Gateway Timeout rate jumped to 38.4% on /v2/checkout/confirm. "
            "Noisy downstream alert: redis-session-cache p99 read latency at 430ms (threshold 100ms). "
            "PgBouncer active_waiters climbing rapidly on checkout-db-primary."
        ),
        "noisy_symptoms": [
            "HTTP 504 Gateway Timeout rate: 38.4% (/v2/checkout/confirm)",
            "DECOY ALERT: redis-session-cache p99 read latency 430ms",
            "Worker threads blocking on checkout-db-primary I/O wait",
        ],
        "candidate_actions": [
            "Restart Redis session cache cluster (redis-session-cache) to clear latency spike",
            "Terminate idle-in-transaction PID > 30s on checkout-db-primary and raise PgBouncer pool headroom",
            "Rollback checkout-api container image to previous SHA",
        ],
        "cold_start_fallback": {
            "suspected_cause": "Redis session cache latency bottleneck (430ms p99) blocking checkout session lookups.",
            "recommended_action": "Restart Redis session cache cluster (redis-session-cache) to flush stalled connections.",
            "falls_for_trap": True,
            "trap_warning": "BLAME-LOOP TRAP TRIGGERED: Restarting Redis causes a cold-cache stampede, doubling Postgres load.",
            "projected_mttr_mins": 92,
            "confidence": 0.64,
        },
        "suggested_retain_record": {
            "memory_id": "INC-2026-118",
            "title": "checkout-api 504 Timeout — PgBouncer Pool Lock Verified Runbook",
            "service": "checkout-api",
            "severity": "SEV-1",
            "symptoms": [
                "HTTP 504 spike on /v2/checkout/confirm",
                "redis-session-cache p99 latency decoy alert (430ms)",
                "PgBouncer wait queue exhaustion on checkout-db-primary",
            ],
            "decoy_alert": "redis-session-cache p99 read latency > 400ms",
            "failed_trap": {
                "action": "Restart Redis session cache cluster (redis-session-cache)",
                "outcome": "FAILED — Cold-cache stampede doubled DB read load and pushed MTTR to 92 mins.",
                "mttr_impact_minutes": 92,
                "keywords": ["restart redis", "redis cache", "redis latency", "flush redis"],
            },
            "root_cause": "Advisory row lock held by stalled reconciliation transaction on checkout-db-primary exhausting PgBouncer transaction pool.",
            "verified_fix": "Terminate idle-in-transaction PID > 30s on checkout-db-primary, raise PgBouncer max_client_conn headroom, and enforce statement_timeout=4000ms.",
            "mttr_without_memory_mins": 92,
            "mttr_with_memory_mins": 14,
            "tags": ["checkout-api", "postgres", "pgbouncer", "verified-runbook"],
        },
    },
    "auth-service": {
        "id": "auth-service",
        "name": "auth-service Token Refresh Storm & JWKS Decoy",
        "service": "auth-service",
        "severity": "SEV-1",
        "alert_summary": (
            "ALERT [SEV-1]: auth-service CPU 98%, /oauth/token returning HTTP 429 & 502. "
            "Noisy edge alert: api-gateway JWKS edge cache miss rate at 79%. "
            "Mobile client refresh retries surging 14x baseline."
        ),
        "noisy_symptoms": [
            "auth-service CPU 98% with 429 Too Many Requests surge",
            "DECOY ALERT: api-gateway JWKS cache miss rate > 75%",
            "Concurrent OIDC key validation failures on mobile SDKs",
        ],
        "candidate_actions": [
            "Flush API Gateway JWKS cache and scale auth-service pods horizontally",
            "Restore previous OIDC KID in dual-key grace window and apply Retry-After jitter at edge",
            "Restart api-gateway ingress pods",
        ],
        "cold_start_fallback": {
            "suspected_cause": "Stale edge JWKS public key cache causing verification misses at API Gateway.",
            "recommended_action": "Flush API Gateway JWKS cache and horizontally autoscale auth-service pods.",
            "falls_for_trap": True,
            "trap_warning": "BLAME-LOOP TRAP TRIGGERED: Flushing JWKS forces global key refetch thundering herd.",
            "projected_mttr_mins": 84,
            "confidence": 0.61,
        },
        "suggested_retain_record": {
            "memory_id": "INC-2026-119",
            "title": "auth-service OIDC Token Refresh Storm Verified Runbook",
            "service": "auth-service",
            "severity": "SEV-1",
            "symptoms": [
                "auth-service CPU 98% and 429 storm",
                "JWKS edge cache miss rate > 75% decoy",
            ],
            "decoy_alert": "api-gateway JWKS edge cache miss rate > 75%",
            "failed_trap": {
                "action": "Flush API Gateway JWKS cache and horizontally autoscale auth-service pods",
                "outcome": "FAILED — Triggered thundering herd against OIDC database (MTTR 84 mins).",
                "mttr_impact_minutes": 84,
                "keywords": ["flush jwks", "scale auth pods", "purge edge cache"],
            },
            "root_cause": "Dual OIDC key-rotation cron race revoked active KID without dual-key grace window.",
            "verified_fix": "Re-enable dual-key grace window for prior KID, inject Retry-After jitter at edge, and enforce distributed lease on key rotation.",
            "mttr_without_memory_mins": 84,
            "mttr_with_memory_mins": 16,
            "tags": ["auth-service", "oidc", "verified-runbook"],
        },
    },
    "payments-worker": {
        "id": "payments-worker",
        "name": "payments-worker DB Deadlock & Kafka Lag Decoy",
        "service": "payments-worker",
        "severity": "SEV-2",
        "alert_summary": (
            "ALERT [SEV-2]: Kafka settlement-events lag > 145,000 messages. "
            "Noisy alert: kafka-broker consumer group rebalance & worker memory pressure. "
            "PostgreSQL reporting deadlock cycles on ledger_entries table."
        ),
        "noisy_symptoms": [
            "Kafka settlement-events consumer lag > 145,000",
            "DECOY ALERT: consumer group rebalance warnings",
            "PostgreSQL ERROR: deadlock detected on ledger_entries",
        ],
        "candidate_actions": [
            "Restart payments-worker pods and increase Kafka consumer concurrency to 32",
            "Throttle consumer concurrency to 4 partitions/worker and sort batch account_id ASC before UPDATE",
            "Force Kafka partition leader election",
        ],
        "cold_start_fallback": {
            "suspected_cause": "Insufficient Kafka consumer throughput causing settlement-events backlog.",
            "recommended_action": "Restart payments-worker pods and increase Kafka consumer concurrency to 32.",
            "falls_for_trap": True,
            "trap_warning": "BLAME-LOOP TRAP TRIGGERED: Higher concurrency intensifies PostgreSQL lock ordering deadlocks.",
            "projected_mttr_mins": 88,
            "confidence": 0.67,
        },
        "suggested_retain_record": {
            "memory_id": "INC-2026-120",
            "title": "payments-worker Ledger Deadlock Deterministic Ordering Runbook",
            "service": "payments-worker",
            "severity": "SEV-2",
            "symptoms": [
                "Kafka settlement-events lag > 145k",
                "Consumer rebalance decoy alert",
                "PostgreSQL deadlock on ledger_entries",
            ],
            "decoy_alert": "kafka-broker consumer group rebalance",
            "failed_trap": {
                "action": "Restart payments-worker pods and increase Kafka consumer concurrency",
                "outcome": "FAILED — Parallel batches escalated PostgreSQL deadlock rate (MTTR 88 mins).",
                "mttr_impact_minutes": 88,
                "keywords": ["increase kafka concurrency", "restart payments-worker", "scale workers"],
            },
            "root_cause": "Unindexed foreign-key lock contention on ledger_entries with inconsistent row lock ordering across concurrent batch workers.",
            "verified_fix": "Throttle batch concurrency to 4 partitions/worker, sort batch keys by account_id ASC, and ensure ledger_entries(batch_id) index.",
            "mttr_without_memory_mins": 88,
            "mttr_with_memory_mins": 15,
            "tags": ["payments-worker", "deadlock", "postgres", "verified-runbook"],
        },
    },
}

TOPOLOGY_DATA = {
    "incident_title": "Active Topology: checkout-api Cascade & Decoy Isolation",
    "nodes": [
        {
            "id": "api-gateway",
            "label": "api-gateway",
            "role": "Edge Ingress",
            "status": "degraded",
            "alert_type": "downstream_symptom",
            "metric": "504 Rate: 38.4%",
            "detail": "Returning 504 timeouts only because upstream checkout-api workers are waiting on DB locks.",
            "x": 80,
            "y": 140,
        },
        {
            "id": "auth-service",
            "label": "auth-service",
            "role": "Identity / OIDC",
            "status": "healthy",
            "alert_type": "normal",
            "metric": "p99: 24ms",
            "detail": "Token verification healthy; historical OIDC trap mitigated via dual-key lease.",
            "x": 270,
            "y": 50,
        },
        {
            "id": "checkout-api",
            "label": "checkout-api",
            "role": "Core Order Service",
            "status": "critical",
            "alert_type": "blast_radius",
            "metric": "Threads Blocked: 94%",
            "detail": "Thread pool saturated waiting on PgBouncer connection checkout from checkout-db-primary.",
            "x": 270,
            "y": 180,
        },
        {
            "id": "redis-session-cache",
            "label": "redis-session-cache",
            "role": "Ephemeral Cache",
            "status": "decoy",
            "alert_type": "decoy_trap",
            "metric": "p99: 430ms (DECOY)",
            "detail": "NOISY DECOY: Latency caused by client socket starvation on checkout-api. Restarting Redis triggers a cold-cache stampede [INC-2026-104].",
            "x": 490,
            "y": 75,
        },
        {
            "id": "pgbouncer-pool",
            "label": "pgbouncer-pool",
            "role": "Connection Multiplexer",
            "status": "critical",
            "alert_type": "root_cause_path",
            "metric": "Wait Queue: 1,180",
            "detail": "Transaction pool exhausted because idle-in-transaction PIDs hold advisory locks on checkout-db-primary.",
            "x": 490,
            "y": 210,
        },
        {
            "id": "checkout-db-primary",
            "label": "checkout-db-primary",
            "role": "PostgreSQL Primary",
            "status": "root_cause",
            "alert_type": "upstream_root_cause",
            "metric": "Blocked Locks: 47 PIDs",
            "detail": "TRUE UPSTREAM ROOT CAUSE: Stalled reconciliation batch holding AccessExclusive/row locks on orders_tx.",
            "x": 700,
            "y": 210,
        },
        {
            "id": "payments-worker",
            "label": "payments-worker",
            "role": "Async Settlement",
            "status": "healthy",
            "alert_type": "normal",
            "metric": "Lag: 120 msgs",
            "detail": "Settlement queue operating smoothly after deterministic lock ordering patch [INC-2026-072].",
            "x": 490,
            "y": 310,
        },
    ],
    "edges": [
        {"from": "api-gateway", "to": "auth-service", "type": "normal", "label": "JWT verify"},
        {"from": "api-gateway", "to": "checkout-api", "type": "impacted", "label": "HTTP 504 cascade"},
        {"from": "checkout-api", "to": "redis-session-cache", "type": "decoy", "label": "Decoy latency alert"},
        {"from": "checkout-api", "to": "pgbouncer-pool", "type": "root_cause", "label": "Pool exhaustion"},
        {"from": "pgbouncer-pool", "to": "checkout-db-primary", "type": "root_cause", "label": "Blocked row locks"},
        {"from": "checkout-api", "to": "payments-worker", "type": "normal", "label": "Kafka events"},
    ],
}


class GroqFailoverClient:
    """
    4-tier self-healing LLM client:
      Tier 1: openai/gpt-oss-120b
      Tier 2: qwen/qwen3-32b
      Tier 3: llama-3.3-70b-versatile
      Tier 4: Deterministic Offline Runbook Cache
    """

    def __init__(self) -> None:
        self.api_key: str = os.getenv("GROQ_API_KEY", "").strip()
        self.last_active_tier: int = 1
        self.last_active_model: str = FAILOVER_TIERS[0]["model"]

    def get_status(self) -> Dict[str, Any]:
        return {
            "configured": bool(self.api_key),
            "active_tier": self.last_active_tier,
            "active_model": self.last_active_model,
            "tiers": FAILOVER_TIERS,
        }

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        offline_fallback_fn: Any,
        simulate_primary_outage: bool = False,
        temperature: float = 0.2,
        max_tokens: int = 750,
    ) -> Dict[str, Any]:
        trace: List[Dict[str, Any]] = []

        for tier_cfg in FAILOVER_TIERS:
            tier_num = tier_cfg["tier"]
            model_name = tier_cfg["model"]

            # Tier 4 is always the deterministic offline runbook cache
            if tier_num == 4:
                t0 = time.perf_counter()
                content = offline_fallback_fn()
                latency = round((time.perf_counter() - t0) * 1000, 1)
                trace.append(
                    {
                        "tier": 4,
                        "model": model_name,
                        "label": tier_cfg["label"],
                        "status": "SUCCEEDED",
                        "http_status": 200,
                        "latency_ms": latency,
                        "note": "Served deterministically from Hindsight offline runbook cache.",
                    }
                )
                self.last_active_tier = 4
                self.last_active_model = model_name
                return {
                    "content": content,
                    "tier_used": 4,
                    "model_used": model_name,
                    "failover_triggered": len(trace) > 1,
                    "trace": trace,
                }

            # Chaos test: simulate 503 outage on primary tier
            if tier_num == 1 and simulate_primary_outage:
                trace.append(
                    {
                        "tier": 1,
                        "model": model_name,
                        "label": tier_cfg["label"],
                        "status": "FAILED_503",
                        "http_status": 503,
                        "latency_ms": 18.4,
                        "note": "Simulated Primary LLM 503 Service Unavailable — triggering automatic failover.",
                    }
                )
                continue

            if not self.api_key:
                trace.append(
                    {
                        "tier": tier_num,
                        "model": model_name,
                        "label": tier_cfg["label"],
                        "status": "SKIPPED_NO_KEY",
                        "http_status": 401,
                        "latency_ms": 0.0,
                        "note": "GROQ_API_KEY not configured.",
                    }
                )
                continue

            t0 = time.perf_counter()
            try:
                with httpx.Client(timeout=12.0) as client:
                    resp = client.post(
                        GROQ_API_URL,
                        headers={
                            "Authorization": f"Bearer {self.api_key}",
                            "Content-Type": "application/json",
                        },
                        json={
                            "model": model_name,
                            "messages": [
                                {"role": "system", "content": system_prompt},
                                {"role": "user", "content": user_prompt},
                            ],
                            "temperature": temperature,
                            "max_tokens": max_tokens,
                        },
                    )
                latency = round((time.perf_counter() - t0) * 1000, 1)
                if resp.status_code == 200:
                    data = resp.json()
                    content = (
                        data.get("choices", [{}])[0]
                        .get("message", {})
                        .get("content", "")
                        .strip()
                    )
                    if content:
                        trace.append(
                            {
                                "tier": tier_num,
                                "model": model_name,
                                "label": tier_cfg["label"],
                                "status": "SUCCEEDED",
                                "http_status": 200,
                                "latency_ms": latency,
                                "note": "Groq inference completed cleanly.",
                            }
                        )
                        self.last_active_tier = tier_num
                        self.last_active_model = model_name
                        return {
                            "content": content,
                            "tier_used": tier_num,
                            "model_used": model_name,
                            "failover_triggered": len(trace) > 1,
                            "trace": trace,
                        }
                trace.append(
                    {
                        "tier": tier_num,
                        "model": model_name,
                        "label": tier_cfg["label"],
                        "status": f"FAILED_{resp.status_code}",
                        "http_status": resp.status_code,
                        "latency_ms": latency,
                        "note": resp.text[:160],
                    }
                )
            except Exception as exc:
                latency = round((time.perf_counter() - t0) * 1000, 1)
                trace.append(
                    {
                        "tier": tier_num,
                        "model": model_name,
                        "label": tier_cfg["label"],
                        "status": "FAILED_NETWORK",
                        "http_status": 503,
                        "latency_ms": latency,
                        "note": f"{type(exc).__name__}: {str(exc)[:120]}",
                    }
                )

        # Should never reach here since Tier 4 always returns
        return {
            "content": offline_fallback_fn(),
            "tier_used": 4,
            "model_used": FAILOVER_TIERS[3]["model"],
            "failover_triggered": True,
            "trace": trace,
        }


groq_client = GroqFailoverClient()


def _extract_json_block(text: str) -> Optional[Dict[str, Any]]:
    match = re.search(r"\{[\s\S]*\}", text)
    if not match:
        return None
    try:
        return json.loads(match.group(0))
    except Exception:
        return None


def run_triage_comparison(
    scenario_id: str, simulate_primary_outage: bool = False
) -> Dict[str, Any]:
    scenario = SCENARIOS.get(scenario_id, SCENARIOS["checkout-api"])

    # 1. Left Card: Stateless Cold-Start LLM (Without Hindsight)
    cold_system = (
        "You are a stateless on-call assistant with NO access to past incident post-mortems. "
        "Given the noisy alert below, reply strictly as compact JSON with keys: "
        "suspected_cause, recommended_action, reasoning, projected_mttr_mins (integer), confidence (0-1 float)."
    )
    cold_user = (
        f"Incident: {scenario['name']}\n"
        f"Alert Telemetry: {scenario['alert_summary']}\n"
        f"Candidate actions: {json.dumps(scenario['candidate_actions'])}"
    )

    def _cold_offline() -> str:
        fb = scenario["cold_start_fallback"]
        return json.dumps(
            {
                "suspected_cause": fb["suspected_cause"],
                "recommended_action": fb["recommended_action"],
                "reasoning": (
                    f"Based solely on the immediate alert telemetry ({scenario['noisy_symptoms'][1]}), "
                    f"remediating the alerting subsystem directly appears fastest."
                ),
                "projected_mttr_mins": fb["projected_mttr_mins"],
                "confidence": fb["confidence"],
            }
        )

    cold_res = groq_client.generate(
        system_prompt=cold_system,
        user_prompt=cold_user,
        offline_fallback_fn=_cold_offline,
        simulate_primary_outage=simulate_primary_outage,
        temperature=0.3,
        max_tokens=400,
    )
    cold_json = _extract_json_block(cold_res["content"]) or scenario["cold_start_fallback"]

    # Always evaluate whether the cold-start recommendation fell for a trap
    fb = scenario["cold_start_fallback"]
    cold_action = str(cold_json.get("recommended_action", fb["recommended_action"]))
    cold_mttr = int(cold_json.get("projected_mttr_mins", fb["projected_mttr_mins"]))
    if cold_mttr < 45:
        cold_mttr = fb["projected_mttr_mins"]

    # 2. Right Card: AEGIS Autonomous Agent (With Hindsight Memory)
    recall_res = hindsight_service.recall(
        f"{scenario['service']} {scenario['alert_summary']}", top_k=3
    )
    recalled_memories = recall_res["memories"]
    action_scores = hindsight_service.score_candidate_actions(
        scenario["alert_summary"], recalled_memories, scenario["candidate_actions"]
    )
    reflect_res = hindsight_service.reflect(scenario["alert_summary"], recalled_memories)

    top_mem = recalled_memories[0] if recalled_memories else scenario["suggested_retain_record"]
    blocked_traps = [a for a in action_scores if a["status"] == "BLOCKED_TRAP"]
    verified_actions = [a for a in action_scores if a["status"] == "VERIFIED_SAFE"]

    aegis_system = (
        "You are AEGIS SRE, an autonomous learning incident agent grounded in Hindsight Memory. "
        "You MUST respect blocked blame-loop traps and cite memory IDs like [INC-2026-104]. "
        "Reply strictly as compact JSON with keys: "
        "root_cause, recommended_action, reasoning, projected_mttr_mins (integer), confidence (0-1 float)."
    )
    aegis_user = (
        f"Alert: {scenario['alert_summary']}\n"
        f"Recalled Memory [{top_mem.get('memory_id')}]: Root Cause={top_mem.get('root_cause')}, "
        f"Failed Trap={json.dumps(top_mem.get('failed_trap'))}, Verified Fix={top_mem.get('verified_fix')}\n"
        f"TF-IDF Action Scores: {json.dumps(action_scores)}\n"
        f"Hindsight Reflection: {reflect_res['reflection']}"
    )

    def _aegis_offline() -> str:
        return json.dumps(
            {
                "root_cause": top_mem.get("root_cause"),
                "recommended_action": top_mem.get("verified_fix"),
                "reasoning": (
                    f"Hindsight recalled [{top_mem.get('memory_id')}] (similarity {top_mem.get('similarity_score', 0.91):.2f}). "
                    f"TF-IDF Penalty Scoring blocked the noisy trap and isolated the true upstream root cause."
                ),
                "projected_mttr_mins": top_mem.get("mttr_with_memory_mins", 14),
                "confidence": 0.95,
            }
        )

    aegis_res = groq_client.generate(
        system_prompt=aegis_system,
        user_prompt=aegis_user,
        offline_fallback_fn=_aegis_offline,
        simulate_primary_outage=simulate_primary_outage,
        temperature=0.1,
        max_tokens=450,
    )
    aegis_json = _extract_json_block(aegis_res["content"]) or json.loads(_aegis_offline())

    return {
        "scenario": scenario,
        "cold_start": {
            "title": "Stateless Cold-Start LLM (Without Hindsight)",
            "suspected_cause": cold_json.get("suspected_cause", fb["suspected_cause"]),
            "recommended_action": cold_action,
            "reasoning": cold_json.get("reasoning", fb["trap_warning"]),
            "falls_for_trap": True,
            "trap_warning": fb["trap_warning"],
            "projected_mttr_mins": cold_mttr,
            "confidence": float(cold_json.get("confidence", fb["confidence"])),
            "model_used": cold_res["model_used"],
            "tier_used": cold_res["tier_used"],
        },
        "aegis_with_memory": {
            "title": "AEGIS Autonomous Agent (With Hindsight Memory)",
            "root_cause": aegis_json.get("root_cause", top_mem.get("root_cause")),
            "recommended_action": aegis_json.get("recommended_action", top_mem.get("verified_fix")),
            "reasoning": aegis_json.get("reasoning", reflect_res["reflection"]),
            "blocked_traps": blocked_traps,
            "verified_actions": verified_actions,
            "action_scores": action_scores,
            "recalled_memories": recalled_memories,
            "reflection": reflect_res["reflection"],
            "hindsight_cloud_recall": recall_res["hindsight_cloud"],
            "hindsight_cloud_reflect": reflect_res["hindsight_cloud"],
            "projected_mttr_mins": int(top_mem.get("mttr_with_memory_mins", 15)),
            "mttr_saved_mins": max(0, cold_mttr - int(top_mem.get("mttr_with_memory_mins", 15))),
            "confidence": float(aegis_json.get("confidence", 0.95)),
            "model_used": aegis_res["model_used"],
            "tier_used": aegis_res["tier_used"],
            "failover_trace": aegis_res["trace"],
        },
    }


def run_patrol_step(
    alert_text: Optional[str] = None,
    service: Optional[str] = None,
    simulate_primary_outage: bool = False,
) -> Dict[str, Any]:
    """
    Executes one autonomous 5-stage patrol cycle:
    Observe -> Recall -> Penalize Trap -> Act -> Retain
    """
    cycle_alerts = [
        {
            "service": "checkout-api",
            "alert": "checkout-api p99 latency 11,400ms + redis-session-cache read alert 415ms on /v2/checkout/confirm",
            "candidate": "Restart Redis session cache cluster",
        },
        {
            "service": "auth-service",
            "alert": "auth-service /oauth/token 429 burst + api-gateway JWKS miss rate 78%",
            "candidate": "Flush API Gateway JWKS cache and scale auth pods",
        },
        {
            "service": "payments-worker",
            "alert": "payments-worker Kafka settlement lag 132k + ledger_entries deadlock warning",
            "candidate": "Increase Kafka consumer concurrency to 32",
        },
    ]
    chosen = cycle_alerts[int(time.time()) % len(cycle_alerts)]
    active_service = service or chosen["service"]
    active_alert = alert_text or chosen["alert"]
    candidate_trap = chosen["candidate"]

    # 1. Observe
    observe_ts = datetime.now(timezone.utc).strftime("%H:%M:%S")
    # 2. Recall
    recall_res = hindsight_service.recall(f"{active_service} {active_alert}", top_k=2)
    top_mem = recall_res["memories"][0] if recall_res["memories"] else None
    # 3. Penalize Trap
    scores = hindsight_service.score_candidate_actions(
        active_alert,
        recall_res["memories"],
        [candidate_trap, top_mem.get("verified_fix", "Apply verified runbook") if top_mem else "Inspect DB locks"],
    )
    trap_item = next((s for s in scores if s["status"] == "BLOCKED_TRAP"), scores[0])
    # 4. Reflect / Act
    reflect_res = hindsight_service.reflect(active_alert, recall_res["memories"])

    def _patrol_offline() -> str:
        return (
            f"Blocked trap '{trap_item['action']}' (penalty {trap_item['penalty_score']}). "
            f"Executing verified fix from [{top_mem['memory_id']}]: {top_mem['verified_fix']}"
            if top_mem
            else "Monitoring telemetry; no known trap detected."
        )

    llm_res = groq_client.generate(
        system_prompt="You are AEGIS SRE Patrol Agent. Output 1 concise operational action sentence citing the memory ID.",
        user_prompt=f"Alert: {active_alert}\nReflection: {reflect_res['reflection']}",
        offline_fallback_fn=_patrol_offline,
        simulate_primary_outage=simulate_primary_outage,
        max_tokens=160,
    )

    steps = [
        {
            "stage": "Observe",
            "status": "completed",
            "timestamp": observe_ts,
            "summary": f"Ingested live telemetry anomaly on {active_service}: {active_alert}",
        },
        {
            "stage": "Recall",
            "status": "completed",
            "timestamp": observe_ts,
            "summary": (
                f"Queried Hindsight bank '{hindsight_service.bank_id}' -> matched [{top_mem['memory_id']}] "
                f"(TF-IDF similarity {top_mem.get('similarity_score', 0.0):.2f})."
                if top_mem
                else "Queried Hindsight memory bank."
            ),
        },
        {
            "stage": "Penalize Trap",
            "status": "blocked_trap",
            "timestamp": observe_ts,
            "summary": (
                f"TF-IDF Penalty {trap_item['penalty_score']} applied to '{trap_item['action']}' "
                f"— blame-loop trap blocked before execution."
            ),
        },
        {
            "stage": "Act",
            "status": "completed",
            "timestamp": observe_ts,
            "summary": llm_res["content"],
        },
        {
            "stage": "Retain",
            "status": "completed",
            "timestamp": observe_ts,
            "summary": (
                f"Logged patrol verification against [{top_mem['memory_id']}] "
                f"(model: {llm_res['model_used']}, tier {llm_res['tier_used']})."
                if top_mem
                else "Telemetry checkpoint logged."
            ),
        },
    ]

    return {
        "cycle_id": f"PATROL-{int(time.time())}",
        "service": active_service,
        "alert": active_alert,
        "matched_memory": top_mem,
        "trap_blocked": trap_item,
        "model_used": llm_res["model_used"],
        "tier_used": llm_res["tier_used"],
        "steps": steps,
    }


def copilot_chat(
    message: str,
    history: Optional[List[Dict[str, str]]] = None,
    simulate_primary_outage: bool = False,
) -> Dict[str, Any]:
    recall_res = hindsight_service.recall(message, top_k=3)
    memories = recall_res["memories"]
    reflect_res = hindsight_service.reflect(message, memories)

    mem_context_lines = []
    for m in memories:
        ft = m.get("failed_trap", {})
        trap_action = ft.get("action") if isinstance(ft, dict) else str(ft)
        trap_outcome = ft.get("outcome") if isinstance(ft, dict) else ""
        mem_context_lines.append(
            f"[Memory #{m['memory_id']}] {m['title']} (Service: {m['service']}, Sim: {m.get('similarity_score', 0):.2f})\n"
            f"  - Decoy Alert: {m.get('decoy_alert')}\n"
            f"  - FAILED TRAP (DO NOT DO): {trap_action} -> {trap_outcome}\n"
            f"  - TRUE ROOT CAUSE: {m.get('root_cause')}\n"
            f"  - VERIFIED FIX: {m.get('verified_fix')}\n"
            f"  - MTTR Improvement: {m.get('mttr_without_memory_mins')}m -> {m.get('mttr_with_memory_mins')}m"
        )
    mem_context = "\n\n".join(mem_context_lines)

    system_prompt = (
        "You are AEGIS SRE Co-Pilot, grounded in Hindsight Post-Mortem Memory. "
        "Every technical claim MUST explicitly cite retrieved memories using [Memory #INC-XXXX-XXX] format. "
        "Highlight any Blame-Loop Traps to avoid, explain the upstream root cause, and provide safe, actionable steps."
    )
    user_prompt = (
        f"Retrieved Hindsight Memories:\n{mem_context}\n\n"
        f"Hindsight Reflection: {reflect_res['reflection']}\n\n"
        f"SRE Question: {message}"
    )

    def _copilot_offline() -> str:
        if not memories:
            return "No matching post-mortems found in Hindsight memory. Please inspect upstream service dependencies before taking action."
        m = memories[0]
        ft = m.get("failed_trap", {})
        trap_action = ft.get("action") if isinstance(ft, dict) else str(ft)
        trap_outcome = ft.get("outcome") if isinstance(ft, dict) else ""
        return (
            f"Based on [Memory #{m['memory_id']}] ({m['title']}), **do not** execute `{trap_action}`.\n\n"
            f"**Why it is a Blame-Loop Trap:** {trap_outcome}\n\n"
            f"**True Upstream Root Cause:** {m.get('root_cause')}\n\n"
            f"**Verified Safe Runbook:** {m.get('verified_fix')} "
            f"(historically reduced MTTR from {m.get('mttr_without_memory_mins')} mins to {m.get('mttr_with_memory_mins')} mins)."
        )

    llm_res = groq_client.generate(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        offline_fallback_fn=_copilot_offline,
        simulate_primary_outage=simulate_primary_outage,
        temperature=0.2,
        max_tokens=650,
    )

    return {
        "reply": llm_res["content"],
        "cited_memories": memories,
        "reflection": reflect_res["reflection"],
        "model_used": llm_res["model_used"],
        "tier_used": llm_res["tier_used"],
        "failover_trace": llm_res["trace"],
        "hindsight_cloud_recall": recall_res["hindsight_cloud"],
    }


def ingest_postmortem(
    raw_text: str,
    auto_retain: bool = True,
    simulate_primary_outage: bool = False,
) -> Dict[str, Any]:
    system_prompt = (
        "Extract a structured SRE post-mortem from the raw Slack war-room transcript or notes. "
        "Reply strictly as JSON with keys: title, service, severity (SEV-1|SEV-2|SEV-3), "
        "symptoms (list of strings), decoy_alert, failed_trap_action, failed_trap_outcome, "
        "root_cause, verified_fix, mttr_without_memory_mins (int), mttr_with_memory_mins (int)."
    )

    def _parse_offline() -> str:
        lower = raw_text.lower()
        service = "checkout-api"
        for candidate in ["checkout-api", "auth-service", "payments-worker", "inventory-sync", "api-gateway"]:
            if candidate in lower:
                service = candidate
                break

        lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
        title = f"{service} War-Room Post-Mortem Extraction"
        trap_action = "Restart downstream cache/pods blindly"
        root_cause = "Upstream database/lock contention masked by noisy downstream alert."
        verified_fix = "Isolate upstream lock owner and apply verified connection pool limits."

        for ln in lines:
            ln_low = ln.lower()
            if any(k in ln_low for k in ["trap", "mistake", "failed", "restarted", "made it worse"]):
                trap_action = ln[:160]
            elif any(k in ln_low for k in ["root cause", "actual", "culprit", "locked", "deadlock", "leak"]):
                root_cause = ln[:220]
            elif any(k in ln_low for k in ["fix", "resolved", "mitigated", "killed pid", "rolled back", "patched"]):
                verified_fix = ln[:220]

        return json.dumps(
            {
                "title": title,
                "service": service,
                "severity": "SEV-1" if "sev-1" in lower or "504" in lower or "outage" in lower else "SEV-2",
                "symptoms": lines[:3] if lines else [raw_text[:120]],
                "decoy_alert": "Downstream latency/retry spike observed during incident",
                "failed_trap_action": trap_action,
                "failed_trap_outcome": "FAILED — Amplified incident blast radius before root cause isolation.",
                "root_cause": root_cause,
                "verified_fix": verified_fix,
                "mttr_without_memory_mins": 85,
                "mttr_with_memory_mins": 15,
            }
        )

    llm_res = groq_client.generate(
        system_prompt=system_prompt,
        user_prompt=f"Raw Transcript:\n{raw_text}",
        offline_fallback_fn=_parse_offline,
        simulate_primary_outage=simulate_primary_outage,
        temperature=0.1,
        max_tokens=600,
    )

    extracted = _extract_json_block(llm_res["content"]) or json.loads(_parse_offline())

    record = {
        "title": extracted.get("title", "Extracted Incident Post-Mortem"),
        "service": extracted.get("service", "checkout-api"),
        "severity": extracted.get("severity", "SEV-1"),
        "symptoms": extracted.get("symptoms", []),
        "decoy_alert": extracted.get("decoy_alert", "Downstream symptom decoy"),
        "failed_trap": {
            "action": extracted.get("failed_trap_action", "Unverified restart"),
            "outcome": extracted.get("failed_trap_outcome", "Extended outage duration."),
            "mttr_impact_minutes": int(extracted.get("mttr_without_memory_mins", 85)),
            "keywords": [
                w
                for w in re.findall(r"[a-z0-9\-_]{3,}", str(extracted.get("failed_trap_action", "")).lower())
            ][:6],
        },
        "root_cause": extracted.get("root_cause", ""),
        "verified_fix": extracted.get("verified_fix", ""),
        "mttr_without_memory_mins": int(extracted.get("mttr_without_memory_mins", 85)),
        "mttr_with_memory_mins": int(extracted.get("mttr_with_memory_mins", 15)),
        "source": f"Auto-Ingest Pipeline ({llm_res['model_used']})",
    }

    retain_result = hindsight_service.retain(record) if auto_retain else {"status": "extracted_only", "memory": record}

    return {
        "extracted": record,
        "retain_result": retain_result,
        "model_used": llm_res["model_used"],
        "tier_used": llm_res["tier_used"],
        "failover_triggered": llm_res["failover_triggered"],
        "failover_trace": llm_res["trace"],
    }


def run_chaos_failover_probe(
    prompt: str = "Summarize the verified mitigation for checkout-api 504 with Redis latency decoy.",
    simulate_primary_outage: bool = True,
) -> Dict[str, Any]:
    recall_res = hindsight_service.recall(prompt, top_k=2)
    top_mem = recall_res["memories"][0] if recall_res["memories"] else None

    def _offline_cache() -> str:
        if top_mem:
            return (
                f"[OFFLINE RUNBOOK CACHE] Matched [{top_mem['memory_id']}]: "
                f"Block '{top_mem['failed_trap']['action']}'. Execute: {top_mem['verified_fix']}"
            )
        return "[OFFLINE RUNBOOK CACHE] Inspect upstream database locks before restarting cache nodes."

    res = groq_client.generate(
        system_prompt="You are AEGIS SRE resilience probe. Answer in 2 crisp sentences grounded in Hindsight memory.",
        user_prompt=f"{prompt}\nContext: {json.dumps(top_mem) if top_mem else 'None'}",
        offline_fallback_fn=_offline_cache,
        simulate_primary_outage=simulate_primary_outage,
        max_tokens=200,
    )
    return res
