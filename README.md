# RealCheck (working name — rename before launch)
Buyer-side real-estate trust platform: paste a listing → a team of AI agents
investigates → cited trust report (score, confidence, red flags, unknowns,
verdict) + 1–10y price forecast ranges → visit/negotiation/documents →
monitoring. Broker module: consent-safe lead qualification/follow-up/copilot.

## Run (one command)
    cd ~/workspace/ai-agent-lab/realcheck && python3 app.py
Open http://127.0.0.1:8765 — works fully offline/test mode with empty keys.
Fill `.env` (copy `.env.example`, see KEY_SETUP.md) to switch LLM/tools live.
Never paste keys in chat; never commit `.env`.

## Test (unit + integration + E2E + security)
    python3 run_tests.py

## Architecture
- `core.py` evidence ledger + deterministic judge + forecast maths
- `intake.py` text/link/screenshot/PDF/voice intake interfaces
- `agents.py` supervisor, parallel verification team, critic, fraud graph,
  regulatory audit · `roster.py` all 25+ agents mapped to code
- `ml.py` price-anomaly, forecast+backtest, intent, lead-score (synthetic-
  trained, labelled; MODEL_CARDS.md)
- `journey.py` matching/rejection memory, visit, negotiation drafts, loan/
  total-cost, document RAG + lawyer gate, closing, underwriting,
  deep-agent checkpoint/resume/HITL, monitoring
- `broker.py` leads, consent registry, WhatsApp/SMS/voice test adapters, widget
- `platform_ops.py` auth/roles, PII redaction, injection guardrails, rate
  limits, tracing, cache/retry/DLQ/circuit breaker, SQLite store +
  backup/restore, golden evals
- `providers.py` Gemini-default LLM config, offline-mock labelled
- `tools.py` web/RERA/geo/calendar interfaces, sample adapters labelled, pHash
- `app.py` stdlib web UI + API, security headers, IDOR/SSRF/XSS/upload guards
- `demo_data.py` 10 fictional labelled demo listings + golden eval set
- Dockerfile + .github/workflows/ci.yml (not deployed; Om gate)

## Honest status
Complete runnable system in offline/test mode. NOT live: real LLM (needs
Om's key), real RERA/portal/maps data (lawful sources to approve), real
WhatsApp/SMS sending (CHANNELS_LIVE=0), public deployment, rename/brand,
pilot users. Synthetic metrics are never real-world claims. Trust score is
decision support, never a legitimacy/legal/investment guarantee.
