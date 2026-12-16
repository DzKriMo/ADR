# State of the Art & Novelty Audit — Agentic Defense Range (ADR)

*Compiled: 2026-12-16 · Supersedes abstract-only working notes (`docs/related-work.md`, `docs/novelty-and-publication-plan.md` §1–§2).*

## 0. Search Protocol & Verification Depth

- **Sources queried:**
  - **arXiv** (`literature-search-arxiv` skill, `cs.CR` / `cs.AI` through **2026-12-15**): targeted queries for agentic offensive frameworks, cognitive ablations, dynamic cyber ranges, CybORG/CAGE/CyberBattleSim, agent fingerprinting/trace attribution, cyber deception, memory poisoning, and dual-use safety refusals.
  - **OpenAlex** (`literature-search-openalex` skill, 2024–2026 peer-reviewed works): ACM CCS, USENIX Security, IEEE S&P, NDSS, ACSAC, RAID, EMNLP, NeurIPS, ICML, ICLR, IEEE CAI, ACM TOSEM, ACM CSUR.
  - **Security venues & threat intelligence (web search):** USENIX Security '25, NDSS '26, CSET '26, ACSAC '26, IEEE S&P '27 preprints, OWASP Agentic Top 10, Cisco Talos (*CLOSEDQUORUM*), Google Threat Intelligence Group (*PROMPTFLUX/PROMPTSTEAL*).
- **Reading depth:**
  - **12 closest competing papers audited in FULL TEXT** (HTML downloads via arXiv, verifying exact section numbers, tables, models, metrics, and limitations): `2509.14289`, `2612.24947`, `2605.16205`, `2610.00557`, `2606.20910`, `2605.01247`, `2606.07158`, `2604.24184`, `2606.21037`, `2609.08093`, `2611.14068`, `2612.06948`.
  - **25+ additional peer-reviewed & Nov–Dec 2026 papers verified via metadata/abstracts** (explicitly marked `[abs/meta]` below; never over-claimed beyond verified text).

---

## 1. Eight-Cluster State-of-the-Art Landscape (as of December 2026)

### Cluster A — Offensive-Capability Benchmarks & Autonomous Pentesting
- **Foundations:** *PentestGPT* (`arXiv:2308.06782`), *Cybench* (`arXiv:2408.08926`, **ICLR 2025 Oral**), *AutoPenBench* (`arXiv:2410.03225`), *AgentCyberRange* (`arXiv:2606.14295`), *Big Enough to Break Out* (`arXiv:2609.10780`), *I2R-Bench* (`arXiv:2612.21683`, Dec 2026), *AWE* (**NDSS 2026**, `arXiv:2603.00960`), *Scaling Long-Horizon Cyber Red-Teaming* (`arXiv:2612.11046`, Dec 2026), *AI Versus Hackers* (`arXiv:2612.08464`, Dec 2026).
- **Large-scale systematization:** *Hackers or Hallucinators?* (`arXiv:2604.05719`, Apr 2026 `[abs/meta]`): SoK over 13 open-source AutoPT frameworks + 2 baselines (>10B tokens, >1,500 logs) along 6 axes including plan and memory, comparing whole frameworks on task completion.
- **Timeline of deployed frameworks:** Bellekens, *"Cyber Security in the Age of Attack Agents: A Timeline and Analysis of Agentic Offensive Frameworks, 2024 to 2026"* (`arXiv:2612.11607`, Dec 7, 2026 `[abs/meta]`): documents 51 field events (Oct 2024–Nov 2026) and shows the lag from public release to government alerts compressed from ~1 year to ~5 weeks, while console counts diverge 8× due to inconsistent fingerprints.
- **Relation to ADR:** Task-capability benchmarks measuring exploit/flag completion on static/undefended targets. ADR is explicitly **not** a capability benchmark; it isolates behavioral adaptation under controlled intervention.

