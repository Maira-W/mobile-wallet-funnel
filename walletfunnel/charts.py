"""The figures in docs/figures, drawn from the tables in data/processed.

Figures 01 to 12 and 16 to 21 show what the analysis found, as a product team would see it (16 to 21 are the second layer). The
planted truth appears only in 13 to 15 and 22, which check the analysis and the simulation.
"""

from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402
from matplotlib.dates import DateFormatter, DayLocator  # noqa: E402
from matplotlib.font_manager import FontProperties  # noqa: E402
from matplotlib.ticker import FuncFormatter, PercentFormatter  # noqa: E402
from scipy import stats as st  # noqa: E402

from . import config  # noqa: E402

BLUE, ORANGE, AQUA, YELLOW = config.SERIES
_LIGHT = config.INK["light"]
INK, INK2, MUTED, GRID, AXIS = _LIGHT["primary"], _LIGHT["secondary"], _LIGHT["muted"], _LIGHT["grid"], _LIGHT["axis"]
WASH = "#eef4fc"                     # a pale step of the blue ramp, for bands behind the data
PP = FuncFormatter(lambda v, _: f"{v * 100:+.0f}" if abs(v) > 1e-12 else "0")      # percentage points
SHARE = PercentFormatter(1.0, decimals=0)


def _style() -> None:
    plt.rcParams.update({
        "figure.dpi": 100, "savefig.dpi": 150, "font.size": 9.5, "axes.edgecolor": AXIS, "axes.linewidth": 0.8,
        "axes.labelcolor": INK2, "axes.titlecolor": INK, "axes.titlesize": 10, "axes.titleweight": "semibold",
        "axes.titlelocation": "left", "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
        "axes.axisbelow": True, "grid.color": GRID, "grid.linewidth": 0.8, "xtick.color": MUTED, "ytick.color": MUTED,
        "xtick.labelcolor": INK2, "ytick.labelcolor": INK2, "legend.frameon": False, "text.color": INK2, "lines.linewidth": 2,
        "lines.solid_capstyle": "round", "figure.facecolor": "white", "axes.facecolor": "white"})


def _read(name: str) -> pd.DataFrame:
    return pd.read_csv(config.PROCESSED / name)


def _summary() -> dict:
    return json.loads((config.PROCESSED / "summary.json").read_text(encoding="utf-8"))


def _figure(width: float, height: float, title: str, ncols: int = 1, **kwargs):
    fig, axes = plt.subplots(1, ncols, figsize=(width, height), layout="constrained", **kwargs)
    fig.suptitle(title, x=0.01, ha="left", fontsize=11.5, fontweight="semibold", color=INK)
    return fig, axes


def _note(fig, text: str, size: float = 8) -> None:
    """A small grey note under the figure. The lines are broken here, by measuring the words, so that each stays inside the figure:
    matplotlib's own wrap=True re-wraps against the cropped edge when the figure is saved with bbox_inches="tight", which let lines
    run to the very edge of the image."""
    renderer = fig.canvas.get_renderer()
    prop = FontProperties(size=size)
    limit = 0.97 * fig.bbox.width                          # display pixels from x = 0.01 to 0.98 of the figure
    lines = []
    for paragraph in text.split("\n"):
        line = ""
        for word in paragraph.split():
            trial = f"{line} {word}" if line else word
            if line and renderer.get_text_width_height_descent(trial, prop, ismath=False)[0] > limit:
                lines.append(line)
                line = word
            else:
                line = trial
        lines.append(line)
    fig.text(0.01, -0.01, "\n".join(lines), ha="left", va="top", fontsize=size, color=MUTED)


def _save(fig, name: str) -> None:
    config.FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(config.FIGURES / name, bbox_inches="tight", facecolor="white", metadata={"Software": None})
    plt.close(fig)


def _interval(ax, y, estimate, low, high, color=BLUE, filled=True, size=5.5) -> None:
    """A dot with its 95% interval as a thin line (one series)."""
    ax.hlines(y, low, high, color=color, linewidth=1.6)
    ax.plot(estimate, y, "o", ms=size, color=color, markerfacecolor=color if filled else "white", markeredgewidth=1.6, zorder=3)


# ---------------------------------------------------------------------------
# What the analysis found
# ---------------------------------------------------------------------------
def funnel() -> None:
    f, s = _read("funnel_overall.csv"), _summary()
    fig, ax = _figure(8.4, 3.5, "Share of installs reaching each step within 30 days")
    y = np.arange(len(f))[::-1]
    ax.barh(y, f["share"], height=0.46, color=BLUE)
    for yi, r in zip(y, f.itertuples()):
        ax.text(r.share + 0.012, yi + (0.1 if r.key != "installed" else 0), f"{r.share:.1%}  ({r.users:,})", va="center", color=INK, fontsize=9)
        if r.key != "installed":
            ax.text(r.share + 0.012, yi - 0.26, f"{r.step_conversion:.0%} of the step before", va="center", color=MUTED, fontsize=8)
    ax.set_yticks(y, f["step"])
    ax.set_xlim(0, 1.2)
    ax.set_xticks([0, 0.25, 0.5, 0.75, 1])
    ax.xaxis.set_major_formatter(SHARE)
    ax.grid(axis="y", visible=False)
    ax.tick_params(axis="y", length=0)
    _note(fig, f"{s['data']['usual_installs']:,} installs from 1 January to 1 December 2025, each followed for 30 days (experiment 1's "
               f"treatment arm left out). The biggest loss is at {s['funnel']['biggest_loss_step']}: "
               f"{s['funnel']['biggest_loss_users']:,} people, {s['funnel']['biggest_loss_share']:.0%} of installs. Simulated data.")
    _save(fig, "01_funnel.png")


