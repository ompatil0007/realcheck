<div align="center">

# 🏠 RealCheck

### Is this home real? Is it worth it?

**A team of 25+ AI agents investigates a real-estate listing like detectives —
and returns a cited trust report before you pay a single rupee.**

![Tests](https://img.shields.io/badge/tests-45%20passing-brightgreen)
![Agents](https://img.shields.io/badge/agents-25%2B-blue)
![Security](https://img.shields.io/badge/security-tested%20every%20phase-orange)
![Python](https://img.shields.io/badge/python-3.12-yellow)
![Status](https://img.shields.io/badge/status-offline%20demo%20mode-lightgrey)

</div>

---

## The problem

Indian home buyers lose money to fake listings, duplicate postings, hidden
delays, price manipulation and brokers who vanish after token payment.
Portals help sellers sell. **Nobody verifies for the buyer.**

## What RealCheck does

Paste a listing — link, screenshot, PDF or voice note — and a multi-agent
team investigates in parallel:

| Agent | Checks |
|-------|--------|
| 🔎 Investigator | Builder/broker history, news, complaints |
| 🏛️ Official Record | MahaRERA registration, possession dates, approvals |
| 🔁 Cross-Check | Same property across portals: price, area, photos |
| 🖼️ Photo Forensics | Reused/stolen listing photos (perceptual hash) |
| 📍 Geo Intelligence | Commute, schools, hospitals, risk signals |
| 📊 Price Analyst | Trained ML anomaly detection + comparables |
| ⚖️ Critic | Red-team agent that tries to prove the listing fake |
| 🧑‍⚖️ Judge | Deterministic scoring code — never an LLM guess |

### You get a trust report, not a chatbot answer

```
Trust score   61 / 100        Confidence  0.80
Verdict       Visit with checks
Red flags     Price differs 12% across two portals
Unknowns      Documents, geo health — shown, never hidden
Evidence      Every claim cited, timestamped, fingerprinted
Forecast      5y: ₹97L conservative · ₹1.07Cr base · ₹1.23Cr optimistic
```

## Beyond verification

- 📈 **Forecast agent** — 1–10 year price scenario ranges from a trained,
  backtested model, with an accountability ledger for every prediction
- 🧭 **Buyer journey** — matching with rejection memory, price-drop alerts,
  visit planning, negotiation drafts, EMI/total-cost, document red flags
  with a lawyer gate, closing checklist, long-term monitoring
- 🤝 **Broker module** — consent-safe lead qualification, scoring,
  follow-up and copilot briefs
- 🛡️ **Production hardening** — auth/roles, prompt-injection guardrails,
  PII redaction, rate limits, tracing, evals, backup/restore

## Architecture

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) · [Agent roster](docs/AGENTS.md) ·
[Security](docs/SECURITY.md) · [API](docs/API.md) · [Demo](docs/DEMO.md) ·
[Roadmap & market gaps](docs/ROADMAP.md)

**Design rules:** evidence before opinions · LLM reasons, code decides ·
unknowns shown openly · human gates for money/legal/contact · consent first.

## Run it

```bash
python3 app.py        # http://127.0.0.1:8765 — works offline, empty keys
python3 run_tests.py  # unit + integration + E2E + security
```

Copy `.env.example` to `.env` and add keys (see KEY_SETUP.md) to switch
LLM and data tools live. Never commit `.env`.

## Honest status

Complete runnable system in offline/demo mode with labelled sample data and
synthetic-trained models. Live RERA/portal data, real-data retraining, pilot
users and public deployment are the next milestones — see the roadmap.
Trust score is decision support, never a legitimacy, legal or investment
guarantee.

---

<div align="center">

**RealCheck — har ghar, jaanch ke saath.** 🏠✅

Built by [Om K. Patil](https://github.com/ompatil0007)

</div>
