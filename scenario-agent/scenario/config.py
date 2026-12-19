"""Every assumption the Scenario agent uses. Change values here, nowhere else."""
from pathlib import Path

DATA_PATH = Path(__file__).resolve().parent.parent / "tests" / "data" / "FinSight_Intake_TestSet.xlsx"

MODEL = "claude-opus-5-5"
EFFORT = "medium"

# Home loan
LOAN_RATE_PCT = 8.5
LOAN_YEARS = 20
LOAN_START_IN_MONTHS = 12      # "next year"
MAX_EMI_TO_INCOME_PCT = 50     # banks cap all EMIs at this share of net income

# City cost multipliers, applied to rent and to other spending. A user who pays no rent keeps paying none.
CITY_COST = {
    "bengaluru": {"rent": 1.4, "spending": 1.15},
}
CITY_ALIASES = {"bangalore": "bengaluru", "blr": "bengaluru"}

# Goals
GOAL_RETURN_PCT = 7.0          # yearly return on money saved for goals; no inflation
EMERGENCY_FUND_MONTHS = 6      # x average monthly outflow (rent + EMIs + family + card bill + spending)
MAX_MONTHS = 600               # beyond 50 years a goal counts as unreachable
