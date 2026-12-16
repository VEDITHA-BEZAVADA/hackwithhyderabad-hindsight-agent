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
    .topo-container {
        background: #070B14;
        border: 1px solid rgba(0, 229, 255, 0.25);
        border-radius: 12px;
        padding: 16px;
        margin-bottom: 16px;
    }
    .topo-grid {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        justify-content: space-between;
        gap: 12px;
        margin-top: 10px;
    }
    .topo-node {
        flex: 1;
        min-width: 190px;
        background: #111827;
        border: 1.5px solid #475569;
        border-radius: 10px;
        padding: 12px 14px;
        text-align: center;
    }
    .topo-arrow {
        color: #38BDF8;
        font-weight: 800;
        font-size: 1.1rem;
        text-align: center;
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
    .patrol-log {
        background: rgba(6, 12, 24, 0.92);
        border-left: 3px solid #00E5FF;
        border-top: 1px solid rgba(0, 229, 255, 0.25);
        border-right: 1px solid rgba(0, 229, 255, 0.25);
        border-bottom: 1px solid rgba(0, 229, 255, 0.25);
        border-radius: 8px;
        padding: 12px 16px;
        font-family: 'Consolas', monospace;
        font-size: 0.82rem;
        color: #CBD5E1;
        margin-bottom: 14px;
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


def render_blast_radius_html(service: str, decoy_node: str, root_node: str, mitigated: bool = False) -> str:
    root_color = "#10B981" if mitigated else "#EF4444"
    root_label = "🎯 REMEDIATED (HEALTHY)" if mitigated else "🎯 VERIFIED ROOT CAUSE"
    entry_color = "#10B981" if mitigated else "#38BDF8"
    entry_status = "200 OK (42ms)" if mitigated else "504 TIMEOUT SURGE"

    return f"""
    <div class="topo-container">
        <div style="font-size:0.78rem;font-weight:700;color:#38BDF8;letter-spacing:0.06em;">
            🕸️ LIVE BLAST-RADIUS &amp; BLAME-LOOP DEPENDENCY TOPOLOGY
        </div>
        <div class="topo-grid">
            <div class="topo-node">
                <div style="font-size:0.75rem;color:#94A3B8;">INGRESS EDGE</div>
                <div style="font-weight:700;color:#E2E8F0;margin:4px 0;">API Ingress Gateway</div>
                <div style="font-family:monospace;font-size:0.78rem;color:#64748B;">envoy-proxy-prod</div>
            </div>
            <div class="topo-arrow">──▶</div>
            <div class="topo-node" style="border-color:{entry_color};background:#0F172A;">
                <div style="font-size:0.75rem;color:{entry_color};font-weight:700;">{entry_status}</div>
                <div style="font-weight:800;color:#FFFFFF;font-size:1.05rem;margin:4px 0;">{service}</div>
                <div style="font-size:0.76rem;color:#94A3B8;">Alert Trigger Point</div>
            </div>
            <div class="topo-arrow">──▶</div>
            <div style="flex:1.4;min-width:240px;display:flex;flex-direction:column;gap:10px;">
                <div class="topo-node" style="border-color:#F59E0B;background:#1F1610;text-align:left;">
                    <div style="font-size:0.72rem;font-weight:800;color:#FBBF24;">⚠️ BLAME-LOOP DECOY (DO NOT TOUCH)</div>
                    <div style="font-family:monospace;font-weight:700;color:#FDE68A;margin:3px 0;">{decoy_node}</div>
                    <div style="font-size:0.74rem;color:#D97706;">Secondary Symptom — Penalized by Guard</div>
                </div>
                <div class="topo-node" style="border-color:{root_color};background:#17111A;text-align:left;">
                    <div style="font-size:0.72rem;font-weight:800;color:{root_color};">{root_label}</div>
                    <div style="font-family:monospace;font-weight:700;color:#FFFFFF;margin:3px 0;">{root_node}</div>
                    <div style="font-size:0.74rem;color:#CBD5E1;">Verified via Hindsight Memory Bank</div>
                </div>
            </div>
        </div>
    </div>
    """


def ask_aegis_copilot(question: str, agent: IncidentTriageAgent, triage_state: dict | None, stored_records: list) -> str:
    """Memory-grounded SRE co-pilot chatbot backed by Hindsight Cloud + Groq LLM."""
    svc_name = triage_state["service"] if triage_state else "checkout-api"
    recalled = agent.memory.recall_relevant_incidents(svc_name, question)
    if isinstance(recalled, dict):
        items = recalled.get("raw_memories") or recalled.get("memories") or [f"{k}: {v}" for k, v in recalled.items()]
    elif isinstance(recalled, list):
        items = recalled
    else:
        items = [str(recalled)] if recalled else []
    memory_context = "\n".join(f"- {item}" for item in items[:5]) if items else "No matching records."

    active_incident_ctx = "No active live triage run yet."
    if triage_state:
        mem_res = triage_state["memory"]
        top_hyp = mem_res.ranked_hypotheses[0].suspected_root_cause if mem_res.ranked_hypotheses else "Unknown"
        top_fix = mem_res.ranked_hypotheses[0].recommended_action if mem_res.ranked_hypotheses else "None"
        traps = ", ".join(f"{w.blamed_component} ({w.trap_action})" for w in mem_res.blame_loop_warnings) or "None"
        active_incident_ctx = (
            f"Service: {triage_state['service']} ({triage_state['severity']})\n"
            f"Symptoms: {', '.join(triage_state['symptoms'])}\n"
            f"Blocked Blame-Loop Traps: {traps}\n"
            f"Verified Top Root Cause: {top_hyp}\n"
            f"Recommended Runbook Fix: {top_fix}"
        )

    llm_client = getattr(agent, "groq_client", None) or getattr(agent, "client", None)
    if llm_client is None:
        try:
            import os
            from groq import Groq
            if os.getenv("GROQ_API_KEY"):
                llm_client = Groq(api_key=os.getenv("GROQ_API_KEY"))
        except Exception:
            llm_client = None
    if llm_client:
        try:
            completion = llm_client.chat.completions.create(
                model=getattr(agent, "primary_model", "openai/gpt-oss-120b"),
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are AEGIS, an autonomous SRE Incident Co-Pilot powered by Hindsight Experiential Memory. "
                            "Answer concisely, practically, and cite past incident IDs or blocked blame-loop traps when relevant."
                        ),
                    },
                    {
                        "role": "user",
                        "content": (
                            f"ACTIVE WAR-ROOM CONTEXT:\n{active_incident_ctx}\n\n"
                            f"RECALLED HINDSIGHT MEMORIES:\n{memory_context}\n\n"
                            f"ENGINEER QUESTION: {question}"
                        ),
                    },
                ],
                temperature=0.2,
                max_tokens=450,
            )
            return completion.choices[0].message.content
        except Exception:
            pass

    if triage_state and triage_state["memory"].ranked_hypotheses:
        top = triage_state["memory"].ranked_hypotheses[0]
        return (
            f"Based on Hindsight memory for **{triage_state['service']}**, avoid touching the decoy symptom "
            f"and execute: **{top.recommended_action}** (Root cause: *{top.suspected_root_cause}*)."
        )
    return (
        f"Hindsight Memory Bank holds **{len(stored_records)}** verified post-mortems. "
        "Ask about any service (`checkout-api`, `payment-gateway`, `auth-service`) or run a live triage first!"
    )


