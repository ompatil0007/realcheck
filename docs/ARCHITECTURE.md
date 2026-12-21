# RealCheck Architecture

```mermaid
flowchart TD
    U[Buyer: listing link / screenshot / PDF / voice] --> I[Intake Agent]
    I --> S[Supervisor Deep Agent<br/>visible plan · checkpoint · HITL]
    S --> A1[Investigator]
    S --> A2[MahaRERA Official Record]
    S --> A3[Cross-Portal Check]
    S --> A4[Photo Forensics]
    S --> A5[Geo Intelligence]
    S --> A6[Price Analyst ML]
    A1 & A2 & A3 & A4 & A5 & A6 --> L[(Evidence Ledger<br/>append-only · fingerprinted)]
    L --> C[Critic / Red-Team]
    C -->|gaps| S
    L --> J[Judge<br/>deterministic scoring code]
    J --> R[Trust Report<br/>score · confidence · red flags · unknowns]
    R --> F[Forecast Agent<br/>1-10y scenario ranges]
    R --> B[Buyer Journey<br/>visit · negotiation · loan · documents · monitoring]
    R --> K[Broker Module<br/>consent-safe leads · copilot]
```

## Design rules
1. **Evidence before opinions** — every score point traces to a source.
2. **LLM reasons, code decides** — money and trust maths are deterministic.
3. **Unknowns are shown** — missing evidence lowers confidence, never hidden.
4. **Human gates** — contacting people, money and legal steps need approval.
5. **Consent first** — broker messaging enforces opt-in/opt-out before sending.
