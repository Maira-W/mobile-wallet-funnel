"""The figures in docs/figures, drawn from the tables in data/processed.

Figures 01 to 12 show what the analysis found, as a product team would see it: the planted truth appears only in 13 to 15,
which check the analysis and the simulation.
"""

from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402
from matplotlib.dates import DateFormatter  # noqa: E402
from matplotlib.ticker import FuncFormatter, PercentFormatter  # noqa: E402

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


def _note(fig, text: str) -> None:
    fig.text(0.01, -0.01, text, ha="left", va="top", fontsize=8, color=MUTED, wrap=True)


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
    ax.set_xlabel("(estimate minus planted value) / standard error; the shaded band is where a 95% interval covers the truth")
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
                  "exp2_cuped": "Effect on bill payments per user, CUPED"}
    main = rec.set_index("quantity")["distance_se"]
    fig, ax = _figure(9.6, 4.0, "The experiments on 20 more simulated years: where each estimate landed")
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


FIGURES = [funnel, segments, gender_gap, over_the_year, cohorts, survival, churn_drivers, channel_value, experiment1,
           experiment1_segments, experiment2, peeking, recovery, repeats, calibration]


def make_all() -> None:
    _style()
    for draw in FIGURES:
        draw()
    print(f"[charts] {len(FIGURES)} figures in {config.FIGURES.relative_to(config.ROOT)}")
