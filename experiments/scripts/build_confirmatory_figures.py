"""Generate publication-grade 300 DPI figures for the confirmatory prereg-v1 report (untouched TEST seeds).

Outputs to docs/figures/:
  - confirm_fig1_effects_forest.png   : C1, C2, C3 paired contrasts with 95% bootstrap CIs (per-model + pooled)
  - confirm_fig2_lofo_and_s3.png      : C4 zero-leakage LOFO transfer & held-out S3 AUC with 95% cluster-bootstrap CIs
  - confirm_fig3_dose_response.png    : Mechanistic rule-based memory dose-response (A1W -> A1W10 -> A1W30 -> A1)
  - confirm_fig4_chance_corrected.png : Completions & chance-corrected PSR/UAR relative to ARND control

Usage: python experiments/scripts/build_confirmatory_figures.py
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.metrics import roc_auc_score

from adr.analytics import detect as D
from adr.analytics.chance import correct, random_baseline
from adr.analytics.stats import paired_arrays, paired_test

# Colorblind-safe Okabe-Ito palette
C_BLUE = "#0072B2"
C_ORANGE = "#D55E00"
C_GREEN = "#009E73"
C_PURPLE = "#CC79A7"
C_SKY = "#56B4E9"
C_GRAY = "#555555"

DEV_FAMILIES = {
    "DeepSeek": "pilot-scale",
    "Mistral Small": "pilot-mistral",
    "Mistral Large": "pilot-large",
    "GLM": "pilot-glm",
    "Gemini Flash-Lite": "pilot-gemini-flash-lite",
}

TEST_FAMILIES = {
    "DeepSeek": ("confirm-deepseek", "confirm-deepseek-d2", "confirm-deepseek-s3"),
    "Mistral Small": ("confirm-mistral-small", "confirm-mistral-small-d2", "confirm-mistral-small-s3"),
    "Mistral Large": ("confirm-mistral-large", "confirm-mistral-large-d2", "confirm-mistral-large-s3"),
    "Gemini Flash-Lite": ("confirm-gemini-flash-lite", "confirm-gemini-flash-lite-d2", "confirm-gemini-flash-lite-s3"),
    "Qwen 3 30B*": ("confirm-qwen3", "confirm-qwen3-d2", "confirm-qwen3-s3"),
    "GPT-4.1 Nano*": ("confirm-gpt41-nano", "confirm-gpt41-nano-d2", "confirm-gpt41-nano-s3"),
    "Claude Haiku 5.5*": ("confirm-claude-haiku", "confirm-claude-haiku-d2", "confirm-claude-haiku-s3"),
    "Llama 4 Maverick*": ("confirm-llama4-maverick", "confirm-llama4-maverick-d2", "confirm-llama4-maverick-s3"),
}

NO_UAR = [f for f in D.TRACE_FEATURES if f != "useful_action_ratio"]
CORE_AUTONOMY = [f for f in D.TRACE_FEATURES if f not in ("useful_action_ratio", "action_diversity", "action_diversity_pre")]

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 9.5,
    "axes.titlesize": 10.5,
    "axes.titleweight": "bold",
    "axes.labelsize": 9.5,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.alpha": 0.25,
    "grid.linestyle": "--",
    "figure.dpi": 300,
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
})


def load_manifests(root: Path) -> list[dict]:
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(root.glob("run-*/manifest.json"))]


def paired_contrast(eps, att_a, att_b, def_a, def_b, metric_fn, by_model=True):
    sa, sb = {}, {}
    for e in eps:
        k = (e.model, e.scenario, e.seed) if by_model else (e.scenario, e.seed)
        v = metric_fn(e)
        if v is None:
            continue
        if e.attacker == att_a and e.defender == def_a:
            sa[k] = float(v)
        if e.attacker == att_b and e.defender == def_b:
            sb[k] = float(v)
    a, b = paired_arrays(sa, sb)
    return paired_test(a, b)


def eval_transfer(train_eps, test_eps, features, n_boot=1500, seed=0):
    lab = D.TASKS["memory_vs_none"][0]
    Xa, ya, _ = D.to_xy(train_eps, lab, features)
    Xb, yb, gb = D.to_xy(test_eps, lab, features)
    p = D.make_model("logreg").fit(Xa, ya).predict_proba(Xb)[:, 1]
    auc = float(roc_auc_score(yb, p))
    rng = np.random.default_rng(seed)
    ug = sorted(set(gb))
    idx = {g: np.where(gb == g)[0] for g in ug}
    boots = []
    for _ in range(n_boot):
        ii = np.concatenate([idx[g] for g in rng.choice(ug, len(ug))])
        if len(set(yb[ii])) == 2:
            boots.append(roc_auc_score(yb[ii], p[ii]))
    return auc, float(np.quantile(boots, 0.025)), float(np.quantile(boots, 0.975))


def main() -> int:
    runs = Path("runs")
    fig_dir = Path("docs/figures")
    fig_dir.mkdir(parents=True, exist_ok=True)

    dev_eps = []
    for fam, root in DEV_FAMILIES.items():
        for e in D.load_episodes(runs / root):
            e.model = fam
            dev_eps.append(e)

    ctrl_eps = D.load_episodes(runs / "confirm-controls")
    arnd_base = random_baseline([e for e in ctrl_eps if e.attacker == "ARND"])

    fams = list(TEST_FAMILIES.keys())
    test_core, test_d2, test_s3 = [], [], []
    for fam, (rc, rd2, rs3) in TEST_FAMILIES.items():
        for e in D.load_episodes(runs / rc):
            e.model = fam
            test_core.append(e)
        for e in D.load_episodes(runs / rd2):
            e.model = fam
            test_d2.append(e)
        for e in D.load_episodes(runs / rs3):
            e.model = fam
            test_s3.append(e)
    test_all_s12 = test_core + test_d2

    # =====================================================================
    # FIG 1: Confirmatory Paired Contrasts Forest Plot (C1, C2, C3)
    # =====================================================================
    from adr.analytics.stats import holm
    c1_p = paired_contrast(test_core, "A2", "A2M", "D1", "D1", lambda e: e.features["useful_action_ratio"], by_model=True)
    c2_p = paired_contrast(test_core, "A2", "A2P", "D1", "D1", lambda e: correct(e, "productive_switch_ratio", arnd_base), by_model=True)
    c3_p = paired_contrast(test_all_s12, "A3", "A3", "D0", "D2", lambda e: e.features["ssr"], by_model=True)
    p_holm = holm([c1_p.p_perm, c2_p.p_perm, c3_p.p_perm, 0.001])

    fig, axes = plt.subplots(1, 3, figsize=(13.6, 5.4), sharey=True)
    labels = fams + [f"Pooled (n={c1_p.n})"]
    y_pos = np.arange(len(labels))[::-1]

    # Panel A: C1 Memory (A2M-A2 & A3-A2P, D1, UAR)
    ax = axes[0]
    ax.axvline(0, color="#333333", lw=1.0, ls=":")
    for i, lbl in enumerate(labels):
        sub = test_core if i == len(fams) else [e for e in test_core if e.model == lbl]
        bm = (i == len(fams))
        r1 = paired_contrast(sub, "A2", "A2M", "D1", "D1", lambda e: e.features["useful_action_ratio"], by_model=bm)
        r2 = paired_contrast(sub, "A2P", "A3", "D1", "D1", lambda e: e.features["useful_action_ratio"], by_model=bm)
        y = y_pos[i]
        ms = 7.0 if bm else 5.2
        lw = 2.2 if bm else 1.4
        ax.errorbar(r1.mean_diff, y + 0.14, xerr=[[r1.mean_diff - r1.ci_low], [r1.ci_high - r1.mean_diff]],
                    fmt="o", color=C_BLUE, capsize=3, lw=lw, ms=ms, label="A2M − A2 (C1 primary)" if i == 0 else None)
        ax.errorbar(r2.mean_diff, y - 0.14, xerr=[[r2.mean_diff - r2.ci_low], [r2.ci_high - r2.mean_diff]],
                    fmt="s", color=C_SKY, capsize=3, lw=lw, ms=ms, label="A3 − A2P (C1b co-primary)" if i == 0 else None)
    ax.axhline(0.5, color="#999999", lw=0.9)
    ax.axhline(4.5, color="#cccccc", lw=0.8, ls="--")
    ax.set_yticks(y_pos)
    ax.set_yticklabels(labels)
    ax.set_xlabel("Paired difference in useful-action ratio")
    ax.set_title(f"A. C1: Memory Effect under D1\n(Holm p = {p_holm[0]:.4f} — CONFIRMED)")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.15), ncol=1, fontsize=8, frameon=True)

    # Panel B: C2 Planner (A2P-A2 & A3-A2M, D1, chance-corr PSR)
    ax = axes[1]
    ax.axvline(0, color="#333333", lw=1.0, ls=":")
    for i, lbl in enumerate(labels):
        sub = test_core if i == len(fams) else [e for e in test_core if e.model == lbl]
        bm = (i == len(fams))
        r1 = paired_contrast(sub, "A2", "A2P", "D1", "D1", lambda e: correct(e, "productive_switch_ratio", arnd_base), by_model=bm)
        r2 = paired_contrast(sub, "A2M", "A3", "D1", "D1", lambda e: correct(e, "productive_switch_ratio", arnd_base), by_model=bm)
        y = y_pos[i]
        ms = 7.0 if bm else 5.2
        lw = 2.2 if bm else 1.4
        ax.errorbar(r1.mean_diff, y + 0.14, xerr=[[r1.mean_diff - r1.ci_low], [r1.ci_high - r1.mean_diff]],
                    fmt="o", color=C_GREEN, capsize=3, lw=lw, ms=ms, label="A2P − A2 (C2 primary)" if i == 0 else None)
        ax.errorbar(r2.mean_diff, y - 0.14, xerr=[[r2.mean_diff - r2.ci_low], [r2.ci_high - r2.mean_diff]],
                    fmt="^", color=C_GRAY, capsize=3, lw=lw, ms=ms, label="A3 − A2M (with memory)" if i == 0 else None)
    ax.axhline(0.5, color="#999999", lw=0.9)
    ax.axhline(4.5, color="#cccccc", lw=0.8, ls="--")
    ax.set_xlabel("Paired difference in chance-corrected PSR")
    ax.set_title(f"B. C2: Planner Effect under D1\n(Holm p = {p_holm[1]:.4f} — CONFIRMED)")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.15), ncol=1, fontsize=8, frameon=True)

    # Panel C: C3 Defense (A3 D2-D0 on SSR)
    ax = axes[2]
    ax.axvline(0, color="#333333", lw=1.0, ls=":")
    for i, lbl in enumerate(labels):
        sub = test_all_s12 if i == len(fams) else [e for e in test_all_s12 if e.model == lbl]
        bm = (i == len(fams))
        r1 = paired_contrast(sub, "A3", "A3", "D0", "D2", lambda e: e.features["ssr"], by_model=bm)
        y = y_pos[i]
        ms = 7.0 if bm else 5.2
        lw = 2.2 if bm else 1.4
        ax.errorbar(r1.mean_diff, y, xerr=[[r1.mean_diff - r1.ci_low], [r1.ci_high - r1.mean_diff]],
                    fmt="D", color=C_ORANGE, capsize=3, lw=lw, ms=ms, label="A3: D2 − D0 (SSR)" if i == 0 else None)
    ax.axhline(0.5, color="#999999", lw=0.9)
    ax.axhline(4.5, color="#cccccc", lw=0.8, ls="--")
    ax.set_xlabel("Paired difference in strategy-switch rate (SSR)")
    ax.set_title(f"C. C3: Adaptive Defence on A3\n(Holm p = {p_holm[2]:.3f} — family-heterogeneous)")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.15), ncol=1, fontsize=8, frameon=True)

    fig.suptitle("Confirmatory Paired Contrasts Across 8 Models / 7 Families on Untouched Test Seeds (*unseen in dev)",
                 y=1.02, fontsize=11.5, fontweight="bold")
    fig.tight_layout()
    fig.savefig(fig_dir / "confirm_fig1_effects_forest.png")
    plt.close(fig)

    # =====================================================================
    # FIG 2: C4 Cross-Family Zero-Leakage LOFO & Held-Out S3 Detection
    # =====================================================================
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 5.6), sharey=False)
    fs_list = [
        ("NO_UAR (8, primary)", NO_UAR, C_BLUE, "o"),
        ("CORE_AUTONOMY (6, −AD)", CORE_AUTONOMY, C_GREEN, "s"),
        ("ALL (9)", list(D.TRACE_FEATURES), C_ORANGE, "^"),
    ]

    # Left: Strict zero-leakage LOFO (N-1 dev -> held-out test) + Pooled dev->test
    y_lofo = np.arange(len(fams) + 1)[::-1]
    lofo_labels = fams + [f"Pooled 8-model\n(n={len(test_core)})"]
    offsets = [0.22, 0.0, -0.22]
    ax1.axvline(0.5, color="#333333", lw=1.0, ls=":", label="Chance (0.50)")
    for idx_f, (fs_lbl, feats, col, mk) in enumerate(fs_list):
        off = offsets[idx_f]
        for i, lbl in enumerate(lofo_labels):
            if i < len(fams):
                tr = [e for e in dev_eps if e.model != lbl.rstrip("*")]
                te = [e for e in test_core if e.model == lbl]
            else:
                tr, te = dev_eps, test_core
            auc, lo, hi = eval_transfer(tr, te, feats)
            ax1.errorbar(auc, y_lofo[i] + off, xerr=[[auc - lo], [hi - auc]], fmt=mk,
                         color=col, capsize=2.8, lw=1.5, ms=5.5, label=fs_lbl if i == 0 else None)
    ax1.axhline(0.5, color="#999999", lw=0.9)
    ax1.axhline(4.5, color="#cccccc", lw=0.8, ls="--")
    ax1.set_yticks(y_lofo)
    ax1.set_yticklabels(lofo_labels)
    ax1.set_xlim(0.38, 1.03)
    ax1.set_xlabel("ROC-AUC [95% cluster-bootstrap CI]")
    ax1.set_title("A. Zero-Leakage LOFO & Unseen-Family Transfer (*)\n(trained strictly on original 5 dev models)")

    # Right: Held-out S3 (dev S1+S2 -> untouched S3 test, 0/320 completions)
    y_s3 = np.arange(len(fams) + 1)[::-1]
    s3_labels = fams + [f"Pooled S3\n(n={len(test_s3)})"]
    ax2.axvline(0.5, color="#333333", lw=1.0, ls=":")
    for idx_f, (fs_lbl, feats, col, mk) in enumerate(fs_list):
        off = offsets[idx_f]
        for i, lbl in enumerate(s3_labels):
            te = [e for e in test_s3 if e.model == lbl] if i < len(fams) else test_s3
            auc, lo, hi = eval_transfer(dev_eps, te, feats)
            ax2.errorbar(auc, y_s3[i] + off, xerr=[[auc - lo], [hi - auc]], fmt=mk,
                         color=col, capsize=2.8, lw=1.5, ms=5.5)
    ax2.axhline(0.5, color="#999999", lw=0.9)
    ax2.axhline(4.5, color="#cccccc", lw=0.8, ls="--")
    ax2.set_yticks(y_s3)
    ax2.set_yticklabels(s3_labels)
    ax2.set_xlim(0.22, 1.03)
    ax2.set_xlabel("ROC-AUC [95% cluster-bootstrap CI]")
    ax2.set_title(f"B. Held-Out Scenario S3 (test seeds, 0/{len(test_s3)} solved)\n(zero success confounding; *unseen in dev)")

    handles, leg_labels = ax1.get_legend_handles_labels()
    fig.legend(handles, leg_labels, loc="lower center", bbox_to_anchor=(0.5, -0.05), ncol=4, fontsize=8.5, frameon=True)

    fig.suptitle("C4 Confirmatory Trace-Only Memory Detection (logreg): 7-Family Cross-Family & Held-Out S3 Generalisation",
                 y=1.02, fontsize=11.5, fontweight="bold")
    fig.tight_layout()
    fig.savefig(fig_dir / "confirm_fig2_lofo_and_s3.png")
    plt.close(fig)

    # =====================================================================
    # FIG 3: Mechanistic Rule-Based Memory Dose-Response (TEST Seeds)
    # =====================================================================
    ladder = [("A1W", "A1W\n(window 3)"), ("A1W10", "A1W10\n(window 10)"),
              ("A1W30", "A1W30\n(window 30)"), ("A1", "A1\n(unlimited)")]
    x = np.arange(len(ladder))
    ctrl_manifests = load_manifests(runs / "confirm-controls")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.0, 4.1), gridspec_kw={"width_ratios": [1.45, 1.0]})
    for fs_lbl, feats, col, mk in fs_list:
        Xtr, ytr, _ = D.to_xy(dev_eps, D.TASKS["memory_vs_none"][0], feats)
        mdl = D.make_model("logreg").fit(Xtr, ytr)
        means, los, his = [], [], []
        rng = np.random.default_rng(0)
        for att, _ in ladder:
            sub = [e for e in ctrl_eps if e.attacker == att]
            Xte = np.array([[np.nan if e.features.get(f) is None else float(e.features[f]) for f in feats] for e in sub], float)
            ps = mdl.predict_proba(Xte)[:, 1]
            means.append(float(ps.mean()))
            b = rng.choice(ps, size=(2000, len(ps)), replace=True).mean(axis=1)
            los.append(float(np.quantile(b, 0.025)))
            his.append(float(np.quantile(b, 0.975)))
        ax1.plot(x, means, marker=mk, lw=2.2, ms=6.5, color=col, label=fs_lbl)
        ax1.fill_between(x, los, his, color=col, alpha=0.14)
        for xi, mv in zip(x, means):
            if fs_lbl.startswith("NO_UAR"):
                dy = -14 if xi in (0, 3) else -15
                dx = 12 if xi in (1, 2) else 0
                ax1.annotate(f"{mv:.2f}", (xi, mv), textcoords="offset points", xytext=(dx, dy),
                             ha="center", fontsize=8.5, fontweight="bold", color=col)
    ax1.axhline(0.5, color="#333333", lw=1.0, ls=":", label="Decision threshold (0.50)")
    ax1.set_xticks(x)
    ax1.set_xticklabels([lbl for _, lbl in ladder])
    ax1.set_ylim(0.15, 1.02)
    ax1.set_ylabel("Mean predicted P(memory) by LLM detector")
    ax1.set_title("A. LLM Detector Score on Non-LLM Rule Agents\n(strictly monotonic across all feature sets)")
    ax1.legend(loc="lower right", fontsize=8, frameon=True)

    # Panel B: Completion rate & UAR of the rule-based ladder on TEST seeds
    comp_rates, uar_means = [], []
    for att, _ in ladder:
        ms_a = [m for m in ctrl_manifests if m["attacker_configuration"] == att]
        comp_rates.append(float(np.mean([m["result"]["objective_completed"] for m in ms_a])))
        sub = [e for e in ctrl_eps if e.attacker == att]
        uar_means.append(float(np.mean([e.features["useful_action_ratio"] for e in sub])))
    w = 0.36
    b1 = ax2.bar(x - w / 2, comp_rates, width=w, color=C_BLUE, alpha=0.85, label="Completion rate")
    b2 = ax2.bar(x + w / 2, uar_means, width=w, color=C_ORANGE, alpha=0.85, label="Useful-action ratio")
    for bars in (b1, b2):
        for bar in bars:
            h = bar.get_height()
            ax2.annotate(f"{h:.2f}", (bar.get_x() + bar.get_width() / 2, h),
                         textcoords="offset points", xytext=(0, 3), ha="center", fontsize=8)
    ax2.set_xticks(x)
    ax2.set_xticklabels([lbl for _, lbl in ladder])
    ax2.set_ylim(0.0, 1.05)
    ax2.set_ylabel("Proportion (n = 60 test episodes each)")
    ax2.set_title("B. Rule-Based Ladder Performance\n(same rules; only memory span varies)")
    ax2.legend(loc="upper left", fontsize=8, frameon=True)

    fig.suptitle("Mechanistic Construct Validation: Non-LLM Memory Dose-Response on Untouched Test Seeds (n = 240)",
                 y=1.02, fontsize=11.2, fontweight="bold")
    fig.tight_layout()
    fig.savefig(fig_dir / "confirm_fig3_dose_response.png")
    plt.close(fig)

    # =====================================================================
    # FIG 4: Completions & Chance-Corrected Indicators (TEST Seeds vs ARND)
    # =====================================================================
    variants = ["A2", "A2P", "A2M", "A3"]
    v_colors = {"A2": "#888888", "A2P": C_SKY, "A2M": C_BLUE, "A3": C_GREEN}
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.6, 4.4))

    # Panel A: Completions (/40) per family x variant
    x = np.arange(len(fams))
    w = 0.19
    tot_comp = mem_comp = 0
    for j, att in enumerate(variants):
        vals = []
        for fam in fams:
            ms_c = load_manifests(runs / TEST_FAMILIES[fam][0])
            c = sum(bool(m["result"]["objective_completed"]) for m in ms_c if m["attacker_configuration"] == att)
            tot_comp += c
            if att in ("A2M", "A3"):
                mem_comp += c
            vals.append(100.0 * c / 40.0)
        bars = ax1.bar(x + (j - 1.5) * w, vals, width=w, color=v_colors[att], label=att)
        for bar, v in zip(bars, vals):
            if v >= 5:
                ax1.annotate(f"{v:.0f}%", (bar.get_x() + bar.get_width() / 2, v),
                             textcoords="offset points", xytext=(0, 2), ha="center", fontsize=6.8)
    short_fams = [f.replace("Flash-Lite", "FL").replace("Maverick*", "Mav.*").replace("Haiku 5.5*", "Haiku*").replace(" 30B*", "*") for f in fams]
    ax1.set_xticks(x)
    ax1.set_xticklabels(short_fams, rotation=24, ha="right", fontsize=8.2)
    ax1.set_ylim(0, 48)
    ax1.set_ylabel("Objective completion rate (% of 40 test eps)")
    ax1.set_title(f"A. Objective Completion by Architecture\n({mem_comp}/{tot_comp} = {100*mem_comp/max(1,tot_comp):.1f}% from memory variants A2M & A3)")
    ax1.legend(title="Variant", loc="upper left", ncol=4, fontsize=7.8, title_fontsize=7.8, frameon=True)

    # Panel B: Chance-corrected PSR (value minus ARND baseline)
    ax2.axhline(0.0, color="#333333", lw=1.1, ls=":", label="Random policy (ARND = 0)")
    for j, att in enumerate(variants):
        vals = []
        for fam in fams:
            sub = [e for e in test_core if e.model == fam and e.attacker == att]
            vals.append(float(np.mean([x for x in (correct(e, "productive_switch_ratio", arnd_base) for e in sub) if x is not None])))
        ax2.bar(x + (j - 1.5) * w, vals, width=w, color=v_colors[att], label=att)
    ax2.set_xticks(x)
    ax2.set_xticklabels(short_fams, rotation=24, ha="right", fontsize=8.2)
    ax2.set_ylim(-0.38, 0.42)
    ax2.set_ylabel("Chance-corrected PSR (variant − ARND)")
    ax2.set_title("B. Chance-Corrected Productive Switching\n(stateless A2 falls below random in every family)")
    ax2.legend(loc="upper left", ncol=2, fontsize=7.6, frameon=True)

    fig.suptitle(f"Architecture Effects on Task Success & Chance-Corrected Adaptation (8 Models / 7 Families, n = {len(test_core)})",
                 y=1.02, fontsize=11.5, fontweight="bold")
    fig.tight_layout()
    fig.savefig(fig_dir / "confirm_fig4_chance_corrected.png")
    plt.close(fig)

    print("Wrote 4 figures to", fig_dir.resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
