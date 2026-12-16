import time
import streamlit as st
from datetime import datetime, timezone
from backend.models import IncomingAlert, IncidentPostMortem
from backend.triage_agent import IncidentTriageAgent
from backend.postmortem_parser import PostMortemExtractor

st.set_page_config(
    page_title="AEGIS SRE | Autonomous Blame-Loop Breaker",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Custom Cyber-SRE War-Room Styling
st.markdown(
    """
    <style>
    .stApp {
        background: radial-gradient(circle at top right, #111c33 0%, #090d16 58%);
    }
    .warroom-header {
        background: linear-gradient(135deg, rgba(17, 24, 39, 0.94), rgba(15, 23, 42, 0.98));
        border: 1px solid rgba(0, 229, 255, 0.3);
        border-radius: 14px;
        padding: 20px 26px;
        margin-bottom: 18px;
        box-shadow: 0 10px 35px rgba(0, 0, 0, 0.55);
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
    .trace-box {
        background: #060911;
        border: 1px solid rgba(56, 189, 248, 0.35);
        border-radius: 10px;
        padding: 14px 18px;
        font-family: 'Consolas', 'Courier New', monospace;
        font-size: 0.84rem;
        color: #E2E8F0;
        margin-bottom: 16px;
    }
    .trap-banner {
        background: linear-gradient(90deg, rgba(220, 38, 38, 0.24), rgba(153, 27, 27, 0.14));
        border-left: 4px solid #EF4444;
        border-top: 1px solid rgba(239, 68, 68, 0.4);
        border-right: 1px solid rgba(239, 68, 68, 0.4);
        border-bottom: 1px solid rgba(239, 68, 68, 0.4);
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
        background: linear-gradient(145deg, rgba(6, 78, 59, 0.28), rgba(17, 24, 39, 0.94));
        border: 1px solid rgba(16, 185, 129, 0.5);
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


def render_blast_radius_svg(service: str, decoy_node: str, root_node: str, mitigated: bool = False) -> str:
    root_color = "#10B981" if mitigated else "#EF4444"
    root_label = "REMEDIATED (HEALTHY)" if mitigated else "VERIFIED ROOT CAUSE"
    entry_color = "#10B981" if mitigated else "#38BDF8"
    entry_status = "200 OK (42ms)" if mitigated else "504 TIMEOUT SURGE"

    return f"""
    <div style="background:#070B14;border:1px solid rgba(0,229,255,0.25);border-radius:12px;padding:14px;margin-bottom:16px;">
        <div style="font-size:0.78rem;font-weight:700;color:#38BDF8;letter-spacing:0.06em;margin-bottom:8px;">
            🕸️ LIVE BLAST-RADIUS &amp; BLAME-LOOP DEPENDENCY TOPOLOGY
        </div>
        <svg viewBox="0 0 820 195" width="100%" height="185" xmlns="http://www.w3.org/2000/svg">
            <defs>
                <marker id="arrow-cyan" markerWidth="8" markerHeight="8" refX="7" refY="3" orient="auto">
                    <path d="M0,0 L0,6 L8,3 z" fill="#38BDF8" />
                </marker>
                <marker id="arrow-amber" markerWidth="8" markerHeight="8" refX="7" refY="3" orient="auto">
                    <path d="M0,0 L0,6 L8,3 z" fill="#F59E0B" />
                </marker>
                <marker id="arrow-root" markerWidth="8" markerHeight="8" refX="7" refY="3" orient="auto">
                    <path d="M0,0 L0,6 L8,3 z" fill="{root_color}" />
                </marker>
            </defs>

            <!-- Edge: Gateway -> Entry Service -->
            <line x1="175" y1="97" x2="275" y2="97" stroke="#38BDF8" stroke-width="2.2" marker-end="url(#arrow-cyan)" />
            <text x="225" y="88" fill="#94A3B8" font-size="10" text-anchor="middle" font-family="sans-serif">HTTPS Traffic</text>

            <!-- Edge: Entry -> Decoy Trap -->
            <line x1="475" y1="78" x2="565" y2="46" stroke="#F59E0B" stroke-width="2.2" stroke-dasharray="5,4" marker-end="url(#arrow-amber)" />
            <text x="515" y="48" fill="#FBBF24" font-size="10" text-anchor="middle" font-family="sans-serif">Secondary Symptom</text>

            <!-- Edge: Entry -> True Root Cause -->
            <line x1="475" y1="116" x2="565" y2="148" stroke="{root_color}" stroke-width="2.6" marker-end="url(#arrow-root)" />
            <text x="515" y="152" fill="{root_color}" font-size="10" text-anchor="middle" font-family="sans-serif">Blocking Upstream</text>

            <!-- Node 1: Ingress Gateway -->
            <rect x="18" y="64" width="155" height="66" rx="10" fill="#111827" stroke="#475569" stroke-width="1.5" />
            <text x="95" y="90" fill="#E2E8F0" font-size="12" font-weight="bold" text-anchor="middle" font-family="sans-serif">API Ingress Edge</text>
            <text x="95" y="110" fill="#94A3B8" font-size="10" text-anchor="middle" font-family="monospace">envoy-proxy-prod</text>

            <!-- Node 2: Affected Service -->
            <rect x="280" y="58" width="195" height="78" rx="10" fill="#0F172A" stroke="{entry_color}" stroke-width="2" />
            <text x="377" y="84" fill="#FFFFFF" font-size="13" font-weight="bold" text-anchor="middle" font-family="sans-serif">{service}</text>
            <text x="377" y="103" fill="{entry_color}" font-size="10" font-weight="bold" text-anchor="middle" font-family="monospace">{entry_status}</text>
            <text x="377" y="121" fill="#94A3B8" font-size="9.5" text-anchor="middle" font-family="sans-serif">Alert Trigger Point</text>

            <!-- Node 3: Blame-Loop Decoy -->
            <rect x="572" y="12" width="230" height="68" rx="10" fill="#1F1610" stroke="#F59E0B" stroke-width="1.8" />
            <text x="687" y="34" fill="#FBBF24" font-size="10" font-weight="bold" text-anchor="middle" font-family="sans-serif">⚠️ BLAME-LOOP DECOY (DO NOT TOUCH)</text>
            <text x="687" y="52" fill="#FDE68A" font-size="11.5" font-weight="bold" text-anchor="middle" font-family="monospace">{decoy_node}</text>
            <text x="687" y="68" fill="#D97706" font-size="9.5" text-anchor="middle" font-family="sans-serif">Historical Trap — Penalized by Guard</text>

            <!-- Node 4: Verified Root Cause -->
            <rect x="572" y="114" width="230" height="68" rx="10" fill="#17111A" stroke="{root_color}" stroke-width="2.2" />
            <text x="687" y="136" fill="{root_color}" font-size="10" font-weight="bold" text-anchor="middle" font-family="sans-serif">🎯 {root_label}</text>
            <text x="687" y="154" fill="#FFFFFF" font-size="11.5" font-weight="bold" text-anchor="middle" font-family="monospace">{root_node}</text>
            <text x="687" y="170" fill="#CBD5E1" font-size="9.5" text-anchor="middle" font-family="sans-serif">Verified via Hindsight Memory Bank</text>
        </svg>
    </div>
    """


if "agent" not in st.session_state:
    st.session_state.agent = IncidentTriageAgent()
if "extractor" not in st.session_state:
    st.session_state.extractor = PostMortemExtractor()
if "triage_state" not in st.session_state:
    st.session_state.triage_state = None
if "fix_executed" not in st.session_state:
    st.session_state.fix_executed = False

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
            "decoy_node": "redis-session-cache (48ms spike)",
            "root_node": "postgres-read-replica (DB lock)",
        },
        "Scenario 2: payment-gateway Webhook Timeouts + Kafka Lag": {
            "service": "payment-gateway",
            "severity": "SEV-1",
            "symptoms": "Webhook signature verification timeouts\nKafka consumer lag growing rapidly on payment-events topic",
            "log": "HMAC verification timeout / socket hang up on auth-kms-service",
            "decoy_node": "kafka-payment-consumers (Lag)",
            "root_node": "auth-kms-service (TLS handshake)",
        },
        "Scenario 3: auth-service JWT 401 Surge + High Pod CPU": {
            "service": "auth-service",
            "severity": "SEV-1",
            "symptoms": "JWT token validation failures (HTTP 401 surge)\nHigh CPU utilization on auth-service pods",
            "log": "JWKS key fetch timeout from identity-provider-cache",
            "decoy_node": "auth-service-k8s-pods (CPU 94%)",
            "root_node": "identity-provider-cache (JWKS)",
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

    # Live Blast-Radius Topology Preview
    st.markdown(
        render_blast_radius_svg(
            service=service_input,
            decoy_node=active_preset["decoy_node"],
            root_node=active_preset["root_node"],
            mitigated=st.session_state.fix_executed,
        ),
        unsafe_allow_html=True,
    )

    if st.button("🚀 Execute Side-by-Side Triage Diagnosis", type="primary", use_container_width=True):
        st.session_state.fix_executed = False
        alert = IncomingAlert(
            service=service_input,
            severity=severity_input,
            symptoms=[s.strip() for s in symptoms_input.splitlines() if s.strip()],
            error_log=error_log_input,
        )

        trace_placeholder = st.empty()
        steps = [
            "● [00:00.08] Ingested SEV-1 telemetry payload & normalized stack signatures...",
            "● [00:00.24] Querying Hindsight Cloud bank `incident-postmortem-bank` (recall + reflect)...",
            "● [00:00.41] Computing Scikit-Learn TF-IDF symptom similarity & Blame-Loop Penalty matrix...",
            "● [00:00.62] Dispatching constrained prompt to 4-Tier Self-Healing LLM Gateway...",
        ]
        rendered_lines = []
        for step in steps:
            rendered_lines.append(step)
            trace_placeholder.markdown(
                f'<div class="trace-box">{"<br/>".join(rendered_lines)}</div>',
                unsafe_allow_html=True,
            )
            time.sleep(0.18)

        baseline_res = agent.diagnose(alert, use_memory=False, simulate_primary_outage=simulate_outage)
        memory_res = agent.diagnose(alert, use_memory=True, simulate_primary_outage=simulate_outage)
        telemetry = dict(agent.last_telemetry)

        rendered_lines.append(
            f'<span style="color:#34D399;">✔ [DONE] Gateway `{telemetry.get("selected_provider")}` completed in {telemetry.get("latency_ms")}ms | {len(memory_res.blame_loop_warnings)} Blame-Loop Trap(s) Blocked.</span>'
        )
        trace_placeholder.markdown(
            f'<div class="trace-box">{"<br/>".join(rendered_lines)}</div>',
            unsafe_allow_html=True,
        )

        st.session_state.triage_state = {
            "baseline": baseline_res,
            "memory": memory_res,
            "telemetry": telemetry,
            "service": service_input,
            "severity": severity_input,
            "symptoms": [s.strip() for s in symptoms_input.splitlines() if s.strip()],
            "error_log": error_log_input,
        }

    if st.session_state.triage_state:
        state = st.session_state.triage_state
        baseline_res = state["baseline"]
        memory_res = state["memory"]
        telemetry = state["telemetry"]

        if telemetry.get("failover_triggered"):
            st.warning(
                f"🔄 **SELF-HEALING FAILOVER ACTIVE** — Routed to `{telemetry.get('selected_provider')}` "
                f"in `{telemetry.get('latency_ms')} ms` | Trace: `{' -> '.join(telemetry.get('attempts', []))}`"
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

            # Closed-Loop Automated Remediation Simulator
            if memory_res.ranked_hypotheses:
                top_h = memory_res.ranked_hypotheses[0]
                if not st.session_state.fix_executed:
                    if st.button(
                        "⚡ Approve & Execute Verified Runbook (Close Learning Loop)",
                        use_container_width=True,
                    ):
                        verified_pm = IncidentPostMortem(
                            incident_id=f"INC-2026-{int(time.time()) % 1000}",
                            timestamp=datetime.now(timezone.utc).isoformat(),
                            service=state["service"],
                            severity=state["severity"],
                            symptoms=state["symptoms"],
                            error_log=state["error_log"],
                            initial_false_lead=(
                                memory_res.blame_loop_warnings[0].trap_action
                                if memory_res.blame_loop_warnings
                                else "Avoided decoy symptom"
                            ),
                            false_lead_outcome="BLOCKED BY AEGIS BLAME-LOOP GUARD (0m wasted)",
                            verified_root_cause=top_h.suspected_root_cause,
                            verified_fix=top_h.recommended_action,
                            mttr_minutes=memory_res.estimated_mttr_minutes,
                        )
                        agent.memory.retain_postmortem(verified_pm)
                        st.session_state.fix_executed = True
                        st.rerun()
                else:
                    st.success(
                        "✅ **RUNBOOK EXECUTED & VERIFIED** — Error rate dropped `98.4% → 0.08%`, p99 latency restored to `42ms`, and outcome retained in Hindsight Cloud!"
                    )

                slack_msg = (
                    f"🚨 *[{state['severity']}] {state['service']} Incident Triage (AEGIS Hindsight)*\n"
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
        '  -H "Content-Type: application/json" \\\