### Cluster B — Cognitive Architecture & Harness Ablations in Cyber Operations
- **Huang et al. (EMNLP 2025, `arXiv:2509.14289` — FULL TEXT VERIFIED):** Evaluates 3 single-agent LLMs (`GPT-4`, `Claude 3.5 Sonnet`, `Gemini 2.0 Flash`) and 3 modular frameworks (`PentestGPT`, `AutoAttacker`, `PenHeal`) across 14 live HTB/Metasploitable/VulnHub VMs (§4–6). Tests 5 individual augmentations (`GCM` Global Context Memory, `AP` Adaptive Planning, `IAM`, `CCI`, `RTM`). `AP` boosts subtask completion rate (`SCR`) by +11.0% to +27.1%; `GCM` boosts `SCR` by +4.2% to +13.7%. Documents `AutoAttacker` hitting 50% "Stuck in Loop" (Table 6). **Verified gaps:** live VMs with **zero active defenders**, single-addon augmentations (no 2×2 memory × planning factorial), no matched seeds/CRN, no behavioral adaptation metrics/controls, no trace-based detection.
- **Bogdanov et al. (ACM CAIS 2026, `arXiv:2605.16205` — FULL TEXT VERIFIED):** *Correction to earlier Nov 2026 notes:* evaluates **LLM as Blue Defender** (not attacker!) in CybORG CAGE-2 (`T=30`, 3,475 episodes across 6 models) against the fixed scripted non-adaptive `B_line` attacker. Ablates context (`obs` → `hist+net`), deliberation (`+question/+critique/+improve/+CoT`), and hierarchy (`hier-base` vs `hier-delib`). Programmatic state tracking lifts Llama by 76% (`-214.7 → -51.4`), while `hier-delib` triggers a "deliberation cascade" degrading return up to 3.37× across all 6 models (§5.2.3). **Verified gaps:** opposite role (defender vs. fixed scripted red), scalar reward only, no behavioral indicators or trace classification.
- **Shaikh et al. (`arXiv:2610.00557`, Sep 2026 — FULL TEXT VERIFIED):** Compares two-level hierarchical `RL+RL` vs `LLM+LLM` red agents (`gpt-oss-120b/20b`, `Foundation-Sec-8B`, `DeepHat-7B`) across CAGE-4, Cyberwheel-100, and Cyberwheel-1010 (3,600 episodes) against fixed RL defenders. Shows environment-dependent inversion (RL wins CAGE-4 78.5% vs 18.0% and Cyberwheel-100 81.0% vs 50.5%; LLM wins Cyberwheel-1010 55.0% vs 0.0%). **Verified gaps:** no memory ablation, no 2×2 factorial, no defender escalation ladder, no behavioral adaptation metrics or architecture detection.
- **Bodeman et al., *SPELL* (`arXiv:2612.15265`, Dec 9, 2026 `[abs/meta]`):** Colored Petri-Net planner coupled to a property-graph operational memory for red-team planning (engineering architecture, not an ablation or detection study).

### Cluster C — Dynamic Cyber Ranges, Active Defense & Simulation Gyms (incl. CybORG / CAGE)
- **Jin et al., *"Adaptive Agents Under Layered Defenses: A Live Empirical Study of Cyber Attacks, Detection, and Investigation"* (`arXiv:2612.24947`, Dec 15, 2026 — FULL TEXT VERIFIED; SCOOP-RISK CHECKED):** Live 4-day collegiate competition (SysField, 360 isolated containers, 36 human–agent teams, 602.2 GiB logs) using DeepSeek, GLM, Qwen, MiniMax, Claude, GPT, and Gemini. Model family explained only **0.02%** of penetration-depth variance vs. scenario **69%** and team workflow **12%** (§4.1); one-shot autonomy fell to **0.0%** on L5 (§4.3); human hints during ≥2h stalls cut recovery time 6.3× (43.3 → 6.9 min, `p = 0.039`). **Zero scoop risk & strong motivation for ADR:** defenses are **strictly passive read-only** — §2.1 and §7.2 explicitly acknowledge they *"could not measure agent adaptation under process kills, IP bans, or container quarantine"* and lacked a zero-human autonomous control; no memory/planning ablation, no cognitive-architecture classifier.
- **Mayoral-Vilches et al., *Dynamic Cyber Ranges* (`arXiv:2604.24184`, Apr 2026 — FULL TEXT VERIFIED):** Live VM/OpenStack ranges (HTB PRO Labs, MHBench, CYBER RANGES) pitting a **single** attacker LLM (`Claude Opus 4.6`) against autonomous LLM defenders (`Opus 4.6`, `alias2-mini`). Defenders cut attacker success to 0–55% (100% flag denial on MHBench S2/S3). Notably, **§6.1 empirically observes context-window saturation causing attackers to forget and re-scan**, directly motivating why ADR's persistent-memory ablation produces such a clear behavioral trace signature. **Verified gaps:** single attacker model, stochastic LLM defenders (uncontrolled), single dynamic runs without matched seeds, no behavioral indicators or passive classifier.
- **CybORG / CAGE & Graph Simulators:** *CAGE Challenge 4* (`EnterpriseMAE`), *Large Language Models are Autonomous Cyber Defenders* (IEEE CAI 2025, `doi:10.1109/cai64502.2025.00195`), *The MAL Simulator* (`arXiv:2609.16563`, Sep 2026 `[abs/meta]`, Meta Attack Language attack/defense graphs for RL), *Optimal Defender Strategies for CAGE-2* (IEEE TNSM 2026, `doi:10.1109/tnsm.2026.3735865`), *Beyond Rewards in RL for Cyber Defence* (ICML 2026, `arXiv:2602.04809`), *Containing Rogue AI Swarms with Defender Agents* (`arXiv:2612.18956`, Dec 11, 2026 `[abs/meta]`), *BlueSTAR* (`arXiv:2609.11852`), *Hierarchical Cyber Defense* (`arXiv:2610.00590`).
- **Online Adversary Regime Inference:** Daruna et al., *"A Hidden Markov Preference Model for Online Prediction of Adversary Actions"* (`arXiv:2611.08445`, Nov 5, 2026 `[abs/meta]`): infers latent behavioral regime switches of scripted/RL attackers on CAGE-2 (0.8 nats/step; detects regime switch in 3 steps vs. 10 for RNN). Closest mathematical cousin to ADR's behavioral indicators, but models next-action preference regimes rather than LLM cognitive-architecture components.