def segments() -> None:
    seg, s = _read("funnel_segments.csv"), _summary()
    overall = s["funnel"]["activated_share"]
    fig, axes = _figure(10.5, 3.3, "First transaction within 30 days of install, by segment", ncols=3,
                        gridspec_kw={"width_ratios": [4, 2.4, 6]}, sharex=True)
    for ax, dimension in zip(axes, ["Channel", "Gender", "Province"]):
        part = seg[seg["dimension"] == dimension].sort_values("position")
        y = np.arange(len(part))[::-1]
        ax.axvline(overall, color=MUTED, linewidth=1)
        for yi, r in zip(y, part.itertuples()):
            _interval(ax, yi, r.activated, r.activated_low, r.activated_high)
            ax.text(r.activated_high + 0.01, yi, f"{r.activated:.0%}", va="center", fontsize=8.5, color=INK)
        ax.set_yticks(y, part["segment"])
        ax.set_ylim(-0.7, len(part) - 0.3)
        ax.set_title(dimension)
        ax.grid(axis="y", visible=False)
        ax.tick_params(axis="y", length=0)
    axes[0].set_xlim(0.15, 0.72)
    axes[0].set_xticks([0.2, 0.4, 0.6])
    axes[0].xaxis.set_major_formatter(SHARE)
    _note(fig, f"Dots: share of installs with a first transaction within 30 days; lines: 95% intervals; grey line: all installs "
               f"({overall:.1%}). Simulated data.")
    _save(fig, "02_activation_by_segment.png")


def gender_gap() -> None:
    g, s = _read("gender_gap.csv"), _summary()
    steps = g[g["key"] != "all"].iloc[::-1]
    fig, (left, right) = _figure(9.6, 3.1, "Where women fall behind men in the sign-up funnel", ncols=2)
    y = np.arange(len(steps))
    left.axvline(1, color=MUTED, linewidth=1)
    for yi, r in zip(y, steps.itertuples()):
        _interval(left, yi, r.ratio, r.ratio_low, r.ratio_high)
        left.text(r.ratio_high + 0.004, yi, f"{r.ratio:.2f}", va="center", fontsize=8.5, color=INK)
    left.set_yticks(y, steps["step"])
    left.set_title("Women's step conversion relative to men's")
    left.set_xlim(0.84, 1.03)
    right.barh(y, steps["share_of_gap"], height=0.46, color=BLUE)
    for yi, r in zip(y, steps.itertuples()):
        right.text(max(r.share_of_gap, 0) + 0.01, yi, f"{r.share_of_gap:.0%}", va="center", fontsize=8.5, color=INK)
    right.set_yticks(y, [""] * len(y))
    right.set_title("Share of the whole gap")
    right.set_xlim(min(0, steps["share_of_gap"].min() - 0.05), 0.68)
    right.xaxis.set_major_formatter(SHARE)
    for ax in (left, right):
        ax.grid(axis="y", visible=False)
        ax.tick_params(axis="y", length=0)
    gender = s["gender"]
    _note(fig, f"Women reach a first transaction {gender['ratio']:.2f} times as often as men ({gender['activation_women']:.1%} against "
               f"{gender['activation_men']:.1%}). The step ratios multiply to that, so each step's share of the gap is its share of "
               f"the log ratio. Simulated data: only the overall gap is anchored to Findex.")
    _save(fig, "03_gender_gap.png")


def over_the_year() -> None:
    daily, monthly = _read("daily_installs.csv"), _read("funnel_monthly.csv")
    daily["date"] = pd.to_datetime(daily["date"])
    fig, (top, bottom) = plt.subplots(2, 1, figsize=(9.4, 5.2), layout="constrained", sharex=True)
    fig.suptitle("Installs and activation through 2025", x=0.01, ha="left", fontsize=11.5, fontweight="semibold", color=INK)
    for name, day in zip(("Eid ul-Fitr", "Eid ul-Adha"), pd.to_datetime(list(config.EID_DAYS))):
        top.axvspan(day - pd.Timedelta(days=7), day, color=WASH, linewidth=0)
        top.text(day - pd.Timedelta(days=3.5), daily["installs"].max() * 1.02, f"week before\n{name}", ha="center", va="bottom",
                 fontsize=7.5, color=MUTED)
    top.plot(daily["date"], daily["installs"], color=BLUE, linewidth=1.2)
    top.set_ylim(0, daily["installs"].max() * 1.22)
    top.set_title("Installs a day")
    middle = pd.to_datetime([f"2025-{m:02d}-15" for m in monthly["month"]])
    bottom.fill_between(middle, monthly["activated_low"], monthly["activated_high"], color=BLUE, alpha=0.12, linewidth=0)
    bottom.plot(middle, monthly["activated"], color=BLUE, marker="o", ms=5)
    bottom.set_ylim(0.3, 0.45)
    bottom.set_yticks([0.30, 0.35, 0.40, 0.45])
    bottom.yaxis.set_major_formatter(SHARE)
    bottom.set_title("Installs with a first transaction within 30 days, by month of install")
    bottom.xaxis.set_major_formatter(DateFormatter("%b"))
    _note(fig, "The band is the 95% interval. September and October count only experiment 1's control arm; December is left out "
               "because its installs had not had 30 days by the data cut. Simulated data.")
    _save(fig, "04_installs_and_activation.png")


def cohorts() -> None:
    c = _read("retention_cohorts.csv")
    grid = c[c["months_since"] >= 1].pivot(index="cohort", columns="months_since", values="share")
    grid = grid.drop(index=[m for m in grid.index if grid.loc[m].isna().all()])
    labels = c.drop_duplicates("cohort").set_index("cohort")
    fig, ax = _figure(9.4, 4.6, "Share of each month's new users who transacted again, month by month")
    cmap = LinearSegmentedColormap.from_list("ramp", config.RAMP)
    ax.imshow(grid.to_numpy(dtype=float), cmap=cmap, vmin=0, vmax=1, aspect="auto")
    for i, cohort in enumerate(grid.index):
        for j, since in enumerate(grid.columns):
            v = grid.loc[cohort, since]
            if np.isfinite(v):
                ax.text(j, i, f"{v:.0%}", ha="center", va="center", fontsize=7.5, color="white" if v > 0.5 else INK)
    ax.set_xticks(range(len(grid.columns)), [str(m) for m in grid.columns])
    ax.set_yticks(range(len(grid.index)), [f"{labels.loc[m, 'label']} ({labels.loc[m, 'users']:,})" for m in grid.index])
    ax.set_xlabel("Months after the month of the first transaction")
    ax.grid(False)
    ax.tick_params(length=0)
    for spine in ax.spines.values():
        spine.set_visible(False)
    _note(fig, "Rows: users by the month of their first transaction (number of users). Every user transacts in their first month, "
               "so that column is left out. Simulated data.")
    _save(fig, "05_retention_cohorts.png")


