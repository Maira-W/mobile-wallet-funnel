"""Every setting of the project in one place: paths, the simulation's planted truths, the calibration targets' sources and the
experiment designs.

Two kinds of numbers live here, and the documents keep them apart:
  * REAL: figures read from the State Bank of Pakistan's branchless-banking statistics and the World Bank's Global Findex (in
    data/raw). They are not typed here; calibrate.py reads them from the files.
  * PLANTED: the simulation's own parameters, chosen to be plausible and marked as assumptions. The analysis never sees them; the
    tests check that it recovers them.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"
DOCS = ROOT / "docs"
FIGURES = DOCS / "figures"
DASHBOARD = ROOT / "dashboard"
NOTEBOOKS = ROOT / "notebooks"
TEMPLATES = Path(__file__).resolve().parent / "templates"
MANIFEST = RAW / "MANIFEST.json"

SEED = 20251231

# ---------------------------------------------------------------------------
# Real calibration sources (read by calibrate.py)
# ---------------------------------------------------------------------------
BB_QUARTERS = ("2025Q2", "2025Q3", "2025Q4", "2026Q1", "2026Q2")      # State Bank branchless-banking statistics in data/raw
BB_LATEST = "2026Q2"
BB_LABELS = {"2025Q2": "Apr-Jun 2025", "2025Q3": "Jul-Sep 2025", "2025Q4": "Oct-Dec 2025", "2026Q1": "Jan-Mar 2026", "2026Q2": "Apr-Jun 2026"}
FINDEX_FILE = RAW / "worldbank" / "findex_panel_pakistan_and_peers.json"
FINDEX_YEAR = 2024
# Findex indicators used: adults with an account (all, women, men), adults who own a mobile phone (all, women, men), mobile money
# account, made a digital payment, main phone is a smartphone.
FINDEX_USED = {"account.t.d": "Account", "account.t.d.1": "Account, women", "account.t.d.2": "Account, men",
               "con1": "Own a mobile phone", "con1.1": "Own a mobile phone, women", "con1.2": "Own a mobile phone, men",
               "mobileaccount.t.d": "Mobile money account", "g20.made": "Made a digital payment", "con9a": "Main mobile phone is a smartphone"}
PROVINCES = ["Punjab (Including ISB)", "Sindh", "Khyber Pakhtunkhwa", "Balochistan", "Azad Kashmir", "Gilgit-Baltistan"]
PROVINCE_SHORT = {"Punjab (Including ISB)": "Punjab", "Sindh": "Sindh", "Khyber Pakhtunkhwa": "KP", "Balochistan": "Balochistan",
                  "Azad Kashmir": "AJK", "Gilgit-Baltistan": "GB"}
ACTIVE_DAYS_SBP = 180      # the State Bank counts an account as active if opened or used in the last 180 days (see docs)

# ---------------------------------------------------------------------------
# The simulated app: when people install it
# ---------------------------------------------------------------------------
START = "2025-01-01"
END = "2025-12-31"                   # the data cut: nothing after this day is observed
INSTALLS = 80_000                    # installs over the year (PLANTED)
GROWTH = 1.6                         # daily installs at the end of the year relative to the start (PLANTED)
WEEKEND_FACTOR = 0.85                # Saturday and Sunday installs relative to a weekday (PLANTED)
EID_DAYS = ("2025-03-31", "2025-06-07")    # Eid ul-Fitr and Eid ul-Adha 2025: installs rise in the week before each (PLANTED)
EID_LIFT = 0.35

# Who installs (PLANTED, except the province mix and the women's share, which calibrate.py sets from the State Bank and Findex)
CHANNELS = {"Organic": 0.35, "Paid social": 0.25, "Referral": 0.20, "Agent-assisted": 0.20}

# ---------------------------------------------------------------------------
# The funnel: install -> registered (OTP) -> CNIC verified (an account) -> first cash-in -> first transaction (activated)
# Each step is a logistic model on the log-odds scale. PLANTED, except STEP2 female, which calibrate.py solves for.
# ---------------------------------------------------------------------------
STEPS = ["Installed", "Registered", "CNIC verified", "First cash-in", "First transaction"]
STEP_KEYS = ["installed", "registered", "verified", "funded", "activated"]
STEP1 = {"intercept": 1.45, "female": -0.05, "channel": {"Organic": 0.0, "Paid social": -0.55, "Referral": 0.30, "Agent-assisted": 1.60}}
STEP2 = {"intercept": 0.85, "channel": {"Organic": 0.0, "Paid social": -0.15, "Referral": 0.10, "Agent-assisted": 0.90}}
STEP3 = {"intercept": 1.05, "female": -0.30, "channel": {"Organic": 0.0, "Paid social": -0.20, "Referral": 0.15, "Agent-assisted": 0.70},
         "province": {"Punjab (Including ISB)": 0.0, "Sindh": -0.05, "Khyber Pakhtunkhwa": -0.15, "Balochistan": -0.55,
                      "Azad Kashmir": -0.20, "Gilgit-Baltistan": -0.60}}
STEP4 = {"intercept": 2.20, "female": -0.10, "channel": {"Organic": 0.0, "Paid social": -0.10, "Referral": 0.10, "Agent-assisted": -0.30}}
# Days from one step to the next for those who make it (PLANTED): a log-normal with this median and spread
STEP_DELAY = {"registered": (0.05, 1.2), "verified": (0.8, 1.3), "funded": (3.0, 1.1), "activated": (1.5, 1.2)}
WINDOW_DAYS = 30                     # a step counts only if it happens within 30 days of the step before

# ---------------------------------------------------------------------------
# After activation: who keeps using the wallet (PLANTED; the base churn is solved by calibrate.py)
# ---------------------------------------------------------------------------
FIRST_TYPE = {"P2P transfer": 0.40, "Mobile top-up": 0.28, "Bill payment": 0.20, "Merchant payment": 0.12}
CHURN_FACTOR = {"first_type": {"P2P transfer": 1.00, "Mobile top-up": 1.25, "Bill payment": 0.70, "Merchant payment": 0.90},
                "channel": {"Organic": 1.00, "Paid social": 1.20, "Referral": 0.90, "Agent-assisted": 1.15},
                "female": 1.05}
ACTIVE_WHILE_ENGAGED = 0.88          # chance an engaged user transacts in a given month (PLANTED)
TXN_SHAPE = 1.6                      # transactions a month when active: Poisson with a gamma-distributed mean (PLANTED)
TXN_MEAN = 9.0
TYPE_MIX = {"P2P transfer": 0.38, "Mobile top-up": 0.27, "Bill payment": 0.17, "Merchant payment": 0.08, "Cash-out": 0.10}
CHURN_DEFINITION_MONTHS = 2          # the analysis calls a user churned after two calendar months without a transaction

# ---------------------------------------------------------------------------
# Experiment 1: a simpler CNIC check for new users (randomised by install)
# ---------------------------------------------------------------------------
EXP1 = {"name": "Simpler CNIC check", "start": "2025-09-01", "end": "2025-10-31", "share_treated": 0.5,
        "effect_logit": 0.30, "extra_female_logit": 0.30,          # PLANTED: the change helps everyone, women more
        "fraud_control": 0.008, "fraud_treated": 0.010,            # PLANTED guardrail: a few more accounts flagged for fraud
        "primary": "activated within 30 days of install", "alpha": 0.05, "power": 0.80,
        "fraud_margin": 0.005}             # decision rule: the fraud-flag rate may not rise by more than 0.5 percentage points
# Experiment 2: a bill-payment reminder with a small cashback, for users already active (randomised by user on 1 October)
EXP2 = {"name": "Bill-payment reminder", "pre_month": 9, "month": 10,     # September is the pre-period (for CUPED), October the test
        "effect_relative": 0.15,                                          # PLANTED: +15% on a user's usual bill payments that month
        "alpha": 0.05}
PEEKING = {"simulations": 2000, "seed": 7}
# The experiment analysis repeated on other simulated years: same planted truths, different random draws (seeds 1001 to 1020)
REPEATS = {"runs": 20, "first_seed": 1001}

# ---------------------------------------------------------------------------
# The second layer
# ---------------------------------------------------------------------------
# A launch the team did not randomise: more cash-in agents in Sindh from 1 July 2025. It raises the log-odds of a first cash-in
# for accounts verified in Sindh from that day on (PLANTED). The analysis compares Sindh with the other provinces before and after
# (difference-in-differences) on accounts verified from January to November, whose 30 days to cash in all end before the data cut.
LAUNCH = {"name": "More cash-in agents in Sindh", "province": "Sindh", "start": "2025-07-01", "effect_logit": 0.40,
          "last_month": 11, "reference_month": 6, "placebo_month": 4}
SEQUENTIAL = {"look_every_days": 7, "simulations": 2000, "seed": 8}   # weekly looks (O'Brien-Fleming) or daily ones (mSPRT)
BAYES = {"draws": 200_000, "seed": 9, "fraud_costs": (5, 10, 20, 50)}  # one fraud flag costs as much as this many first transactions
UPLIFT = {"folds": 2, "seed": 10, "target_share": 0.3}                  # the reminder sent to this share of users, by predicted uplift

# ---------------------------------------------------------------------------
# Analysis settings
# ---------------------------------------------------------------------------
CONFIDENCE = 0.95
MIN_SEGMENT = 200                   # a segment with fewer installs is shown but not ranked

# Colours shared by the figures and the dashboard. The four series colours (always used in this order) were checked with a
# colour-vision-deficiency validator in both themes: neighbours stay apart under protanopia and deuteranopia, and the first
# three stay apart in any pairing. Aqua and yellow are under 3:1 contrast on white, so charts that use them label the marks.
SERIES = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100"]            # blue, orange, aqua, yellow (light theme)
SERIES_DARK = ["#3987e5", "#d95926", "#199e70", "#c98500"]       # the same hues stepped for the dark theme
RAMP = ["#cde2fb", "#b7d3f6", "#9ec5f4", "#86b6ef", "#6da7ec", "#5598e7", "#3987e5", "#2a78d6", "#256abf", "#1c5cab",
        "#184f95", "#104281", "#0d366b"]                          # one hue, light to dark, for magnitudes (heatmap)
INK = {"light": {"surface": "#ffffff", "primary": "#0b0b0b", "secondary": "#52514e", "muted": "#898781", "grid": "#e1e0d9",
                 "axis": "#c3c2b7"},
       "dark": {"surface": "#1a1a19", "primary": "#f0efec", "secondary": "#c3c2b7", "muted": "#898781", "grid": "#2c2c2a",
                "axis": "#383835"}}
PLOTLY_JS = "https://cdn.plot.ly/plotly-3.5.0.min.js"
REPO_URL = "https://github.com/Maira-W/mobile-wallet-funnel"
DASHBOARD_URL = "https://maira-w.github.io/mobile-wallet-funnel/"
