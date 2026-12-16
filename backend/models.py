from pydantic import BaseModel, Field
from typing import List, Optional


class IncidentPostMortem(BaseModel):
    incident_id: str
    timestamp: str
    service: str
    severity: str = "SEV-1"
    symptoms: List[str]
    error_log: str
    initial_false_lead: str
    false_lead_outcome: str
    verified_root_cause: str
    verified_fix: str
    mttr_minutes: int = 45


class IncomingAlert(BaseModel):
    service: str = Field(..., example="checkout-api")
    severity: str = Field(default="SEV-1")
    symptoms: List[str]
    error_log: str


class BlameLoopWarning(BaseModel):
    blamed_component: str
    trap_action: str
    failure_count: int
    penalty_score: float
    historical_evidence: str


class TriageHypothesis(BaseModel):
    rank: int
    suspected_root_cause: str
    recommended_action: str
    confidence_score: float
    ml_similarity_score: float
    blame_loop_adjusted: bool
    reasoning: str


class TriageResponse(BaseModel):
    memory_enabled: bool
    incident_summary: str
    blame_loop_warnings: List[BlameLoopWarning]
    ranked_hypotheses: List[TriageHypothesis]
    estimated_mttr_minutes: int
    raw_memories_used: List[str]