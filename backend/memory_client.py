import os
import json
from typing import List, Dict, Any
from dotenv import load_dotenv
from backend.models import IncidentPostMortem

load_dotenv()

try:
    from hindsight_client import Hindsight
    HINDSIGHT_SDK_AVAILABLE = True
except ImportError:
    HINDSIGHT_SDK_AVAILABLE = False


class PostMortemMemoryManager:
    """
    Wraps Hindsight Cloud (retain, recall, reflect) to persist verified SRE
    post-mortems and negative experiential lessons (failed blame-loop actions).
    """

    def __init__(self):
        self.api_key = os.getenv("HINDSIGHT_API_KEY", "")
        self.base_url = os.getenv("HINDSIGHT_BASE_URL", "https://api.hindsight.vectorize.io")
        self.bank_id = os.getenv("HINDSIGHT_BANK_ID", "incident-postmortem-bank")
        self.local_store_path = "data/local_memory_mirror.json"
        self.client = None

        if HINDSIGHT_SDK_AVAILABLE and self.api_key and "your_hindsight" not in self.api_key:
            try:
                self.client = Hindsight(base_url=self.base_url, api_key=self.api_key)
            except TypeError:
                # Fallback if client version reads HINDSIGHT_API_KEY from env automatically
                self.client = Hindsight(base_url=self.base_url)
            except Exception as e:
                print(f"[Hindsight Init Warning] Falling back to local mirror: {e}")

        if not os.path.exists(self.local_store_path):
            os.makedirs("data", exist_ok=True)
            with open(self.local_store_path, "w", encoding="utf-8") as f:
                json.dump([], f)

    def _load_local_mirror(self) -> List[Dict[str, Any]]:
        try:
            with open(self.local_store_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []

    def _save_local_mirror(self, records: List[Dict[str, Any]]) -> None:
        with open(self.local_store_path, "w", encoding="utf-8") as f:
            json.dump(records, f, indent=2)

    def retain_postmortem(self, pm: IncidentPostMortem) -> Dict[str, Any]:
        """Stores both the false-lead failure experience and the verified root cause."""
        narrative = (
            f"INCIDENT {pm.incident_id} on service '{pm.service}' ({pm.severity}) at {pm.timestamp}.\n"
            f"Symptoms observed: {', '.join(pm.symptoms)}. Error log: {pm.error_log}.\n"
            f"BLAME-LOOP TRAP (DO NOT REPEAT): Engineers initially '{pm.initial_false_lead}'. "
            f"Outcome: {pm.false_lead_outcome}\n"
            f"VERIFIED ROOT CAUSE: {pm.verified_root_cause}.\n"
            f"VERIFIED FIX: {pm.verified_fix} (Resolved in {pm.mttr_minutes} mins)."
        )

        cloud_synced = False
        if self.client:
            try:
                self.client.retain(
                    bank_id=self.bank_id,
                    content=narrative,
                    context=f"postmortem|{pm.service}|{pm.incident_id}",
                )
                cloud_synced = True
            except Exception as e:
                print(f"[Hindsight Retain Warning] {e}")

        records = self._load_local_mirror()
        records = [r for r in records if r.get("incident_id") != pm.incident_id]
        records.append(pm.model_dump())
        self._save_local_mirror(records)

        return {
            "status": "retained",
            "incident_id": pm.incident_id,
            "hindsight_cloud_synced": cloud_synced,
            "bank_id": self.bank_id,
        }

    def recall_relevant_incidents(self, service: str, query: str) -> Dict[str, Any]:
        """Recalls past post-mortems and synthesizes a reflection via Hindsight."""
        cloud_memories = []
        reflection_summary = ""

        if self.client:
            try:
                recall_res = self.client.recall(
                    bank_id=self.bank_id,
                    query=f"Service: {service}. Alert symptoms and past failed fixes: {query}",
                )
                results = getattr(recall_res, "results", recall_res) or []
                for item in results:
                    text = getattr(item, "text", str(item))
                    cloud_memories.append(text)
            except Exception as e:
                print(f"[Hindsight Recall Warning] {e}")

            try:
                reflect_res = self.client.reflect(
                    bank_id=self.bank_id,
                    query=(
                        f"For service '{service}' experiencing '{query}', what misleading "
                        f"first-response actions failed previously and what was the true root cause?"
                    ),
                )
                reflection_summary = getattr(reflect_res, "text", str(reflect_res))
            except Exception as e:
                print(f"[Hindsight Reflect Warning] {e}")

        local_records = self._load_local_mirror()
        return {
            "cloud_memories": cloud_memories,
            "reflection_summary": reflection_summary,
            "structured_incidents": local_records,
        }

    def seed_from_file(self, filepath: str = "data/seed_incidents.json") -> int:
        with open(filepath, "r", encoding="utf-8") as f:
            items = json.load(f)
        for item in items:
            self.retain_postmortem(IncidentPostMortem(**item))
        return len(items)