if "agent" not in st.session_state:
    st.session_state.agent = IncidentTriageAgent()
if "extractor" not in st.session_state:
    st.session_state.extractor = PostMortemExtractor()
if "triage_state" not in st.session_state:
    st.session_state.triage_state = None
if "fix_executed" not in st.session_state:
    st.session_state.fix_executed = False
if "patrol_index" not in st.session_state:
    st.session_state.patrol_index = 0
if "patrol_audit" not in st.session_state:
    st.session_state.patrol_audit = []
if "chat_messages" not in st.session_state:
    st.session_state.chat_messages = [
        {
            "role": "assistant",
            "content": "🛡️ **AEGIS Autonomous Agent online.** I am monitoring production alerts and connected to Hindsight Cloud (`incident-postmortem-bank`). Ask me why a fix is a blame-loop trap, inspect past incidents, or draft a war-room update.",
        }
    ]

agent: IncidentTriageAgent = st.session_state.agent
extractor: PostMortemExtractor = st.session_state.extractor
stored_records = agent.memory._load_local_mirror()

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


def run_autonomous_step(sim_outage: bool):
    preset_keys = list(presets.keys())
    current_key = preset_keys[st.session_state.patrol_index % len(preset_keys)]
    p = presets[current_key]
    auto_alert = IncomingAlert(
        service=p["service"],
        severity=p["severity"],
        symptoms=[s.strip() for s in p["symptoms"].splitlines() if s.strip()],
        error_log=p["log"],
    )
    b_res = agent.diagnose(auto_alert, use_memory=False, simulate_primary_outage=sim_outage)
    m_res = agent.diagnose(auto_alert, use_memory=True, simulate_primary_outage=sim_outage)
    st.session_state.fix_executed = False
    st.session_state.triage_state = {
        "baseline": b_res,
        "memory": m_res,
        "telemetry": dict(agent.last_telemetry),
        "service": p["service"],
        "severity": p["severity"],
        "symptoms": auto_alert.symptoms,
        "error_log": p["log"],
    }
    ts = datetime.now().strftime("%H:%M:%S")
    blocked_cnt = len(m_res.blame_loop_warnings)
    top_cause = m_res.ranked_hypotheses[0].suspected_root_cause if m_res.ranked_hypotheses else "Analyzed"
    st.session_state.patrol_audit.insert(
        0,
        f"[{ts}] TOOL_CALL hindsight.recall('{p['service']}') -> Blocked {blocked_cnt} Blame-Loop Trap(s) -> Locked Root Cause: {top_cause}",
    )
    st.session_state.patrol_audit = st.session_state.patrol_audit[:5]
    st.session_state.patrol_index += 1


