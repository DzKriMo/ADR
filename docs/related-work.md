# Related work and positioning (working notes, 2026-11-09)

**Reading depth: abstracts only.** Nothing below has been read in full. Search was arXiv keyword search; Google Scholar, ACM/IEEE/USENIX and CybORG/CAGE were not searched.
Claims about what a paper does *not* do are inferred from its abstract and must be checked in the full text before they go in the thesis.

## Closest prior work

| Paper | What it does (from abstract) | Overlap with ADR | What it does not appear to do |
|---|---|---|---|
| **Huang et al., "From Capabilities to Performance: Evaluating Key Functional Properties of LLM Architectures in Penetration Testing"**, EMNLP 2025, arXiv:2509.14289 | Evaluates single-agent to modular LLM pentest agents; isolates five augmentations — Global Context Memory, Inter-Agent Messaging, Context-Conditioned Invocation, **Adaptive Planning**, Real-Time Monitoring — and measures performance and failure patterns | **Memory and planning ablations on LLM offensive agents** (our 2×2) | Performance-oriented; no defender that intervenes during the episode; no behavioural indicators of autonomy; no detection of agentic behaviour from traces; no matched-seed paired protocol (as far as the abstract says) |
| **Peng et al., "Hackers or Hallucinators?" (SoK)**, arXiv:2604.05719 | Systematises LLM auto-pentest frameworks along agent architecture, plan, **memory**, execution, external knowledge, benchmarks; runs 13 frameworks on a unified benchmark (>10B tokens, 1,500+ logs) | Taxonomy of the same design dimensions we ablate; large empirical comparison | Compares whole frameworks, not controlled single-component ablations; success-focused |
| **Mayoral-Vilches et al., "Dynamic Cyber Ranges"**, arXiv:2604.24184 [ref 8] | LLM *defender agents* inside cyber ranges; defenders cut attacker success to 0-55% | Dynamic defence as an evaluation device | Measures attacker *success*, not how attacker behaviour changes; defenders are LLMs, uncontrolled as a variable |
| **Balassone et al., "Synthetic APTs"**, arXiv:2606.07158 | LLM agents configured as APT groups vs AI defenders on two commercial ranges (20 experiments); observes convergent behaviour (8/10 weaponised the defender's Velociraptor as C2); argues TTP-based attribution collapses | Motivates *behavioural* rather than TTP-based characterisation of AI adversaries | No controlled ablation of attacker components; no autonomy indicators; small n; real tooling (not our simulator-only setting) |
| **Nyberg et al., "The MAL Simulator"**, arXiv:2609.16563 | Simulator built on the Meta Attack Language (attack/defence graphs); trains RL attacker and defender; grounded in the CRATE range; noisy alerts | Abstract attack/defence-graph simulator with noisy detection and agent interfaces | Trains RL policies for efficiency/cost; no LLM-agent architecture ablation, no autonomy measurement or detection study |
| **AgentCyberRange**, arXiv:2606.14295 [ref 7] | Open multi-host ranges (110 vulns, 156 hosts) to benchmark frontier-model attack capability | Realistic multi-host evaluation | Capability benchmark; no defence adaptation, no behavioural indicators; real exploits (outside our safety scope) |

## Also noted (not yet read)
Red-MIRROR 2603.27127 (reflective verification + knowledge-augmented pentest agent); "Thinking in Graphs" 2610.20902 (Neo4j-backed exploit-chain reasoning, a graph-structured memory for pentest agents); AWE 2603.00960 (adaptive agents for dynamic web pentesting); BlueSTAR 2609.11852 and "Hierarchical Cyber Defense with LLMs" 2610.00590 (LLM defenders).

## What this means for the thesis

1. **"Memory and planning ablation for LLM offensive agents" is not novel** (Huang et al. 2025 do it, measuring performance). The thesis must **not** claim it as the contribution. Cite it as prior art and position ADR as extending it.
2. **Defensible contributions** (pending full-text confirmation that nobody else does them):
   - measuring **behavioural adaptation** (strategy switching, recovery after intervention, failure persistence) rather than only task success, with an explicit success-versus-autonomy separation;
   - doing so **under controlled, machine-triggered defensive intervention** with matched seeds and common random numbers, in a **simulator-only, safety-gated** setting that can be shared and reproduced;
   - a **detection study**: whether architecture-agnostic trace indicators separate agentic from non-agentic attackers on held-out seeds/scenarios (none of the papers above, per their abstracts, ask this).
3. **Reframe the proposal's Section 2 table**: the "remaining problem" column should say *behavioural measurement under intervention and detectability*, not "ablation of memory and planning".
4. **Pilot results connect to the literature, not replace it**: our finding that memory dominates and a planner helps mainly without memory is consistent in direction with Huang et al.'s claim that context memory and planning augmentations matter, but it is a different measurement (behaviour under defence) and should be reported as such, with their numbers cited for comparison once the full paper is read.
5. **Defender design is a known axis**: Dynamic Cyber Ranges uses LLM defenders. ADR's deterministic D2 is a deliberate control choice (one confounder fewer) and should be justified as such; an LLM defender is a natural stretch goal.

## To do before the related-work chapter
- Read in full: 2509.14289, 2604.05719, 2604.24184, 2606.07158, 2609.16563.
- Re-run the search with other terms (e.g. "agent memory ablation", "autonomy metrics LLM agents security", "behavioral detection of AI agents", "CybORG LLM") and on Google Scholar and proceedings.
- Verify references 1-6, 9, 11-13 and the unchecked claims about [10].
