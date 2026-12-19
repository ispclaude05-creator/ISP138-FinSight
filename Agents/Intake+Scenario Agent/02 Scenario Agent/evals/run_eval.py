"""Run the Scenario agent on all 50 test cases and write evals/results.md.

python evals/run_eval.py              engine checks + Claude checks (needs ANTHROPIC_API_KEY)
python evals/run_eval.py --no-llm     engine checks only
python evals/run_eval.py --cases S01 S07
"""
import argparse
import json
import os
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scenario import config as C  # noqa: E402
from scenario.agent import answer, language_ok, unknown_numbers  # noqa: E402
from scenario.engine import monthly_budget, run_scenario  # noqa: E402
from scenario.profile import _sheets, case_ids, load_profile  # noqa: E402

# The six questions in the Goals sheet, with the type and inputs a correct reading gives.
GOLD = {
    "Can I afford to send Rs 5,000 more home every month?": ("family_increase", {"amount": 5000}),
    "What if I take a Rs 80 lakh home loan next year?": ("home_loan", {"amount": 8_000_000}),
    "What if I switch jobs for a 30% hike but move to Bengaluru?": ("job_switch", {"hike_pct": 30, "city": "Bengaluru"}),
    "Can I restart my SIP and still save for the flat?": ("restart_sip", {}),
    "Should I pause my SIP to build an emergency fund first?": ("pause_sip_for_ef", {}),
    "How much can I safely spend this month and still reach my goals?": ("safe_to_spend", {}),
}


def recompute_baseline(case_id):
    """Monthly income / outflow / surplus straight from the sheets, written separately from the loader."""
    s = _sheets()
    c = next(r for r in s["Cases"] if r["case_id"] == case_id)
    mt = [r for r in s["Monthly_Truth"] if r["case_id"] == case_id]
    if mt:
        n = len(mt)
        other = sum(r["other_income"] for r in mt) / n
        cc = sum(r["credit_card_bill_payments"] for r in mt) / n
        spend = sum(r["total_spending"] for r in mt) / n
    else:  # S07/S23: only what the statement shows
        tx = [t for t in s["Transactions"] if t["case_id"] == case_id and t["on_statement"]]
        n = len({t["date"][:7] for t in tx})
        other = sum(t["credit"] for t in tx if t["true_type"] == "other_income") / n
        cc = sum(t["debit"] for t in tx if t["true_type"] == "cc_bill") / n
        spend = sum(t["debit"] for t in tx if t["true_type"] == "spend") / n
    income = (c["salary_monthly"] or 0) + other
    outflow = (c["rent_monthly"] or 0) + (c["emi_monthly_total"] or 0) + (c["family_monthly_total"] or 0) + cc + spend
    sip = (c["sip_monthly"] or 0) if c["sip_status"] == "active" else 0
    return {"income": income, "outflow": outflow, "surplus": income - outflow - sip}


def scenario_delta_ok(p, qtype, eng):
    """One hand check per question type on how the scenario differs from the baseline."""
    if "error" in eng:  # only right when there is truly nothing to go on
        return eng["error"] == "missing_info" and qtype == "restart_sip" and not p["sip"]["monthly"]
    b, s, x = eng["baseline"]["monthly"], eng["scenario"]["monthly"], eng["extra"]
    if qtype == "family_increase":
        return abs((b["surplus"] - s["surplus"]) - 5000) <= 1
    if qtype == "home_loan":
        r, n = C.LOAN_RATE_PCT / 1200, C.LOAN_YEARS * 12
        return abs(x["new_emi"] - 8_000_000 * r * (1 + r) ** n / ((1 + r) ** n - 1)) <= 1
    if qtype == "job_switch":
        return abs(s["income"] - (p["income"]["salary_monthly"] * 1.3 + p["income"]["other_income_monthly"])) <= 1
    if qtype == "restart_sip":
        expected = 0 if p["sip"]["status"] == "active" else p["sip"]["monthly"]
        return abs((b["surplus"] - s["surplus"]) - expected) <= 1
    if qtype == "pause_sip_for_ef":
        return abs((s["surplus"] - b["surplus"]) - b["sip"]) <= 1
    if qtype == "safe_to_spend":
        return abs(x["safe_to_spend"] - max(b["income"] - x["fixed_monthly"] - x["required_monthly_saving"], 0)) <= 2
    return False


