"""Run FinSight's current text reader (the fallback, no AI, no network) on every PDF and compare it with the ground truth.
Read-only: it imports the intake agent and changes nothing. Failures here are findings about the app, not the dataset.

Usage: python3 parser_baseline.py     (needs the intake agent's requirements.txt)"""
import json
import sys
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT.parents[2] / "01 Intake Agent"))
from intake.pipeline import Unreadable, draft  # noqa: E402

print("| ID | Rows found / expected | Rows with right date, amount and sign | Category right (of those) | Opening | Closing | App's quality status |\n|---|---|---|---|---|---|---|")
for path in sorted((ROOT / "ground_truth").glob("*.json")):
    gt = json.loads(path.read_text(encoding="utf-8"))
    try:
        d = draft((ROOT / gt["pdf_file"]).read_bytes(), use_claude=False)
    except Unreadable:
        print(f"| {gt['statement_id']} | 0 / {len(gt['transactions'])} | 0% | n/a | no | no | Unreadable (no text layer) |")
        continue
    pool = {}
    for t in gt["transactions"]:
        pool.setdefault((t["date"], round((t["credit"] or 0) - (t["debit"] or 0), 2)), []).append(t)
    hit = Counter()
    for line in d["lines"]:
        same = pool.get((line["date"], line["amount"]))
        if same:
            t = next((x for x in same if x["balance"] == line["balance"]), same[0])
            same.remove(t)
            hit["row"] += 1
            hit["cat"] += t["category"] == line["category"]
    n, h = len(gt["transactions"]), d["header"]
    ok = lambda k: "yes" if h[k] == gt[k] else f"no ({h[k]})"
    print(f"| {gt['statement_id']} | {len(d['lines'])} / {n} | {hit['row'] / n:.0%} | {hit['cat'] / hit['row']:.0%} |" if hit["row"] else
          f"| {gt['statement_id']} | {len(d['lines'])} / {n} | 0% | n/a |", ok("opening_balance"), "|", ok("closing_balance"), "|", d["quality"]["status"], "|")
