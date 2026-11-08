# PFE - Agentic Defense Range (ADR)

Safety-constrained, **simulator-only** cyber range for measuring how memory, planning and
feedback-driven action selection change the observable behaviour of a malware-like agent under
defensive intervention. No real exploits, scanning, credentials or OS access - every effect is a
state transition in an in-memory graph.

* Spec: [`docs/architecture.md`](docs/architecture.md)
* Proposal fixes: [`docs/PROPOSAL_AMENDMENTS.md`](docs/PROPOSAL_AMENDMENTS.md)

```
pip install -e .[dev]
pytest
adr run --config experiments/configs/pilot-a0a1.yaml
adr verify runs/<experiment>/<run>
```