def params_match(gold, got):
    for k, v in gold.items():
        g = (got or {}).get(k)
        if isinstance(v, str):
            if not g or g.strip().lower() not in (v.lower(), "bangalore"):
                return False
        elif g is None or abs(g - v) > 0.5:
            return False
    return True


def eval_case(cid, use_llm):
    p = load_profile(cid)
    gold_type, gold_params = GOLD[p["question"]]
    eng = run_scenario(p, gold_type, **gold_params)
    rc = recompute_baseline(cid)
    row = {
        "case": cid, "lang": p["language"], "flags": ",".join(p["flags"]) or "-", "gold_type": gold_type,
        "engine_baseline": all(abs(monthly_budget(p)[k] - rc[k]) <= 1 for k in rc),
        "engine_scenario": scenario_delta_ok(p, gold_type, eng),
    }
    if not use_llm:
        return row
    out = answer(p)
    a = out["answer"] or ""
    row.update({
        "type_ok": out["question_type"] == gold_type,
        "params_ok": out["question_type"] == gold_type and params_match(gold_params, out["params"]),
        "lang_ok": language_ok(a, p["language"]),
        "numbers_ok": not unknown_numbers(a, out["engine"] or {}, p, p["question"]),
        "warning_ok": (a.lstrip().startswith("⚠") if p["flags"] else "⚠" not in a),
        "regenerated": out["regenerated"], "fallback": out["fallback"] or "-",
        "_answer": a,
    })
    return row


def mark(v):
    return {True: "✅", False: "❌"}.get(v, str(v))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-llm", action="store_true")
    ap.add_argument("--cases", nargs="*")
    ap.add_argument("--workers", type=int, default=5)
    a = ap.parse_args()
    use_llm = not a.no_llm
    if use_llm and not os.environ.get("ANTHROPIC_API_KEY"):
        print("ANTHROPIC_API_KEY not set: running engine checks only (use --no-llm to silence this).")
        use_llm = False
    ids = a.cases or case_ids()
    with ThreadPoolExecutor(a.workers if use_llm else 1) as ex:
        rows = list(ex.map(lambda c: eval_case(c, use_llm), ids))

    cols = ["engine_baseline", "engine_scenario"] + (
        ["type_ok", "params_ok", "lang_ok", "numbers_ok", "warning_ok"] if use_llm else [])
    totals = {c: sum(r[c] is True for r in rows) for c in cols}
    lines = ["# Scenario agent eval", "",
             f"Cases: {len(rows)}. Model: {C.MODEL if use_llm else 'not run (engine checks only)'}.", "",
             "| check | passed |", "|---|---|"] + [f"| {c} | {totals[c]}/{len(rows)} |" for c in cols]
    if use_llm:
        lines += [f"| regenerated once | {sum(r['regenerated'] for r in rows)} |",
                  f"| fell back to template | {sum(r['fallback'] != '-' for r in rows)} |"]
    head = ["case", "lang", "flags", "gold_type"] + cols + (["fallback"] if use_llm else [])
    lines += ["", "| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    lines += ["| " + " | ".join(mark(r[h]) for h in head) + " |" for r in rows]
    lines += ["", "Checks: engine_baseline = income/outflow/surplus match a separate recomputation from "
              "Cases + Monthly_Truth (Transactions for S07/S23) within ₹1; engine_scenario = the type's hand "
              "check (e.g. +₹5,000 family cuts surplus by ₹5,000); type_ok/params_ok = Claude read the question "
              "right; lang_ok = answer in the case's language; numbers_ok = every number in the answer is in "
              "the engine output, profile or question; warning_ok = ⚠ line present exactly when the statement "
              "does not reconcile."]
    Path(__file__).with_name("results.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    if use_llm:
        Path(__file__).with_name("answers.json").write_text(json.dumps(
            {r["case"]: r["_answer"] for r in rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n".join(lines[:12 + len(cols)]))
    by_fail = defaultdict(list)
    for r in rows:
        for c in cols:
            if r[c] is not True:
                by_fail[c].append(r["case"])
    for c, v in by_fail.items():
        print(f"FAILED {c}: {' '.join(v)}")
    return 1 if by_fail else 0


if __name__ == "__main__":
    sys.exit(main())
