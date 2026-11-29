"""The interactive dashboard: one HTML file with the data inside, Plotly from a CDN, and no server. It shows the same tables as the
documents, and the same sentences (docs.statements), so the two cannot disagree."""

from __future__ import annotations

import json
import math

import pandas as pd

from . import config, docs

PAGE = config.TEMPLATES / "dashboard.html"
TABLES = {"funnel": "funnel_overall", "segments": "funnel_segments", "monthly": "funnel_monthly", "daily": "daily_installs",
          "gap": "gender_gap", "timeTo": "time_to_step", "days": "days_to_activation", "drivers": "step_drivers", "mau": "mau",
          "cohorts": "retention_cohorts", "survival": "survival", "churn": "churn_drivers", "value": "channel_value", "usage": "usage",
          "exp1": "exp1_metrics", "exp1Seg": "exp1_segments", "exp1Int": "exp1_interactions", "exp1Model": "exp1_gender_model",
          "exp2": "exp2_metrics", "peeking": "peeking", "recovery": "truth_recovery", "repeats": "repeat_runs",
          "repeatSummary": "repeat_summary", "calibration": "calibration", "sbp": "sbp_quarters",
          "seqDesigns": "seq_designs", "seqReplay": "seq_replay", "bayesValue": "bayes_value", "upliftTenths": "uplift_tenths",
          "upliftCurve": "uplift_curve", "upliftCheck": "uplift_check", "adjustment": "adjustment", "perTransaction": "per_transaction",
          "followUps": "follow_ups", "launchCells": "launch_cells", "launchEstimates": "launch_estimates", "launchEvent": "launch_event"}


def _records(frame: pd.DataFrame, digits: int = 6) -> list[dict]:
    return json.loads(frame.round(digits).to_json(orient="records"))


def _clean(value):
    """Strict JSON has no NaN or infinity, so a number that could not be worked out travels as null."""
    if isinstance(value, dict):
        return {key: _clean(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_clean(item) for item in value]
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def payload() -> dict:
    s = docs.summary()
    out = {key: _records(pd.read_csv(config.PROCESSED / f"{name}.csv")) for key, name in TABLES.items()}
    out.update(stats=s, text=docs.statements(s), memo=docs.memo_parts(s), steps=list(config.STEPS), eid=list(config.EID_DAYS),
               channels=list(config.CHANNELS), firstTypes=list(config.FIRST_TYPE), alpha=config.EXP1["alpha"],
               power=config.EXP1["power"], window=config.WINDOW_DAYS, margin=config.EXP1["fraud_margin"],
               launch={"name": config.LAUNCH["name"], "start": config.LAUNCH["start"], "reference": config.LAUNCH["reference_month"]},
               links={"repo": config.REPO_URL, "memo": f"{config.REPO_URL}/blob/main/docs/recommendation_memo.md",
                      "method": f"{config.REPO_URL}/blob/main/docs/methodology.md",
                      "simulation": f"{config.REPO_URL}/blob/main/docs/simulation_and_data.md",
                      "notebook": f"{config.REPO_URL}/blob/main/notebooks/wallet_funnel_walkthrough.ipynb"})
    return _clean(out)


def render() -> str:
    page = PAGE.read_text(encoding="utf-8")
    data = json.dumps(payload(), separators=(",", ":"), allow_nan=False)
    return page.replace("__PLOTLY__", config.PLOTLY_JS).replace("__DATA__", data.replace("</", "<\\/"))


def build() -> None:
    config.DASHBOARD.mkdir(parents=True, exist_ok=True)
    (config.DASHBOARD / "dashboard.html").write_text(render(), encoding="utf-8", newline="\n")
    (config.ROOT / "index.html").write_text(
        '<!doctype html><html lang="en"><meta charset="utf-8"><meta http-equiv="refresh" content="0; url=dashboard/dashboard.html">'
        '<title>Mobile-wallet funnel</title><p><a href="dashboard/dashboard.html">Open the dashboard</a></p></html>\n',
        encoding="utf-8", newline="\n")
    print(f"[dashboard] {(config.DASHBOARD / 'dashboard.html').stat().st_size / 1e3:,.0f} kB")