def survival() -> None:
    sv, s = _read("survival.csv"), _summary()
    part = sv[sv["group_type"] == "First transaction"]
    fig, ax = _figure(8.6, 4.0, "Share still using the wallet, by the type of the first transaction")
    order = sorted(config.FIRST_TYPE, key=lambda g: -s["retention"]["by_first_type"][g]["s6"])
    for color, group in zip(config.SERIES, list(config.FIRST_TYPE)):
        curve = part[part["group"] == group]
        ax.step(curve["time"], curve["survival"], where="post", color=color, label=f"{group} ({int(curve['users'].iloc[0]):,})")
    for group in (order[0], order[-1]):
        curve = part[part["group"] == group]
        ax.text(curve["time"].max() + 0.15, curve["survival"].iloc[-1], f"{group}\n{curve['survival'].iloc[-1]:.0%}", va="center",
                fontsize=8, color=INK)
    handles, labels = ax.get_legend_handles_labels()
    rank = [list(config.FIRST_TYPE).index(g) for g in order]
    ax.legend([handles[i] for i in rank], [labels[i] for i in rank], loc="lower left", fontsize=8.5, title="First transaction (users)",
              title_fontsize=8.5)
    ax.set_xlim(0, part["time"].max() + 1.6)
    ax.set_ylim(0, 1.02)
    ax.yaxis.set_major_formatter(SHARE)
    ax.set_xlabel("Months after the month of the first transaction")
    _note(fig, "Kaplan-Meier estimates. A user has left once two calendar months pass with no transaction and none follows; users "
               "still transacting at the end of the data are counted until then. Simulated data.")
    _save(fig, "06_survival_by_first_transaction.png")


def churn_drivers() -> None:
    d = _read("churn_drivers.csv")
    d = d[~d["term"].isin(["Intercept"]) & ~d["term"].str.startswith("Month")].iloc[::-1]
    fig, ax = _figure(7.8, 3.6, "What goes with leaving: risk ratios for the monthly chance of churning")
    y = np.arange(len(d))
    ax.axvline(1, color=MUTED, linewidth=1)
    for yi, r in zip(y, d.itertuples()):
        _interval(ax, yi, r.risk_ratio, r.ci_low, r.ci_high)
        ax.text(r.ci_high + 0.015, yi, f"{r.risk_ratio:.2f}", va="center", fontsize=8.5, color=INK)
    ax.set_yticks(y, [t.replace("First: ", "First transaction: ") for t in d["term"]])
    ax.grid(axis="y", visible=False)
    ax.tick_params(axis="y", length=0)
    ax.set_xlabel("Risk ratio (1 = no difference)")
    _note(fig, "Against a user whose first transaction was a P2P transfer, who came in organically, and who is a man. Poisson model "
               "of each month's churn with errors clustered by user; lines are 95% intervals. Associations, not causes. Simulated data.")
    _save(fig, "07_churn_drivers.png")


def channel_value() -> None:
    v, s = _read("channel_value.csv"), _summary()
    fig, ax = _figure(8.6, 3.4, "Per 100 installs: first transactions, and users still active three months later")
    y = np.arange(len(v))[::-1]
    first = 100 * v["activated"]
    ax.barh(y + 0.15, first, height=0.28, color=BLUE, label="First transaction within 30 days")
    ax.barh(y - 0.15, v["per_100"], height=0.28, color=ORANGE, label="Still using the wallet 3 months after it")
    for yi, a, r in zip(y, first, v.itertuples()):
        ax.text(a + 0.8, yi + 0.15, f"{a:.0f}", va="center", fontsize=8.5, color=INK)
        ax.text(r.per_100 + 0.8, yi - 0.15, f"{r.per_100:.0f}", va="center", fontsize=8.5, color=INK)
    ax.set_yticks(y, v["channel"])
    ax.set_xlim(0, 66)
    ax.grid(axis="y", visible=False)
    ax.tick_params(axis="y", length=0)
    ax.legend(loc="upper right", fontsize=8.5)
    _note(fig, f"Still using = first transaction within 30 days times the Kaplan-Meier share still transacting three months on. "
               f"{s['channel_value']['best']} gives {s['channel_value']['best_per_100']:.0f} per 100 installs, "
               f"{s['channel_value']['worst']} {s['channel_value']['worst_per_100']:.0f}. Simulated data.")
    _save(fig, "08_channel_value.png")


