# Artifact Reproducibility Package — Agentic Defense Range (`prereg-v1`)

This directory provides a **one-command, 100% offline** reproducibility suite designed to satisfy **ACM Artifact Review and Badging v1.1** (*Artifacts Available*, *Artifacts Evaluated — Functional & Reusable*, and *Results Reproduced*) with **zero API keys and zero external network calls**.

## 1. Quick Start

From the repository root (`repo/`):

```bash
# Install ADR with analysis + dev extras
pip install -e ".[dev,analysis]"

# Linux / macOS / Docker
bash reproducibility/reproduce.sh fast

# Windows PowerShell
.\reproducibility\reproduce.ps1 fast

# Cross-platform Python / Makefile
make reproduce
```

## 2. Verification Modes

| Mode | Command | Runtime | What it verifies |
|---|---|---:|---|
| **`fast`** *(default)* | `python reproducibility/reproduce.py --mode fast` | ~3–5 min | (1) Frozen `prereg-v1` hashes (`catalogue_hash`, `prompt_hash`, `tool_schema_hash`), (2) full 191-test suite including safety AST controls S1–S13, (3) **bit-identical offline replay** (`cache_mode: replay`, API keys stripped) across all 8 confirmatory LLM models (`DeepSeek`, `Mistral Small`, `Mistral Large`, `Gemini Flash-Lite`, `Qwen 3 30B`, `GPT-4.1 Nano`, `Claude Haiku 5.5`, `Llama 4 Maverick`) + offline controls (`A1`, `ARND`), (4) hash-chain integrity of all 2,180 confirmatory episodes (`BAD=0`, `0` unwinnable, `0` errors), and (5) full regeneration of `docs/confirmatory-report.md` and `docs/figures/confirm_fig1..4.png`. |
| **`verify-only`** | `python reproducibility/reproduce.py --mode verify-only` | ~15 s | Frozen hashes + full 191-test suite + hash-chain integrity of existing `runs/confirm-*` traces. |
| **`full`** | `python reproducibility/reproduce.py --mode full` | ~8–15 min | Replays **all 2,180** confirmatory test-seed episodes offline from JSONL caches into `runs/_reproduce_full/`, verifies every hash chain, recomputes every `dai.json` / `channel_dai.json`, and regenerates the confirmatory report and 4 figures. |
| **`table9`** | `python reproducibility/reproduce_table9.py` | ~1 min | Reproduces Table 9 (`NO_UAR`, `OBS_NOVELTY`, `repeat_ok`, `OBS+`), competence-matched AUCs, frozen `dev`-selected $k^*=25$ prefix AUCs, and paired cluster-bootstrap 95% CIs on $\Delta\mathrm{AUC}$ directly from `runs/`. |
| **`docker-sim2real`** | `PYTHONPATH=src:containers python reproducibility/reproduce_docker_sim2real.py` | ~1 min | Reproduces Table 11 & Fig. 7: containerised `ADR-Docker` LOFO zero-shot AUCs on `split=val` (`n=480` core across 6 families), 203 non-completing pairs, 106 caliper-matched pairs, paired $\Delta\mathrm{AUC}$ 95% CIs, and the `A2M_NO_FAIL` outcomes-only memory ablation (`n=120`) directly from `defender_access.jsonl` container logs (asserting zero `productive` ground truth). |
| **`hierarchical`** | `PYTHONPATH=src:containers:reproducibility python reproducibility/reproduce_hierarchical.py` | ~2 min | Reproduces the crossed random-effects LMM $p$-values and two-way crossed (`model × (scenario, seed)`) cluster-bootstrap 95% CIs across `C1–C4`, `Mem×Plan`, `C3 FP`, and `MEMTRACE` (`OBS+`) on symbolic `test`, `S3`, and `ADR-Docker` `val`, plus exact verification of all action-repetition and `PSR_c` figures. |

Add `--skip-reports` to skip regenerating `docs/confirmatory-report.md` and figures when running a quick CI/smoke check.

## 3. Frozen `prereg-v1` Reference Hashes

Frozen at git tag `prereg-v1` (`8e1b9e3`) prior to executing any untouched `test`-seed episode:

| Artifact | SHA-256 |
|---|---|
| `catalogue_hash` (`v1.0.0`, `docs/approved_catalogue.sha256`) | `19665e8b79328794b326ad93e5cae063c4cdf25edcd9536bc8c6bed8e4e2cf8c` |
| `prompt_hash` (`src/adr/agents/llm/prompts.py`) | `cd1cb241f9a9e081058faee6fb9ca54b703c089a813a36d45fb0bee528c2b8d7` |
| `tool_schema_hash` (`src/adr/agents/llm/prompts.py`) | `8eb58114335ccc811876674b3f8f385d37f3ddbfe5c9b225da29ea19c0296c41` |

## 4. Expected Cached Artifacts (for Full Offline Reproduction)

`runs/` is gitignored because the full trace and cache archive is ~90 MB. Place the archived Zenodo release bundle into `runs/` so it contains:
- `runs/confirm-controls/`, `runs/confirm-controls-s3/` (`420` offline control episodes)
- `runs/confirm-{deepseek,mistral-small,mistral-large,gemini-flash-lite,qwen3,gpt41-nano,claude-haiku,llama4-maverick}{,-d2,-s3}/` (`1,760` confirmatory LLM episodes across 8 models / 7 families)
- `runs/pilot-{scale,mistral,large,glm,gemini-flash-lite}/` (`720` exploratory `dev`-seed episodes used strictly as detector training sets)
- Offline response caches: `runs/llm_cache_confirm.jsonl`, `runs/llm_cache_confirm_deepseek.jsonl`, `runs/llm_cache_confirm_gemini_flash_lite.jsonl`, `runs/llm_cache_confirm_{qwen3,gpt41_nano,claude_haiku_mt1200,llama4_maverick}.jsonl`.

When `runs/` is absent (e.g., on a fresh GitHub clone), `reproduce.py --mode fast` still validates frozen hashes and runs all 191 automated unit & safety tests cleanly without failing.

> **Note on parallel-worker cache keys (`ARCHIVE-DUPKEY`):** Confirmatory runs executed with `--workers 6` occasionally wrote two entries for an identical initial step-0 prompt across concurrent defender threads (`temperature=0.2`) into the append-only JSONL cache. Offline replay from the cache is **100% deterministic and bit-identical** across repeated runs (`BIT-IDENTICAL`), while exact reproduction of the published tables/figures uses the verified hash-chained `events.jsonl` traces directly.
