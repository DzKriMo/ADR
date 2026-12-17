# References - verification log

Every reference must be resolved by hand before submission (architecture §19, decision 7).
`Resolved` = opened the URL, confirmed title/authors/date match the proposal's claim.

| # | Reference (as cited in the proposal) | URL | Resolved? | Date checked | Notes |
|---|---|---|---|---|---|
| 1 | Miller et al., Automated Adversary Emulation (MITRE, 2018) | mitre.org/news-insights/publication/automated-adversary-emulation-case-planning-and-acting-unknowns | **yes** | 2026-12-17 | Verified MITRE 2018 technical report (Miller, Alford, Applebaum, Foster, Little, Strom); integrated planning+acting under partial observability |
| 2 | MITRE CALDERA (now Apache Caldera) | caldera.apache.org / github.com/apache/caldera | **yes** | 2026-12-17 | Verified; original MITRE CALDERA project transitioned to Apache Software Foundation (`caldera.apache.org`, docs at `caldera.readthedocs.io`) |
| 3 | Microsoft CyberBattleSim | github.com/microsoft/CyberBattleSim | **yes** | 2026-12-17 | Verified Microsoft Research open-source graph-based RL cyber range (`microsoft.com/en-us/research/project/cyberbattlesim/`) |
| 4 | Deng et al., PentestGPT (USENIX Security 2024) | arxiv.org/abs/2308.06782 | **yes** | 2026-12-17 | Verified published proceedings: 33rd USENIX Security Symposium, 2024, pp. 847–864 (Deng et al.) |
| 5 | Zhang et al., Cybench (ICLR 2025 Oral) | arxiv.org/abs/2408.08926 | **yes** | 2026-12-17 | Verified published proceedings: ICLR 2025, pp. 25094–25243 (Zhang et al.) |
| 6 | Gioacchini et al., AutoPenBench | arxiv.org/abs/2410.03225 | **yes** | 2026-12-16 | Verified via arXiv metadata (`2410.03225`) |
| 7 | Liu et al., AgentCyberRange, arXiv:2606.14295 | arxiv.org/abs/2606.14295 | **yes** | 2026-11-09 | arXiv v2 (12/16 Jun 2026); title, authors and claims match the proposal |
| 8 | Mayoral-Vilches et al., Dynamic Cyber Ranges, arXiv:2604.24184 | arxiv.org/abs/2604.24184 | **yes** | 2026-11-09 | arXiv v1 (27 Apr 2026); full-text audited 2026-12-16; LLM defender agents reduce attacker success to 0–55% |
| 9 | Google TIG, AI Threat Tracker (PROMPTFLUX / PROMPTSTEAL) | cloud.google.com/blog/topics/threat-intelligence/threat-actor-usage-of-ai-tools/ | **yes** | 2026-12-16 | Verified GTIG PROMPTFLUX/PROMPTSTEAL; PROMPTLOCK tracked by ESET |
| 10 | Cisco Talos, The Closed Quorum | blog.talosintelligence.com/the-closed-quorum-inside-the-first-reported-autonomous-ai-c2-implant/ | **yes** | 2026-12-16 | Verified (22 Sep 2026, Ryan Fetterman): Go Windows implant querying DeepSeek, Qwen, Mistral & Google Gemini via structured JSON schemas |
| 11 | NIST AI 600-1 | doi.org/10.6028/nist.ai.600-1 | **yes** | 2026-12-16 | Verified via OpenAlex/DOI (`10.6028/nist.ai.600-1`) |
| 12 | MITRE ATT&CK | attack.mitre.org | **yes** | 2026-12-17 | HTTP 200 verified (`MITRE ATT&CK®`) |
| 13 | ACM Artifact Review and Badging v1.1 | acm.org/publications/policies/artifact-review-and-badging-current | **yes** | 2026-12-17 | Verified official ACM policy URL (`acm.org/publications/policies/artifact-review-and-badging-current`) |

## Candidate additions found on 2026-11-09 (arXiv keyword search only; abstracts skimmed, NOT read in full)
Read each before citing; check overlap with this project's novelty claim.

| arXiv id | Title | Why it matters |
|---|---|---|
| 2609.16563 | The MAL Simulator: Cyber Operations Simulation based on Attack & Defense Graphs | closest to the ADR simulator (attack/defence graphs): compare |
| 2609.11852 | BlueSTAR: Tiered Agentic Architecture for Autonomous Cyber Defense | autonomous blue-team agents (D2 comparison / stretch) |
| 2610.00590 | Towards Hierarchical Cyber Defense with LLMs: From Planning to Execution | LLM defender planning |
| 2606.07158 | Synthetic APTs: the Collapse of TTP-Based Attribution | behavioural fingerprinting of AI-driven adversaries: relevant to DAI detection (same group as [8]) |
| 2602.02595 | To Defend Against Cyber Attacks, We Must Teach AI Agents to Hack | position paper |