def experiment1() -> None:
    m, s = _read("exp1_metrics.csv"), _summary()
    e = s["exp1"]
    fig, (left, right) = _figure(9.8, 3.0, "Experiment 1, a simpler CNIC check: treatment minus control", ncols=2,
                                 gridspec_kw={"width_ratios": [3, 2]})
    steps = m[m["role"] != "guardrail"].iloc[::-1]
    y = np.arange(len(steps))
    left.axvline(0, color=MUTED, linewidth=1)
    for yi, r in zip(y, steps.itertuples()):
        _interval(left, yi, r.diff, r.ci_low, r.ci_high)
        left.text(r.ci_high + 0.003, yi, f"{r.diff * 100:+.1f} pts", va="center", fontsize=8.5, color=INK)
    left.set_yticks(y, [t.replace(" within 30 days", "") for t in steps["metric"]])
    left.set_title("Reached within 30 days of install (percentage points)")
    left.xaxis.set_major_formatter(PP)
    left.set_xlim(-0.012, 0.095)
    fraud = m[m["key"] == "fraud"].iloc[0]
    right.axvline(0, color=MUTED, linewidth=1)
    right.axvline(e["fraud_margin"], color=ORANGE, linewidth=1.4)
    right.text(e["fraud_margin"], 0.42, " margin", color=INK2, fontsize=8, va="bottom")
    _interval(right, 0, fraud["diff"], fraud["ci_low"], fraud["ci_high"])
    right.plot([e["fraud_upper"]], [0], marker="|", ms=14, color=INK, markeredgewidth=1.6)
    right.text(e["fraud_upper"], -0.32, f"one-sided bound {e['fraud_upper'] * 100:+.2f}", ha="center", fontsize=8, color=INK2)
    right.set_yticks([0], ["Accounts flagged\nfor fraud"])
    right.set_ylim(-0.6, 0.6)
    right.set_title("Guardrail (percentage points)")
    right.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v * 100:+.1f}" if abs(v) > 1e-12 else "0"))
    right.set_xlim(-0.003, 0.0085)
    for ax in (left, right):
        ax.grid(axis="y", visible=False)
        ax.tick_params(axis="y", length=0)
    _note(fig, f"{e['installs']:,} installs from 1 September to 31 October 2025, split at random ({e['treatment']:,} treatment, "
               f"{e['control']:,} control; sample-ratio check p = {e['srm_p']:.2f}). Lines are 95% intervals. Decision: {e['decision']}. "
               f"Simulated data.")
    _save(fig, "09_experiment1.png")


def experiment1_segments() -> None:
    seg, s = _read("exp1_segments.csv"), _summary()
    seg = seg.iloc[::-1].reset_index(drop=True)
    fig, ax = _figure(8.0, 4.4, "Experiment 1: effect on the CNIC step itself, by segment")
    y = np.arange(len(seg))
    ax.axvline(0, color=MUTED, linewidth=1)
    for yi, r in zip(y, seg.itertuples()):
        _interval(ax, yi, r.diff, r.ci_low, r.ci_high, filled=r.p_holm < config.EXP1["alpha"])
        ax.text(r.ci_high + 0.004, yi, f"{r.diff * 100:+.1f}", va="center", fontsize=8.5, color=INK)
    ax.set_yticks(y, [f"{r.dimension}: {r.segment}" for r in seg.itertuples()])
    for boundary in np.flatnonzero(seg["dimension"].to_numpy()[1:] != seg["dimension"].to_numpy()[:-1]):
        ax.axhline(boundary + 0.5, color=GRID, linewidth=0.8)
    ax.xaxis.set_major_formatter(PP)
    ax.set_xlabel("Treatment minus control, verified among those who registered (percentage points)")
    ax.grid(axis="y", visible=False)
    ax.tick_params(axis="y", length=0)
    e = s["exp1"]
    _note(fig, f"Filled dots: significant after Holm's correction over all {e['segments_tested']} segments ({e['segments_significant']} are). "
               f"Is the effect different for women? On the log-odds scale the extra effect is {e['extra_log_odds_women']:+.2f} "
               f"(Holm p = {e['interaction_gender_holm']:.2f}). Simulated data.")
    _save(fig, "10_experiment1_segments.png")


def experiment2() -> None:
    m, s = _read("exp2_metrics.csv"), _summary()
    rows = m[m["method"] != "difference in shares"].copy()
    rows["label"] = ["October bill payments: raw", "October bill payments: CUPED", "October non-bill transactions (guardrail)",
                     "September bill payments, before the split"]
    rows = rows.iloc[::-1]
    fig, ax = _figure(8.4, 2.9, "Experiment 2, a bill-payment reminder: treatment minus control, per user")
    y = np.arange(len(rows))
    ax.axvline(0, color=MUTED, linewidth=1)
    for yi, r in zip(y, rows.itertuples()):
        _interval(ax, yi, r.diff, r.ci_low, r.ci_high, color=BLUE if "bill payments:" in r.label else MUTED)
        ax.text(r.ci_high + 0.012, yi, f"{r.diff:+.2f}", va="center", fontsize=8.5, color=INK)
    ax.set_yticks(y, rows["label"])
    ax.grid(axis="y", visible=False)
    ax.tick_params(axis="y", length=0)
    ax.set_xlabel("Transactions per user")
    e = s["exp2"]
    _note(fig, f"{e['users']:,} users split on 1 October. CUPED uses September's bill payments (correlation {e['correlation']:.2f}) and "
               f"cuts the variance by {e['variance_reduction']:.0%}: its interval is {1 - e['ci_width_ratio']:.0%} narrower, worth "
               f"{e['equivalent_sample_factor']:.2f} times the users. Lines are 95% intervals. Simulated data.")
    _save(fig, "11_experiment2_cuped.png")


def peeking() -> None:
    p, s = _read("peeking.csv"), _summary()
    k = s["peeking"]
    fig, ax = _figure(7.6, 3.2, "How often an A/A test 'finds' a winner, by how often the team checks it")
    ax.axhline(0.05, color=MUTED, linewidth=1)
    ax.text(p["looks"].max(), 0.056, "5%: the promised rate", ha="right", va="bottom", fontsize=8, color=INK2)
    ax.plot(p["looks"], p["false_positive_rate"], color=BLUE, marker="o", ms=6)
    for r in p.itertuples():
        ax.text(r.looks, r.false_positive_rate + 0.02, f"{r.false_positive_rate:.0%}", ha="center", fontsize=8.5, color=INK)
    ax.set_xscale("log")
    ax.set_xticks(p["looks"], [f"{n}" for n in p["looks"]])
    ax.minorticks_off()
    ax.set_xlabel("Times the result is checked over 61 days (stopping at the first p < 0.05)")
    ax.yaxis.set_major_formatter(SHARE)
    ax.set_ylim(0, max(0.4, p["false_positive_rate"].max() + 0.06))
    _note(fig, f"{k['simulations']:,} simulated tests with no real difference, sized like experiment 1. Checking daily, a constant "
               f"boundary of |z| > {k['boundary']:.2f} instead of 1.96 keeps false alarms at {k['fresh_false_positive_rate']:.1%} on a "
               f"fresh set of simulations; for a real lift of {k['lift'] * 100:.1f} points it finds it {k['power_boundary']:.0%} of the "
               f"time, against {k['power_fixed']:.0%} for one look at the end.")
    _save(fig, "12_peeking.png")


