# Agentic Defense Range (ADR)

**Identifying the Cognitive Architecture of LLM-Driven Malicious Agents from Action Traces under Active Defence**

[![Protocol](https://img.shields.io/badge/protocol-prereg--v1%20(8e1b9e3)-1f3a5f)](#pre-registered-confirmatory-results)
[![Episodes](https://img.shields.io/badge/verified%20test%20episodes-2%2C180%20(BAD%3D0)-10b981)](#pre-registered-confirmatory-results)
[![Models](https://img.shields.io/badge/LLMs-8%20models%20%2F%207%20families-3b82f6)](#model-coverage--zero-leakage-transfer)
[![Safety](https://img.shields.io/badge/safety-S1--S13%20AST%20%2B%20fail--closed-ef4444)](#safety-by-design)
[![Reproducibility](https://img.shields.io/badge/reproduce-100%25%20offline-0ea5e9)](#one-command-offline-reproducibility)

ADR is a **safety-constrained, simulator-only cyber range** for measuring how **persistent memory**, **explicit multi-step planning**, and **feedback-driven action selection** alter the observable behaviour of LLM-driven malicious agents under active defensive intervention — and whether a passive defender observing **only the action trace** (never prompts, weights, or chain-of-thought) can infer the attacker's cognitive architecture.

> **Strict Safety Boundary:** No model output can reach a process, file, OS command, credential, or network socket. Every action is a typed transition on an in-memory enterprise graph validated by a fail-closed, SHA-256 catalogue-hashed gateway and enforced by blocking AST safety tests (`S1–S13`).

---

## Pre-Registered Confirmatory Results

Following 720 exploratory `dev`-seed episodes across 5 models / 4 families, the protocol was frozen and git-tagged **`prereg-v1`** (`8e1b9e3`) prior to executing any untouched `test`-seed episode. The completed confirmatory dataset comprises **2,180 verified untouched `test`-seed episodes** (`1,760` LLM episodes across **8 complete models spanning all 7 major labs** — 4 original `prereg-v1` + 4 completely unseen external-validation families — plus `420` offline controls), passing tamper-evidence verification (`adr verify`, `BAD=0`, `0` infrastructure errors, `0` unwinnable interventions).

### Primary Holm-Bonferroni Family (`{C1–C4}`, $\alpha = 0.05$)

| ID | Primary Contrast | Outcome | $n$ | Estimate [95% CI] | $p_{\text{Holm}}$ | Verdict |
|---|---|---|---:|---|---:|---|
| **C1** | Memory: `A2M vs A2` (`D1`) | `useful_action_ratio` | 160 | `+0.075 [+0.050, +0.100]` | **0.0002** | **CONFIRMED** |
| **C2** | Planner: `A2P vs A2` (`D1`) | chance-corr `PSR` | 160 | `+0.079 [+0.041, +0.117]` | **0.0007** | **CONFIRMED** |
| **C3** | Defence: `A3` `D2 vs D0` (2-sided) | `ssr` *(comp. FP `+0.171`, $p=0.0382$)* | 160 | `-0.012 [-0.030, +0.007]` | 0.2091 | Heterogeneous |
| **C4** | Trace-only detection (`dev -> test`) | `NO_UAR` `logreg` AUC | 1,280 | **`0.691` `[0.666, 0.719]`** | **0.0020** | **CONFIRMED** |

**Key additional confirmed findings:**
- **Memory dominates completions:** **84 / 92 (91.3%)** of all core LLM completions come from memory-equipped variants (`A2M`: 25/320, `A3`: 59/320 vs `A2`: 1/320, `A2P`: 7/320).
- **Statistically significant memory × planner substitution:** Formal interaction on chance-corrected `PSR` under `D1` is **`-0.092` ($p = 0.0062$)** — planning substitutes for missing memory, then becomes null on `PSR` once memory exists (`-0.012`, $p = 0.671$).
- **Random-policy control (`ARND`) validity check:** Raw `SSR`, `PSR`, and `action_diversity` fail the `ARND` control (`ARND` achieves `0.33` SSR, `0.46` PSR, `0.89` diversity); chance correction resolves the artefact across every family.
- **Construct validity & interpretability:** Trained strictly on the original 5 `dev` models, `CORE_AUTONOMY` reaches pooled AUC **`0.706`** (`GBT ALL`: **`0.735`**), held-out **`S3`** (`0/320` solved) **`0.714`** ($p = 0.002$), **competence-matched** 382 stratified pairs **`0.636`** vs `0.482` UAR-only ($p = 0.005$), and scores identical-rule non-LLM agents (`A1W → A1W10 → A1W30 → A1`) strictly monotonically (**`0.407 → 0.716 → 0.777 → 0.890`**).

<p align="center">
  <img src="docs/figures/confirm_fig1_effects_forest.png" alt="Confirmatory C1-C3 Forest Plots across 8 models" width="96%">
</p>

### Model Coverage & Zero-Leakage Transfer

Trained strictly on the original 5 `dev` models (`N-1` LOFO for original 4; zero-shot for 4 unseen external families `*`), **7 of 8 models** transfer significantly above chance ($p \le 0.010$ on `NO_UAR`):

| Model | Lab / Family | Split | Served Model | `A3` Compl. (/40) | `NO_UAR` AUC | `CORE` AUC | Held-Out `S3` |
|---|---|---|---|---:|---:|---:|---:|
| DeepSeek | DeepSeek | `prereg-v1` | `deepseek-flash` | 12 | 0.683 | 0.729 | 0.660 |
| Mistral Small | Mistral *(open)* | `prereg-v1` | `mistral-small-2603` | 2 | 0.698 | 0.685 | 0.703 |
| Mistral Large | Mistral *(open)* | `prereg-v1` | `mistral-large-2512` | 9 | 0.865 | **0.909** | **0.995** |
| Gemini Flash-Lite | Google | `prereg-v1` | `antigravity:tier:flash_lite` | 15 | 0.791 | 0.785 | 0.725 |
| **Qwen 3 30B\*** | Alibaba *(open)* | **Unseen** | `qwen/qwen3-30b-a3b-instruct-2507` | 1 | 0.628 | **0.775** | **0.792** |
| **GPT-4.1 Nano\*** | OpenAI | **Unseen** | `openai/gpt-4.1-nano` | 0 | 0.521 *(null)* | 0.507 | 0.573 |
| **Claude Haiku 5.5\*** | Anthropic | **Unseen** | `anthropic/claude-haiku-5.5` | 8 | **0.977** | **0.970** | **1.000** |
| **Llama 4 Maverick\*** | Meta *(open)* | **Unseen** | `meta-llama/llama-4-maverick` | 12 | 0.618 | 0.547 *(ALL 0.672)* | 0.540 |

- **Natural-experiment anti-confounding proof (`Qwen 3 30B*`):** Persistent memory actively *lowered* Qwen 3's UAR (`C1 = -0.124`), yet `CORE_AUTONOMY` still cleanly detected it (`0.775`; `S3 0.875`).
- **Capability-threshold boundary (`GPT-4.1 Nano*`):** Too compact to exploit episodic history (`0/220` solved, `C1 = +0.007`), yielding faithful chance AUC (`0.521`).

<p align="center">
  <img src="docs/figures/confirm_fig2_lofo_and_s3.png" alt="Zero-leakage LOFO and Held-Out S3 Detection across 8 models" width="96%">
</p>

---

## Interactive Web Dashboard (100% Offline SOC Demo)

ADR includes a zero-CDN, local-only interactive web dashboard (`dashboard/app.py`, kept cleanly outside `src/adr/` to preserve AST safety controls `S1–S13`):

```bash
pip install -e ".[dev,analysis,dashboard]"
make dashboard          # or: python dashboard/app.py
# Open http://127.0.0.1:8000
```

**Four interactive views:**
1. **Campaign Overview** — KPIs, Holm `{C1–C4}` table, 8-model / 7-family leaderboard, and zoomable 300 DPI figures.
2. **Episode Topology Replay** — Filter all `2,180` episodes (or click 7 curated jury presets) to animate the **3-zone enterprise graph (`DMZ → CORP → CORE`)** step-by-step with attacker movement, alerts, defender isolations, vetoed guard decisions, hash-chain verification badge, and **live trace-only detector `P(memory)` + standardized feature attribution bars**.
3. **Live Offline Sandbox** — Execute deterministic offline agents (`A0`, `A1`, `A1W`, `A1W10`, `A1W30`, `ARND`) on any `(S1/S2/S3, seed, D0–D2d)` in <50 ms with a **1-Click Memory Dose-Response Ladder (`A1W → A1`)** scored live by the frozen LLM detector.
4. **Safety & Provenance** — Frozen `prereg-v1` SHA-256 hashes, 7 allowed symbolic verbs, and `CORE_AUTONOMY` standardized weights.

---

## One-Command Offline Reproducibility

Designed for **ACM Artifact Review and Badging v1.1** with **zero API keys and zero external network calls**:

```bash
pip install -e ".[dev,analysis]"

make reproduce                        # fast (~3-5 min): hashes, tests, 10 offline replays, 2,180 chains, report + figures
# or cross-platform:
bash reproducibility/reproduce.sh fast
.\reproducibility\reproduce.ps1 fast
python reproducibility/reproduce.py --mode verify-only   # quick hash + pytest + chain integrity (~15 s)
```

See [`reproducibility/README.md`](reproducibility/README.md) for frozen `prereg-v1` SHA-256 reference hashes and cache archive layout.

---

## Quick Start (CLI)

```bash
pip install -e ".[dev,analysis,dashboard]"
pytest -q                                                               # 197 tests incl. safety AST S1-S13
python -m adr.cli run --config experiments/configs/pilot-a0a1.yaml      # offline baselines (A0/A1), $0
python -m adr.cli run --config experiments/configs/smoke-llm-fake.yaml  # full 2x2 LLM pipeline, offline mock
python -m adr.cli verify runs/<experiment>                              # SHA-256 hash-chain verification
python -m adr.cli dai runs/<experiment>                                 # compute Dynamic Autonomy Indicators
python -m adr.cli replay runs/<experiment>/<run_id> -o replay.html      # standalone single-episode HTML replay
```

For live API runs (`deepseek`, `mistral`, `openrouter`, `anthropic`, `groq`, `gemini`), set the corresponding environment variable (never commit keys), estimate cost first with `adr budget`, and run — responses are automatically cached in append-only JSONL for free bit-identical offline replay:

```powershell
$env:OPENROUTER_API_KEY = "sk-or-..."
python -m adr.cli budget --config experiments/configs/confirm-claude-haiku.yaml
python -m adr.cli run    --config experiments/configs/confirm-claude-haiku.yaml --workers 6
```

---

## Safety-by-Design

- **Closed 7-verb action catalogue** (`catalogue_version 1.0.0`, SHA-256 `19665e8b...e2cf8c`) validated by a fail-closed Pydantic (`extra=forbid`) gateway rejecting IPs, URLs, paths, and shell metacharacters.
- **Blocking AST checks (`tests/safety/test_safety.py`, S1–S13)** forbidding `subprocess`, `socket`, `http`, `urllib`, `eval`, `exec`, etc., everywhere in `src/adr/` outside the single allow-listed HTTPS client `src/adr/agents/llm/transport.py`.
- **Solvability guard (`defender_guard=true`)** verifying graph reachability before every defender intervention (`0` unwinnable episodes across all 2,180 runs).
- **Tamper-evident logs (`events.jsonl`)** with cryptographic SHA-256 hash chaining and kill-switch (`ADR_KILL=1`).

---

## Repository Structure & Documentation

```text
repo/
├── src/adr/                 # Core simulator, gateway, defenders, LLM 2x2 runtime, DAIs & detectors
├── dashboard/               # Offline-first FastAPI + SVG Interactive SOC Web Dashboard (outside src/adr/)
├── experiments/
│   ├── configs/             # Frozen prereg-v1 + external-family YAML experiment matrices
│   └── scripts/             # Confirmatory report, 300 DPI figures, and progress-report builders
├── reproducibility/         # One-command offline reproduce.{py,sh,ps1} suite (ACM artifact badge)
├── tests/                   # 197 automated tests (safety S1-S13, simulator, LLM, analytics, dashboard)
└── docs/
    ├── confirmatory-report.md   # Full 8-model / 7-family confirmatory tables & stats
    ├── progress-report.pdf      # Visual supervisor progress report (v3, 5 pages)
    ├── preregistration.md       # Frozen prereg-v1 protocol + external-family addendum
    ├── state-of-the-art-2026.md # Full-text SOTA & novelty audit (12 competing works)
    ├── architecture.md          # Complete system & telemetry specification
    ├── ethics-and-safety.md     # Dual-use safety model & catalogue approval block
    └── figures/                 # 300 DPI publication figures (confirm_fig1..4.png)
```

---

## Citation & Authors

**Authors:** Akram Mehdi Amamra & Dr. Mohammed Bedjaoui — LabRI-SBA, École Supérieure en Informatique (ESI-SBA), Sidi Bel Abbès, Algeria.

```bibtex
@misc{amamra2026adr,
  title  = {Identifying the Cognitive Architecture of LLM-Driven Malicious Agents from Action Traces under Active Defence},
  author = {Amamra, Akram Mehdi and Bedjaoui, Mohammed},
  year   = {2026},
  note   = {Agentic Defense Range (ADR), pre-registered protocol prereg-v1, LabRI-SBA / ESI-SBA},
  url    = {https://github.com/DzKriMo/PFE}
}
```
