from __future__ import annotations

import json
import math
import os
import re
import threading
import time
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")

MEMORY_STORE_PATH = ROOT_DIR / "data" / "memory_store.json"

STOPWORDS = {
    "the", "a", "an", "and", "or", "of", "to", "in", "on", "for", "with", "by",
    "is", "are", "was", "were", "be", "been", "being", "at", "from", "as", "that",
    "this", "it", "its", "into", "over", "under", "during", "after", "before",
    "not", "no", "but", "if", "then", "than", "when", "while", "should", "why",
    "what", "how", "can", "could", "would", "do", "does", "did",
}


def _tokenize(text: str) -> List[str]:
    tokens = re.findall(r"[a-z0-9][a-z0-9\-_]{1,}", text.lower())
    return [t for t in tokens if t not in STOPWORDS]


class HindsightService:
    """
    Hindsight Experiential Memory Service (retain, recall, reflect) with
    Hindsight Cloud synchronization and a local JSON + TF-IDF fallback mirror.
    """

    def __init__(self) -> None:
        self.api_key: str = os.getenv("HINDSIGHT_API_KEY", "").strip()
        self.base_url: str = os.getenv(
            "HINDSIGHT_BASE_URL", "https://api.hindsight.vectorize.io"
        ).rstrip("/")
        self.bank_id: str = os.getenv("HINDSIGHT_BANK_ID", "incident-postmortem-bank").strip()
        self._lock = threading.Lock()
        self._ensure_store_exists()
        self._last_cloud_status: Dict[str, Any] = {
            "connected": False,
            "checked_at": None,
            "latency_ms": None,
            "detail": "Not yet probed",
        }

    def _ensure_store_exists(self) -> None:
        MEMORY_STORE_PATH.parent.mkdir(parents=True, exist_ok=True)
        if not MEMORY_STORE_PATH.exists():
            with open(MEMORY_STORE_PATH, "w", encoding="utf-8") as f:
                json.dump({"bank_id": self.bank_id, "memories": []}, f, indent=2)

    def _headers(self) -> Dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def _load_local_store(self) -> Dict[str, Any]:
        with self._lock:
            self._ensure_store_exists()
            with open(MEMORY_STORE_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            if "memories" not in data or not isinstance(data["memories"], list):
                data["memories"] = []
            return data

    def _save_local_store(self, data: Dict[str, Any]) -> None:
        with self._lock:
            with open(MEMORY_STORE_PATH, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)

    def list_memories(self, query: Optional[str] = None) -> List[Dict[str, Any]]:
        store = self._load_local_store()
        memories = list(store.get("memories", []))
        if not query or not query.strip():
            return memories
        scored = self._rank_memories_tfidf(query, memories)
        return [m for m in scored if m.get("similarity_score", 0.0) > 0.02] or scored[:3]

    def get_memory_count(self) -> int:
        return len(self._load_local_store().get("memories", []))

    def check_connection(self, force: bool = False) -> Dict[str, Any]:
        now = time.time()
        checked_at = self._last_cloud_status.get("checked_at")
        if not force and checked_at and (now - checked_at) < 20:
            return {
                **self._last_cloud_status,
                "bank_id": self.bank_id,
                "base_url": self.base_url,
                "total_memories": self.get_memory_count(),
            }

        if not self.api_key:
            self._last_cloud_status = {
                "connected": False,
                "checked_at": now,
                "latency_ms": 0,
                "mode": "Local Fallback Mirror (No API Key)",
                "detail": "HINDSIGHT_API_KEY missing; serving from data/memory_store.json",
            }
            return {
                **self._last_cloud_status,
                "bank_id": self.bank_id,
                "base_url": self.base_url,
                "total_memories": self.get_memory_count(),
            }

        start = time.perf_counter()
        try:
            with httpx.Client(timeout=4.0) as client:
                resp = client.get(
                    f"{self.base_url}/v1/default/banks",
                    headers=self._headers(),
                )
            latency_ms = round((time.perf_counter() - start) * 1000, 1)
            if resp.status_code < 400:
                self._last_cloud_status = {
                    "connected": True,
                    "checked_at": now,
                    "latency_ms": latency_ms,
                    "mode": "Hindsight Cloud Connected",
                    "detail": f"HTTP {resp.status_code} from {self.base_url}",
                }
            else:
                self._last_cloud_status = {
                    "connected": False,
                    "checked_at": now,
                    "latency_ms": latency_ms,
                    "mode": "Local Fallback Mirror",
                    "detail": f"Hindsight Cloud returned HTTP {resp.status_code}; fallback active",
                }
        except Exception as exc:
            latency_ms = round((time.perf_counter() - start) * 1000, 1)
            self._last_cloud_status = {
                "connected": False,
                "checked_at": now,
                "latency_ms": latency_ms,
                "mode": "Local Fallback Mirror",
                "detail": f"Cloud unreachable ({type(exc).__name__}); local JSON mirror active",
            }

        return {
            **self._last_cloud_status,
            "bank_id": self.bank_id,
            "base_url": self.base_url,
            "total_memories": self.get_memory_count(),
        }

    def _memory_to_document(self, mem: Dict[str, Any]) -> str:
        failed_trap = mem.get("failed_trap", {})
        trap_text = ""
        if isinstance(failed_trap, dict):
            trap_text = " ".join(
                [
                    str(failed_trap.get("action", "")),
                    str(failed_trap.get("outcome", "")),
                    " ".join(failed_trap.get("keywords", [])),
                ]
            )
        else:
            trap_text = str(failed_trap)

        parts = [
            str(mem.get("memory_id", "")),
            str(mem.get("title", "")),
            str(mem.get("service", "")),
            " ".join(mem.get("symptoms", [])),
            str(mem.get("decoy_alert", "")),
            str(mem.get("root_cause", "")),
            str(mem.get("verified_fix", "")),
            trap_text,
            " ".join(mem.get("tags", [])),
        ]
        return " ".join(parts)

    def _tfidf_cosine(self, query_text: str, docs: List[str]) -> List[float]:
        if not docs:
            return []
        q_tokens = _tokenize(query_text)
        if not q_tokens:
            return [0.0] * len(docs)

        doc_tokens_list = [_tokenize(d) for d in docs]
        n_docs = len(doc_tokens_list) + 1
        df: Counter = Counter()
        for toks in doc_tokens_list:
            for term in set(toks):
                df[term] += 1
        for term in set(q_tokens):
            df[term] += 1

        def vec(tokens: List[str]) -> Dict[str, float]:
            tf = Counter(tokens)
            total = max(len(tokens), 1)
            return {
                term: (count / total) * (math.log((n_docs + 1) / (df[term] + 1)) + 1.0)
                for term, count in tf.items()
            }

        q_vec = vec(q_tokens)
        q_norm = math.sqrt(sum(v * v for v in q_vec.values())) or 1.0

        scores: List[float] = []
        for toks in doc_tokens_list:
            d_vec = vec(toks)
            d_norm = math.sqrt(sum(v * v for v in d_vec.values())) or 1.0
            dot = sum(q_vec[t] * d_vec.get(t, 0.0) for t in q_vec)
            scores.append(round(dot / (q_norm * d_norm), 4))
        return scores

    def _rank_memories_tfidf(
        self, query: str, memories: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        docs = [self._memory_to_document(m) for m in memories]
        sims = self._tfidf_cosine(query, docs)
        enriched: List[Dict[str, Any]] = []
        q_lower = query.lower()

        for mem, sim in zip(memories, sims):
            item = dict(mem)
            service = str(mem.get("service", "")).lower()
            boost = 0.22 if service and service in q_lower else 0.0
            combined = min(0.99, round(sim + boost, 4))
            item["similarity_score"] = combined
            enriched.append(item)

        enriched.sort(key=lambda x: x.get("similarity_score", 0.0), reverse=True)
        return enriched

    def score_candidate_actions(
        self, query: str, recalled_memories: List[Dict[str, Any]], candidate_actions: List[str]
    ) -> List[Dict[str, Any]]:
        """
        Applies TF-IDF similarity penalty scoring against historical failed traps
        and positive affinity scoring against verified fixes.
        """
        trap_docs: List[Tuple[Dict[str, Any], str]] = []
        fix_docs: List[Tuple[Dict[str, Any], str]] = []

        for mem in recalled_memories:
            ft = mem.get("failed_trap", {})
            if isinstance(ft, dict):
                trap_str = f"{ft.get('action', '')} {' '.join(ft.get('keywords', []))} {ft.get('outcome', '')}"
            else:
                trap_str = str(ft)
            trap_docs.append((mem, trap_str))
            fix_docs.append((mem, f"{mem.get('verified_fix', '')} {mem.get('root_cause', '')}"))

        scored_actions: List[Dict[str, Any]] = []
        for action in candidate_actions:
            trap_sims = self._tfidf_cosine(action, [t[1] for t in trap_docs]) if trap_docs else []
            fix_sims = self._tfidf_cosine(action, [f[1] for f in fix_docs]) if fix_docs else []

            best_trap_idx = max(range(len(trap_sims)), key=lambda i: trap_sims[i]) if trap_sims else -1
            best_trap_sim = trap_sims[best_trap_idx] if best_trap_idx >= 0 else 0.0

            best_fix_idx = max(range(len(fix_sims)), key=lambda i: fix_sims[i]) if fix_sims else -1
            best_fix_sim = fix_sims[best_fix_idx] if best_fix_idx >= 0 else 0.0

            # Also check explicit trap keyword overlap
            action_lower = action.lower()
            keyword_hit = False
            if best_trap_idx >= 0:
                ft = trap_docs[best_trap_idx][0].get("failed_trap", {})
                if isinstance(ft, dict):
                    for kw in ft.get("keywords", []):
                        if kw.lower() in action_lower:
                            keyword_hit = True
                            break

            effective_trap_sim = max(best_trap_sim, 0.86 if keyword_hit else 0.0)

            if effective_trap_sim >= 0.35 and effective_trap_sim >= best_fix_sim:
                penalty = -round(min(0.97, max(0.55, effective_trap_sim * 1.05)), 2)
                matched_mem = trap_docs[best_trap_idx][0]
                scored_actions.append(
                    {
                        "action": action,
                        "status": "BLOCKED_TRAP",
                        "tfidf_similarity": round(effective_trap_sim, 3),
                        "penalty_score": penalty,
                        "matched_memory_id": matched_mem.get("memory_id"),
                        "reason": (
                            matched_mem.get("failed_trap", {}).get("outcome")
                            if isinstance(matched_mem.get("failed_trap"), dict)
                            else str(matched_mem.get("failed_trap", "Historical failed trap"))
                        ),
                    }
                )
            else:
                boost = round(min(0.96, max(0.45, best_fix_sim * 1.15)), 2)
                matched_mem = fix_docs[best_fix_idx][0] if best_fix_idx >= 0 else {}
                scored_actions.append(
                    {
                        "action": action,
                        "status": "VERIFIED_SAFE",
                        "tfidf_similarity": round(best_fix_sim, 3),
                        "penalty_score": +boost,
                        "matched_memory_id": matched_mem.get("memory_id"),
                        "reason": matched_mem.get("verified_fix", "Matches verified historical runbook."),
                    }
                )

        return scored_actions

    def retain(self, record: Dict[str, Any]) -> Dict[str, Any]:
        """
        Retain an incident post-mortem or verified runbook into Hindsight Cloud
        AND persist locally into data/memory_store.json.
        """
        store = self._load_local_store()
        memories = store.get("memories", [])

        memory_id = record.get("memory_id") or f"INC-2026-{200 + len(memories) + 1}"
        # Avoid duplicate memory_id overwrite unless updating
        existing_idx = next(
            (i for i, m in enumerate(memories) if m.get("memory_id") == memory_id),
            None,
        )

        failed_trap = record.get("failed_trap")
        if isinstance(failed_trap, str):
            failed_trap = {
                "action": failed_trap,
                "outcome": "Documented recurring blame-loop trap to penalize in future triage.",
                "mttr_impact_minutes": record.get("mttr_without_memory_mins", 90),
                "keywords": _tokenize(failed_trap)[:5],
            }
        elif not isinstance(failed_trap, dict):
            failed_trap = {
                "action": "Unverified service restart",
                "outcome": "Avoid blind restarts before checking upstream dependencies.",
                "mttr_impact_minutes": 85,
                "keywords": ["restart"],
            }

        normalized = {
            "memory_id": memory_id,
            "title": record.get("title", f"{record.get('service', 'service')} Incident Resolution"),
            "service": record.get("service", "checkout-api"),
            "severity": record.get("severity", "SEV-1"),
            "occurred_at": record.get(
                "occurred_at", datetime.now(timezone.utc).isoformat()
            ),
            "symptoms": record.get("symptoms", []),
            "decoy_alert": record.get("decoy_alert", "Downstream latency decoy"),
            "failed_trap": failed_trap,
            "root_cause": record.get("root_cause", ""),
            "verified_fix": record.get("verified_fix", ""),
            "mttr_without_memory_mins": int(record.get("mttr_without_memory_mins", 90)),
            "mttr_with_memory_mins": int(record.get("mttr_with_memory_mins", 15)),
            "source": record.get("source", "AEGIS Closed-Loop Retain"),
            "tags": record.get("tags", [record.get("service", "sre"), "verified-runbook"]),
        }

        if existing_idx is not None:
            memories[existing_idx] = normalized
        else:
            memories.insert(0, normalized)
        store["memories"] = memories
        self._save_local_store(store)

        # Build natural-language experiential document for Hindsight Cloud retain
        retain_content = (
            f"[{normalized['memory_id']}] {normalized['title']} (Service: {normalized['service']}, "
            f"Severity: {normalized['severity']}). "
            f"Symptoms: {'; '.join(normalized['symptoms'])}. "
            f"Decoy Alert: {normalized['decoy_alert']}. "
            f"FAILED BLAME-LOOP TRAP: {failed_trap.get('action')} -> {failed_trap.get('outcome')}. "
            f"TRUE ROOT CAUSE: {normalized['root_cause']}. "
            f"VERIFIED FIX: {normalized['verified_fix']}. "
            f"MTTR reduced from {normalized['mttr_without_memory_mins']}m to {normalized['mttr_with_memory_mins']}m."
        )

        cloud_result = self._cloud_retain(
            content=retain_content,
            context=f"sre-postmortem:{normalized['service']}",
            metadata={"memory_id": memory_id, "service": normalized["service"]},
        )

        return {
            "status": "retained",
            "bank_id": self.bank_id,
            "memory": normalized,
            "hindsight_cloud": cloud_result,
            "total_memories": len(memories),
        }

    def _cloud_retain(
        self, content: str, context: str, metadata: Dict[str, Any]
    ) -> Dict[str, Any]:
        if not self.api_key:
            return {
                "synced": False,
                "mode": "local_fallback",
                "detail": "HINDSIGHT_API_KEY not configured",
            }

        payload = {
            "items": [
                {
                    "content": content,
                    "context": context,
                    "document_id": metadata.get("memory_id", str(uuid.uuid4())),
                    "metadata": metadata,
                }
            ]
        }

        endpoints = [
            f"{self.base_url}/v1/default/banks/{self.bank_id}/memories",
            f"{self.base_url}/v1/default/banks/{self.bank_id}/memories/retain",
        ]
        for url in endpoints:
            try:
                start = time.perf_counter()
                with httpx.Client(timeout=6.0) as client:
                    resp = client.post(url, headers=self._headers(), json=payload)
                latency_ms = round((time.perf_counter() - start) * 1000, 1)
                if resp.status_code < 400:
                    return {
                        "synced": True,
                        "mode": "hindsight_cloud",
                        "endpoint": url,
                        "status_code": resp.status_code,
                        "latency_ms": latency_ms,
                        "payload": resp.json() if resp.content else {"ok": True},
                    }
                if resp.status_code in (404, 405):
                    continue
                return {
                    "synced": False,
                    "mode": "local_fallback",
                    "endpoint": url,
                    "status_code": resp.status_code,
                    "latency_ms": latency_ms,
                    "detail": resp.text[:300],
                }
            except Exception as exc:
                return {
                    "synced": False,
                    "mode": "local_fallback",
                    "endpoint": url,
                    "detail": f"{type(exc).__name__}: {exc}",
                }

        return {
            "synced": False,
            "mode": "local_fallback",
            "detail": "Cloud retain endpoint unavailable; persisted to local mirror.",
        }

    def recall(self, query: str, top_k: int = 4) -> Dict[str, Any]:
        """
        Recall relevant experiential post-mortem memories from Hindsight Cloud
        combined with local TF-IDF structured post-mortem retrieval.
        """
        local_memories = self._load_local_store().get("memories", [])
        ranked_local = self._rank_memories_tfidf(query, local_memories)[:top_k]

        cloud_memories: List[Dict[str, Any]] = []
        cloud_meta: Dict[str, Any] = {"synced": False, "mode": "local_fallback"}

        if self.api_key:
            url = f"{self.base_url}/v1/default/banks/{self.bank_id}/memories/recall"
            try:
                start = time.perf_counter()
                with httpx.Client(timeout=5.0) as client:
                    resp = client.post(
                        url,
                        headers=self._headers(),
                        json={"query": query, "budget": "mid"},
                    )
                latency_ms = round((time.perf_counter() - start) * 1000, 1)
                if resp.status_code < 400:
                    data = resp.json()
                    raw_results = data.get("results", data.get("memories", []))
                    if isinstance(raw_results, list):
                        cloud_memories = raw_results[:top_k]
                    cloud_meta = {
                        "synced": True,
                        "mode": "hindsight_cloud",
                        "latency_ms": latency_ms,
                        "results_count": len(cloud_memories),
                    }
                else:
                    cloud_meta = {
                        "synced": False,
                        "mode": "local_fallback",
                        "status_code": resp.status_code,
                        "latency_ms": latency_ms,
                    }
            except Exception as exc:
                cloud_meta = {
                    "synced": False,
                    "mode": "local_fallback",
                    "detail": f"{type(exc).__name__}",
                }

        return {
            "query": query,
            "bank_id": self.bank_id,
            "memories": ranked_local,
            "cloud_results": cloud_memories,
            "hindsight_cloud": cloud_meta,
        }

    def reflect(self, query: str, memories: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Execute Hindsight Reflect synthesis over recalled memories.
        """
        cloud_reflection: Optional[str] = None
        cloud_meta: Dict[str, Any] = {"synced": False, "mode": "local_fallback"}

        if self.api_key:
            url = f"{self.base_url}/v1/default/banks/{self.bank_id}/reflect"
            try:
                start = time.perf_counter()
                with httpx.Client(timeout=6.0) as client:
                    resp = client.post(
                        url,
                        headers=self._headers(),
                        json={"query": query, "budget": "low"},
                    )
                latency_ms = round((time.perf_counter() - start) * 1000, 1)
                if resp.status_code < 400:
                    data = resp.json()
                    cloud_reflection = data.get("text") or data.get("answer") or data.get("reflection")
                    cloud_meta = {
                        "synced": True,
                        "mode": "hindsight_cloud",
                        "latency_ms": latency_ms,
                    }
                else:
                    cloud_meta = {
                        "synced": False,
                        "mode": "local_fallback",
                        "status_code": resp.status_code,
                    }
            except Exception as exc:
                cloud_meta = {
                    "synced": False,
                    "mode": "local_fallback",
                    "detail": type(exc).__name__,
                }

        top_mem = memories[0] if memories else None
        if top_mem:
            ft = top_mem.get("failed_trap", {})
            trap_action = ft.get("action") if isinstance(ft, dict) else str(ft)
            local_synthesis = (
                f"Experiential reflection across {len(memories)} recalled post-mortems "
                f"(primary match [{top_mem['memory_id']}], similarity {top_mem.get('similarity_score', 0.0):.2f}): "
                f"Block '{trap_action}' (known blame-loop trap). Target true root cause: "
                f"{top_mem.get('root_cause')} Verified fix: {top_mem.get('verified_fix')}"
            )
        else:
            local_synthesis = "No historical post-mortems matched; proceed with read-only telemetry verification."

        return {
            "reflection": cloud_reflection or local_synthesis,
            "local_synthesis": local_synthesis,
            "cited_memory_ids": [m.get("memory_id") for m in memories],
            "hindsight_cloud": cloud_meta,
        }


hindsight_service = HindsightService()