# ---------------------------------------------------------------------------
# Checking the analysis and the simulation against the truth
# ---------------------------------------------------------------------------
def recovery() -> None:
    r, s = _read("truth_recovery.csv"), _summary()
    groups = list(dict.fromkeys(r["group"]))
    fig, ax = _figure(9.2, 3.8, "Did the analysis find what was planted? Distance from the truth, in standard errors")
    ax.axvspan(-1.96, 1.96, color=WASH, linewidth=0)
    ax.axvline(0, color=MUTED, linewidth=1)
    missed = []
    for gi, group in enumerate(groups):
        part = r[r["group"] == group].reset_index(drop=True)
        offsets = (np.argsort(np.argsort(part["distance_se"].to_numpy())) % 5 - 2) * 0.09
        yi = len(groups) - 1 - gi
        inside = part["covered"].to_numpy()
        ax.plot(part.loc[inside, "distance_se"], yi + offsets[inside], "o", ms=5.5, color=BLUE, markeredgecolor="white",
                markeredgewidth=0.8, label="Interval covered the truth" if gi == 0 else None)
        ax.plot(part.loc[~inside, "distance_se"], yi + offsets[~inside], "o", ms=6.5, color=ORANGE, markeredgecolor="white",
                markeredgewidth=0.8, label="Interval missed it" if gi == 0 else None)
        for row, off in zip(part[~inside].itertuples(), offsets[~inside]):
            missed.append(f"({len(missed) + 1}) {row.quantity}, {row.distance_se:+.1f}")
            ax.annotate(str(len(missed)), (row.distance_se, yi + off), xytext=(5, 3), textcoords="offset points", fontsize=8, color=INK)
    ax.set_yticks(range(len(groups)), [f"{g} ({(r['group'] == g).sum()})" for g in groups][::-1])
    ax.set_xlim(-4, 4)
    ax.set_xlabel("Estimate minus planted value, in standard errors\n(inside the shaded band, the 95% interval covers the planted value)")
    ax.grid(axis="y", visible=False)
    ax.tick_params(axis="y", length=0)
    ax.legend(loc="upper left", fontsize=8, ncol=2, bbox_to_anchor=(0, 1.13))
    rec = s["recovery"]
    _note(fig, f"{rec['covered']} of {rec['quantities']} planted values ({rec['share_covered']:.0%}) lie inside the analysis's 95% "
               f"interval; about 95% is what chance allows. Missed: {'; '.join(missed) if missed else 'none'}.")
    _save(fig, "13_truth_recovery.png")


def repeats() -> None:
    runs, summ, rec = _read("repeat_runs.csv"), _read("repeat_summary.csv"), _read("truth_recovery.csv")
    main_label = {"exp1_ate": "Effect on activation within 30 days", "cnic_women": "Effect on the CNIC step for women",
                  "cnic_men": "Effect on the CNIC step for men", "extra_women": "Extra log-odds effect on the CNIC step for women",
                  "fraud_rise": "Rise in the fraud-flag rate", "exp2_raw": "Effect on bill payments per user",
                  "exp2_cuped": "Effect on bill payments per user, CUPED",
                  "exp2_lin": "Experiment 2: effect on bill payments, regression-adjusted",
                  "exp2_later": "Experiment 2: effect on November-December transactions", "launch_did": "Sindh after the launch"}
    main = rec.set_index("quantity")["distance_se"]
    fig, ax = _figure(9.6, 5.2, "The experiments on 20 more simulated years: where each estimate landed")
    ax.axvspan(-1.96, 1.96, color=WASH, linewidth=0)
    ax.axvline(0, color=MUTED, linewidth=1)
    keys = list(summ["key"])
    for i, key in enumerate(keys):
        part = runs[runs["key"] == key]
        yi = len(keys) - 1 - i
        z = (part["estimate"] - part["planted"]) / part["se"]
        jitter = (np.argsort(np.argsort(z.to_numpy())) % 3 - 1) * 0.12
        ax.plot(z, yi + jitter, "o", ms=4.5, color=BLUE, alpha=0.85, label="Another simulated year" if i == 0 else None)
        ax.plot(main[main_label[key]], yi, "D", ms=6.5, color=ORANGE, markeredgecolor="white", label="This project's year" if i == 0 else None)
        row = summ[summ["key"] == key].iloc[0]
        ax.text(4.15, yi, f"{row.flag}: {row.flag_share:.0%}", va="center", fontsize=8, color=INK2)
    ax.set_yticks(range(len(keys)), list(summ["quantity"])[::-1])
    ax.set_xlim(-4, 4)
    ax.set_xlabel("(estimate minus planted value) / standard error")
    ax.grid(axis="y", visible=False)
    ax.tick_params(axis="y", length=0)
    ax.legend(loc="upper left", fontsize=8, ncol=2, bbox_to_anchor=(0, 1.12))
    _note(fig, "Same app, same planted effects, new random draws (seeds 1001 to 1020). The text on the right is how often each was "
               "found (or, for the fraud guardrail, passed): the power the design really had.")
    _save(fig, "14_repeated_experiments.png")


