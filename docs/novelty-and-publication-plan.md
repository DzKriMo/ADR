# Novelty analysis and publication path (2026-11-10)

**Coverage statement (read first).** "All relevant papers" is not achievable; this is a structured sweep. Sources: arXiv keyword search (about 20 queries; arXiv ANDs every word, so long queries return nothing and *zero-hit results are inconclusive*), arXiv listing pages, and arXiv abstract pages. Semantic Scholar was rate-limited and Google Scholar / ACM / IEEE / USENIX / conference proceedings were **not** searched. **Only abstracts were read.** Statements of the form "paper X does not do Y" are inferences from abstracts and must be confirmed in the full text before they appear in a paper. Conference dates below are not given because they were not verified: check current CFPs.

---

## 1. Landscape (what exists)

| Cluster | Representative papers (arXiv id) | What they measure | Relation to ADR |
|---|---|---|---|
| **A. Offensive-capability benchmarks** | Cybench 2408.08926; AutoPenBench 2410.03225; AgentCyberRange 2606.14295; "Big Enough to Break Out" 2609.10780 | task success of LLM attackers | ADR is not a capability benchmark |
| **B. Architecture / component ablations of cyber agents** | Huang et al. 2509.14289 (EMNLP'25: memory, adaptive planning, monitoring ablations); Peng et al. SoK 2604.05719; Bogdanov et al. 2605.16205 (context, reasoning, hierarchy in an adversarial POMDP); Shaikh et al. 2610.00557 (hierarchical red-team agents across environments); FORGE 2605.16233 (self-evolving memory) | **performance and cost** | Our 2×2 ablation is *not* novel as an ablation |
| **C. Dynamic ranges with active defenders** | Dynamic Cyber Ranges 2604.24184; BlueSTAR 2609.11852; Hierarchical Cyber Defense 2610.00590; MAL Simulator 2609.16563 | attacker success under defence; RL training | closest to our defender side |
| **D. Deception against AI attackers** | Honeyquest for LLMs 2606.21037 (21 LLMs, 174 single-turn recon queries: LLMs fall for traps more than humans; a "recognition-action gap" of 73.4%); LLM-Based Pentest in the Presence of Honeypots 2609.08093 (attacker-side budget allocation); Gingerbread House 2611.07611 (LLM-planned honeypots + shadow routing on web CVEs); Analyzing Defensive Misdirection (ACSAC'26) 2606.20470; HoneyTrap 2601.04034; Honeyval 2605.29963 | trap susceptibility, compromise rates | our decoy defender (D2d) |
| **E. Detecting / fingerprinting AI agents** | LLM Agent Honeypot 2410.13919 (AI hacking agents in the wild); FP-Agent 2605.01247; Whose Agent Are You? 2606.20910; AgentShield 2610.41181 (IEEE S&P 2027) | "is this an AI agent / which agent" from network, browser, timing and prompt-injection signals | our detection study (different level: action-sequence behaviour, and *which components*) |
| **F. AI-driven malware threat studies** | AI Agents Enable Adaptive Computer Worms 2606.03811; Cisco Talos CLOSEDQUORUM [10]; Synthetic APTs 2606.07158 | demonstrations and convergent behaviours | motivation; none measures autonomy systematically |
| **G. Defensive prompt-injection against AI attackers** | Hacking Back the AI-Hacker 2410.20911; The Best Defense is a Good Offense 2410.15396 | attacker disruption | a defender action we do not model |

## 2. The gap (supported by this sweep, to be confirmed in full texts)

None of the abstracts read does **all three** of the following together:

1. **Measures behavioural adaptation, not task success**, for a malicious agent after foothold, with explicit separation of success from autonomy.
2. **Identifies which cognitive component** (persistent memory, explicit planning) an unseen attacker uses, **from its action trace alone**, and shows the signature **transfers across defenders, scenarios and (to be shown) model families**.
3. Does 1-2 in a **controlled, matched-seed, safety-gated, reproducible** setting with a **random-policy control** and chance-corrected indicators.

Clusters B and C do the ablations/defence but measure performance; D measures deception susceptibility but on single-turn or web tasks; E detects *that* an agent is present (or its provenance), not its architecture.

## 3. Candidate contributions, ranked

| # | Candidate | Novelty (my read) | Evidence from our own data | Feasibility | Main risk |
|---|---|---|---|---|---|
| **1** | **Architecture signatures are detectable from action traces** (memory leaves a fingerprint; planner mostly does not) and transfer across defenders/scenarios/models | **Moderate-high** | AUC 0.78-0.85 (dev, p=0.005); 0.75-0.93 cross-defender/scenario; success measure removal costs ~0.04 AUC; random control separated at AUC≈1.0 | **High** (pipeline built) | Single model family; effect carried mostly by memory; needs confirmatory seeds |
| **2** | **Measurement validity of adaptation indicators**: strategy-switch and productive-switch ratios fail a random-policy control (PSR 0.49 random vs 0.57 A3; vs 0.23 plain LLM) and success-vs-autonomy must be separated | **Moderate** (methodological; strong as a section of #1, thin alone) | Already in pilot; chance-corrected PSR to be defined | High | Reviewers may see it as a negative/methods note |
| **3** | **Persistence under containment**: LLM attackers retry blocked targets rather than switch (SSR down, failure persistence up under D1/D2) → defender cost-imposition | Uncertain (needs a targeted search) | Pilot: SSR −0.076 (p=0.014), failure persistence +0.25 to +0.73; recovery latency as defined **saturates** (median 1-2 steps) so a new definition is needed | Medium | Metric redesign; effect sizes modest |
| **4** | **Deception × agent architecture over multi-step episodes** (does memory/planning change decoy exploitation, and does the "recognition-action gap" appear in episodes?) | Moderate; **fast-moving, crowded** (three relevant papers Jun-Nov 2026) | Pilot: decoy touched in 70-89 % of D2d episodes for *all* variants (n=20 each); **no memory effect visible**; decoys are unrecognisable by design | Medium (needs new decoy design with cues + recognition logging) | Scooped; null result |
| **5** | **Memory-targeted deception**: defender plants consistent false observations that persist in an agent's memory | **Potentially high** (not seen in this sweep, but I did **not** search it specifically) | none | Medium-low (new mechanism) | Unverified novelty; may be a stretch for the time budget |
| 6 | Open dataset / testbed (traces with architecture labels, safety-gated simulator) | Low as a stand-alone (benchmarks are crowded) | exists | High | Better as the artifact accompanying #1 |

**Not viable as a headline:** memory/planning ablation per se (cluster B); recovery latency as currently defined.

## 4. Recommended path

**One strong paper = #1 + #2 (+ the #3 finding as a secondary result), with #6 as the artifact.** Working title:

> *Does Memory Leave a Footprint? Detecting the Cognitive Architecture of Malicious LLM Agents from Action Traces under Active Defence*

Claims it would make, each tied to evidence we must still produce:
1. Chance-corrected, success-independent adaptation indicators, validated against a random-policy control (and a scripted/rule-based control).
2. A trace-only detector separates agent architectures; memory is detectable, planning largely is not; the signature holds across defenders and scenarios **and across model families**.
3. Under containment, LLM attackers persist rather than switch; implications for cost-imposing defence.
4. A safety-gated, reproducible simulator and an open trace dataset.

### What a reviewer will demand (and our status)
| Requirement | Status |
|---|---|
| ≥ 2-3 model families; **cross-model transfer of the detector** | **Missing (critical).** One model (DeepSeek chat). Need open-weight and a frontier model; this also needs the transport allow-list extended and new API keys |
| Confirmatory results on untouched seeds, pre-registered | Planned; pilot informed the protocol |
| Stronger controls: random policy ✅; rule-based A1 ✅; **a scripted agent *with* memory** (to show the signature is architectural, not "LLM-ness") | A1 and ARND exist; scripted-with-memory not built |
| More scenarios (S3, held-out topology family) | S3 LLM pilot running; held-out family not built |
| Defender realism (an LLM defender as in Dynamic Cyber Ranges) | Not built (stretch); at least justify deterministic defenders |
| Ecological validity argument | Simulator-only by design; state limits; optionally replay-validate on public traces |
| Real-human or real-malware comparison | Out of scope (safety); say so |

### Experiments to add (in priority order)
1. Second and third model family; train-on-A, test-on-B detector transfer.
2. Chance-corrected indicators (subtract ARND baseline per scenario/defender) and a pre-registered primary outcome (useful-action ratio) separated from autonomy indicators.
3. "Scripted-with-memory" control agent.
4. Redefine recovery as "return to pre-intervention progress rate" and re-test (#3).
5. Optional: a designed deception experiment with recognisable cues (#4) as a second paper.

### Second paper options (after the first)
- **Persistence/cost-imposition** (#3) if the redefinition gives clean effects.
- **Memory-targeted deception** (#5) after a dedicated literature search; highest upside, highest risk.

## 5. Venue strategy (verify every CFP; I did not check dates)
- **Fast feedback first:** an AI-security or experimentation/testbed workshop (families to check: ACM CCS AISec, NDSS co-located workshops such as LAST-X, USENIX/ACSAC-adjacent CSET-style testbed workshops, IEEE S&P workshops).
- **Main track targets for the extended version:** ACSAC (it accepted a 2026 deception-vs-AI-attacker paper, so the topic fits), RAID, ESORICS, DIMVA, ARES; journals such as Computers & Security, ACM TOPS, IEEE TIFS.
- Always: arXiv preprint at submission time; artifact submission (the reproducibility package fits ACM badging, reference [13]).

## 6. Schedule fit (6 months, to about May 2027)
| When | Paper-related work |
|---|---|
| Nov-Dec 2026 | read full texts of clusters B, D, E; add model families; scripted-with-memory control; freeze pre-registration |
| Jan-Feb 2027 | confirmatory campaign on untouched seeds, all models; held-out scenario test |
| Feb-Mar 2027 | analysis, figures; write the paper (the thesis methods/results chapters double as the draft) |
| Mar-Apr 2027 | submit to the best-fitting venue (choose by verified deadlines); thesis writing in parallel |

## 7. Honest risks
- **Novelty is moderate, not breakthrough.** The defensible claim is "behavioural signatures of agent architecture under active defence", and its strength depends on cross-model transfer.
- **Pilot effects are exploratory;** the confirmatory run may weaken them.
- **The field moves monthly** (three relevant deception papers appeared between June and November 2026): re-run this sweep before submission.
- **One-model results are routinely rejected** in this area.
- **Dual-use:** keep the simulator-only boundary explicit; get faculty sign-off on the catalogue before submission.

## 8. Next literature actions
1. Read in full: 2509.14289, 2606.21037, 2609.08093, 2410.13919, 2606.20910, 2605.16205, 2610.00557, 2604.24184.
2. Dedicated searches not yet done: "memory poisoning/deception against attacker agents", "behavioural indicators of agent autonomy", "agent trace anomaly detection", plus Google Scholar and proceedings (CCS/NDSS/USENIX/S&P 2025-2026).
3. Re-run the sweep two weeks before any submission.
