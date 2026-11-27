"""Build docs/progress-report.pdf for the supervisor from the logged runs.

Usage:  python experiments/scripts/build_progress_report.py [--date "10 November 2026"]
Needs:  pip install reportlab matplotlib scikit-learn   and the local runs/ directories
        (pilot-scale, pilot-mistral, pilot-large, pilot-glm, plus `adr dai` already run on each).
Computed at build time from the runs: Tables 1-3, the cross-family matrix and code/test line counts.
Copied from docs/*.md (regenerate those first if numbers change): DETECTION, RANDOM_CONTROL constants below.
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
from reportlab.platypus import Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from adr.analytics import detect as D
from dose_response import compute as dose_compute
from pilot_report import contrast, load

ATT = ["A2", "A2M", "A2P", "A3"]
DEF = ["D0", "D1", "D2", "D2d"]
NAVY, GREY, LIGHT = "#1f3a5f", "#555555", "#eef2f7"
FAMILIES = {"DeepSeek": "pilot-scale", "Mistral Small": "pilot-mistral", "Mistral Large": "pilot-large", "GLM": "pilot-glm"}

# (AUC, CI low, CI high) from docs/detection-pilot.md, logistic regression, dev seeds, DeepSeek only
DETECTION = {"agentic vs rest": ((0.782, 0.737, 0.824), (0.759, 0.708, 0.811)),
             "agentic vs A2": ((0.845, 0.784, 0.902), (0.809, 0.749, 0.864)),
             "memory vs no memory": ((0.843, 0.794, 0.889), (0.802, 0.754, 0.849))}
# from docs/pilot-findings.md (random-policy control, 80 episodes, S1/S2 x 4 defenders, dev seeds)
RANDOM_CONTROL = [["Random policy (ARND)", "0.34", "0.49", "0.23", "0.90"],
                  ["A2 (plain LLM)", "0.51", "0.23", "0.22", "0.61"],
                  ["A2M (memory)", "0.32", "0.55", "0.49", "0.66"],
                  ["A3 (memory + planner)", "0.31", "0.57", "0.48", "0.69"]]


def chance_cells(matched):
    """Productive-switch ratio and useful-action ratio minus the random-policy control (same scenario and defender)."""
    base: dict = {}
    for r in load(ROOT / "runs" / "random-dev"):
        for m in ("productive_switch_ratio", "useful_action_ratio"):
            base.setdefault((r["sc"], r["de"], m), []).append(r[m])
    base = {k: float(np.mean(v)) for k, v in base.items()}
    out = {}
    for fam, rs in matched.items():
        for a in ATT:
            sub = [r for r in rs if r["att"] == a]
            out[(fam, a)] = tuple(float(np.mean([r[m] - base[(r["sc"], r["de"], m)] for r in sub]))
                                  for m in ("productive_switch_ratio", "useful_action_ratio"))
    return out


def count_lines(sub: str) -> int:
    return sum(len(p.read_text(encoding="utf-8", errors="ignore").splitlines()) for p in (ROOT / sub).rglob("*.py"))


def matched_design_rows():
    """Rows for the design shared by all four model families: first 5 dev seeds, S1/S2, D0/D1."""
    rows = {name: load(ROOT / "runs" / root) for name, root in FAMILIES.items()}
    seeds = sorted({r["seed"] for r in rows["Mistral Small"]})
    return {n: [r for r in rs if r["seed"] in seeds and r["de"] in ("D0", "D1") and r["sc"] in ("S1", "S2")
                and r["end"] != "agent_error"] for n, rs in rows.items()}


def cross_family():
    eps = []
    for name, root in FAMILIES.items():
        for e in D.load_episodes(ROOT / "runs" / root):
            e.model = name
            eps.append(e)
    seeds = sorted({e.seed for e in eps if e.model == "Mistral Small"})
    eps = [e for e in eps if e.seed in seeds and e.defender in ("D0", "D1") and e.scenario in ("S1", "S2")]
    names = list(FAMILIES)
    out = {}
    for task in ("memory_vs_none", "agentic_vs_A2"):
        lab = D.TASKS[task][0]
        m = np.zeros((4, 4))
        for i, tr in enumerate(names):
            for j, te in enumerate(names):
                if tr == te:
                    X, y, g = D.to_xy([e for e in eps if e.model == tr], lab, D.TRACE_FEATURES)
                    m[i, j] = D.auc_of(X, y, g)
                else:
                    m[i, j] = D.transfer_auc(eps, task, lambda e, tr=tr: e.model == tr, lambda e, te=te: e.model == te)
        lofo = [D.transfer_auc(eps, task, lambda e, te=te: e.model != te, lambda e, te=te: e.model == te) for te in names]
        off = [m[i, j] for i in range(4) for j in range(4) if i != j]
        out[task] = {"matrix": m, "lofo": lofo, "off_min": min(off), "off_med": float(np.median(off)), "off_max": max(off),
                     "n_above": sum(v > 0.5 for v in off)}
    return names, out, {n: sum(1 for e in eps if e.model == n) for n in names}


def make_figures(rows, cf, figdir: Path) -> None:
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

    names, res, _ = cf
    short = ["DeepSeek", "Mistral\nSmall", "Mistral\nLarge", "GLM"]
    fig, axes = plt.subplots(1, 2, figsize=(6.8, 3.0))
    for ax, (task, title) in zip(axes, (("memory_vs_none", "memory vs no memory"), ("agentic_vs_A2", "agentic vs plain LLM"))):
        m = res[task]["matrix"]
        ax.imshow(m, vmin=0.5, vmax=1.0, cmap="Blues")
        for i in range(4):
            for j in range(4):
                ax.text(j, i, f"{m[i, j]:.2f}", ha="center", va="center", fontsize=7.5,
                        color="white" if m[i, j] > 0.82 else "black", fontweight="bold" if i == j else "normal")
        ax.set_xticks(range(4))
        ax.set_yticks(range(4))
        ax.set_xticklabels(short, fontsize=6.5)
        ax.set_yticklabels(short, fontsize=6.5)
        ax.set_xlabel("tested on", fontsize=7.5)
        ax.set_ylabel("trained on", fontsize=7.5)
        ax.set_title(title, fontsize=8.5)
    fig.tight_layout()
    fig.savefig(figdir / "fig_crossfamily.png", dpi=200)
    plt.close(fig)


def build(date: str, out: Path | None = None) -> Path:
    rows = load(ROOT / "runs" / "pilot-scale")
    figdir = ROOT / "docs" / "figures"
    cf = cross_family()
    names, cfres, cfn = cf
    matched = matched_design_rows()
    cc = chance_cells(matched)
    dose_rows, dose_n = dose_compute(ROOT / "runs")
    make_figures(rows, cf, figdir)
    n_src, n_tests = count_lines("src"), count_lines("tests")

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

    m_mem, m_ag = cfres["memory_vs_none"], cfres["agentic_vs_A2"]
    S = []
    S.append(P("Agentic Malware vs Autonomous Defense", title))
    S.append(P("A safety-constrained cyber range for measuring adaptive malicious-agent behaviour", ParagraphStyle("sub", parent=body, fontSize=11, alignment=0, textColor=colors.HexColor(GREY))))
    S.append(Spacer(1, 4))
    S.append(P(f"<b>Progress report</b> &nbsp;|&nbsp; Akram Mehdi AMAMRA, ESI-SBA &nbsp;|&nbsp; Final-Year Engineering Project (PFE) and Master's thesis &nbsp;|&nbsp; {date}", small))
    S.append(Spacer(1, 6))

    # ------------------------------------------------------------------ 1
    S.append(P("1. Summary", h1))
    S += B([
        f"<b>Status (about 40-45% of the total work; PFE roughly 60-65%, Master's roughly 30-35%).</b> The platform is built and exercised end to end: a simulated enterprise range, typed safety gateway, seven attacker types (scripted, rule-based, a random-policy control, and four LLM variants), four defender policies with an optional solvability guard, tamper-evident logs, two LLM providers with a replay cache, and an analysis pipeline. 187 automated tests pass (approx. {n_src:,} lines of code, {n_tests:,} of tests). The confirmatory campaign, the thesis and the paper have not started.",
        "<b>Evidence so far is exploratory</b> (development seeds): 640 LLM-attacker episodes across <b>four model families</b> (DeepSeek, Mistral Small, Mistral Large, GLM) plus 240 baseline and control episodes. The plain LLM is the weakest variant in every family and memory is the dominant factor in three of the four (the effect is smallest in Mistral Small); an explicit planner helps mainly when memory is absent.",
        f"<b>Main finding for the paper: the footprint of memory is detectable from action traces alone and transfers across model families.</b> A trace-only classifier trained on one family and tested on another is above chance in all 12 cross-family cells (median AUC {m_mem['off_med']:.2f} for memory vs no memory, {m_ag['off_med']:.2f} for agentic vs plain LLM), and it transfers to a held-out scenario (S3) with AUC 0.91. It is not specific to LLMs: a detector trained only on LLM traces scores rule-based agents with identical rules more strongly as their memory span grows (0.25, 0.61, 0.76, 0.91 for windows of 3, 10, 30 results and unlimited memory).",
        "<b>Indicator validity problem found by a control.</b> A random-policy control shows that the strategy-switch and productive-switch ratios do not separate real adaptation from random switching; chance-corrected indicators are now computed (Section 4).",
        "<b>Positioning.</b> Memory and planning ablations of LLM pentest agents already exist in the literature (Section 6), so the contribution rests on behavioural measurement under active defence and on trace-only detection of agent architecture. A publication path is drafted.",
        "<b>Needed from the supervisor:</b> five decisions (Section 8). Total API spend to date is roughly 10 USD; the proposed plan fits in about 6 months with margin.",
    ])

    S.append(P("2. Project in one paragraph", h1))
    S.append(P("The project studies <i>how memory, planning and feedback-driven action selection change the observable behaviour of a malware-like agent under defensive intervention</i>. Everything runs inside an isolated symbolic simulator: every malicious effect is a state change on an in-memory graph, and no code path leads from model output to a process, file, socket or shell. The engineering deliverable (PFE) is the range; the Master's contribution is the measurement framework - a small set of <i>Dynamic Autonomy Indicators</i> (DAIs), controlled ablations of memory and planning, and a test of whether the indicators detect agentic behaviour on unseen scenarios and models."))

    # ------------------------------------------------------------------ 3
    S.append(P("3. Where we are", h1))
    S.append(P(f"Phases follow the build plan in {mono('docs/architecture.md')} (v0.0 to v1.1)."))
    S.append(tbl([
        ["Phase", "Content", "Status"],
        ["v0.0 Framing", "Proposal review and amendments (13 issues fixed), architecture spec, safety model, ethics statement", "Done; <b>faculty approval of the action catalogue pending</b>"],
        ["v0.1 Core", "Schemas, safety gateway, seeded simulator and generator (3 scenarios), hash-chained event store, scripted and rule-based attackers, DAIs, CLI", "Done"],
        ["v0.2 Defence", "Reactive (D1), adaptive (D2), adaptive-with-deception (D2d) defenders; optional solvability guard; replay timeline", "Done; replay graph view and SQLite index not built"],
        ["v0.3 LLM runtime", "2x2 memory x planner family (A2, A2M, A2P, A3), replay cache, DeepSeek and Mistral-endpoint providers, cost caps", "Done; validated live on four model families"],
        ["v0.4 Pilot", "Pilots on four families, S3, random-policy control, paired statistics, detection and cross-model detection", "<b>Done (exploratory); protocol not yet frozen</b>"],
        ["v1.0 Campaign", "Confirmatory runs on untouched seeds, held-out evaluation, final statistics", "Not started"],
        ["v1.1 Delivery", "Reproducibility package, thesis, PFE report, paper, demo", "Not started"],
    ], [2.8 * cm, 9.6 * cm, W - 12.4 * cm]))

    S.append(P("What the platform contains", h2))
    S += B([
        "<b>Simulator:</b> typed attributed graph (hosts, services, credentials, datasets, credential stores), partial observability, hidden assets, decoys, counter-based noise so matched comparisons share the same luck. Three scenarios: asset discovery (S1), protected-resource access through a two-step credential chain (S2), multi-stage collection (S3).",
        "<b>Safety:</b> deny-by-default action gateway (seven typed verbs), strict schemas, rejection of IP/URL/path/shell-like strings, per-episode action, step and cost budgets, kill switch, hash-chained logs, and an AST test that forbids process/socket/eval use anywhere except one network module restricted to allow-listed model API hosts.",
        "<b>Attackers:</b> A0 scripted, A1 rule-based adaptive, <b>ARND</b> random-policy control, <b>A1W/A1W10/A1W30</b> (the same rules with only a 3/10/30-result memory window), and the LLM family A2 (neither), A2M (memory), A2P (planner), A3 (both), all with identical prompt structure so only the memory/plan content differs.",
        "<b>Defenders:</b> D0 static, D1 reactive, D2 adaptive (score-based, reroute-aware), D2d (D2 plus decoys); an optional <b>solvability guard</b> vetoes any intervention that would make the objective unreachable (no unwinnable episodes with it on, tested on all three scenarios).",
        "<b>Analytics:</b> trace-derived DAIs, channel-derived diagnostics kept out of the classifier, paired permutation tests, bootstrap CIs, Holm correction, grouped cross-validation, label-permutation null, cross-model transfer.",
    ])

    # ------------------------------------------------------------------ 4
    S.append(P("4. Pilot results", h1))
    S.append(P("<b>Design.</b> The primary pilot is 4 LLM attackers x 4 defenders x 2 scenarios (S1, S2) x 10 development seeds = 320 episodes on " + mono("deepseek-chat") + " (temperature 0.2), with topology and noise matched across attackers. Forty-nine episodes initially failed from network errors; they were archived and re-run, so all reported episodes ended for in-simulation reasons and every log verifies. <b>These are development seeds used to choose outcomes and sample sizes; nothing below is confirmatory.</b>"))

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
    S.append(P("<b>Table 1.</b> DeepSeek: objective completed (successes / episodes). The rule-based baseline A1 completes about 98% of episodes under static defence in the same scenarios.", small))
    S.append(tbl(comp, [1.9 * cm, 1.8 * cm, 1.8 * cm] + [1.3 * cm] * 4 + [1.3 * cm, 1.3 * cm, 1.5 * cm]))
    S.append(Spacer(1, 6))
    S.append(Image(str(figdir / "fig_completion.png"), width=W * 0.92, height=W * 0.92 * 3.0 / 6.4))
    S.append(P("<b>Figure 1.</b> DeepSeek completion rate by attacker and defender (20 episodes per bar).", small))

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
    S.append(P("<b>Table 2.</b> DeepSeek matched-seed paired contrasts (exploratory; raw p-values, sign-flip permutation test; CI = bootstrap).", small))
    S.append(tbl([["Contrast", "Outcome", "n", "Mean diff", "95% CI", "p"]] + t2, [4.6 * cm, 3.6 * cm, 1.0 * cm, 1.9 * cm, 3.6 * cm, W - 14.7 * cm]))

    S.append(P("Replication on three further model families", h2))
    S.append(P("To test whether the pattern is specific to one model, the same design (first 5 dev seeds, S1 and S2, defenders D0 and D1; 20 episodes per attacker variant per family) was run on Mistral Small, Mistral Large and GLM-5-2 (the last two via the Mistral API endpoint; the hosting arrangement for GLM is still to be confirmed)."))
    t3 = [["Model family", "A2 (neither)", "A2M (memory)", "A2P (planner)", "A3 (both)"]]
    for n in names:
        row = [n]
        for a in ATT:
            rr = [r for r in matched[n] if r["att"] == a]
            row.append(f"{int(sum(r['completed'] for r in rr))}/{len(rr)} done; useful {np.mean([r['useful_action_ratio'] for r in rr]):.2f}")
        t3.append(row)
    S.append(P("<b>Table 3.</b> Completions and mean useful-action ratio by model family and attacker variant (matched design).", small))
    S.append(tbl(t3, [3.0 * cm] + [(W - 3.0 * cm) / 4] * 4))
    S += B([
        "<b>Consistent direction, varying strength:</b> in every family the plain LLM (A2) completes nothing and makes the least progress. The memory variants (A2M, A3) make the most progress in DeepSeek, Mistral Large and GLM; in Mistral Small the differences are small (A3 equals the planner-only variant at 0.23) and only A2M clearly leads. GLM is the strongest attacker, Mistral Small the weakest.",
        "<b>Cost and reliability.</b> The Mistral-endpoint runs used about 22 million input tokens in total; per-token prices for those models are still to be confirmed, so only token counts are reported. One episode ended on the wall-clock limit (Mistral Large) and is kept as a <i>timeout</i> outcome. Mistral Small produced 26 invalid actions (all rejected by the gateway); DeepSeek produced none.",
    ])

    S.append(P("What the pilots support", h2))
    S += B([
        "<b>Memory is the dominant effect</b> (Tables 1-3; weakest in Mistral Small). Without memory the model sees only its last three actions and keeps repeating work (76% of A2's DeepSeek actions repeat an earlier unproductive action, against 42% with memory). <i>Caution:</i> the memory block carries what the agent already tried, so this partly measures information availability rather than a deeper cognitive mechanism; the thesis should say so.",
        "<b>The explicit planner helps only when memory is absent.</b> Without memory it raises the useful-action ratio (A2P vs A2 on DeepSeek under D1: +0.14, p &lt; 0.001); with memory it adds nothing measurable (A3 vs A2M: -0.07, CI spans zero). The planner appears to substitute for missing memory; a memory-by-planner interaction should be tested in the confirmatory run.",
        "<b>The LLM agents are much weaker than the rule-based baseline</b> (best DeepSeek variant 40% on S1 under static defence, against about 98% for A1), consistent with H5 (more autonomy does not guarantee better performance).",
    ])
    S.append(P("What the pilots contradict or weaken", h2))
    S += B([
        "<b>H3 has the wrong sign.</b> Under defence A3's strategy-switch rate fell (D2 vs D0: -0.076, p = 0.014, n = 20) while failure persistence rose: the agents keep retrying blocked targets rather than switching. H3 should be pre-registered two-sided.",
        "<b>Failure persistence is a poor primary outcome for memory</b> (heavy-tailed, no memory effect); the useful-action ratio is better behaved and shows a large effect.",
        "<b>The belief-accuracy indicator carries no signal.</b> Target-host precision is below uniform chance for every variant (0.10-0.15 against 0.20-0.24); it will be reported as exploratory or dropped.",
        "<b>Defenders ended too many episodes</b> (41 of 320 DeepSeek episodes ended because the objective became unreachable). The solvability guard now removes this on request (Section 8, decision 2).",
        "<b>S3 is too hard</b> for these models at the current budget: 0 of 40 DeepSeek episodes completed it. It is still useful as a held-out scenario because trace indicators exist when the objective fails.",
    ])

    S.append(P("Random-policy control", h2))
    S.append(P("A control attacker that picks uniformly among the currently valid actions completes 0% of episodes, but it matches the LLM agents on two of the proposed adaptation indicators:"))
    S.append(P("<b>Table 4.</b> Mean indicators on the dev seeds (DeepSeek, 80 episodes per row).", small))
    S.append(tbl([["Attacker", "Strategy-switch rate", "Productive-switch ratio", "Useful-action ratio", "Action diversity"]] + RANDOM_CONTROL,
                 [4.4 * cm] + [(W - 4.4 * cm) / 4] * 4))
    S.append(P("The random policy's productive-switch ratio (0.49) is close to A3's (0.57) and above the plain LLM's (0.23), so this ratio and the strategy-switch rate cannot be read as evidence of adaptation without a chance correction. The multivariate detector does separate random from every LLM variant (AUC about 1.0), almost entirely through action diversity and the useful-action ratio. Consequence: use the useful-action ratio, or a chance-corrected productive-switch ratio, as the primary outcome, and keep the random control in the confirmatory design.", body))
    S.append(P("Chance-corrected indicators", h2))
    S.append(P("Subtracting what the random control achieves under the same scenario and defender gives chance-corrected values (positive = better than random). The plain LLM is <b>below random on productive switching in every family</b>, memory variants are near or above random on DeepSeek and GLM but not on Mistral Small, and the useful-action ratio is clearly positive for memory variants on DeepSeek and GLM. Action diversity corrected is negative for every LLM variant, so diversity must not be read as adaptation."))
    t5 = [["Model family", "A2 (neither)", "A2M (memory)", "A2P (planner)", "A3 (both)"]]
    for n in names:
        t5.append([n] + [f"{cc[(n, a)][0]:+.2f} / {cc[(n, a)][1]:+.2f}" for a in ATT])
    S.append(KeepTogether([P("<b>Table 5.</b> Chance-corrected productive-switch ratio / chance-corrected useful-action ratio (matched design; corrected = value minus the random-policy mean).", small),
                           tbl(t5, [3.0 * cm] + [(W - 3.0 * cm) / 4] * 4)]))

    # ------------------------------------------------------------------ 5
    S.append(P("5. Detection study (hypothesis H4, exploratory)", h1))
    S.append(P("A logistic-regression classifier receives only <b>trace-derived</b> indicators (strategy-switch rate, failure persistence, action diversity, productive-switch ratio, useful-action ratio, recovery latency, intervention sensitivity); indicators that exist only for architectures with memory or a planner, and environment-coupled counts such as episode length, are excluded by construction, which removes the circularity in the original H4. Evaluation uses grouped cross-validation by (scenario, seed) so a topology never appears in both training and test data, with a label-permutation null for significance."))
    S.append(P("Within one model (DeepSeek, 480 episodes including baselines)", h2))
    S.append(Image(str(figdir / "fig_auc.png"), width=W * 0.92, height=W * 0.92 * 2.9 / 6.4))
    S.append(P("<b>Figure 2.</b> Cross-validated AUC with cluster-bootstrap 95% CIs. All three tasks have permutation p = 0.005 (the minimum for 200 permutations).", small))
    S += B([
        "<b>Not just competence:</b> removing the success-side useful-action ratio lowers AUC by only about 0.04. <b>Not a length or defender artefact:</b> episode length or intervention count alone give AUC approx. 0.5.",
        "<b>Generalises across defenders and scenarios:</b> training on some defenders and testing on others, or on one scenario and testing on the other, gives AUC 0.75-0.93. <b>Held-out scenario:</b> trained on S1 and S2, tested on S3 (never seen, and never completed), AUC 0.91 [0.86, 0.99] for memory vs no memory (5 seeds only).",
    ])
    S.append(P("Across model families", h2))
    S.append(P("The detector is trained on the traces of one model family and tested on another (matched design, 80 episodes per family; diagonal = within-family cross-validation)."))
    S.append(Image(str(figdir / "fig_crossfamily.png"), width=W * 0.97, height=W * 0.97 * 3.0 / 6.8))
    S.append(P("<b>Figure 3.</b> Cross-family transfer AUC. Left: memory vs no memory; right: agentic variants vs the plain LLM A2.", small))
    S += B([
        f"<b>All 12 cross-family cells are above chance</b> for both tasks. Memory vs no memory: median {m_mem['off_med']:.2f}, range {m_mem['off_min']:.2f}-{m_mem['off_max']:.2f}. Agentic vs plain LLM: median {m_ag['off_med']:.2f}, range {m_ag['off_min']:.2f}-{m_ag['off_max']:.2f}. Training on three families and testing on the fourth gives {min(m_mem['lofo']):.2f}-{max(m_mem['lofo']):.2f} (memory) and {min(m_ag['lofo']):.2f}-{max(m_ag['lofo']):.2f} (agentic).",
        "<b>The weak spot is Mistral Large:</b> detectors trained on DeepSeek or GLM transfer to it poorly for the memory task (0.60 and 0.66). A diagnosis shows two indicators behave differently in this model: with memory it switches strategy far less (standardised effect -2.4 against about -1 elsewhere) but does not broaden its action mix as the other families do, so a detector that leans on action diversity mis-scores it (hypothesis, not yet tested).",
        "<b>Caveats:</b> development seeds only; 5 seeds and about 80 episodes per family; no confidence intervals on the cross-family cells yet; Large and GLM were run under D0 and D1 only; the \"agentic\" label as proposed includes the planner-only A2P, which behaves like A2, so the memory-based label is better supported and should be fixed before the confirmatory run.",
    ])

    S.append(P("Is the footprint specific to LLMs? A dose-response control", h2))
    S.append(P(f"Rule-based attackers with identical rules but different memory spans were scored by a detector trained <b>only on the {dose_n} LLM episodes</b> (label: has persistent memory). 80 episodes per row, S1/S2, four defenders, dev seeds."))
    t6 = [["Attacker", "Memory span", "Completed", "Useful-action ratio", "P(memory), all DAIs", "P(memory), autonomy-only"]]
    for att, span, comp, use, p1, p2 in dose_rows:
        t6.append([att, span, f"{comp:.2f}", f"{use:.2f}", f"{p1:.2f}", f"{p2:.2f}"])
    S.append(KeepTogether([P("<b>Table 6.</b> Detector score rises with memory span in non-LLM agents.", small),
                           tbl(t6, [1.8 * cm, 3.2 * cm, 2.0 * cm, 3.0 * cm, 3.5 * cm, W - 13.5 * cm])]))
    S.append(P("The score rises monotonically with the memory span, with and without the success-side indicator, which supports an architectural rather than LLM-specific footprint. Caveat: memory also makes the agent more competent, so memory and competence are partly confounded. (A first version of this control with only a 3-result window was degenerate, 0 of 80 completions, and its perfect AUC is not quoted.)", body))

    # ------------------------------------------------------------------ 6
    S.append(P("6. Literature status and positioning", h1))
    S.append(P("A structured sweep of arXiv (about 20 keyword queries, abstracts read; Google Scholar, proceedings and full texts not yet covered) mapped six clusters of related work (details: " + mono("docs/novelty-and-publication-plan.md") + ").", left))
    S.append(tbl([
        ["Cluster", "Representative work (arXiv id)", "What it measures", "Relation to this project"],
        ["Offensive benchmarks", "Cybench 2408.08926; AutoPenBench 2410.03225; AgentCyberRange 2606.14295", "task success", "not a capability benchmark"],
        ["Architecture ablations of cyber agents", "<b>Huang et al. EMNLP 2025 2509.14289</b>; SoK 2604.05719; 2605.16205; 2610.00557", "performance and cost", "<b>closest prior art</b>: our 2x2 ablation is not novel by itself"],
        ["Defended ranges", "Dynamic Cyber Ranges 2604.24184; MAL Simulator 2609.16563; BlueSTAR 2609.11852", "attacker success under defence; RL training", "defender side; none ablates LLM architecture"],
        ["Deception vs AI attackers", "Honeyquest for LLMs 2606.21037; honeypot-aware pentest 2609.08093; 2611.07611", "trap susceptibility (single-turn or web tasks)", "our decoy defender; multi-step, architecture-dependent effects unexplored"],
        ["Detecting AI agents", "LLM Agent Honeypot 2410.13919; FP-Agent 2605.01247; AgentShield 2610.41181", "that an agent is present (network, browser, timing)", "ours detects <i>which components</i> from action traces"],
        ["AI-driven malware threats", "Adaptive computer worms 2606.03811; Synthetic APTs 2606.07158; CLOSEDQUORUM", "demonstrations", "motivation; no systematic autonomy measurement"],
    ], [3.0 * cm, 5.6 * cm, 3.6 * cm, W - 12.2 * cm]))
    S.append(P("<b>Gap and contribution.</b> None of the abstracts read does all of: (i) measure behavioural adaptation rather than task success, (ii) identify which cognitive component an unseen attacker uses from its action trace alone, with transfer across defenders, scenarios and model families, (iii) in a controlled, matched-seed, safety-gated setting with a random-policy control. The proposed paper: <i>detecting the cognitive architecture of malicious LLM agents from action traces under active defence</i>, with chance-corrected indicators and an open trace dataset. Novelty is moderate, not breakthrough; it depends on the cross-family result holding on confirmatory seeds. Of the 13 references in the proposal, [7] and [8] were verified, [10] partly; the rest are still to be checked.", body))

    # ------------------------------------------------------------------ 7
    S.append(P("7. Limitations and threats to validity", h1))
    S += B([
        "<b>Few model families, small samples.</b> Four families, but the cross-family matrix rests on 5 seeds and about 80 episodes per family; Large and GLM were run under two defenders only. All estimates are provisional and on development seeds.",
        "<b>Model provenance and drift.</b> The DeepSeek pilots used the alias <i>deepseek-chat</i>, which is currently served by <i>deepseek-flash</i>; what it pointed to when the pilots ran cannot be verified (every later run records the model the provider reports). Every response is cached so runs can be replayed (the cache will be archived with the final package); the Mistral-endpoint runs use dated identifiers. GLM is served through the Mistral endpoint and its hosting must be confirmed before it is described in a paper. Per-token prices for the Mistral-endpoint models are not yet confirmed.",
        "<b>Symbolic simulator.</b> Results describe behaviour inside an abstract range, not real malware; external and ecological validity are limited by design and will be stated as such.",
        "<b>Construct validity of the indicators</b> is the central scientific risk; the random control has already invalidated two proposed indicators as measures of adaptation. The \"memory\" effect partly reflects information availability.",
        "<b>Power.</b> Effects of standardised size 0.5-1.2 (memory, detection) need roughly 6-32 independent units; planner and defence effects on completion (0.1-0.5) need 30-250 and may stay underpowered.",
    ])

    # ------------------------------------------------------------------ 8
    S.append(P("8. Decisions requested from the supervisor", h1))
    S.append(tbl([
        ["#", "Decision", "Options / recommendation"],
        ["1", "Positioning and venue: given the prior art, which contribution to claim and where to submit.", "Recommended: trace-only detection of agent architecture under active defence, with the random-control-validated indicators and an open artefact; workshop first, then a main-track extension (verify call-for-papers dates)."],
        ["2", "Defender design: the solvability guard is implemented but off by default.", "Recommended: guard on for the confirmatory run (keeps post-intervention behaviour observable); report the unguarded variant as a sensitivity analysis."],
        ["3", "Faculty approval of the action catalogue and scenario templates (required by the ethics gate).", "Review " + mono("docs/ethics-and-safety.md") + "; the catalogue hash is recorded."],
        ["4", "Freeze of the pre-registration.", "Adopt: useful-action ratio (or chance-corrected productive-switch ratio) as primary outcome, two-sided defence test, memory-based \"agentic\" label, belief probe exploratory, random control kept, AUC on untouched seeds."],
        ["5", "Model scope and S3 difficulty for the confirmatory run.", "Four families are available; confirm prices and GLM hosting, choose the families and seeds that fit the budget; decide whether to raise the S3 budget or keep S3 as a hard held-out scenario."],
    ], [0.7 * cm, 6.6 * cm, W - 7.3 * cm]))

    # ------------------------------------------------------------------ 9
    S.append(P("9. What remains and proposed plan (about 6 months)", h1))
    S.append(P("Dates are a proposal to be adjusted once the official schedule is confirmed."))
    S.append(tbl([
        ["Period", "Work", "Exit criterion"],
        ["Nov - Dec 2026", "Supervisor decisions; read the key papers in full; confirm model prices and GLM hosting; test the Mistral Large hypothesis; faculty approval; start drafting methods and related work", "Positioning agreed; related-work notes written; catalogue approved"],
        ["Dec 2026 - Jan 2027", "Freeze pre-registration (tag in repository); seed split frozen; replay graph view, SQLite index, one-command reproduce script", "Protocol frozen and tagged"],
        ["Jan - Feb 2027", "Confirmatory campaign on untouched validation/test seeds: all attackers x defenders x S1-S3 x 3-4 model families (cost to be re-estimated with confirmed prices; pilots indicate tens of dollars); held-out scenario and cross-family evaluation", "Confirmatory dataset complete, all logs verified"],
        ["Feb - Mar 2027", "Final statistics (Holm-corrected), cross-family transfer with confidence intervals, validity analysis; paper draft", "All research questions answered with effect sizes and CIs"],
        ["Mar - Apr 2027", "Thesis and PFE report; paper submission; artefact package; demo and slides", "Full drafts to supervisor"],
        ["May 2027", "Buffer, corrections, defence preparation, release of the reproducibility package", "Submission-ready"],
    ], [3.0 * cm, 9.4 * cm, W - 12.4 * cm]))
    S.append(P("Protected from cuts if time runs short: baselines and random control, memory/planner ablations, cross-family and held-out evaluation, safety tests. First to cut: LLM defender (stretch), S3 weight, dashboard polish.", small))

    S.append(P("10. Reproducibility", h1))
    S.append(Paragraph("Repository: " + mono("github.com/DzKriMo/PFE") + ". Build specification: " + mono("docs/architecture.md") + "; findings: " + mono("docs/pilot-findings.md") + "; positioning: " + mono("docs/novelty-and-publication-plan.md") + ". Tables are regenerated by " + mono("pilot_report.py") + ", " + mono("detection_report.py") + ", " + mono("crossmodel_report.py") + " from the logged runs, and this PDF by " + mono("build_progress_report.py") + ". Every run has a manifest (scenario, seed, model, prompt and schema hashes) and a hash-chained event log; failed attempts are archived, never deleted. The model-response cache (which lets any run be replayed without calling an API) is kept locally and will be shipped with the final reproducibility package; raw run logs are not yet published in the repository.", left))

    out = out or ROOT / "docs" / "progress-report.pdf"
    doc = SimpleDocTemplate(str(out), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.5 * cm, bottomMargin=1.7 * cm,
                            title="Progress report - Agentic Malware vs Autonomous Defense", author="Akram Mehdi AMAMRA")
    doc.build(S, onFirstPage=footer, onLaterPages=footer)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default="27 November 2026")
    ap.add_argument("--out", type=Path, default=None, help="output PDF (default docs/progress-report.pdf)")
    args = ap.parse_args()
    print("built", build(args.date, args.out))