def calibration() -> None:
    c = _read("calibration.csv").iloc[::-1].reset_index(drop=True)
    fig, ax = _figure(9.4, 3.9, "The simulated app against the real figures it was calibrated to")
    y = np.arange(len(c))
    gap = (c["simulated"] - c["real"]) * 100
    ax.barh(y, 2 * c["tolerance"] * 100, left=-c["tolerance"] * 100, height=0.5, color=WASH, label="Tolerance")
    ax.axvline(0, color=MUTED, linewidth=1)
    ax.plot(gap, y, "o", ms=6, color=BLUE, label="Simulated minus real")
    for yi, r in zip(y, c.itertuples()):
        fmt = (lambda v: f"{v:.3f}") if "relative" in r.target else (lambda v: f"{v:.1%}")
        ax.text(3.4, yi, f"real {fmt(r.real)}, simulated {fmt(r.simulated)}", va="center", fontsize=8, color=INK2)
    ax.set_yticks(y, c["target"])
    ax.set_xlim(-3.4, 3.2)
    ax.set_xlabel("Percentage points (the women-to-men ratio: hundredths)")
    ax.grid(axis="y", visible=False)
    ax.tick_params(axis="y", length=0)
    ax.legend(loc="upper left", fontsize=8, ncol=2, bbox_to_anchor=(0, 1.13))
    _note(fig, "Real: State Bank of Pakistan branchless-banking statistics (Apr-Jun 2026) and World Bank Global Findex 2024. "
               "Everything else in the app is a planted assumption.")
    _save(fig, "15_calibration.png")


# ---------------------------------------------------------------------------
# The second layer
# ---------------------------------------------------------------------------
def sequential() -> None:
    r, d, s = _read("seq_replay.csv"), _read("seq_designs.csv"), _summary()["advanced"]["replay"]
    r["date"] = pd.to_datetime(r["date"])
    fig, (left, right) = _figure(11.4, 3.9, "Stopping early without fooling yourself", ncols=2, gridspec_kw={"width_ratios": [3, 2.4]})
    left.plot(r["date"], r["z"].abs(), color=BLUE, linewidth=1.8, label="|z| on the results known that day")
    looks = r[r["look"] & (r["obf_bound"] <= 7.5)]                 # the first looks' boundaries are far off the scale
    left.plot(looks["date"], looks["obf_bound"], "_", ms=14, mew=2, color=INK, label="O'Brien-Fleming boundary (weekly)")
    left.axhline(1.96, color=MUTED, linewidth=1)
    left.text(r["date"].iloc[0], 2.02, "1.96: stop at the first p < 0.05", fontsize=8, color=INK2, va="bottom")
    for key, label in (("naive_first", "first p < 0.05"), ("always_valid_first", "always-valid p < 0.05"), ("obf_first", "boundary crossed")):
        if s[key]:
            day = pd.Timestamp(s[key])
            z = float(r.loc[r["date"] == day, "z"].abs().iloc[0])
            left.annotate(f"{label}\n{day:%d %b}", (day, z), xytext=(0, 26), textcoords="offset points", ha="center", fontsize=7.5,
                          color=INK, arrowprops={"arrowstyle": "-", "color": MUTED, "lw": 0.8})
    left.set_ylim(0, 8)
    left.xaxis.set_major_locator(DayLocator(bymonthday=[1, 15]))
    left.xaxis.set_major_formatter(DateFormatter("%d %b"))
    left.set_title("Experiment 1 replayed as its 30-day results arrived")
    left.legend(loc="upper right", fontsize=7.5)
    d = d.iloc[::-1].reset_index(drop=True)
    y = np.arange(len(d))
    right.barh(y + 0.17, d["power"], height=0.3, color=BLUE, label="Finds a real lift of the planned size")
    right.barh(y - 0.17, d["false_alarms"], height=0.3, color=ORANGE, label="Declares a winner when there is none")
    for yi, row in zip(y, d.itertuples()):
        right.text(row.power + 0.01, yi + 0.17, f"{row.power:.0%}", va="center", fontsize=8, color=INK)
        right.text(row.false_alarms + 0.01, yi - 0.17, f"{row.false_alarms:.0%}", va="center", fontsize=8, color=INK)
    right.axvline(0.05, color=MUTED, linewidth=1)
    right.set_yticks(y, [textwrap(rule, 30) for rule in d["rule"]], fontsize=8)
    right.set_xlim(0, 1.08)
    right.xaxis.set_major_formatter(SHARE)
    right.set_title("Five ways to run a test this size")
    right.legend(loc="upper left", bbox_to_anchor=(-0.02, -0.1), fontsize=7.5, ncol=2)
    for ax in (right,):
        ax.grid(axis="y", visible=False)
        ax.tick_params(axis="y", length=0)
    _note(fig, f"Left: each install's outcome is known 30 days after it installed. Right: {_summary()['advanced']['sequential_design'].get('tau', 0) * 100:.1f}-point "
               "lift, 2,000 simulated tests each way; the grey line is 5%. Simulated data.")
    _save(fig, "16_sequential.png")


