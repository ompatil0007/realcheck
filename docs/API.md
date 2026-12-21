# API Reference

| Route | Method | Purpose |
|-------|--------|---------|
| `/` | GET | Landing + intake |
| `/investigate` | POST | Listing text → scored trust report |
| `/demo` | GET | 10 labelled fictional demo listings |
| `/demo/<id>` | GET | Investigate a demo listing |
| `/agents` | GET | Full agent roster |
| `/methodology` | GET | How scoring works, limitations |
| `/privacy` | GET | Privacy + AI disclosure |
| `/health` | GET | Health check |

Reports include trust score, confidence, verdict, red flags, unknowns,
evidence with sources/fingerprints, and forecast scenarios.
