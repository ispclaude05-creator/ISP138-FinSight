import sys
from pathlib import Path

AGENTS = Path(__file__).resolve().parents[1]
for d in ("01 Intake Agent", "02 Scenario Agent", "03 Explainer Agent", "04 Compliance Guard"):
    sys.path.insert(0, str(AGENTS / d))