def bayesian() -> None:
    b, v = _summary()["advanced"]["bayes"], _read("bayes_value.csv")
    margin = config.EXP1["fraud_margin"]
    fig, axes = _figure(12.4, 3.4, "Experiment 1, read the Bayesian way", ncols=3, gridspec_kw={"width_ratios": [1, 1, 1.35]})
    one_decimal = FuncFormatter(lambda v, _: f"{v * 100:+.1f}" if abs(v) > 1e-12 else "0")
    for ax, (mean, low, high, title, line, label, fmt) in zip(axes[:2], [
            (b["lift_mean"], b["lift_low"], b["lift_high"], "First transactions within 30 days", 0.0,
             f"chance it helps\n{b['p_better']:.2%}", PP),
            (b["rise_mean"], b["rise_low"], b["rise_high"], "Accounts flagged for fraud", margin,
             f"chance the rise passes\nthe {margin * 100:.1f}-point margin: {b['p_rise_over_margin']:.0%}", one_decimal)]):
        sd = (high - low) / (2 * 1.959964)
        xs = np.linspace(mean - 4.2 * sd, mean + 4.2 * sd, 300)
        ys = st.norm.pdf(xs, mean, sd)
        ax.plot(xs, ys, color=BLUE)
        ax.fill_between(xs, 0, ys, where=xs > line if line else xs < line, color=ORANGE if line else MUTED, alpha=0.35, linewidth=0)
        ax.axvline(line, color=INK2 if line else MUTED, linewidth=1)
        ax.text(0.03, 0.95, label, transform=ax.transAxes, fontsize=8, color=INK, va="top")
        ax.set_ylim(0, ys.max() * 1.35)
        ax.set_yticks([])
        ax.xaxis.set_major_formatter(fmt)
        ax.set_title(title)
        ax.set_xlabel("rise, percentage points", fontsize=8)
        ax.spines["left"].set_visible(False)
    ax = axes[2]
    y = np.arange(len(v))[::-1]
    colors = [BLUE if n > 0 else ORANGE for n in v["expected_net"]]
    ax.barh(y, v["expected_net"], height=0.45, color=colors)
    for yi, row in zip(y, v.itertuples()):
        ax.text(row.expected_net + (8 if row.expected_net >= 0 else -8), yi, f"{row.expected_net:+,.0f} ({row.p_positive:.0%} it pays)",
                va="center", ha="left" if row.expected_net >= 0 else "right", fontsize=8, color=INK)
    ax.axvline(0, color=MUTED, linewidth=1)
    ax.set_yticks(y, [f"a flag costs {k} first transactions" for k in v["fraud_cost"]], fontsize=8)
    ax.set_xlim(v["expected_net"].min() * 1.9 - 50, max(v["expected_net"].max() * 2.2, 200))
    ax.set_title("Net value of shipping, per 10,000 installs")
    ax.grid(axis="y", visible=False)
    ax.tick_params(axis="y", length=0)
    _note(fig, "Uniform priors and Beta posteriors for each arm; the curves are drawn from the posterior means and 95% credible "
               "intervals. Right: first transactions gained minus k times the fraud flags added. Simulated data.")
    _save(fig, "17_bayesian.png")


def uplift_figure() -> None:
    tenths, curve, s = _read("uplift_tenths.csv"), _read("uplift_curve.csv"), _summary()["advanced"]["uplift"]
    fig, (left, right) = _figure(11.0, 3.7, "Who to remind: the reminder's effect by predicted uplift", ncols=2)
    left.vlines(tenths["tenth"], tenths["ci_low"], tenths["ci_high"], color=BLUE, linewidth=1.6)
    left.plot(tenths["tenth"], tenths["observed"], "o", ms=5.5, color=BLUE)
    left.plot(tenths["tenth"], tenths["predicted"], "D", ms=5, color=ORANGE, label="predicted")
    left.axhline(s["reminder_effect"], color=MUTED, linewidth=1)
    left.set_xticks(range(1, 11))
    left.set_xlabel("Tenth of users by predicted uplift (1 = predicted to gain most)")
    left.set_ylabel("Extra bill payments in October")
    left.set_title("Observed effect in each tenth of users")
    left.plot([], [], "o", color=BLUE, label="observed, with 95% interval")
    left.legend(loc="upper right", fontsize=8)
    left.grid(axis="x", visible=False)
    right.plot(curve["share"], curve["proportional_kept"], color=BLUE, marker="o", ms=4, label="One model, effect proportional to usual use")
    right.plot(curve["share"], curve["two_models_kept"], color=ORANGE, marker="o", ms=4, label="Two models, one per arm")
    right.plot([0, 1], [0, 1], color=MUTED, linewidth=1, label="Remind at random")
    right.axvline(s["target_share"], color=GRID, linewidth=1)
    right.set_xlim(0, 1.02)
    right.xaxis.set_major_formatter(SHARE)
    right.yaxis.set_major_formatter(SHARE)
    right.set_xlabel("Share of users reminded, highest predicted uplift first")
    right.set_ylabel("Share of the extra bill payments kept")
    right.set_title("Held-out users (estimated, so noisy)")
    right.legend(loc="lower right", fontsize=8)
    _note(fig, f"Tenths by the learner that kept more on held-out users ({s['chosen_name'].lower()}). Each user's uplift is predicted "
               "by models fitted on the other half of the users. The kept share is the difference between the arms among the users "
               "reminded, so it can pass 100% by chance. Simulated data.")
    _save(fig, "18_uplift.png")


def adjustment_figure() -> None:
    a, p = _read("adjustment.csv"), _read("per_transaction.csv")
    fig, (left, right) = _figure(11.0, 2.9, "Sharper and honest standard errors", ncols=2)
    a = a.iloc[::-1].reset_index(drop=True)
    y = np.arange(len(a))
    for yi, row in zip(y, a.itertuples()):
        _interval(left, yi, row.diff, row.ci_low, row.ci_high)
        left.text(row.ci_high + 0.006, yi, f"{row.diff:+.3f}  (variance {-row.variance_reduction:+.0%})" if row.variance_reduction else f"{row.diff:+.3f}",
                  va="center", fontsize=8, color=INK)
    left.set_yticks(y, a["estimator"])
    left.set_xlim(0, 0.44)
    left.set_title("Experiment 2: extra bill payments per user")
    p = p.iloc[::-1].reset_index(drop=True)
    y = np.arange(len(p))
    for yi, row in zip(y, p.itertuples()):
        _interval(right, yi, row.diff, row.ci_low, row.ci_high, color=ORANGE if row.method.startswith("Each") else BLUE)
        right.text(row.ci_high + 0.0006, yi, f"SE {row.se * 100:.2f} pts", va="center", fontsize=8, color=INK)
    right.set_yticks(y, [textwrap(m, 30) for m in p["method"]], fontsize=8)
    right.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v * 100:+.1f}" if abs(v) > 1e-12 else "0"))
    right.set_xlim(0, 0.03)
    right.set_title("Share of October transactions that were bills (points)")
    for ax in (left, right):
        ax.grid(axis="y", visible=False)
        ax.tick_params(axis="y", length=0)
    _note(fig, "Left: lines are 95% intervals; regression adjustment uses everything known before the split. Right: users were "
               "randomised, not transactions, so counting transactions as independent makes the interval too narrow. Simulated data.")
    _save(fig, "19_adjustment.png")