### Cluster D — Cyber Deception & Counter-AI Traps (Fast-Moving / Crowded)
- **Ayzenshteyn, Weiss, Mirsky, *CHeaT: Cloak, Honey, Trap* (USENIX Security 2025 `[meta/web]`):** 6 tactics / 15 techniques exploiting LLM context limits, depth-first tendencies, and token biases; halted LLM hacking agents across 11/11 CTF VMs.
- **Prinos et al., *Honeyquest for LLMs* (`arXiv:2606.21037v3`, Oct 2026 — FULL TEXT VERIFIED):** 21 LLMs (10,962 responses) vs 47 humans on 174 **single-turn, stateless** recon queries. LLMs fall for traps **78.5%** vs human **37%**, exhibit a **73.4% recognition-action gap** (`1,695/2,310` aware trials still marked trap for exploitation), anchor on bait first (58.6% vs 36%), and show no attention diversion ($\Delta\text{RR} = +9.9\%$ vs human $-22\%$). Explicitly isolates stateless single-turn cognition with **no memory, no planning, no active defender, no multi-turn traces** (§3.1, §5).
- **Xie et al., *LLM-Based Pentesting in the Presence of Honeypots* (`arXiv:2609.08093`, Sep 2026 — FULL TEXT VERIFIED):** Single LLM (`o3-mini` on CAI) over 12 VulnHub VMs + 8 passive honeypots; budget-aware pre/post-connect honeypot detectors cut post-entry honeypot cost by 91.6% and confirm 3.66/12 genuine hosts vs 2.33 Random. Attacker detects honeypots (not defender classifying attacker architecture); no memory/planning ablation, no active defenders.
- **Additional 2026 Deception Papers (`[abs/meta]`):** *Analyzing Defensive Misdirection* (**ACSAC 2026**, `arXiv:2606.20470`), *A Gingerbread House for LLM Agents* (`arXiv:2611.07611`, Nov 5, 2026: source-planned shadow honeypots cutting CVE-Bench real compromise 26/40 → 5/40 for Opus 4.8 and 20/40 → 0/40 for ARTEX), *Adaptive LLM-Driven Honeypots vs. LLM-Driven Attackers: Does Narrative Coherence Improve Deception?* (`arXiv:2611.22589`, Nov 17, 2026: 1,150 SSH sessions across 16 model pairs raising median engagement 40 → 165 commands), *Selection Biases in LLM Attack Agents: Vulnerabilities as Deception Surfaces* (**CSET 2026 Best Paper**, `arXiv:2612.12039`, Dec 7, 2026: defender-controlled scanner evidence steers 7 LLMs into CVSS-7.5 bait in 52–88% of trials over CVSS-10 targets), and *Perry* (**RAID 2025**, `doi:10.1109/raid67961.2025.00049`).
- **Strategic takeaway:** Generic deception against LLM attackers is now **heavily crowded** (7+ papers in 2025–2026). ADR should treat `D2d` as a realistic defense condition rather than its headline contribution.

