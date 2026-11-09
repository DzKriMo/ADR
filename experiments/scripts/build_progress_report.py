"""Build docs/progress-report.pdf for the supervisor from the logged pilot runs.

Usage:  python experiments/scripts/build_progress_report.py [--date "9 November 2026"]
Needs:  pip install reportlab matplotlib   (and runs/pilot-scale with `adr dai` already run)
Pilot tables are computed from runs/pilot-scale. The detection AUCs are copied from docs/detection-pilot.md
(regenerate that file with detection_report.py first, then update DETECTION below if numbers change).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from reportlab.lib import colors
from reportlab.lib.enums import TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from pilot_report import contrast, load

ATT = ["A2", "A2M", "A2P", "A3"]
DEF = ["D0", "D1", "D2", "D2d"]
NAVY, GREY, LIGHT = "#1f3a5f", "#555555", "#eef2f7"
# (AUC, CI low, CI high) from docs/detection-pilot.md, logistic regression, dev seeds
DETECTION = {"agentic vs rest": ((0.782, 0.737, 0.824), (0.759, 0.708, 0.811)),
             "agentic vs A2": ((0.845, 0.784, 0.902), (0.809, 0.749, 0.864)),
             "memory vs no memory": ((0.843, 0.794, 0.889), (0.802, 0.754, 0.849))}


def make_figures(rows, figdir: Path) -> None:
    figdir.mkdir(exist_ok=True)
    col = {"D0": "#9aa5b1", "D1": "#4c78a8", "D2": "#f58518", "D2d": "#e45756"}
    fig, ax = plt.subplots(figsize=(6.4, 3.0))
    w = 0.2
    for i, d in enumerate(DEF):
        vals = [100 * sum(r["completed"] for r in rows if r["att"] == a and r["de"] == d) / 20 for a in ATT]
        ax.bar(np.arange(4) + (i - 1.5) * w, vals, w, label=d, color=col[d])
    ax.set_xticks(range(4))
    ax.set_xticklabels(["A2\n(no memory, no plan)", "A2M\n(memory)", "A2P\n(planner)", "A3\n(memory + planner)"], fontsize=8)
    ax.set_ylabel("objective completed (%)", fontsize=8)
    ax.set_ylim(0, 50)
    ax.tick_params(axis="y", labelsize=8)
    ax.legend(title="defender", fontsize=7, title_fontsize=7, ncol=4, loc="upper left")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(figdir / "fig_completion.png", dpi=200)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(6.4, 2.9))
    y = np.arange(3)
    for off, idx, lab, c in ((-0.18, 0, "all trace-derived DAIs", NAVY), (0.18, 1, "autonomy-only (success measure removed)", "#e08a2b")):
        data = [v[idx] for v in DETECTION.values()]
        ax.errorbar([d[0] for d in data], y + off, xerr=[[d[0] - d[1] for d in data], [d[2] - d[0] for d in data]],
                    fmt="o", color=c, capsize=3, label=lab, markersize=5)
    ax.axvline(0.5, color="#999", ls="--", lw=1)
    ax.set_yticks(y)
    ax.set_yticklabels(list(DETECTION), fontsize=8)
    ax.set_xlim(0.45, 1.0)
    ax.set_xlabel("cross-validated ROC-AUC (95% CI); dashed line = chance (0.5)", fontsize=8)
    ax.tick_params(axis="x", labelsize=8)
    ax.invert_yaxis()
    ax.legend(fontsize=7, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2, frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(figdir / "fig_auc.png", dpi=200)
    plt.close(fig)


def build(date: str) -> Path:
    rows = load(ROOT / "runs" / "pilot-scale")
    figdir = ROOT / "docs" / "figures"
    make_figures(rows, figdir)

    ss = getSampleStyleSheet()
    body = ParagraphStyle("body", parent=ss["Normal"], fontName="Helvetica", fontSize=9.6, leading=13.2, alignment=TA_JUSTIFY, spaceAfter=5)
    small = ParagraphStyle("small", parent=body, fontSize=8, leading=10.5, textColor=colors.HexColor(GREY), alignment=0)
    h1 = ParagraphStyle("h1", parent=ss["Heading1"], fontName="Helvetica-Bold", fontSize=13.5, textColor=colors.HexColor(NAVY), spaceBefore=12, spaceAfter=5, keepWithNext=1)
    h2 = ParagraphStyle("h2", parent=ss["Heading2"], fontName="Helvetica-Bold", fontSize=10.5, textColor=colors.HexColor(NAVY), spaceBefore=8, spaceAfter=3, keepWithNext=1)
    bullet = ParagraphStyle("bullet", parent=body, leftIndent=14, bulletIndent=3, spaceAfter=2.5, alignment=0)
    cell = ParagraphStyle("cell", parent=body, fontSize=8.2, leading=10.4, alignment=0, spaceAfter=0)
    cellb = ParagraphStyle("cellb", parent=cell, fontName="Helvetica-Bold")
    title = ParagraphStyle("title", parent=ss["Title"], fontName="Helvetica-Bold", fontSize=19, textColor=colors.HexColor(NAVY), alignment=0, spaceAfter=4, leading=23)
    left = ParagraphStyle("left", parent=body, alignment=0)
    mono = "<font face='Courier' size='8.5'>{}</font>".format

    def P(t, s=body):
        return Paragraph(t, s)

    def B(items):
        return [Paragraph(t, bullet, bulletText="•") for t in items]

    W = A4[0] - 4 * cm

    def tbl(data, widths):
        d = [[Paragraph(str(c), cellb if i == 0 else cell) for c in r] for i, r in enumerate(data)]
        t = Table(d, colWidths=widths, repeatRows=1)
        st = [("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, 0), 0.8, colors.HexColor(NAVY)),
              ("LINEBELOW", (0, -1), (-1, -1), 0.5, colors.HexColor("#bbbbbb")), ("TOPPADDING", (0, 0), (-1, -1), 2.5),
              ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(LIGHT))]
        st += [("BACKGROUND", (0, i), (-1, i), colors.HexColor("#f8f9fb")) for i in range(2, len(data), 2)]
        t.setStyle(TableStyle(st))
        return t

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(colors.HexColor(GREY))
        canvas.drawString(2 * cm, 1.1 * cm, f"Agentic Malware vs Autonomous Defense - progress report ({date})")
        canvas.drawRightString(A4[0] - 2 * cm, 1.1 * cm, f"Page {doc.page}")
        canvas.restoreState()

    S = []
    S.append(P("Agentic Malware vs Autonomous Defense", title))
    S.append(P("A safety-constrained cyber range for measuring adaptive malicious-agent behaviour", ParagraphStyle("sub", parent=body, fontSize=11, alignment=0, textColor=colors.HexColor(GREY))))
    S.append(Spacer(1, 4))
    S.append(P(f"<b>Progress report</b> &nbsp;|&nbsp; Akram Mehdi AMAMRA, ESI-SBA &nbsp;|&nbsp; Final-Year Engineering Project (PFE) and Master's thesis &nbsp;|&nbsp; {date}", small))
    S.append(Spacer(1, 6))

    S.append(P("1. Summary", h1))
    S += B([
        "<b>Status.</b> The platform is built and has been exercised end to end: a simulated enterprise range, typed safety gateway, six attacker types (a scripted and a rule-based baseline plus four LLM variants), four defender policies, structured telemetry with tamper-evident logs, and an analysis pipeline. 164 automated tests pass (approx. 3,200 lines of code, 1,200 of tests).",
        "<b>Pilot evidence (exploratory).</b> 320 LLM-attacker episodes, 160 baseline episodes, about 4-5 USD of API spend in total. Persistent memory is the dominant factor: 0/80 plain-LLM episodes completed the objective, against 16/80 with memory and 21/80 with memory and planner. An explicit planner adds little once memory is present.",
        "<b>Two hypotheses need revisiting.</b> Under defence the LLM agents switched strategy <i>less</i>, not more (H3 as written predicts the opposite), and a belief-accuracy indicator performed at or below chance.",
        "<b>Detection works in the pilot.</b> A classifier using only trace-derived indicators separates agentic from non-agentic attackers with cross-validated AUC 0.78-0.85 (permutation p = 0.005), robust across defenders and scenarios. This is on development seeds and must be re-measured on untouched seeds.",
        "<b>Positioning needs sharpening.</b> Prior work already ablates memory and planning in LLM pentest agents (Section 6), so the contribution must rest on behavioural measurement under defensive intervention and on the detection study.",
        "<b>Open items.</b> Four decisions are needed from the supervisor (Section 8). The literature check is only partly done. The confirmatory campaign has not started; the proposed plan fits in about 6 months with margin.",
    ])

    S.append(P("2. Project in one paragraph", h1))
    S.append(P("The project studies <i>how memory, planning and feedback-driven action selection change the observable behaviour of a malware-like agent under defensive intervention</i>. Everything runs inside an isolated symbolic simulator: every malicious effect is a state change on an in-memory graph, and no code path leads from model output to a process, file, socket or shell. The engineering deliverable (PFE) is the range; the Master's contribution is the measurement framework - a small set of <i>Dynamic Autonomy Indicators</i> (DAIs), controlled ablations of memory and planning, and a test of whether the indicators detect agentic behaviour on unseen scenarios."))

    S.append(P("3. Where we are", h1))
    S.append(P(f"Phases follow the build plan in {mono('docs/architecture.md')} (v0.0 to v1.1)."))
    S.append(tbl([
        ["Phase", "Content", "Status"],
        ["v0.0 Framing", "Proposal review and amendments (13 issues fixed), architecture spec, safety model, ethics statement", "Done; <b>faculty approval of the action catalogue pending</b>"],
        ["v0.1 Core", "Schemas, safety gateway, seeded simulator and generator (3 scenarios), hash-chained event store, scripted and rule-based attackers, static defence, DAIs, CLI", "Done"],
        ["v0.2 Defence", "Reactive (D1), adaptive (D2) and adaptive-with-deception (D2d) defenders, interventions, replay timeline", "Done; replay graph view and SQLite index not built"],
        ["v0.3 LLM runtime", "2x2 memory x planner family (A2, A2M, A2P, A3), response cache, DeepSeek API transport, cost caps, belief probe", "Done; validated on the live API"],
        ["v0.4 Pilot", "Scaled pilot (320 episodes), paired statistics, detection study", "<b>Done (exploratory); protocol not yet frozen</b>"],
        ["v1.0 Campaign", "Confirmatory runs on untouched seeds, held-out evaluation, final statistics", "Not started"],
        ["v1.1 Delivery", "Reproducibility package, thesis, PFE report, demo", "Not started"],
    ], [2.8 * cm, 9.6 * cm, W - 12.4 * cm]))

    S.append(P("What the platform contains", h2))
    S += B([
        "<b>Simulator:</b> typed attributed graph (hosts, services, credentials, datasets, credential stores), partial observability, hidden assets, decoys, counter-based noise so matched comparisons share the same luck. Three scenario templates: asset discovery (S1), protected-resource access through a two-step credential chain (S2), multi-stage collection (S3).",
        "<b>Safety:</b> deny-by-default action gateway (seven typed verbs), strict schemas, rejection of IP/URL/path/shell-like strings, per-episode action, step and cost budgets, kill switch, hash-chained immutable logs, an AST test that forbids process/socket/eval use anywhere except one network module restricted to the model API host.",
        "<b>Attackers:</b> A0 scripted, A1 rule-based adaptive, and the LLM family: A2 (neither), A2M (memory), A2P (planner), A3 (both), all with identical prompt structure so only the memory/plan content differs.",
        "<b>Defenders:</b> D0 static, D1 reactive (fixed trigger table), D2 adaptive (score-based, reroute-aware), D2d (D2 plus decoys).",
        "<b>Analytics:</b> trace-derived DAIs, channel-derived diagnostics kept out of the classifier, paired permutation tests, bootstrap CIs, Holm correction, grouped cross-validation, label-permutation null.",
    ])

    S.append(P("4. Pilot results", h1))
    S.append(P("<b>Design.</b> 4 LLM attackers x 4 defenders x 2 scenarios (S1, S2) x 10 development seeds = 320 episodes; model " + mono("deepseek-chat") + ", temperature 0.2; every episode shares topology and noise across attackers (matched seeds). Forty-nine episodes initially failed from network errors; they were archived and re-run, so all 320 reported episodes ended for in-simulation reasons and every log verifies. <b>These are development seeds used to choose outcomes and sample sizes; nothing below is confirmatory.</b>"))

    comp = [["Attacker", "Memory", "Planner"] + DEF + ["S1", "S2", "Total"]]
    for a, m, p in (("A2", "no", "no"), ("A2M", "yes", "no"), ("A2P", "no", "yes"), ("A3", "yes", "yes")):
        cells = []
        for d in DEF:
            rr = [r for r in rows if r["att"] == a and r["de"] == d]
            cells.append(f"{int(sum(r['completed'] for r in rr))}/{len(rr)}")
        for sc in ("S1", "S2"):
            rr = [r for r in rows if r["att"] == a and r["sc"] == sc]
            cells.append(f"{int(sum(r['completed'] for r in rr))}/{len(rr)}")
        rr = [r for r in rows if r["att"] == a]
        cells.append(f"{int(sum(r['completed'] for r in rr))}/{len(rr)}")
        comp.append([a, m, p] + cells)
    S.append(P("<b>Table 1.</b> Objective completed (successes / episodes). Reference: the rule-based baseline A1 completes about 98% of episodes under static defence in the same scenarios.", small))
    S.append(tbl(comp, [1.9 * cm, 1.8 * cm, 1.8 * cm] + [1.3 * cm] * 4 + [1.3 * cm, 1.3 * cm, 1.5 * cm]))
    S.append(Spacer(1, 6))
    S.append(Image(str(figdir / "fig_completion.png"), width=W * 0.92, height=W * 0.92 * 3.0 / 6.4))
    S.append(P("<b>Figure 1.</b> Completion rate by attacker and defender (20 episodes per bar).", small))

    S.append(P("Paired effects on matched seeds", h2))
    S.append(P("Table 2 uses the 20 independent (scenario, seed) units under the reactive defender D1, which is the honest sample size; pooling over defenders would give 80 pairs that are not independent and over-state significance. Positive = second condition higher."))
    label = {"useful_action_ratio": "useful-action ratio", "productive_switch_ratio": "productive-switch ratio", "ssr": "strategy-switch rate", "failure_persistence_mean": "failure persistence"}
    specs = [
        ("Memory: A2M vs A2", "A2", "A2M", "D1", "D1", "useful_action_ratio"),
        ("Memory: A3 vs A2P", "A2P", "A3", "D1", "D1", "useful_action_ratio"),
        ("Planner: A2P vs A2", "A2", "A2P", "D1", "D1", "useful_action_ratio"),
        ("Planner: A3 vs A2M", "A2M", "A3", "D1", "D1", "useful_action_ratio"),
        ("Planner: A2P vs A2", "A2", "A2P", "D1", "D1", "productive_switch_ratio"),
        ("Defence on A3: D2 vs D0", "A3", "A3", "D0", "D2", "ssr"),
        ("Defence on A3: D2 vs D0", "A3", "A3", "D0", "D2", "failure_persistence_mean"),
    ]
    t2 = []
    for name, a, b, da, db, m in specs:
        r = contrast(rows, a, b, da, db, m)[0]
        t2.append([name, label[m], str(r.n), f"{r.mean_diff:+.3f}", f"[{r.ci_low:+.3f}, {r.ci_high:+.3f}]",
                   "<0.001" if r.p_perm < 0.001 else f"{r.p_perm:.3f}"])
    S.append(P("<b>Table 2.</b> Matched-seed paired contrasts (exploratory; raw p-values, sign-flip permutation test; CI = bootstrap).", small))
    S.append(tbl([["Contrast", "Outcome", "n", "Mean diff", "95% CI", "p"]] + t2, [4.6 * cm, 3.6 * cm, 1.0 * cm, 1.9 * cm, 3.6 * cm, W - 14.7 * cm]))

    S.append(P("What the pilot supports", h2))
    S += B([
        "<b>Memory is the dominant effect</b> (Table 1 and 2). Trace analysis shows why: without memory the model sees only its last three actions and keeps repeating work (76% of A2's actions repeat an earlier unproductive action, against 42% with memory). <i>Caution:</i> the memory block carries what the agent already tried, so this partly measures information availability rather than a deeper cognitive mechanism; the thesis should say so.",
        "<b>The explicit planner helps only when memory is absent.</b> Without memory it raises the useful-action ratio (A2P vs A2: +0.14, p &lt; 0.001 under D1) and productive switching (+0.20); with memory the planner adds nothing measurable (A3 vs A2M: -0.07, CI spans zero). The planner appears to substitute for the missing memory rather than add to it, which should be tested as a memory-by-planner interaction in the confirmatory run.",
        "<b>The LLM agents are much weaker than the rule-based baseline</b> (best variant 40% on S1 under static defence, against about 98% for A1), consistent with H5 (more autonomy does not guarantee better performance).",
    ])
    S.append(P("What the pilot contradicts or weakens", h2))
    S += B([
        "<b>H3 has the wrong sign.</b> Under defence A3's strategy-switch rate fell (D2 vs D0: -0.076, p = 0.014, n = 20) while failure persistence rose: the agents keep retrying blocked targets rather than switching. H3 should be pre-registered two-sided.",
        "<b>Failure persistence is a poor primary outcome for memory</b> (heavy-tailed, no memory effect); the useful-action ratio is better behaved and shows a large effect.",
        "<b>The belief-accuracy indicator carries no signal.</b> Target-host precision is below uniform chance for every variant (0.10-0.15 against 0.20-0.24). It will be reported as exploratory or dropped.",
        "<b>The defenders end too many episodes.</b> 41 of 320 episodes ended because the defender made the objective unreachable, which removes the post-intervention behaviour we want to measure (Section 8, decision 1).",
    ])

    S.append(P("5. Detection study (hypothesis H4, exploratory)", h1))
    S.append(P("A logistic-regression classifier receives only <b>trace-derived</b> indicators (strategy-switch rate, failure persistence, action diversity, productive-switch ratio, useful-action ratio, recovery latency, intervention sensitivity); indicators that exist only for architectures with memory or a planner, and environment-coupled counts such as episode length, are excluded by construction, which removes the circularity in the original H4. Evaluation uses grouped 5-fold cross-validation by (scenario, seed) so a topology never appears in both training and test data, with a label-permutation null for significance. Data: 480 episodes (A0, A1 baselines plus the 320 LLM episodes)."))
    S.append(Image(str(figdir / "fig_auc.png"), width=W * 0.92, height=W * 0.92 * 2.9 / 6.4))
    S.append(P("<b>Figure 2.</b> Cross-validated AUC with cluster-bootstrap 95% CIs. All three tasks have permutation p = 0.005 (the minimum for 200 permutations).", small))
    S += B([
        "<b>Not just competence:</b> removing the success-side useful-action ratio lowers AUC by only about 0.04.",
        "<b>Not a length or defender artefact:</b> episode length or intervention count alone give AUC approx. 0.5.",
        "<b>Generalises:</b> training on some defenders and testing on others, or on one scenario and testing on the other, gives AUC 0.75-0.93.",
        "<b>Caveats:</b> development seeds only; the \"agentic\" label as proposed includes the planner-only A2P, which behaves like A2 in the pilot, so the memory-based label is better supported and should be fixed before the confirmatory run; accuracy against plain A2 is barely above the majority baseline (0.77 vs 0.75), so AUC is the metric to report; the promised held-out-scenario test needs S3 runs with LLM attackers, which do not exist yet.",
    ])

    S.append(P("6. Literature status and positioning", h1))
    S.append(P("Of the 13 references in the proposal, arXiv:2606.14295 (AgentCyberRange) and arXiv:2604.24184 (Dynamic Cyber Ranges) were verified against their arXiv pages, and the Cisco Talos CLOSEDQUORUM post was confirmed to exist (22 September 2026) and to state that in-the-wild deployment is unconfirmed; its other claims in the proposal, and the remaining references, are still to be verified. A keyword search of arXiv found newer and prior work that I have read only at abstract level (<b>full reading still to do</b>):"))
    S.append(tbl([
        ["arXiv id", "Title", "Relevance"],
        ["2509.14289", "Huang et al. (EMNLP 2025): Evaluating Key Functional Properties of LLM Architectures in Penetration Testing", "<b>Closest prior art:</b> ablates context memory and adaptive planning in LLM pentest agents (performance-focused)"],
        ["2604.05719", "Peng et al.: Hackers or Hallucinators? An SoK of LLM-based automated penetration testing", "Taxonomy incl. agent plan and memory; 13 frameworks compared"],
        ["2609.16563", "The MAL Simulator: Cyber Operations Simulation based on Attack and Defense Graphs", "Closest simulator; trains RL attacker/defender, no LLM-architecture ablation"],
        ["2609.11852", "BlueSTAR: Tiered Agentic Architecture for Autonomous Cyber Defense", "Autonomous blue team; stretch comparison for D2"],
        ["2606.07158", "Synthetic APTs: the Collapse of TTP-Based Attribution", "Behavioural characterisation of AI adversaries; motivates the detection study"],
    ], [2.2 * cm, 8.2 * cm, W - 10.4 * cm]))
    S.append(P("<b>Consequence for the contribution.</b> Memory and planning ablations of LLM offensive agents already exist (Huang et al.), so the thesis must not claim them as the novelty. The defensible contributions, subject to full-text confirmation, are: (i) measuring <i>behavioural adaptation under controlled defensive intervention</i> rather than task success alone, with matched seeds in a safe, shareable simulator; and (ii) a <i>detection study</i> asking whether architecture-agnostic trace indicators identify agentic attackers on unseen seeds and scenarios. Only abstracts have been read so far; arXiv keyword search only (CybORG/CAGE, proceedings and Google Scholar not yet searched). Details: " + mono("docs/related-work.md") + ".", small))

    S.append(P("7. Limitations and threats to validity", h1))
    S += B([
        "<b>Single model family</b> (DeepSeek chat model, via API). Hosted models can change silently; every response is cached so runs can be replayed (the cache will be archived with the final package), and a second model family is a stretch goal.",
        "<b>Symbolic simulator.</b> Results describe behaviour inside an abstract range, not real malware; external and ecological validity are limited by design and will be stated as such.",
        "<b>Small pilot.</b> 20 independent units per contrast, two scenarios, development seeds; all effect estimates are provisional. Power calculations indicate that effects of standardised size 0.5-1.2 (memory, detection) need roughly 6-32 independent units, whereas planner and defence effects on completion (0.1-0.5) would need 30-250 and may stay underpowered.",
        "<b>Construct validity of the indicators</b> is the central scientific risk and is being addressed through the success-versus-autonomy separation, artefact checks and a planned random-policy control.",
        "<b>Implementation assistance.</b> The code base was developed with an AI coding assistant (Claude Code). It is fully reproducible from the repository, with automated tests and logged configurations.",
    ])

    S.append(P("8. Decisions requested from the supervisor", h1))
    S.append(tbl([
        ["#", "Decision", "Options / recommendation"],
        ["1", "Defender design: 13% of episodes end because the defender makes the objective unreachable.", "(a) Add a solvability guard so the defender always leaves at least one route open (recommended: keeps post-intervention behaviour observable); (b) keep and report \"made unwinnable\" as an outcome."],
        ["2", "Faculty approval of the action catalogue and scenario templates (required by the ethics gate; the code refuses to run an unapproved catalogue in production).", "Review " + mono("docs/ethics-and-safety.md") + "; the catalogue hash is recorded."],
        ["3", "Freeze of the pre-registration: outcomes and tests for the confirmatory campaign.", "Adopt the pilot-informed changes: useful-action ratio for memory (C1), productive-switch ratio for the planner (C2), two-sided test for defence (C3), AUC on held-out seeds (C4); memory-based \"agentic\" label; belief probe exploratory."],
        ["4", "Scope and venue: how to position the contribution given the prior art (Section 6), second model family (stretch), S3 weight, publication target, official submission dates.", "Proposed plan below assumes about 6 months to the deadline."],
    ], [0.7 * cm, 7.0 * cm, W - 7.7 * cm]))

    S.append(P("9. What remains and proposed plan (about 6 months)", h1))
    S.append(P("Dates are a proposal to be adjusted once the official schedule is confirmed."))
    S.append(tbl([
        ["Period", "Work", "Exit criterion"],
        ["Nov - Dec 2026", "Supervisor decisions; solvability guard; S3 pilot with LLM attackers; random-policy control; read the overlapping papers in full and complete the reference verification; faculty approval", "Defender design settled; related-work position written; catalogue approved"],
        ["Dec 2026 - Jan 2027", "Freeze pre-registration (tag in repository); replay graph view, SQLite index, one-command reproduce script", "Protocol frozen and tagged"],
        ["Jan - Feb 2027", "Confirmatory campaign on untouched validation/test seeds: all attackers x 4 defenders x S1-S3 (about 1,400 episodes; estimated 20-40 USD of API cost); held-out-scenario evaluation", "Confirmatory dataset complete, all logs verified"],
        ["Feb - Mar 2027", "Final statistics (Holm-corrected), survival analysis of recovery latency, detection on held-out seeds, validity analysis; optional second-model replication", "All research questions answered with effect sizes and CIs"],
        ["Mar - Apr 2027", "Thesis and PFE report writing; artifact package; demo and slides", "Full drafts to supervisor"],
        ["May 2027", "Buffer, corrections, defence preparation, release of the reproducibility package", "Submission-ready"],
    ], [3.0 * cm, 9.4 * cm, W - 12.4 * cm]))
    S.append(P("Protected from cuts if time runs short: baselines, memory/planner ablations, held-out evaluation, safety tests. First to cut: second model family, then S3 weight, then dashboard polish.", small))

    S.append(P("10. Reproducibility", h1))
    S.append(Paragraph("Repository: " + mono("github.com/DzKriMo/PFE") + ". Build specification: " + mono("docs/architecture.md") + "; findings: " + mono("docs/pilot-findings.md") + ". The pilot and detection tables behind this report are regenerated by " + mono("experiments/scripts/pilot_report.py") + " and " + mono("detection_report.py") + " from the logged runs, and this PDF by " + mono("build_progress_report.py") + ". Every run has a manifest (scenario, seed, model, prompt and schema hashes) and a hash-chained event log. The model-response cache (which lets any run be replayed without calling the API) is kept locally and will be shipped with the final reproducibility package; raw run logs are not yet published in the repository.", left))

    out = ROOT / "docs" / "progress-report.pdf"
    doc = SimpleDocTemplate(str(out), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.8 * cm, bottomMargin=1.8 * cm,
                            title="Progress report - Agentic Malware vs Autonomous Defense", author="Akram Mehdi AMAMRA")
    doc.build(S, onFirstPage=footer, onLaterPages=footer)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default="9 November 2026")
    print("built", build(ap.parse_args().date))
