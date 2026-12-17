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
| **`fast`** *(default)* | `python reproducibility/reproduce.py --mode fast` | ~1–2 min | (1) Frozen `prereg-v1` hashes (`catalogue_hash`, `prompt_hash`, `tool_schema_hash`), (2) full 190-test suite including safety AST controls S1–S13, (3) **bit-identical offline replay** (`cache_mode: replay`, API keys stripped) across all 4 confirmatory LLM models (`DeepSeek`, `Mistral Small`, `Mistral Large`, `Gemini Flash-Lite`) + offline controls (`A1`, `ARND`), (4) hash-chain integrity of all 1,300 confirmatory episodes (`BAD=0`, `0` unwinnable, `0` errors), and (5) full regeneration of `docs/confirmatory-report.md` and `docs/figures/confirm_fig1..4.png`. |
| **`verify-only`** | `python reproducibility/reproduce.py --mode verify-only` | ~10 s | Frozen hashes + full 190-test suite + hash-chain integrity of existing `runs/confirm-*` traces. |
| **`full`** | `python reproducibility/reproduce.py --mode full` | ~5–10 min | Replays **all 1,300** confirmatory test-seed episodes offline from JSONL caches into `runs/_reproduce_full/`, verifies every hash chain, recomputes every `dai.json` / `channel_dai.json`, and regenerates the confirmatory report and 4 figures. |

Add `--skip-reports` to skip regenerating `docs/confirmatory-report.md` and figures when running a quick CI/smoke check.

## 3. Frozen `prereg-v1` Reference Hashes

Frozen at git tag `prereg-v1` (`8e1b9e3`) prior to executing any untouched `test`-seed episode:

| Artifact | SHA-256 |
|---|---|
| `catalogue_hash` (`v1.0.0`, `docs/approved_catalogue.sha256`) | `19665e8b79328794b326ad93e5cae063c4cdf25edcd9536bc8c6bed8e4e2cf8c` |
| `prompt_hash` (`src/adr/agents/llm/prompts.py`) | `cd1cb241f9a9e081058faee6fb9ca54b703c089a813a36d45fb0bee528c2b8d7` |
| `tool_schema_hash` (`src/adr/agents/llm/prompts.py`) | `8eb58114335ccc811876674b3f8f385d37f3ddbfe5c9b225da29ea19c0296c41` |

## 4. Expected Cached Artifacts (for Full Offline Reproduction)

`runs/` is gitignored because the full trace and cache archive is ~50 MB. Place the archived Zenodo release bundle into `runs/` so it contains:
- `runs/confirm-controls/`, `runs/confirm-controls-s3/` (`420` offline control episodes)
- `runs/confirm-{deepseek,mistral-small,mistral-large,gemini-flash-lite}{,-d2,-s3}/` (`880` confirmatory LLM episodes)
- `runs/pilot-{deepseek,mistral-small,mistral-large,glm,gemini-flash-lite}/` (`720` exploratory `dev`-seed episodes used strictly as detector training sets)
- Offline response caches: `runs/llm_cache_confirm.jsonl`, `runs/llm_cache_confirm_deepseek.jsonl`, `runs/llm_cache_confirm_gemini_flash_lite.jsonl`.

When `runs/` is absent (e.g., on a fresh GitHub clone), `reproduce.py --mode fast` still validates frozen hashes and runs all 190 automated unit & safety tests cleanly without failing.

> **Note on parallel-worker cache keys (`ARCHIVE-DUPKEY`):** Confirmatory runs executed with `--workers 6` occasionally wrote two entries for an identical initial step-0 prompt across concurrent defender threads (`temperature=0.2`) into the append-only JSONL cache. Offline replay from the cache is **100% deterministic and bit-identical** across repeated runs (`BIT-IDENTICAL`), while exact reproduction of the published tables/figures uses the verified hash-chained `events.jsonl` traces directly.
