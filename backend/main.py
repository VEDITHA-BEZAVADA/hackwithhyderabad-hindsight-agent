from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from agent import (
    SCENARIOS,
    TOPOLOGY_DATA,
    copilot_chat,
    groq_client,
    ingest_postmortem,
    run_chaos_failover_probe,
    run_patrol_step,
    run_triage_comparison,
)
from hindsight_service import hindsight_service

app = FastAPI(
    title="AEGIS SRE — Post-Mortem Autonomous Agent & Blame-Loop Breaker",
    version="2.0.0",
    description="HackwithHyderabad 4.0 — Team Bitstrom",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class TriageRequest(BaseModel):
    scenario_id: str = "checkout-api"
    simulate_primary_outage: bool = False


class RetainRequest(BaseModel):
    memory: Dict[str, Any]


class PatrolRequest(BaseModel):
    alert_text: Optional[str] = None
    service: Optional[str] = None
    simulate_primary_outage: bool = False


class CopilotRequest(BaseModel):
    message: str
    history: Optional[List[Dict[str, str]]] = None
    simulate_primary_outage: bool = False


class IngestRequest(BaseModel):
    raw_text: str
    auto_retain: bool = True
    simulate_primary_outage: bool = False


class ChaosProbeRequest(BaseModel):
    prompt: str = "Summarize the verified mitigation for checkout-api 504 with Redis latency decoy."
    simulate_primary_outage: bool = True


@app.get("/api/health")
def health(force: bool = False) -> Dict[str, Any]:
    hindsight_status = hindsight_service.check_connection(force=force)
    return {
        "status": "ok",
        "project": "AEGIS SRE — Post-Mortem Autonomous Agent & Blame-Loop Breaker",
        "team": "Team Bitstrom",
        "hindsight": hindsight_status,
        "groq": groq_client.get_status(),
    }


@app.get("/api/topology")
def get_topology() -> Dict[str, Any]:
    return {
        **TOPOLOGY_DATA,
        "total_memories": hindsight_service.get_memory_count(),
    }


@app.get("/api/scenarios")
def get_scenarios() -> Dict[str, Any]:
    return {
        "scenarios": [
            {
                "id": s["id"],
                "name": s["name"],
                "service": s["service"],
                "severity": s["severity"],
                "alert_summary": s["alert_summary"],
                "noisy_symptoms": s["noisy_symptoms"],
            }
            for s in SCENARIOS.values()
        ]
    }


@app.post("/api/triage/compare")
def compare_triage(req: TriageRequest) -> Dict[str, Any]:
    return run_triage_comparison(
        scenario_id=req.scenario_id,
        simulate_primary_outage=req.simulate_primary_outage,
    )


@app.get("/api/memories")
def list_memories(q: Optional[str] = None) -> Dict[str, Any]:
    memories = hindsight_service.list_memories(query=q)
    return {
        "bank_id": hindsight_service.bank_id,
        "total": hindsight_service.get_memory_count(),
        "memories": memories,
    }


@app.post("/api/memories/retain")
def retain_memory(req: RetainRequest) -> Dict[str, Any]:
    return hindsight_service.retain(req.memory)


@app.post("/api/patrol/step")
def patrol_step(req: PatrolRequest) -> Dict[str, Any]:
    return run_patrol_step(
        alert_text=req.alert_text,
        service=req.service,
        simulate_primary_outage=req.simulate_primary_outage,
    )


@app.post("/api/copilot/chat")
def chat_with_copilot(req: CopilotRequest) -> Dict[str, Any]:
    return copilot_chat(
        message=req.message,
        history=req.history,
        simulate_primary_outage=req.simulate_primary_outage,
    )


@app.post("/api/postmortems/ingest")
def ingest_raw_postmortem(req: IngestRequest) -> Dict[str, Any]:
    return ingest_postmortem(
        raw_text=req.raw_text,
        auto_retain=req.auto_retain,
        simulate_primary_outage=req.simulate_primary_outage,
    )


@app.post("/api/chaos/test")
def chaos_test(req: ChaosProbeRequest) -> Dict[str, Any]:
    return run_chaos_failover_probe(
        prompt=req.prompt,
        simulate_primary_outage=req.simulate_primary_outage,
    )
