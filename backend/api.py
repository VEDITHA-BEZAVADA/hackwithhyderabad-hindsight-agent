from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from backend.models import IncomingAlert, IncidentPostMortem, TriageResponse
from backend.triage_agent import IncidentTriageAgent
from backend.postmortem_parser import PostMortemExtractor
app = FastAPI(
    title="Post-Mortem Amnesia & Blame-Loop Breaker API",
    description="Hindsight-powered SRE Incident Triage Webhook & Memory Ingestion Service",
    version="2.0.0",
)
agent = IncidentTriageAgent()
extractor = PostMortemExtractor()
class RawPostMortemPayload(BaseModel):
    raw_text: str
@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "hindsight_bank": agent.memory.bank_id,
        "hindsight_cloud_connected": agent.memory.client is not None,
        "stored_incidents": len(agent.memory._load_local_mirror()),
    }
@app.post("/webhook/alert", response_model=TriageResponse)
def ingest_alert_webhook(alert: IncomingAlert, use_memory: bool = True):
    try:
        return agent.diagnose(alert, use_memory=use_memory)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
@app.post("/postmortem/retain")
def retain_structured_postmortem(pm: IncidentPostMortem):
    return agent.memory.retain_postmortem(pm)
@app.post("/postmortem/ingest-raw")
def ingest_raw_postmortem(payload: RawPostMortemPayload):
    try:
        parsed_pm = extractor.parse_raw_text(payload.raw_text)
        res = agent.memory.retain_postmortem(parsed_pm)
        return {"parsed": parsed_pm.model_dump(), "memory_result": res}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))