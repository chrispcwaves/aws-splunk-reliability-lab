# Incident response runbook

This is a controlled, local lab, not an actual employer outage. A synthetic scenario header injects a bounded fault; it never changes or corrupts inventory records.

| Scenario | Symptoms | Evidence | Action and verification |
|---|---|---|---|
| Dependency | Item 101 returns 503 while other items succeed | Correlated DB event has outcome=error and request cause=injected_dependency_failure | Remove fault injection, test readiness, verify item 101 responds 200 |
| Slow DB | Item 101 has >400 ms latency, HTTP 200 | Request latency and dependency db_ms rise together | Remove delay injection; compare post-recovery P95 with baseline |
| Application bug | Item 102 returns 500 | DB outcome=ok, request cause=serialization_bug; distinguishes app error from DB outage | Stop bug injection; rerun item 102; verify 200 and successful DB event |
| Traffic surge | Higher request volume, no failure deliberately injected | Request counts over time, latency, 5xx | Return to normal rate; inspect latency and error trends. A surge alone is not necessarily an incident. |

## Triage workflow

1. Identify the affected run, phase, status distribution, and time range.
2. Inspect the 5xx breakdown and P95. Distinguish a liveness check (/health) from a DB readiness check (/ready).
3. Pick a trace ID and follow its request and dependency records. If evidence is missing, investigate logging before asserting a cause.
4. Compare healthy and affected items. Use the documented scenario injection for this lab only; do not claim a real production defect was fixed.
5. Disable the injection by switching to normal requests. Verify successful responses and compare latency.
6. Record screenshots, the actual status counts, observed alert state, and residual risks.

## Evidence checklist
- [ ] Docker Compose services running, including database readiness
- [ ] Baseline requests successful
- [ ] 503 with DB error and matching trace ID
- [ ] 500 with successful DB event and matching trace ID
- [ ] Slow DB event and request latency measured
- [ ] Normal requests successful after simulations
- [ ] Splunk dashboard & alert evidence (optional)
- [ ] AWS CloudWatch dashboard & alarms evidence (optional)

Record your own run before checking the boxes.
