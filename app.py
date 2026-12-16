import streamlit as st
from datetime import datetime, timezone
from backend.models import IncomingAlert, IncidentPostMortem
from backend.triage_agent import IncidentTriageAgent

st.set_page_config(
    page_title="Post-Mortem Amnesia & Blame-Loop Breaker",
    page_icon="🛡️",
    layout="wide",
)

if "agent" not in st.session_state:
    st.session_state.agent = IncidentTriageAgent()

agent: IncidentTriageAgent = st.session_state.agent

st.title("🛡️ Post-Mortem 'Amnesia' & Blame-Loop Breaker")
st.caption(
    "Hindsight-Powered SRE Incident Triage Agent with Multi-Tier Self-Healing LLM Gateway"
)

with st.sidebar:
    st.header("🧠 Hindsight Memory Bank")
    st.write(f"**Bank ID:** `{agent.memory.bank_id}`")
    st.write(
        "**Cloud Sync:**",
        "🟢 Connected" if agent.memory.client else "🟡 Local Mirror Mode",
    )

    if st.button("📥 Seed Realistic Incident History", use_container_width=True):
        count = agent.memory.seed_from_file()
        st.success(f"Retained {count} verified post-mortems into Hindsight!")

    st.divider()
    st.header("⚡ Self-Healing LLM Gateway")
    simulate_outage = st.toggle(
        "Simulate Primary LLM (503) Outage",
        value=False,
        help="Tests automatic failover from Groq Primary -> Groq Fallback -> Ollama -> Cache.",
    )

    st.divider()
    st.header("📝 Log New Post-Mortem Lesson")
    with st.form("new_postmortem_form"):
        pm_id = st.text_input("Incident ID", value="INC-2026-129")
        pm_service = st.text_input("Service", value="checkout-api")
        pm_symptoms = st.text_input(
            "Symptoms (comma-separated)",
            value="HTTP 504 timeout on checkout, Redis latency spike 49ms",
        )
        pm_false = st.text_input(
            "Initial False Lead (Blame Trap)",
            value="Restarted Redis session nodes",
        )
        pm_outcome = st.text_input(
            "Why False Lead Failed",
            value="FAILED — Flushed active carts and caused 18m extra downtime",
        )
        pm_root = st.text_input(
            "Verified Root Cause",
            value="postgres-read-replica connection pool exhaustion from report-worker",
        )
        pm_fix = st.text_input(
            "Verified Fix",
            value="Terminated long-running report-worker query PIDs",
        )
        submitted = st.form_submit_button("💾 Retain Lesson in Hindsight")
        if submitted:
            new_pm = IncidentPostMortem(
                incident_id=pm_id,
                timestamp=datetime.now(timezone.utc).isoformat(),
                service=pm_service,
                symptoms=[s.strip() for s in pm_symptoms.split(",") if s.strip()],
                error_log="TimeoutException awaiting DB/session lock",
                initial_false_lead=pm_false,
                false_lead_outcome=pm_outcome,
                verified_root_cause=pm_root,
                verified_fix=pm_fix,
                mttr_minutes=15,
            )
            res = agent.memory.retain_postmortem(new_pm)
            st.success(f"Retained {res['incident_id']}! Cloud synced: {res['hindsight_cloud_synced']}")

st.subheader("🚨 Incoming Production Alert Simulator")
col_in1, col_in2 = st.columns([1, 2])
with col_in1:
    service_input = st.text_input("Affected Service", value="checkout-api")
    severity_input = st.selectbox("Severity", ["SEV-1", "SEV-2", "SEV-3"], index=0)
with col_in2:
    symptoms_input = st.text_area(
        "Observed Symptoms (one per line)",
        value="HTTP 504 Gateway Timeout on /api/v2/checkout\nRedis session cache latency spiked to 48ms\nHigh worker thread saturation",
        height=100,
    )
    error_log_input = st.text_input(
        "Primary Error Log",
        value="Upstream request timeout after 5000ms while awaiting session lock & cart hydration",
    )

if st.button("⚡ Run Side-by-Side Triage Comparison", type="primary", use_container_width=True):
    alert = IncomingAlert(
        service=service_input,
        severity=severity_input,
        symptoms=[s.strip() for s in symptoms_input.splitlines() if s.strip()],
        error_log=error_log_input,
    )

    with st.spinner("Running cold-start baseline vs. Hindsight memory-augmented triage..."):
        baseline_res = agent.diagnose(alert, use_memory=False, simulate_primary_outage=simulate_outage)
        baseline_telemetry = dict(agent.last_telemetry)

        memory_res = agent.diagnose(alert, use_memory=True, simulate_primary_outage=simulate_outage)
        memory_telemetry = dict(agent.last_telemetry)

    if memory_telemetry.get("failover_triggered"):
        st.warning(
            f"🔄 **Self-Healing LLM Failover Triggered!** Active Provider: "
            f"`{memory_telemetry.get('selected_provider')}` | Trace: `{' -> '.join(memory_telemetry.get('attempts', []))}`"
        )
    else:
        st.info(
            f"⚡ **Self-Healing LLM Gateway Healthy:** `{memory_telemetry.get('selected_provider')}` "
            f"({memory_telemetry.get('latency_ms')} ms)"
        )

    left_col, right_col = st.columns(2)

    with left_col:
        st.markdown("### ❌ Without Hindsight Memory (Amnesia)")
        st.metric("Estimated MTTR", f"{baseline_res.estimated_mttr_minutes} mins", delta="High Blame-Loop Risk", delta_color="inverse")
        st.info(baseline_res.incident_summary)
        for h in baseline_res.ranked_hypotheses:
            with st.container(border=True):
                st.markdown(f"**#{h.rank}: {h.suspected_root_cause}** (`{int(h.confidence_score*100)}%` confidence)")
                st.write(f"**Action:** {h.recommended_action}")
                st.caption(h.reasoning)

    with right_col:
        st.markdown("### ✅ With Hindsight Memory (Blame-Loop Broken)")
        mttr_saved = baseline_res.estimated_mttr_minutes - memory_res.estimated_mttr_minutes
        st.metric(
            "Estimated MTTR",
            f"{memory_res.estimated_mttr_minutes} mins",
            delta=f"-{max(mttr_saved, 0)} mins saved via Hindsight",
        )

        for w in memory_res.blame_loop_warnings:
            st.error(
                f"🚫 **BLAME-LOOP TRAP DETECTED ({w.blamed_component}):** Do NOT execute "
                f"*{w.trap_action}* (Failed {w.failure_count}x | Penalty: {w.penalty_score}).\n\n"
                f"**Evidence:** {w.historical_evidence}"
            )

        for h in memory_res.ranked_hypotheses:
            with st.container(border=True):
                badge = "🛡️ Blame-Loop Adjusted" if h.blame_loop_adjusted else ""
                st.markdown(
                    f"**#{h.rank}: {h.suspected_root_cause}** (`{int(h.confidence_score*100)}%` confidence) {badge}"
                )
                st.write(f"**Action:** {h.recommended_action}")
                st.caption(f"ML Similarity: {h.ml_similarity_score} | {h.reasoning}")

        with st.expander("🔍 View Recalled Hindsight Memories"):
            if memory_res.raw_memories_used:
                for m in memory_res.raw_memories_used:
                    st.markdown(f"- {m}")
            else:
                st.write("No memories seeded yet—click **Seed Realistic Incident History** in the sidebar!")