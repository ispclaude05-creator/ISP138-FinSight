"""python -m scenario --case S02 [--question "..."] [--json]"""
import argparse
import json

from .agent import answer
from .profile import load_profile

ap = argparse.ArgumentParser(prog="python -m scenario")
ap.add_argument("--case", required=True, help="case id from the test set, e.g. S02")
ap.add_argument("--question", help="custom what-if question (default: the case's own question)")
ap.add_argument("--json", action="store_true", help="print the full result, engine output included")
a = ap.parse_args()

out = answer(load_profile(a.case), a.question)
if a.json:
    print(json.dumps(out, ensure_ascii=False, indent=2))
else:
    print(f"Q: {out['question']}\nUnderstood as: {out['question_type']} {out['params'] or ''}\n")
    print(out["answer"])
    if out["fallback"]:
        print(f"\n[fallback: {out['fallback']}]")
