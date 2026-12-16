from typing import List, Dict, Any, Tuple
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from backend.models import IncomingAlert, BlameLoopWarning


class BlameLoopRiskScorer:
    """
    Computes TF-IDF symptom similarity and applies a negative experiential
    penalty to recurring false-lead actions.
    """

    def analyze_history(
        self, alert: IncomingAlert, past_incidents: List[Dict[str, Any]]
    ) -> Tuple[List[BlameLoopWarning], List[Dict[str, Any]]]:
        if not past_incidents:
            return [], []

        alert_text = f"{alert.service} {' '.join(alert.symptoms)} {alert.error_log}"
        corpus = [alert_text]
        for inc in past_incidents:
            inc_text = (
                f"{inc['service']} {' '.join(inc['symptoms'])} "
                f"{inc['error_log']} {inc['verified_root_cause']}"
            )
            corpus.append(inc_text)

        vectorizer = TfidfVectorizer(stop_words="english")
        tfidf_matrix = vectorizer.fit_transform(corpus)
        similarities = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:]).flatten()

        scored_incidents = []
        trap_counter: Dict[str, Dict[str, Any]] = {}

        for idx, inc in enumerate(past_incidents):
            sim_score = float(similarities[idx])
            if inc["service"].lower() == alert.service.lower():
                sim_score = min(1.0, sim_score + 0.25)

            scored_incidents.append({"incident": inc, "similarity": round(sim_score, 3)})

            if sim_score >= 0.25:
                trap_key = inc["initial_false_lead"]
                component = self._extract_component(trap_key)
                if component not in trap_counter:
                    trap_counter[component] = {
                        "trap_action": trap_key,
                        "count": 0,
                        "max_sim": 0.0,
                        "evidence": [],
                    }
                trap_counter[component]["count"] += 1
                trap_counter[component]["max_sim"] = max(trap_counter[component]["max_sim"], sim_score)
                trap_counter[component]["evidence"].append(
                    f"{inc['incident_id']}: {inc['false_lead_outcome']}"
                )

        scored_incidents.sort(key=lambda x: x["similarity"], reverse=True)

        warnings: List[BlameLoopWarning] = []
        for component, info in trap_counter.items():
            penalty = min(0.95, round(0.45 * info["count"] * max(info["max_sim"], 0.4), 2))
            warnings.append(
                BlameLoopWarning(
                    blamed_component=component,
                    trap_action=info["trap_action"],
                    failure_count=info["count"],
                    penalty_score=penalty,
                    historical_evidence=" | ".join(info["evidence"]),
                )
            )

        warnings.sort(key=lambda w: w.penalty_score, reverse=True)
        return warnings, scored_incidents

    def _extract_component(self, text: str) -> str:
        lowered = text.lower()
        for keyword in ["redis", "kafka", "postgres", "cache", "pod", "cpu", "network"]:
            if keyword in lowered:
                return keyword.upper()
        return "DECAYED_HYPOTHESIS"