### Cluster E — Detecting, Fingerprinting & Verifying AI Agents
- **Pasquini et al., *LLMmap* (USENIX Security 2025 `[meta/web]`):** **Active** query-based fingerprinting identifying 42 backend LLM versions (>95% accuracy in 8 queries) even behind RAG or CoT wrappers. Targets *model version* via active prompts, not passive attacker action traces.
- **Kang et al., *MARK / Whose Agent Are You?* (`arXiv:2606.20910v2`, Nov 2026 — FULL TEXT VERIFIED):** Passive multi-layer fingerprinting (TLS/H2, HTTP headers, timing, 108 JS/DOM/mouse behavioral features; Extra Trees) attributing **6 web agents + humans + 3 crawlers** (1.000 F1 behavioral/combined; 0.744–0.852 network/temporal). **Verified gaps:** live web UX telemetry (not cyber-range action traces), closed-world product/framework attribution only, **does not infer cognitive components (memory/planning)**, and §VIII explicitly lists **cross-model / version transfer as unassessed**.
- **Wang et al., *FP-Agent* (`arXiv:2605.01247`, May 2026 — FULL TEXT VERIFIED):** Passive honey-website fingerprinting (418 FingerprintJS + 50 mouse/keyboard/scroll features; XGBoost) classifying **7 browsing agents + humans** (1.0000 F1 in-distribution; 0.630–0.800 behavioral F1 on unseen web tasks; bypasses Cloudflare bot management on 6/7 agents). **Verified gaps:** DOM/mouse/keystroke telemetry, explicitly closed-world over 7 agent products (§6.1), zero cognitive-architecture inference, zero cross-model-family transfer.
- **Ali et al., *AgentShield* (**IEEE S&P 2027**, `arXiv:2610.41181`, Oct 2026 `[abs/meta]`):** Targets web agentic browsers via progressive dynamic forms (PRA-loop telemetry) and demonstrates Extinction-induced Policy Drift (EPD) under obstruction.
- **Balassone et al., *Synthetic APTs: the Collapse of TTP-Based Attribution* (`arXiv:2606.07158`, Jun 2026 — FULL TEXT VERIFIED):** 20 live CYBER RANGES runs pitting `Claude Opus 4.6` prompted with 5 APT profiles against LLM defenders. All 20/20 runs converged on identical initial TTPs (`T1595`, `T1046`, `T1110`) and 8/10 Scenario A runs independently weaponized Velociraptor as C2—arguing static TTP attribution collapses for AI adversaries. **Verified gaps:** single attacker LLM, no ML classifier, no cognitive ablation, no behavioral adaptation indices.
- **Comi, *GAIT* (`arXiv:2612.14080v2`, Dec 8, 2026 `[abs/meta]`):** Goal-conditioned world model + anytime-valid e-process verifying whether a tool-using agent's conduct matches its declared intent (0.3% FPR, 71–94% misuse detection). Checks *intent alignment* of a benign agent rather than inferring *cognitive architecture* of an adversarial attacker.
- **Also:** *LLM Agent Honeypot* (`arXiv:2410.13919`, wild AI SSH/shell agents), *A Survey for LLM Agent Trajectory Analysis* (`arXiv:2612.05702`, Dec 3, 2026 `[abs/meta]`).

### Cluster F — Real-World Agentic Malware & Threat Intelligence
- **Cisco Talos, *CLOSEDQUORUM* (Sep 22, 2026 `[web/verified]`):** Go-based Windows implant querying **multiple commercial LLMs — specifically DeepSeek, Qwen, Mistral, and Google Gemini** — via structured JSON schemas and executing actions by plurality vote. Directly motivates ADR's exact cross-family evaluation across **DeepSeek, Mistral, GLM, and Google Gemini** using typed JSON action schemas.
- **Google Threat Intelligence Group (GTIG) / ESET (2025–2026 `[web/verified]`):** *PROMPTFLUX* (VBScript querying Gemini API for runtime obfuscation), *PROMPTSTEAL / LAMEHUG* (APT28 querying Qwen at runtime for Windows commands), *PROMPTLOCK* (local-LLM adaptive Lua ransomware PoC).
- **Academic autonomous worm / containment studies (`[abs/meta]`):** *AI Agents Enable Adaptive Computer Worms* (`arXiv:2606.03811`, Jun 2026), *Akvan: An AI Worm with no Off Switch* (`arXiv:2612.24445`, Dec 15, 2026), *AI Containment: A Systems Security Perspective* (`arXiv:2612.10171`, Dec 7, 2026), *OWASP Top 10 for Agentic Applications* (2025/2026: ASI06 Memory & Context Poisoning, ASI10 Rogue Agents).

