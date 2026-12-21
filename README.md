# MEMTRACE & Agentic Defense Range (ADR)

**MEMTRACE: Passive Detection of Persistent Memory in LLM-Driven Attack Agents from Defender-Only Action Traces**

[![Protocol](https://img.shields.io/badge/protocol-prereg--v1%20(8e1b9e3)-1f3a5f)](#pre-registered-confirmatory-results)
[![Symbolic](https://img.shields.io/badge/symbolic%20test%20episodes-2%2C180%20(BAD%3D0)-10b981)](#pre-registered-confirmatory-results)
[![Docker](https://img.shields.io/badge/ADR--Docker%20val%20episodes-780%20live%20containers-7c3aed)](#adr-docker-containerised-replication--outcomes-only-ablation)
[![Models](https://img.shields.io/badge/LLMs-8%20models%20%2F%207%20families-3b82f6)](#model-coverage--zero-leakage-transfer)
[![Safety](https://img.shields.io/badge/safety-S1--S13%20AST%20%2B%20fail--closed-ef4444)](#safety-by-design)

**MEMTRACE** is a passive defender-side detection methodology that identifies whether an active intruder maintains persistent memory using **only logged defender telemetry** `(verb, target, status)` — requiring zero active probing, prompt-injection traps, model access, or attacker-side progress labels. **ADR (Agentic Defense Range)** is the safety-constrained $2\times 2$ evaluation framework (symbolic range + containerised HTTP backend `ADR-Docker`) used to evaluate MEMTRACE causally under active defence.

> **Strict Safety Boundary:** In `src/adr/`, no model output can reach a process, file, OS command, credential, or network socket; every action is a typed transition on an in-memory enterprise graph validated by a fail-closed, SHA-256 catalogue-hashed gateway and enforced by blocking AST safety tests (`S1–S13`). The post-registration containerised backend (`containers/`, **ADR-Docker**) lives strictly outside `src/adr/`, runs unprivileged Alpine containers (`USER adr`, `cap_drop: [ALL]`, `no-new-privileges:true`) on an `internal: true` bridge with zero internet egress, and serves synthetic mock JSON files only.

---

## Pre-Registered Confirmatory Results

Following 720 exploratory `dev`-seed episodes across 5 models / 4 families, the protocol was frozen and git-tagged **`prereg-v1`** (`8e1b9e3`, 16 Dec 2026) prior to executing any untouched `test`-seed episode. The completed confirmatory dataset comprises **2,180 verified untouched `test`-seed episodes** (`1,760` LLM episodes across **8 complete models spanning 7 LLM families** — 4 original `prereg-v1` + 4 completely unseen external-validation families — plus `420` offline controls), passing tamper-evidence verification (`adr verify`, `BAD=0`, `0` infrastructure errors, `0` unwinnable interventions).

### Primary Holm-Bonferroni Family (`{C1–C4}`, $\alpha = 0.05$)

| ID | Primary Contrast | Outcome | $n$ | Estimate [95% CI] | $p_{\text{Holm}}$ | Verdict |
|---|---|---|---:|---|---:|---|
| **C1** | Memory: `A2M vs A2` (`D1`) | `useful_action_ratio` | 160 | `+0.074 [+0.048, +0.100]` | **0.0002** | **CONFIRMED** |
| **C2** | Planner: `A2P vs A2` (`D1`) | `PSR` (anchored to `ARND`) | 160 | `+0.094 [+0.055, +0.132]` | **0.0002** | **CONFIRMED** |
| **C3** | Defence: `A3` `D2 vs D0` (2-sided) | `ssr` *(expl. FP `+0.173`, $p=0.0290$)* | 160 | `-0.009 [-0.028, +0.010]` | 0.3350 | Heterogeneous |
| **C4** | Trace-only detection (`dev -> test`) | `NO_UAR` `logreg` AUC | 1,280 | **`0.689` `[0.664, 0.714]`** *(4m `prereg-v1`: **0.757**)* | **0.0010** | **CONFIRMED** |

**Key confirmatory findings (symbolic `test` split, $n=2,180$):**
- **Memory dominates completions:** **95 / 105 (90.5%)** of core `D0/D1` LLM completions come from memory variants (`A2M`: 35/320, `A3`: 60/320 vs `A2`: 1/320, `A2P`: 9/320).
- **Defender-observable SIEM telemetry & hierarchical robustness:** Naive stateless status (`OBS_STATUS`) degrades near chance (`0.523–0.556`), whereas a single SIEM counter — re-executing already-succeeded actions (`repeat_ok`) — reaches **`0.701`** (`0.766` on held-out `S3`; `0.819` on GPT-4.1 Nano; while `repeat_fail` is null at `0.496`), session-deduplicated `OBS_NOVELTY` reaches **`0.724`**, and the 7-feature **MEMTRACE (`OBS+`)** linear risk scorer (`OBS_NOVELTY CORE + repeat_ok`) reaches **`0.796`** (**two-way crossed model×seed 95% CI `[0.694, 0.884]`**; **`0.812`** at dev-selected $k^*=25$, **`0.800`** `[0.714, 0.887]` on zero-completion `S3`, **`0.731`** competence-matched across 387 pairs). Crossed random-effects mixed models and two-way pigeonhole bootstraps are reproduced by `reproducibility/reproduce_hierarchical.py`.
- **Mechanistic dose-response:** Scored zero-shot by the LLM-trained detector, identical-rule non-LLM agents (`A1W → A1W10 → A1W30 → A1`) rise strictly monotonically with memory span (`0.407 → 0.716 → 0.777 → 0.890`).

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
| **Claude Haiku 5.5\*** | Anthropic | **Unseen** | `anthropic/claude-haiku-5.5` (`mt=1200`) | 9 | **0.944** | **0.931** (`OBS+ 0.975`) | **0.938** |
| **Llama 4 Maverick\*** | Meta *(open)* | **Unseen** | `meta-llama/llama-4-maverick` | 12 | 0.618 | 0.547 (`R_ok 0.790`) | 0.540 |

- **Complementarity of `repeat_ok` and multi-feature indicators:** Single-feature `repeat_ok` catches GPT-4.1 Nano (`0.819`), DeepSeek (`0.860`), Mistral Small (`0.790`), and Llama 4 Maverick (`0.790`), while multi-feature `OBS_NOVELTY` / `OBS+` resolves Qwen 3 30B (`0.384 → 0.961`) and Mistral Large (`0.547 → 0.915 / 0.725`).

<p align="center">
  <img src="docs/figures/confirm_fig2_lofo_and_s3.png" alt="Zero-leakage LOFO and Held-Out S3 Detection across 8 models" width="96%">
</p>

---

## ADR-Docker: Containerised Replication & Outcomes-Only Ablation

To validate zero-shot transfer across execution backends onto container HTTP access logs (zero `p_t`), independently confirm frozen `OBS+` (frozen at commit `6999627`, 19 Dec 2026; parameter SHA-256 `a93b2183...66c8`) on the previously untouched validation split (`split=val`, seeds `0, 7, 8, 10, 16`), and test the outcomes-only memory ablation (`A2M_NO_FAIL`: stripping all failed/denied/blocked entries from memory), **`containers/`** compiles seeded ADR topologies into live multi-container Docker networks (**780 total live container episodes**, **40,167 real HTTP calls**, **875 live defender control-plane interventions**):

- **Tier-1 Deterministic Controls (`n=180`, 10 topologies / 90 containers):** **`180/180` (100.0%)** exact symbolic parity across `D0–D2`; monotonic zero-shot `OBS+` dose-response (`0.151 → 0.436 → 0.565 → 0.811`; `A1 vs A1W` AUC `1.000`).
- **Tier-2 Fresh-Split Confirmation in Container Backend (`n=480` core across six LLM families, LOFO zero-shot from frozen symbolic `dev`):** **`OBS+` = `0.822`** (seed CI `[0.794, 0.851]`, **two-way crossed CI `[0.712, 0.923]`**; `0.789` at $k^*=25$; **`0.806`** on 203 non-completing pairs; **`0.737`** `[0.674, 0.793]` on 106 strict caliper-matched pairs; **5/6 families with 95% cluster CIs strictly above 0.50**: Claude Haiku 5.5 `0.985`, Qwen 3 30B `0.932`, Llama 4 Maverick `0.881`, DeepSeek `0.839`, Gemini 3.1 Flash-Lite `0.833`; GPT-4.1 Nano `0.619 [.43, .81]`, $p=0.034$) vs. stateless `OBS_STATUS` (`0.585`).
- **Outcomes-Only Memory Ablation (`A2M_NO_FAIL`, `n=120` live Docker episodes):** Stripping every failure and blocked-target entry from `EpisodicMemory` preserves **`OBS+` = `0.821`** (two-way crossed CI `[0.696, 0.925]`) vs. full-memory `A2M vs A2` (`0.826`), collapses `repeat_fail` to `0.479`, and leaves `A2M vs A2M_NO_FAIL` indistinguishable from chance (`0.479` `[0.436, 0.524]`).

<p align="center">
  <img src="docs/figures/confirm_fig6_docker.png" alt="ADR-Docker Fresh-Split Containerised Confirmation and Outcomes-Only Ablation" width="96%">
</p>

```bash
docker build -t adr-target-node:latest containers/node
pytest -v tests/test_docker_range.py
PYTHONPATH=src:containers python reproducibility/reproduce_docker_sim2real.py
PYTHONPATH=src python reproducibility/reproduce_table9.py
PYTHONPATH=src python reproducibility/reproduce_hierarchical.py
```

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
pytest -q                                                               # 201 tests incl. safety AST S1-S13 & ADR-Docker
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
├── src/adr/                 # Core simulator, gateway, defenders, LLM 2x2 runtime, DAIs & detectors (FROZEN)
├── containers/              # ADR-Docker hardened multi-container range, live HTTP engine & A2M_NO_FAIL ablation
├── dashboard/               # Offline-first FastAPI + SVG Interactive SOC Web Dashboard (outside src/adr/)
├── experiments/
│   ├── configs/             # Frozen prereg-v1 + external-family YAML experiment matrices
│   └── scripts/             # Confirmatory report, 300 DPI figures, and progress-report builders
├── reproducibility/         # Offline reproduce.{py,sh,ps1}, reproduce_table9.py, reproduce_docker_sim2real.py & reproduce_hierarchical.py
├── tests/                   # Automated tests (safety S1-S13, simulator, LLM, analytics, dashboard, ADR-Docker)
└── docs/
    ├── confirmatory-report.md   # Full 8-model / 7-family confirmatory tables & stats
    ├── progress-report.pdf      # Visual supervisor progress report (v3, 5 pages)
    ├── preregistration.md       # Frozen prereg-v1 protocol + external-family addendum
    ├── state-of-the-art-2026.md # Full-text SOTA & novelty audit (12 competing works)
    ├── architecture.md          # Complete system & telemetry specification
    ├── ethics-and-safety.md     # Dual-use safety model & catalogue approval block
    └── figures/                 # 300 DPI publication figures (confirm_fig1..6.png)
```

---

## Citation & Authors

**Authors:** Akram Mehdi Amamra & Dr. Mohammed Bedjaoui — LabRI-SBA, École Supérieure en Informatique (ESI-SBA), Sidi Bel Abbès, Algeria.

```bibtex
@misc{amamra2026memtrace,
  title  = {MEMTRACE: Passive Detection of Persistent Memory in LLM-Driven Attack Agents from Defender-Only Action Traces},
  author = {Amamra, Akram Mehdi and Bedjaoui, Mohammed},
  year   = {2026},
  note   = {Agentic Defense Range (ADR), pre-registered protocol prereg-v1 (8e1b9e3), LabRI-SBA / ESI-SBA},
  url    = {https://github.com/DzKriMo/ADR}
}
```