def follow_ups_figure() -> None:
    f = _read("follow_ups.csv")
    fig, axes = _figure(11.0, 2.4, "Did it last? The experiments, months later", ncols=3)
    panels = [(f.iloc[0], "Exp. 1: churn of its users\n(treatment against control)", 1.0, lambda v: f"{v:.2f}", "risk ratio"),
              (f.iloc[1], "Exp. 1: installs transacting\nin December", 0.0, lambda v: f"{v * 100:+.1f} pts", "difference"),
              (f.iloc[2], "Exp. 2: transactions in Nov\nand Dec per user", 0.0, lambda v: f"{v:+.2f}", "difference")]
    for ax, (row, title, ref, fmt, xlabel) in zip(axes, panels):
        ax.axvline(ref, color=MUTED, linewidth=1)
        _interval(ax, 0, row["estimate"], row["ci_low"], row["ci_high"])
        ax.text(row["estimate"], 0.28, fmt(row["estimate"]), ha="center", fontsize=9, color=INK)
        ax.set_ylim(-0.6, 0.7)
        ax.set_yticks([])
        ax.set_title(title, fontsize=9)
        ax.set_xlabel(xlabel, fontsize=8)
        span = max(abs(row["ci_high"] - ref), abs(row["ci_low"] - ref)) * 1.25
        ax.set_xlim(ref - span, ref + span)
        ax.spines["left"].set_visible(False)
    axes[1].xaxis.set_major_formatter(PP)
    _note(fig, "Lines are 95% intervals. Users the simpler check brought in leave no faster, so its extra first transactions carry "
               "through to December; the reminder changed October and nothing after. Simulated data.")
    _save(fig, "20_follow_ups.png")


def launch_figure() -> None:
    ev, est, s = _read("launch_event.csv"), _read("launch_estimates.csv"), _summary()["advanced"]["launch"]
    fig, (left, right) = _figure(11.4, 3.6, "The Sindh agent launch, without a randomised test", ncols=2, gridspec_kw={"width_ratios": [3, 2.6]})
    left.axhline(0, color=MUTED, linewidth=1)
    left.axvline(6.5, color=INK2, linewidth=1)
    left.text(6.55, ev["ci_high"].max(), " launch, 1 July", fontsize=8, color=INK2, va="top")
    for row in ev.itertuples():
        if row.reference:
            left.plot(row.month, 0, "o", ms=6, color="white", markeredgecolor=BLUE, markeredgewidth=1.6)
        else:
            left.vlines(row.month, row.ci_low, row.ci_high, color=BLUE, linewidth=1.6)
            left.plot(row.month, row.estimate, "o", ms=5.5, color=BLUE)
    left.set_xticks(ev["month"], [pd.Timestamp(2025, m, 1).strftime("%b") for m in ev["month"]])
    left.yaxis.set_major_formatter(PP)
    left.set_ylabel("Sindh minus other provinces,\nagainst June (points)")
    left.set_title("Event study: cash-in among new accounts, by month of verification")
    left.grid(axis="x", visible=False)
    e = est.iloc[::-1].reset_index(drop=True)
    y = np.arange(len(e))
    right.axvline(0, color=MUTED, linewidth=1)
    for yi, row in zip(y, e.itertuples()):
        _interval(right, yi, row.estimate, row.ci_low, row.ci_high, color=BLUE if row.kind == "estimate" else MUTED)
    right.set_yticks(y, [textwrap(t, 34) for t in e["test"]], fontsize=8)
    right.xaxis.set_major_formatter(PP)
    right.set_title("Difference-in-differences, and placebo launches")
    right.grid(axis="y", visible=False)
    right.tick_params(axis="y", length=0)
    _note(fig, f"Linear probability models with province and month fixed effects, women and channel; 95% intervals. Joint test that "
               f"the months before July are zero: p = {s['pretrend_p']:.2f}. Simulated data.")
    _save(fig, "21_sindh_launch.png")


def uplift_truth() -> None:
    c, s = _read("uplift_check.csv"), _summary()["uplift_check"]
    fig, ax = _figure(7.6, 3.6, "Checked against each user's planted uplift")
    ax.plot(c["share"], c["oracle_kept"], color=INK, linewidth=1.4, label="Knowing each user's true uplift")
    ax.plot(c["share"], c["proportional_true_kept"], color=BLUE, marker="o", ms=4, label="One model, effect proportional to usual use")
    ax.plot(c["share"], c["two_models_true_kept"], color=ORANGE, marker="o", ms=4, label="Two models, one per arm")
    ax.plot([0, 1], [0, 1], color=MUTED, linewidth=1, label="Remind at random")
    ax.axvline(s["target_share"], color=GRID, linewidth=1)
    ax.xaxis.set_major_formatter(SHARE)
    ax.yaxis.set_major_formatter(SHARE)
    ax.set_xlabel("Share of users reminded")
    ax.set_ylabel("Share of the true extra bill payments kept")
    ax.legend(loc="lower right", fontsize=8)
    _note(fig, f"Reminding the top {s['target_share']:.0%}: the proportional model keeps {s['true_kept_proportional']:.0%} of the true "
               f"extra bill payments, the two-model approach {s['true_kept_two_models']:.0%}, perfect knowledge {s['oracle_kept']:.0%}. "
               f"Rank correlation with the truth: {s['spearman_proportional']:.2f} and {s['spearman_two_models']:.2f}.")
    _save(fig, "22_uplift_truth.png")


def textwrap(text: str, width: int) -> str:
    import textwrap as tw
    return "\n".join(tw.wrap(text, width))


FIGURES = [funnel, segments, gender_gap, over_the_year, cohorts, survival, churn_drivers, channel_value, experiment1,
           experiment1_segments, experiment2, peeking, recovery, repeats, calibration, sequential, bayesian, uplift_figure,
           adjustment_figure, follow_ups_figure, launch_figure, uplift_truth]


def make_all() -> None:
    _style()
    for draw in FIGURES:
        draw()
    print(f"[charts] {len(FIGURES)} figures in {config.FIGURES.relative_to(config.ROOT)}")
