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
python -m adr.cli run --config experiments/configs/pilot-a0a1.yaml      # baselines, no LLM
python -m adr.cli run --config experiments/configs/smoke-llm-fake.yaml  # full LLM pipeline, offline fake model
python -m adr.cli verify runs/<experiment>                             # hash-chain check
python -m adr.cli dai runs/<experiment>                                # DAIs
```

## Paid runs (DeepSeek API)
```
# PowerShell:  $env:DEEPSEEK_API_KEY = "sk-..."      (never commit or paste the key into files)
python -m adr.cli budget --config experiments/configs/pilot-deepseek.yaml   # estimate first
python -m adr.cli run    --config experiments/configs/pilot-deepseek.yaml
```
Responses are cached in `runs/llm_cache.jsonl`; re-running is free and reproducible.
