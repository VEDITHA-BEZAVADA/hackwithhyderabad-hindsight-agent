# AEGIS SRE — Post-Mortem Autonomous Agent & Blame-Loop Breaker

**Hackathon:** HackwithHyderabad 4.0 — *"AI Agents That Learn Using Hindsight"*  
**Track:** Engineering & DevOps — Incident Response Agent  
**Team:** Team Bitstrom  

---

## What AEGIS SRE Does

During high-pressure production outages, stateless LLMs and tired on-call engineers repeatedly fall for **Blame-Loop Traps** — noisy downstream symptoms (e.g., a Redis read latency decoy alert) that mask the true upstream root cause (e.g., an advisory lock in PostgreSQL starving PgBouncer). Acting on the decoy (restarting Redis) triggers a cold-cache stampede and turns a 15-minute fix into a 90+ minute SEV-1 cascade.

**AEGIS SRE** is an autonomous learning incident response agent built on **Hindsight Experiential Memory** (`retain`, `recall`, `reflect`) and a **4-Tier Self-Healing Groq LLM Failover Chain** that remembers which fixes worked, penalizes recurring blame-loop traps using TF-IDF similarity scoring, and continuously retains verified outcomes back into Hindsight Cloud.

---

## Hindsight Experiential Memory Loop

| Stage | Endpoint / Mechanism | Role in AEGIS SRE |
| :--- | :--- | :--- |
| **`recall`** | `POST /v1/default/banks/{bank_id}/memories/recall` + TF-IDF Mirror | Retrieves past post-mortems matching incoming telemetry (`checkout-api`, `auth-service`, `payments-worker`). |
| **Trap Penalty Scoring** | Pure-Python TF-IDF Cosine Similarity | Scores candidate remediations against historical `failed_trap` actions (`-0.55` to `-0.97` penalty) to block unsafe restarts before execution. |
| **`reflect`** | `POST /v1/default/banks/{bank_id}/reflect` | Synthesizes recalled post-mortems and trap penalties into an actionable upstream root-cause diagnosis. |
| **`retain`** | `POST /v1/default/banks/{bank_id}/memories` + `data/memory_store.json` | Writes approved runbooks and Slack war-room extractions back into Hindsight Cloud (`incident-postmortem-bank`) and local JSON fallback. |

---

## Multi-Page Architecture (Enterprise Daylight Cloud Console)

1. **`/` — Autonomous Agent Command Center**
   - Live status bar: Hindsight Cloud (`incident-postmortem-bank`) connection, retained post-mortem count, and active Groq tier.
   - Interactive Service Dependency & Blast-Radius Topology highlighting upstream root causes vs. noisy downstream decoy traps.
   - **Autonomous Patrol Mode** executing the 5-stage reasoning loop (`Observe → Recall → Penalize Trap → Act → Retain`).
2. **`/triage` — Before vs. After Learning Lab (Core Judging Demo)**
   - Side-by-side comparison of a **Stateless Cold-Start LLM (Without Hindsight)** vs. **AEGIS Autonomous Agent (With Hindsight Memory)**.
   - Displays live TF-IDF Trap Penalty Scores, MTTR reduction (`92m → 14m`), and the closed-loop **`Approve & Retain Verified Runbook`** button.
3. **`/copilot` — Memory-Grounded SRE Co-Pilot**
   - Conversational troubleshooting interface with 1-click diagnostic prompts and expandable `[Memory #INC-XXXX-XXX]` post-mortem citations.
4. **`/postmortems` — Post-Mortem Ingest & 4-Tier Failover Lab**
   - **Auto-Ingest Pipeline**: Paste raw Slack war-room transcripts to extract root causes, failed traps, and verified fixes directly into Hindsight.
   - **Resilience & Chaos Testing**: Toggle **`Simulate Primary LLM 503 Outage`** to verify the 4-tier self-healing waterfall:
     1. `openai/gpt-oss-120b` (Primary Groq)
     2. `qwen/qwen3-32b` (Secondary Groq)
     3. `llama-3.3-70b-versatile` (Tertiary Groq)
     4. `deterministic-offline-runbook-cache` (Hindsight Offline Runbook Cache)

---

## Repository Structure

```text
aegis-sre-v2/
├── .env                        # API keys (git-ignored)
├── .gitignore
├── README.md
├── data/
│   └── memory_store.json       # Pre-seeded Hindsight post-mortem fallback mirror
├── backend/
│   ├── main.py                 # FastAPI REST API + CORS
│   ├── agent.py                # 4-tier Groq failover client, patrol, triage & copilot
│   ├── hindsight_service.py    # Hindsight Cloud retain/recall/reflect + TF-IDF penalty engine
│   └── requirements.txt
└── frontend/
    ├── package.json
    └── src/
        ├── app/
        │   ├── layout.tsx      # Persistent sidebar + live top status bar
        │   ├── page.tsx        # / (Command Center)
        │   ├── triage/page.tsx # /triage (Before vs. After Lab)
        │   ├── copilot/page.tsx# /copilot (Memory-Grounded Co-Pilot)
        │   └── postmortems/page.tsx # /postmortems (Ingest & 4-Tier Chaos Lab)
        ├── components/AppShell.tsx
        ├── context/AegisContext.tsx
        └── lib/api.ts
```

---

## Quick Start (2-Terminal Startup)

### Prerequisites
- Python `3.10+`
- Node.js `18+` & `npm`
- `.env` configured in repository root (`HINDSIGHT_API_KEY`, `HINDSIGHT_BASE_URL`, `HINDSIGHT_BANK_ID`, `GROQ_API_KEY`)

### Terminal 1 — Start FastAPI Backend (`:8000`)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

### Terminal 2 — Start Next.js Frontend (`:3000`)

```powershell
cd frontend
npm install
npm run dev
```

Open **http://localhost:3000** in your browser.