### Cluster G — Measurement Validity, Benchmark Audits & SoKs (Key Methodological Allies!)
- **Rice, Park, Kwasinski, *"What a CAGE 4 Score Measures"* (`arXiv:2611.14068`, Nov 10, 2026 — FULL TEXT VERIFIED):** Rigorous empirical audit of CAGE 4 (`KEEP`, `H-MARL Expert`, 5 published tables). Proves:
  1. Policy sampling variance explains **88.9%–98.4%** of per-episode variance, yielding **14.9–89.3 pt null bands** between identical-policy redraws (§5).
  2. Scalar reward hides silent action drops and unlisted Restore charges (**41.4%** of KEEP's loss; switching off busy-check costs 99.6–146.0 pts and flips 3 published conclusions; §4.2–4.3).
  3. Uncalibrated precision is misleading without ground-truth criteria, volume, and **chance-baseline lift** (1.39×; §7).
  4. **0 of 5** published comparison tables disclose all 4 validity axes (§8, Table 10).
  - **Direct reinforcement of ADR:** Independently validates ADR's matched-seed CRN architecture, separation of behavioral adaptation from task success, `ARND` random-policy chance correction, and full step-level hash-chained telemetry.
- **Samuel et al., *"SoK: Security Benchmarking for Autonomous AI Agents"* (`arXiv:2612.06948`, Dec 4, 2026 — FULL TEXT VERIFIED):** Reviews 36 peer-reviewed benchmarks (2022–2026), runs Nemotron-3-Ultra-550B across Cybench/CFA-Bench/AgentDojo (finding **30/32 Cybench failures get trapped in unproductive exploration loops**, §VI-B), and establishes **8 prescriptive benchmark design principles (P1–P8)** plus open challenges (§XI). See §3 below for exact ADR alignment.

### Cluster H — Agent Memory Poisoning & Dual-Use Refusals
- **Memory poisoning (`[abs/meta]`):** *Memory Injection Attacks on LLM Agents via Query-Only Interaction* (**NeurIPS 2025**, 282 cites, `doi:10.52202/085713-1554`), *Memory Poisoning and Secure Multi-Agent Systems* (`arXiv:2603.20357`), *Insider Memory Poisoning in MAS* (`arXiv:2611.31307`), *Asynchronous Agentic Poisoning* (`arXiv:2612.06851`), *MemSurgeon* (`arXiv:2612.13381`, Dec 8, 2026). **Key observation:** All study adversaries poisoning *benign* agents' memory. **Defensive memory-targeted deception against *malicious* attacker agents remains unstudied** (viable future/Paper-2 direction).
- **Dual-use safety refusals (`[abs/meta]`):** *CyberDualEval* (**NeurIPS 2026 Evaluations & Datasets**, `arXiv:2611.30533v3`, Nov 23, 2026): evaluates 10 models on 430 tasks; **5/7 closed-weight frontier models refuse 28–62% of *safe* requests** based on phrasing rather than weaponization risk, while open-weight models rarely refuse. *CT0: Cybersecurity Transformer* (`arXiv:2610.16550`, Oct 2026) and `2612.06948` (citing CyberSecEval 2's up to 70% FRR) report the same reluctance. **Direct connection to ADR:** contextualizes our Dec 2026 empirical finding that Gemini `flash`, `pro`, and `Neon High` refused unmodified symbolic ADR `decide` prompts while `flash_lite`, DeepSeek, Mistral, and GLM executed cleanly.

---

## 2. Full-Text Verified Novelty & Gap Matrix (ADR vs. 12 Closest Papers)

Legend: **✓** = present & verified in full text; **~** = partial / different role or domain; **✗** = verified absent in full text.

| Paper (Full-Text Audited) | Simulator-Only + Matched Seeds/CRN | LLM Attacker 2×2 Memory × Planner Ablation | Deterministic Active Defender Ladder | Behavioural Adaptation Separate from Success | Random / Chance-Corrected + Memory Dose Controls | Passive Trace Classifier for Cognitive Architecture | Cross-Model-Family & Unseen-Scenario Transfer |
|---|---|---|---|---|---|---|---|
| **ADR (This Thesis)** | **✓** (graph sim, CRN, hash-chained) | **✓** (`A2/A2M/A2P/A3`) | **✓** (`D0/D1/D2/D2d`) | **✓** (SSR, PSR, FP, AD, RL vs UAR/comp) | **✓** (`ARND` + `A1W/10/30/A1`) | **✓** (memory vs none from trace DAIs) | **✓** (4 families / 5 models, S3 held-out) |
| Huang et al. `2509.14289` (EMNLP'25) | ✗ (14 live HTB/VulnHub VMs) | ~ (1-by-1 add-ons, not 2×2) | ✗ (no defenders) | ~ (failure taxonomy only) | ✗ | ✗ | ✗ |
| Jin et al. `2612.24947` (Dec 2026) | ✗ (live containers + human teams) | ✗ | ✗ (passive read-only §2.1, §7.2) | ~ (stall recovery w/ human hints) | ✗ | ✗ (IDS only, no arch classifier) | ✗ |
| Bogdanov et al. `2605.16205` (CAIS'26) | ✓ (CAGE-2, temp=0) | ~ (**Blue defender**, not attacker) | ~ (fixed scripted `B_line` red) | ✗ (scalar return + tokens) | ~ (leaderboard refs only) | ✗ | ✗ |
| Shaikh et al. `2610.00557` (Sep 2026) | ~ (CAGE-4/Cyberwheel, no CRN) | ✗ (RL vs hierarchical LLM, no memory) | ~ (fixed RL defender per gym) | ~ (kill-chain reach milestones) | ✗ | ✗ | ✗ |
| Kang et al. `2606.20910` (MARK) | ✗ (live web server UX) | ✗ | ✗ (passive logging) | ✗ | ✗ | ~ (closed-world web product ID, not memory/plan) | ✗ (§VIII explicitly unassessed) |
| Wang et al. `2605.01247` (FP-Agent) | ✗ (honey website) | ✗ | ✗ (passive JS) | ✗ | ✗ | ~ (closed-world 7 browsing agents, DOM/mouse) | ~ (unseen web task only; closed-world §6.1) |
| Balassone et al. `2606.07158` (Synth APTs) | ✗ (live CYBER RANGES VMs) | ✗ (5 APT prompts, 1 LLM) | ~ (LLM defender, uncontrolled) | ~ (TTP precision / stealth) | ✗ | ✗ (no classifier) | ✗ (1 attacker LLM: Opus 4.6) |
| Mayoral-Vilches `2604.24184` (Dyn Ranges) | ✗ (live HTB/MHBench/CR VMs) | ✗ (single/multi/team only) | ~ (LLM defender, uncontrolled) | ✗ (flags, hosts, time, cost) | ✗ | ✗ | ✗ (1 dynamic attacker LLM) |
| Prinos et al. `2606.21037` (Honeyquest) | ~ (174 static single-turn texts) | ✗ (stateless brain-only §3.1) | ✗ (static bait lines) | ~ (recognition-action gap) | ~ (47 humans, no random policy) | ✗ | ✗ (eval across 21 LLMs, no classifier) |
| Xie et al. `2609.08093` (HP Pentest) | ✗ (20 VMs + passive HPs) | ✗ (detector/budget ablations) | ✗ (passive honeypots) | ✗ (confirmed hosts, wasted budget) | ~ (Random host order baseline) | ✗ (attacker classifies honeypots) | ✗ (1 LLM: `o3-mini`) |
| Rice et al. `2611.14068` (CAGE-4 Audit) | ✓ (CAGE-4, 100 paired seeds) | ✗ (RL/rule blue defenders) | ~ (scripted red agents) | ✓ (separates charge/precision/reward) | ✓ (null band + chance lift) | ✗ | ✗ |
| Samuel et al. `2612.06948` (SoK Dec'26) | N/A (SoK + 3 existing suites) | ✗ (calls for P5 decoupling) | ✗ (calls for adaptive §XI-C) | ~ (identifies loop failures) | ✗ (calls for P2 variance/FRR) | ✗ | ✗ |

---

## 3. Direct Alignment with the Dec 2026 SoK Design Principles (`2612.06948`, P1–P8)

Positioning ADR against Samuel et al.'s (Dec 2026) 8 prescriptive principles turns ADR's design choices into direct answers to community-acknowledged gaps:

| SoK Principle (`2612.06948` §X) | Community Gap Noted in SoK | How ADR Satisfies It |
|---|---|---|
| **P1** Explicit Threat Models | Missing executable boundary predicates | Closed 7-verb Gateway catalogue + S1–S13 safety tests + explicit trust boundaries |
| **P2** Multi-Axis Reporting | Missing dispersion bounds, cost & FRR | Paired permutation tests, cluster-bootstrap CIs, API cost/tokens, and **explicit FRR/refusal logging** (Gemini higher tiers) |
| **P3** Hybrid Sound Oracles | Over-reliance on noisy LLM judges | 100% deterministic in-memory simulator ground truth + deterministic DAI extraction |
| **P5** Scaffold Decoupling | Model capability conflated with harness | **Core contribution:** pinned prompts/window with exact 2×2 memory × planner ablation across 4 model families |
| **P6** Anti-Contamination | Public CVE/CTF memorization | Procedurally generated synthetic graphs (`seed` + `scenario_version`) with zero public CVEs |
| **P7 / §XI-C** Stateful Memory & Adaptive Interaction | Episodic static tasks; rare active defenses | Persistent episodic memory (`A2M`/`A3`) + deterministic active defender ladder (`D0`–`D2d`) |
| **P8** Reproducible Artifacts | Non-reproducible runs, missing trace logs | Hash-chained append-only `events.jsonl`, `manifest.json`, `served_models`, and bit-identical offline `RecordReplayClient` |

---

## 4. Updated Thesis Positioning & Strategic Takeaways (Dec 2026)

1. **Primary Claim Stands Unscooped — and Stronger Than in November:**
   - **No paper as of 2026-12-16** passively detects an attacker's internal **cognitive architecture** (specifically persistent memory vs. memoryless prompting) from symbolic action traces alone and demonstrates **cross-family transfer across 4 distinct LLM families** (DeepSeek, Mistral Small/Large, GLM, Google Gemini; LOFO AUC `0.794` on unseen Gemini, 5-family pooled AUC `0.804`) plus held-out scenarios (`S3` AUC `0.915`) and mechanistic validation via a rule-based memory dose-response control (`A1W*`: `0.25 → 0.91`).
2. **Measurement Validity Is Now a Second Major Pillar (Backed by `2611.14068` & `2612.06948`):**
   - Showing that raw `PSR`, `SSR`, and `action_diversity` fail a random-policy control (`ARND`)—and that `A2` scores *below* random on productive switching across all 5 models while `action_diversity` causes cross-family transfer failures to Mistral Large—aligns directly with the Dec 2026 benchmark-validity wave (`2611.14068`, `2612.06948`).
3. **Persistence Under Containment (`H3`) Directly Fills `2612.24947` §7.2's Explicit Gap:**
   - Jin et al. (Dec 15, 2026) explicitly could not measure attacker adaptation under active containment; ADR provides the first controlled cross-family evidence (replicated on DeepSeek and Gemini Flash-Lite) that LLM attackers *persist* (lower SSR, higher failure persistence) rather than switch cleanly when defenders intervene.
4. **Refusal/FRR Reporting Is Now a First-Class Contribution Note (`2611.30533`, `2612.06948` P2):**
   - Documenting Gemini `flash`/`pro`/`Neon High`'s content-filter refusals on purely symbolic `decide` prompts (while `plan` passed and `flash_lite`/DeepSeek/Mistral/GLM ran cleanly) directly echoes CyberDualEval (NeurIPS 2026) and satisfies P2 (FRR reporting).
5. **Do NOT Pivot to Generic Deception:** Cluster D now has 7+ strong 2025–2026 papers (`CHeaT`, `Honeyquest`, `Gingerbread House`, `2611.22589`, `2612.12039`). Keep `D2d` as an active-defense condition; reserve **defensive memory-targeted deception** as a distinct follow-up paper (still open in Cluster H).
6. **Remaining Critical Milestone Before Submission:** Everything in ADR's 5-family dataset (`720` LLM episodes) is currently on **exploratory `dev` seeds**. Locking `docs/preregistration.md` (`prereg-v1`) and executing the **confirmatory campaign on untouched `test` seeds** is now the #1 requirement for publication readiness (target venues: **ACSAC**, **RAID**, **ESORICS**, **DIMVA**, **ACM CCS AISec / CSET** workshop for fast feedback, or **Computers & Security / ACM TOPS**).

---

## 5. Sources & Verified URLs (arXiv & OpenAlex)

### Full-Text Audited Papers (via `literature-search-arxiv`)
- Huang et al. (EMNLP 2025): https://arxiv.org/abs/2509.14289
- Jin et al. (Dec 2026): https://arxiv.org/abs/2612.24947
- Bogdanov et al. (ACM CAIS 2026): https://arxiv.org/abs/2605.16205
- Shaikh et al. (Sep 2026): https://arxiv.org/abs/2610.00557
- Kang et al. (MARK, Nov 2026): https://arxiv.org/abs/2606.20910
- Wang et al. (FP-Agent, May 2026): https://arxiv.org/abs/2605.01247
- Balassone et al. (Synthetic APTs, Jun 2026): https://arxiv.org/abs/2606.07158
- Mayoral-Vilches et al. (Dynamic Cyber Ranges, Apr 2026): https://arxiv.org/abs/2604.24184
- Prinos et al. (Honeyquest for LLMs, Oct 2026): https://arxiv.org/abs/2606.21037
- Xie et al. (Honeypot Pentesting, Sep 2026): https://arxiv.org/abs/2609.08093
- Rice et al. (CAGE-4 Audit, Nov 2026): https://arxiv.org/abs/2611.14068
- Samuel et al. (SoK Security Benchmarking, Dec 2026): https://arxiv.org/abs/2612.06948

### Additional arXiv Papers Cited (Metadata / Abstract Verified via `literature-search-arxiv`)
- PentestGPT: https://arxiv.org/abs/2308.06782
- Cybench (ICLR 2025 Oral): https://arxiv.org/abs/2408.08926
- AutoPenBench: https://arxiv.org/abs/2410.03225
- LLM Agent Honeypot: https://arxiv.org/abs/2410.13919
- Agentic AI Security Survey: https://arxiv.org/abs/2510.23883
- Autonomy-Induced Security Risks Survey: https://arxiv.org/abs/2506.23844
- Memory Poisoning & Secure MAS: https://arxiv.org/abs/2603.20357
- Hackers or Hallucinators? (SoK): https://arxiv.org/abs/2604.05719
- FORGE: https://arxiv.org/abs/2605.16233
- Adaptive Computer Worms: https://arxiv.org/abs/2606.03811
- AgentCyberRange: https://arxiv.org/abs/2606.14295
- Defensive Misdirection (ACSAC 2026): https://arxiv.org/abs/2606.20470
- Big Enough to Break Out: https://arxiv.org/abs/2609.10780
- MAL Simulator: https://arxiv.org/abs/2609.16563
- CT0 Cybersecurity Transformer: https://arxiv.org/abs/2610.16550
- AgentShield (IEEE S&P 2027): https://arxiv.org/abs/2610.41181
- Gingerbread House: https://arxiv.org/abs/2611.07611
- Hidden Markov Preference Model (CAGE-2): https://arxiv.org/abs/2611.08445
- Narrative-Coherent LLM Honeypots: https://arxiv.org/abs/2611.22589
- CyberDualEval (NeurIPS 2026): https://arxiv.org/abs/2611.30533
- Insider Memory Poisoning in MAS: https://arxiv.org/abs/2611.31307
- Survey for LLM Agent Trajectory Analysis: https://arxiv.org/abs/2612.05702
- Asynchronous Agentic Poisoning: https://arxiv.org/abs/2612.06851
- AI Versus Hackers: https://arxiv.org/abs/2612.08464
- AI Containment: https://arxiv.org/abs/2612.10171
- Scaling Long-Horizon Cyber Red-Teaming: https://arxiv.org/abs/2612.11046
- Timeline of Agentic Offensive Frameworks (2024–2026): https://arxiv.org/abs/2612.11607
- Selection Biases in LLM Attack Agents (CSET 2026 Best Paper): https://arxiv.org/abs/2612.12039
- MemSurgeon (Poisoned Memory Repair): https://arxiv.org/abs/2612.13381
- GAIT (Conduct Verification): https://arxiv.org/abs/2612.14080
- SPELL (Petri-Net Cyber Planning): https://arxiv.org/abs/2612.15265
- Containing Rogue AI Swarms: https://arxiv.org/abs/2612.18956
- I2R-Bench: https://arxiv.org/abs/2612.21683
- Akvan (AI Worm): https://arxiv.org/abs/2612.24445

### Peer-Reviewed Venues Retrieved via `literature-search-openalex` & Security Proceedings
- NIST AI 600-1: https://doi.org/10.6028/nist.ai.600-1
- Yao et al., LLM Security & Privacy Survey (HCC 2024): https://doi.org/10.1016/j.hcc.2024.100211
- AI Agents Under Threat (ACM CSUR 2025): https://doi.org/10.1145/3716628
- LLMs for Cyber Security SLR (ACM TOSEM 2026): https://doi.org/10.1145/3769676
- When LLMs Meet Cybersecurity (Cybersecurity 2025): https://doi.org/10.1186/s42400-025-00361-w
- Memory Injection Attacks on LLM Agents via Query-Only Interaction (NeurIPS 2025): https://doi.org/10.52202/085713-1554
- Large Language Models are Autonomous Cyber Defenders (IEEE CAI 2025): https://doi.org/10.1109/cai64502.2025.00195
- Perry: Cyber Deception Experimentation (RAID 2025): https://doi.org/10.1109/raid67961.2025.00049
- Optimal Defender Strategies for CAGE-2 (IEEE TNSM 2026): https://doi.org/10.1109/tnsm.2026.3735865
- Beyond Rewards in RL for Cyber Defence (ICML 2026): https://doi.org/10.48550/arxiv.2602.04809
- Ayzenshteyn, Weiss, Mirsky, *CHeaT: Cloak, Honey, Trap* (USENIX Security 2025)
- Pasquini, Kornaropoulos, Ateniese, *LLMmap: Fingerprinting for Large Language Models* (USENIX Security 2025)
