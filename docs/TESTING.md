# Testing

After every phase and half-phase: unit + integration + E2E + security.

```bash
python3 run_tests.py
```

45 tests: unit 8, integration 7, E2E 1, security 8, core 6, intake 3,
agent-loop lessons 12. CI runs the suite on every push
(.github/workflows/ci.yml). A phase is complete only when all four
test types pass.
