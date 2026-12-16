import json
import streamlit as st
from datetime import datetime, timezone
from backend.models import IncomingAlert, IncidentPostMortem
from backend.triage_agent import IncidentTriageAgent
from backend.postmortem_parser import PostMortemExtractor

st.set_page_config(
    page_title="AEGIS SRE | Hindsight Blame-Loop Breaker",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Custom Cyber-SRE War-Room Styling
st.markdown(
    """
    <style>
    .stApp {
        background: radial-gradient(circle at top right, #111c33 0%, #090d16 55%);
    }
    .warroom-header {
        background: linear-gradient(135deg, rgba(17, 24, 39, 0.92), rgba(15, 23, 42, 0.96));
        border: 1px solid rgba(0, 229, 255, 0.25);
        border-radius: 14px;
        padding: 20px 26px;
        margin-bottom: 18px;
        box-shadow: 0 8px 32px rgba(0, 0, 0, 0.45);
    }
    .warroom-title {
        font-size: 1.85rem;
        font-weight: 800;
        background: linear-gradient(90deg, #FFFFFF 0%, #38BDF8 55%, #00E5FF 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin: 0;
    }
    .warroom-sub {
        color: #94A3B8;
        font-size: 0.95rem;
        margin-top: 4px;
    }
    .status-strip {
        display: flex;
        flex-wrap: wrap;
        gap: 10px;
        margin-top: 14px;
    }
    .pill-green {
        background: rgba(16, 185, 129, 0.14);
        border: 1px solid rgba(16, 185, 129, 0.45);
        color: #34D399;
        padding: 4px 12px;
        border-radius: 999px;
        font-size: 0.78rem;
        font-weight: 600;
    }
    .pill-cyan {
        background: rgba(0, 229, 255, 0.12);
        border: 1px solid rgba(0, 229, 255, 0.4);
        color: #38BDF8;
        padding: 4px 12px;
        border-radius: 999px;
        font-size: 0.78rem;
        font-weight: 600;
    }
    .pill-amber {
        background: rgba(245, 158, 11, 0.14);
        border: 1px solid rgba(245, 158, 11, 0.45);
        color: #FBBF24;
        padding: 4px 12px;
        border-radius: 999px;
        font-size: 0.78rem;
        font-weight: 600;
    }
    .trap-banner {
        background: linear-gradient(90deg, rgba(220, 38, 38, 0.22), rgba(153, 27, 27, 0.12));
        border-left: 4px solid #EF4444;
        border-top: 1px solid rgba(239, 68, 68, 0.35);
        border-right: 1px solid rgba(239, 68, 68, 0.35);
        border-bottom: 1px solid rgba(239, 68, 68, 0.35);
        border-radius: 10px;
        padding: 14px 16px;
        margin-bottom: 12px;
    }
    .hyp-card {
        background: rgba(17, 24, 39, 0.85);
        border: 1px solid rgba(148, 163, 184, 0.2);
        border-radius: 12px;
        padding: 16px;
        margin-bottom: 12px;
    }
    .hyp-card-top {
        background: linear-gradient(145deg, rgba(6, 78, 59, 0.25), rgba(17, 24, 39, 0.92));
        border: 1px solid rgba(16, 185, 129, 0.45);
        border-radius: 12px;
        padding: 16px;
        margin-bottom: 12px;
    }
    .badge-adjusted {
        background: rgba(56, 189, 248, 0.16);
        border: 1px solid rgba(56, 189, 248, 0.45);
        color: #7DD3FC;
        padding: 2px 9px;
        border-radius: 999px;
        font-size: 0.72rem;
        font-weight: 600;
        margin-left: 6px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

if "agent" not in st.session_state:
    st.session_state.agent = IncidentTriageAgent()
if "extractor" not in st.session_state:
    st.session_state.extractor = PostMortemExtractor()

agent: IncidentTriageAgent = st.session_state.agent
extractor: PostMortemExtractor = st.session_state.extractor
stored_records = agent.memory._load_local_mirror()

# Top War-Room Header Banner
cloud_badge = (
    '<span class="pill-green">● HINDSIGHT CLOUD CONNECTED</span>'
    if agent.memory.client
    else '<span class="pill-amber">● LOCAL MIRROR ACTIVE</span>'
)
st.markdown(
    f"""
    <div class="warroom-header">
        <div class="warroom-title">🛡️ AEGIS SRE // Post-Mortem Amnesia & Blame-Loop Breaker</div>
        <div class="warroom-sub">
            Autonomous Incident Triage Engine powered by Hindsight Experiential Memory, TF-IDF Blame Penalties & 4-Tier Self-Healing LLM Failover
        </div>
        <div class="status-strip">
            {cloud_badge}
            <span class="pill-cyan">MEMORY BANK: {agent.memory.bank_id}</span>
            <span class="pill-cyan">RETAINED POST-MORTEMS: {len(stored_records)}</span>
            <span class="pill-green">LLM GATEWAY: 4-TIER SELF-HEALING</span>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# Sidebar Controls
with st.sidebar:
    st.markdown("### 🧠 Hindsight Memory Controls")
    if st.button("📥 Sync Seed Post-Mortems to Cloud", use_container_width=True):
        count = agent.memory.seed_from_file()
        st.success(f"Synced {count} verified post-mortems into Hindsight Cloud!")
        st.rerun()

    st.divider()
    st.markdown("### ⚡ Chaos & Failover Testing")
    simulate_outage = st.toggle(
        "Simulate Primary LLM (503) Outage",
        value=False,
        help="Forces Tier-1 Groq Primary to fail and tests automatic multi-tier recovery.",
    )

    st.divider()
    st.markdown("### ✍️ Quick Post-Mortem Entry")
    with st.form("quick_pm_form"):
        pm_id = st.text_input("Incident ID", value="INC-2026-129")
        pm_service = st.text_input("Service", value="checkout-api")
        pm_symptoms = st.text_input(
            "Symptoms (comma-separated)",
            value="HTTP 504 timeout on checkout, Redis latency spike 49ms",
        )
        pm_false = st.text_input("False Lead Trap", value="Restarted Redis session nodes")
        pm_outcome = st.text_input(
            "Trap Outcome",
            value="FAILED — Flushed active carts and added 18m downtime",
        )
        pm_root = st.text_input(
            "Verified Root Cause",
            value="postgres-read-replica connection pool exhaustion from report-worker",
        )
        pm_fix = st.text_input(
            "Verified Fix",
            value="Terminated long-running report-worker query PIDs",
        )
        if st.form_submit_button("💾 Retain in Hindsight", use_container_width=True):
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
            st.success(f"Retained {res['incident_id']}!")
            st.rerun()

# Main 3-Tab Command Center
tab_triage, tab_ingest, tab_analytics = st.tabs(
    [
        "🚨 Live Triage War-Room",
        "📄 Auto-Ingest Raw Post-Mortem",
        "📊 Blame-Loop Analytics & Webhook API",
    ]
)

with tab_triage:
    preset_choice = st.selectbox(
        "⚡ Quick-Load Production Alert Scenario",
        [
            "Scenario 1: checkout-api 504 + Redis Latency Spike (Blame-Loop Trap)",
            "Scenario 2: payment-gateway Webhook Timeouts + Kafka Lag",
            "Scenario 3: auth-service JWT 401 Surge + High Pod CPU",
        ],
    )

    presets = {
        "Scenario 1: checkout-api 504 + Redis Latency Spike (Blame-Loop Trap)": {
            "service": "checkout-api",
            "severity": "SEV-1",
            "symptoms": "HTTP 504 Gateway Timeout on /api/v2/checkout\nRedis session cache latency spiked to 48ms\nHigh worker thread saturation",
            "log": "Upstream request timeout after 5000ms while awaiting session lock & cart hydration",
        },
        "Scenario 2: payment-gateway Webhook Timeouts + Kafka Lag": {
            "service": "payment-gateway",
            "severity": "SEV-1",
            "symptoms": "Webhook signature verification timeouts\nKafka consumer lag growing rapidly on payment-events topic",
            "log": "HMAC verification timeout / socket hang up on auth-kms-service",
        },
        "Scenario 3: auth-service JWT 401 Surge + High Pod CPU": {
            "service": "auth-service",
            "severity": "SEV-1",
            "symptoms": "JWT token validation failures (HTTP 401 surge)\nHigh CPU utilization on auth-service pods",
            "log": "JWKS key fetch timeout from identity-provider-cache",
        },
    }
    active_preset = presets[preset_choice]

    col_in1, col_in2 = st.columns([1, 2])
    with col_in1:
        service_input = st.text_input("Affected Service", value=active_preset["service"])
        severity_input = st.selectbox("Severity Level", ["SEV-1", "SEV-2", "SEV-3"], index=0)
    with col_in2:
        symptoms_input = st.text_area(
            "Observed Telemetry & Symptoms (one per line)",
            value=active_preset["symptoms"],
            height=96,
        )
        error_log_input = st.text_input("Primary Stack / Error Log", value=active_preset["log"])

    if st.button("🚀 Execute Side-by-Side Triage Diagnosis", type="primary", use_container_width=True):
        alert = IncomingAlert(
            service=service_input,
            severity=severity_input,
            symptoms=[s.strip() for s in symptoms_input.splitlines() if s.strip()],
            error_log=error_log_input,
        )

        with st.spinner("Querying Hindsight Cloud memory bank & running dual-mode inference..."):
            baseline_res = agent.diagnose(alert, use_memory=False, simulate_primary_outage=simulate_outage)
            memory_res = agent.diagnose(alert, use_memory=True, simulate_primary_outage=simulate_outage)
            telemetry = dict(agent.last_telemetry)

        if telemetry.get("failover_triggered"):
            st.warning(
                f"🔄 **SELF-HEALING FAILOVER ACTIVE** — Routed to `{telemetry.get('selected_provider')}` "
                f"in `{telemetry.get('latency_ms')} ms` | Trace: `{' -> '.join(telemetry.get('attempts', []))}`"
            )
        else:
            st.success(
                f"⚡ **LLM GATEWAY HEALTHY** — `{telemetry.get('selected_provider')}` responded in `{telemetry.get('latency_ms')} ms`"
            )

        left_col, right_col = st.columns(2, gap="large")

        with left_col:
            st.markdown("#### ❌ Cold-Start Baseline (Post-Mortem Amnesia)")
            st.metric(
                "Projected Resolution Time (MTTR)",
                f"{baseline_res.estimated_mttr_minutes} mins",
                delta="High Blame-Loop Risk",
                delta_color="inverse",
            )
            st.caption(baseline_res.incident_summary)
            for h in baseline_res.ranked_hypotheses:
                conf_pct = int(h.confidence_score * 100)
                st.markdown(
                    f"""
                    <div class="hyp-card">
                        <strong>#{h.rank} {h.suspected_root_cause}</strong><br/>
                        <span style="color:#F87171;font-size:0.82rem;">Confidence: {conf_pct}%</span>
                        <p style="margin:8px 0 4px 0;font-size:0.9rem;"><strong>Action:</strong> {h.recommended_action}</p>
                        <div style="color:#94A3B8;font-size:0.8rem;">{h.reasoning}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

        with right_col:
            st.markdown("#### ✅ Hindsight Memory-Augmented (Blame-Loop Broken)")
            mttr_saved = max(baseline_res.estimated_mttr_minutes - memory_res.estimated_mttr_minutes, 0)
            st.metric(
                "Projected Resolution Time (MTTR)",
                f"{memory_res.estimated_mttr_minutes} mins",
                delta=f"-{mttr_saved} mins saved via Hindsight",
            )

            for w in memory_res.blame_loop_warnings:
                st.markdown(
                    f"""
                    <div class="trap-banner">
                        <strong style="color:#FCA5A5;">🚫 BLAME-LOOP TRAP DETECTED [{w.blamed_component}] — Penalty {w.penalty_score}</strong><br/>
                        <span style="color:#FECACA;font-size:0.88rem;"><strong>DO NOT EXECUTE:</strong> {w.trap_action} (Failed {w.failure_count}x)</span><br/>
                        <span style="color:#E5E7EB;font-size:0.8rem;">{w.historical_evidence}</span>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

            for idx, h in enumerate(memory_res.ranked_hypotheses):
                conf_pct = int(h.confidence_score * 100)
                card_cls = "hyp-card-top" if idx == 0 else "hyp-card"
                badge = '<span class="badge-adjusted">🛡️ Blame-Loop Adjusted</span>' if h.blame_loop_adjusted else ""
                st.markdown(
                    f"""
                    <div class="{card_cls}">
                        <strong>#{h.rank} {h.suspected_root_cause}</strong> {badge}<br/>
                        <span style="color:#34D399;font-size:0.82rem;">Confidence: {conf_pct}% &nbsp;|&nbsp; ML Similarity: {h.ml_similarity_score}</span>
                        <p style="margin:8px 0 4px 0;font-size:0.9rem;"><strong>Action:</strong> {h.recommended_action}</p>
                        <div style="color:#94A3B8;font-size:0.8rem;">{h.reasoning}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

            if memory_res.ranked_hypotheses:
                top_h = memory_res.ranked_hypotheses[0]
                slack_msg = (
                    f"🚨 *[{severity_input}] {service_input} Incident Triage (AEGIS Hindsight)*\n"
                    f"• *Verified Top Root Cause ({int(top_h.confidence_score*100)}%):* {top_h.suspected_root_cause}\n"
                    f"• *Immediate Runbook Action:* {top_h.recommended_action}\n"
                    f"• *Blame-Loop Guard:* {len(memory_res.blame_loop_warnings)} recurring false-lead trap(s) blocked."
                )
                with st.expander("📋 Copy Slack / PagerDuty War-Room Broadcast"):
                    st.code(slack_msg, language="markdown")

            with st.expander("🔍 Inspect Recalled Hindsight Memories"):
                for m in memory_res.raw_memories_used:
                    st.markdown(f"- {m}")

with tab_ingest:
    st.markdown("#### 📄 Unstructured Post-Mortem & Slack War-Room Auto-Extractor")
    st.caption(
        "Paste any raw Markdown post-mortem or Slack incident recap below. The LLM extracts the false-lead trap and verified fix and retains it straight into Hindsight Cloud."
    )
    sample_raw = (
        "Incident INC-2026-140 on notification-service (SEV-2). At 03:10 UTC, push notifications stalled with "
        "RabbitMQ queue depth hitting 120k and worker memory spiking. On-call initially scaled RabbitMQ consumers from "
        "5 to 25, which failed because all 25 consumers hammered the Firebase APNs token endpoint and got IP-banned for 20 mins. "
        "True root cause was an expired OAuth token refresh lock in Redis. Fixed by deploying single-leader token refresh and throttling worker concurrency."
    )
    raw_input = st.text_area("Raw Incident Post-Mortem / Slack Transcript", value=sample_raw, height=150)
    if st.button("🧠 Extract & Retain into Hindsight Cloud", type="primary"):
        with st.spinner("Extracting structured post-mortem schema & syncing to Hindsight Cloud..."):
            try:
                extracted_pm = extractor.parse_raw_text(raw_input)
                sync_res = agent.memory.retain_postmortem(extracted_pm)
                st.success(
                    f"Extracted & Retained **{extracted_pm.incident_id}** (`{extracted_pm.service}`)! Cloud Synced: `{sync_res['hindsight_cloud_synced']}`"
                )
                st.json(extracted_pm.model_dump())
            except Exception as exc:
                st.error(f"Extraction failed: {exc}")

with tab_analytics:
    st.markdown("#### 📊 Historical Blame-Loop Audit & FastAPI Webhook Integration")
    if stored_records:
        c1, c2, c3 = st.columns(3)
        avg_mttr = int(sum(r.get("mttr_minutes", 45) for r in stored_records) / len(stored_records))
        services_count = len({r.get("service") for r in stored_records})
        c1.metric("Total Retained Post-Mortems", len(stored_records))
        c2.metric("Protected Microservices", services_count)
        c3.metric("Historical Baseline Avg MTTR", f"{avg_mttr} mins")

        st.markdown("##### Stored Post-Mortem Knowledge Base")
        st.dataframe(
            [
                {
                    "ID": r["incident_id"],
                    "Service": r["service"],
                    "Severity": r["severity"],
                    "Blocked False Lead": r["initial_false_lead"],
                    "Verified Root Cause": r["verified_root_cause"],
                    "Historical MTTR (m)": r["mttr_minutes"],
                }
                for r in stored_records
            ],
            use_container_width=True,
        )

    st.markdown("##### 🔌 Live Webhook API (`uvicorn backend.api:app --port 8000`)")
    st.code(
        'curl -X POST "http://localhost:8000/webhook/alert" \\\n'
        '  -H "Content-Type: application/json" \\\n'
        '  -d \'{"service": "checkout-api", "severity": "SEV-1", "symptoms": ["HTTP 504 timeout", "Redis latency 48ms"], "error_log": "Timeout awaiting session lock"}\'',
        language="bash",
    )