import os
import json
from datetime import datetime, timezone
from groq import Groq
from dotenv import load_dotenv
from backend.models import IncidentPostMortem
load_dotenv()
class PostMortemExtractor:
    def __init__(self):
        self.api_key = os.getenv("GROQ_API_KEY", "")
        self.model = os.getenv("GROQ_PRIMARY_MODEL", "openai/gpt-oss-120b")
        self.client = (
            Groq(api_key=self.api_key)
            if self.api_key and "your_groq" not in self.api_key
            else None
        )
    def parse_raw_text(self, raw_text: str) -> IncidentPostMortem:
        if not self.client:
            raise RuntimeError("GROQ_API_KEY is required for automatic post-mortem parsing.")
        system_prompt = (
            "You are an SRE Post-Mortem Knowledge Extractor. Extract structured incident details "
            "from raw post-mortem text or Slack war-room transcripts. Respond ONLY with valid JSON matching:\n"
            '{"incident_id": str, "service": str, "severity": str, "symptoms": [str], '
            '"error_log": str, "initial_false_lead": str, "false_lead_outcome": str, '
            '"verified_root_cause": str, "verified_fix": str, "mttr_minutes": int}. '
            "If incident_id is missing, generate one like INC-2026-901."
        )
        completion = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"RAW POST-MORTEM TEXT:\n{raw_text}"},
            ],
            temperature=0.1,
            response_format={"type": "json_object"},
        )
        data = json.loads(completion.choices[0].message.content)
        data["timestamp"] = datetime.now(timezone.utc).isoformat()
        return IncidentPostMortem(**data)