Update 2026-11-09 (later): the memory/planning niche was re-searched with looser keywords and **prior art exists**: Huang et al., EMNLP 2025, arXiv:2509.14289 ablates Global Context Memory and Adaptive Planning for LLM pentest agents; Peng et al. arXiv:2604.05719 is an SoK covering agent plan/memory. See `docs/related-work.md` for positioning. Search limits: arXiv only, abstracts only. CybORG/CAGE challenges, ACM/IEEE/USENIX venues and Google Scholar were not searched.


### Prior art found while re-searching the memory/planning niche

| arXiv id | Paper | Relevance |
|---|---|---|
| 2509.14289 | Huang et al., Evaluating Key Functional Properties of LLM Architectures in Penetration Testing (EMNLP 2025) | **closest prior art**: memory/planning augmentations of LLM pentest agents |
| 2604.05719 | Peng et al., Hackers or Hallucinators? SoK of LLM auto-pentest | taxonomy incl. agent memory/plan |

### Added 2026-11-10 (novelty sweep; abstracts only, see docs/novelty-and-publication-plan.md)
| arXiv id | Paper | Cluster |
|---|---|---|
| 2606.21037 | Honeyquest for LLMs: Rethinking Cyber Deception for AI Attackers | deception vs AI attackers |
| 2609.08093 | LLM-Based Penetration Testing in the Presence of Honeypots | deception |
| 2611.07611 | A Gingerbread House for LLM Agents (source-planned honeypots, shadow routing) | deception |
| 2606.20470 | Analyzing Defensive Misdirection Against Model-Guided Automated Attacks (ACSAC 2026) | deception |
| 2410.13919 | LLM Agent Honeypot: Monitoring AI Hacking Agents in the Wild | detecting AI agents |
| 2605.01247 | FP-Agent: Fingerprinting AI Browsing Agents | detecting AI agents |
| 2606.20910 | Whose Agent Are You? Fingerprinting and Attribution of Autonomous Web Agents | detecting AI agents |
| 2610.41181 | AgentShield: Fortifying Web Applications Against AI Agents (IEEE S&P 2027) | detecting AI agents |
| 2606.03811 | AI Agents Enable Adaptive Computer Worms | AI-driven malware |
| 2605.16205 | Context, Reasoning, and Hierarchy: Compound LLM Agent Design in an Adversarial POMDP | architecture ablation |
| 2610.00557 | No One Architecture Fits All: Hierarchical Red Team Agents Across Environments | architecture comparison |
| 2605.16233 | FORGE: Self-Evolving Agent Memory With No Weight Updates | agent memory |
| 2410.20911 | Hacking Back the AI-Hacker: Prompt Injection as a Defense Against LLM-driven Cyberattacks | defence vs AI attackers |
| 2410.15396 | The Best Defense is a Good Offense: Countering LLM-Powered Cyberattacks | defence vs AI attackers |

### Added 2026-12-16 (Full-Text Audit & Nov-Dec 2026 Sweep — see `docs/state-of-the-art-2026.md`)
* **12 full-text audited papers:** `2509.14289` (Huang et al., EMNLP'25), `2612.24947` (Jin et al., Dec'26), `2605.16205` (Bogdanov et al., ACM CAIS'26 — note: LLM is Blue Defender), `2610.00557` (Shaikh et al., Sep'26), `2606.20910` (MARK, Nov'26), `2605.01247` (FP-Agent, May'26), `2606.07158` (Synthetic APTs, Jun'26), `2604.24184` (Dynamic Cyber Ranges, Apr'26), `2606.21037` (Honeyquest, Oct'26), `2609.08093` (Honeypot Pentesting, Sep'26), `2611.14068` (CAGE-4 Audit, Nov'26), `2612.06948` (SoK Security Benchmarking, Dec'26).
* **Proposal references verified (2026-12-16):** `[4]` PentestGPT (`2308.06782`), `[5]` Cybench (`2408.08926`, ICLR'25 Oral), `[6]` AutoPenBench (`2410.03225`), `[9]` GTIG PROMPTFLUX/PROMPTSTEAL (PROMPTLOCK tracked by ESET), `[10]` Cisco Talos CLOSEDQUORUM (Go implant querying DeepSeek, Qwen, Mistral & Google Gemini via structured JSON schemas), `[11]` NIST AI 600-1 (`doi:10.6028/nist.ai.600-1`).
* **Key new 2025-2026 additions:** `CHeaT` (USENIX Security '25), `LLMmap` (USENIX Security '25), `Perry` (RAID '25), `2611.22589` (Narrative-Coherent Honeypots, Nov'26), `2611.30533` (CyberDualEval, NeurIPS '26), `2611.08445` (HMM Adversary Prediction on CAGE-2, Nov'26), `2612.11607` (Agentic Offensive Frameworks Timeline 2024-2026), `2612.12039` (Selection Biases as Deception Surfaces, CSET '26 Best Paper), `2612.13381` (MemSurgeon), `2612.14080` (GAIT), `2612.15265` (SPELL), `2612.18956` (Containing Rogue AI Swarms), `2612.24445` (Akvan AI Worm).