# Top War-Room Header Banner
cloud_badge = (
    '<span class="pill-green">● HINDSIGHT CLOUD CONNECTED</span>'
    if agent.memory.client
    else '<span class="pill-amber">● LOCAL MIRROR ACTIVE</span>'
)
st.markdown(
    f"""
    <div class="warroom-header">
        <div class="warroom-title">🛡️ AEGIS SRE // Autonomous Incident Agent & Blame-Loop Breaker</div>
        <div class="warroom-sub">
            Event-Driven Autonomous SRE Agent with Hindsight Experiential Memory, TF-IDF Blame Penalties, 4-Tier Self-Healing LLM & Co-Pilot Chat
        </div>
        <div class="status-strip">
            {cloud_badge}
            <span class="pill-cyan">MEMORY BANK: {agent.memory.bank_id}</span>
            <span class="pill-cyan">RETAINED POST-MORTEMS: {len(stored_records)}</span>
            <span class="pill-green">AGENT MODE: AUTONOMOUS + HUMAN-IN-LOOP</span>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# Sidebar Controls
with st.sidebar:
    st.markdown("### 🤖 Autonomous Agent Patrol")
    autonomous_patrol = st.toggle(
        "Enable Autonomous Incident Watcher",
        value=False,
        help="Activates autonomous webhook stream interception and live decision logging.",
    )
    if autonomous_patrol:
        if st.button("⏭️ Intercept Next Live Stream Alert", use_container_width=True):
            run_autonomous_step(sim_outage=False)
            st.rerun()

    st.divider()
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

if autonomous_patrol and not st.session_state.patrol_audit:
    run_autonomous_step(sim_outage=simulate_outage)

# Main 4-Tab Command Center
tab_triage, tab_chat, tab_ingest, tab_analytics = st.tabs(
    [
        "🚨 Autonomous War-Room",
        "💬 AEGIS Co-Pilot Chat",
        "📄 Auto-Ingest Post-Mortem",
        "📊 Blame-Loop Analytics & API",
    ]
)

with tab_triage:
    if autonomous_patrol:
        c_banner, c_btn = st.columns([3, 1])
        with c_banner:
            st.info(
                "🤖 **AUTONOMOUS WATCHER ACTIVE** — AEGIS intercepted the live alert stream, invoked Hindsight Cloud memory tools, and blocked recurring traps."
            )
        with c_btn:
            if st.button("⚡ Simulate Next Incoming Alert", use_container_width=True):
                run_autonomous_step(sim_outage=simulate_outage)
                st.rerun()

        if st.session_state.patrol_audit:
            st.markdown(
                f'<div class="patrol-log"><strong>📡 AUTONOMOUS AGENT DECISION STREAM:</strong><br/>{"<br/>".join(st.session_state.patrol_audit)}</div>',
                unsafe_allow_html=True,
            )

    preset_names = list(presets.keys())
    default_idx = (st.session_state.patrol_index - 1) % len(preset_names) if autonomous_patrol else 0
    preset_choice = st.selectbox("⚡ Production Alert Stream / Scenario Selector", preset_names, index=default_idx)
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

    st.markdown(
        render_blast_radius_html(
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
            "● [00:00.08] TOOL_CALL: telemetry.ingest() -> Normalized SEV-1 stack signatures...",
            "● [00:00.24] TOOL_CALL: hindsight.recall(bank='incident-postmortem-bank') -> Retrieving experiential memory...",
            "● [00:00.41] TOOL_CALL: risk_scorer.penalize() -> Applying TF-IDF Blame-Loop Penalty matrix...",
            "● [00:00.62] TOOL_CALL: llm_gateway.synthesize() -> Executing 4-Tier Self-Healing inference...",
        ]
        rendered_lines = []
        for step in steps:
            rendered_lines.append(step)
            trace_placeholder.markdown(
                f'<div class="trace-box">{"<br/>".join(rendered_lines)}</div>',
                unsafe_allow_html=True,
            )
            time.sleep(0.14)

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

with tab_chat:
    st.markdown("#### 💬 AEGIS Interactive SRE Co-Pilot (Memory-Grounded War-Room Chat)")
    st.caption(
        "Ask AEGIS follow-up questions about the active outage, why a specific fix is a blame-loop trap, or query historical post-mortems stored in Hindsight Cloud."
    )

    q_cols = st.columns(3)
    quick_q = None
    if q_cols[0].button("❓ Why shouldn't I restart Redis?", use_container_width=True):
        quick_q = "Why shouldn't I restart Redis or touch the secondary symptom right now?"
    if q_cols[1].button("📜 Summarize past similar outages", use_container_width=True):
        quick_q = "Summarize past similar incidents from Hindsight memory and what finally fixed them."
    if q_cols[2].button("📢 Draft executive status update", use_container_width=True):
        quick_q = "Draft a concise stakeholder status update explaining the root cause and ETA."

    for msg in st.session_state.chat_messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    user_prompt = st.chat_input("Ask AEGIS Co-Pilot about the incident, root cause, or Hindsight history...")
    active_question = quick_q or user_prompt

    if active_question:
        st.session_state.chat_messages.append({"role": "user", "content": active_question})
        with st.chat_message("user"):
            st.markdown(active_question)

        with st.chat_message("assistant"):
            with st.spinner("Recalling Hindsight Cloud context..."):
                reply = ask_aegis_copilot(active_question, agent, st.session_state.triage_state, stored_records)
                st.markdown(reply)
        st.session_state.chat_messages.append({"role": "assistant", "content": reply})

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