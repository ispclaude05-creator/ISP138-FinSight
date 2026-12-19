"""Compare Reader A (text layer / Tesseract) with Reader B (Claude).

- A line both readers agree on (same date and amount) is confirmed.
- A line they read differently, or that only one of them found, becomes a question for the user.
- If the user doesn't answer, Claude's reading wins: its value is the default answer.
"""
from datetime import date
from difflib import SequenceMatcher

MIN_AGREEMENT = 0.3   # below this, Reader A clearly couldn't parse the layout: don't ask about every line


def _sim(a, b):
    return SequenceMatcher(None, a.upper(), b.upper()).ratio()


def _days(a, b):
    try:
        return abs((date.fromisoformat(a) - date.fromisoformat(b)).days)
    except ValueError:
        return 99


def _line(t, source):
    return {"date": t["date"], "description": t["description"], "amount": t["amount"],
            "balance": t.get("balance"), "source": source}


def reconcile(a: list, b: list | None):
    """Returns (lines, mode). Each line: {date, description, amount, balance, status, alt?, claude?}.
    status: matched | mismatch | only_claude | only_tesseract | single
    For mismatch, `alt` holds Reader A's version; the line itself holds Claude's (the default)."""
    if b is None:
        return [{**_line(t, "tesseract"), "status": "single"} for t in a], "tesseract_only"
    if not a:
        return [{**_line(t, "claude"), "status": "single", "claude": t} for t in b], "claude_only"

    used_a, out = set(), [None] * len(b)
    for i, tb in enumerate(b):                       # 1. exact: same date and amount
        best = max((j for j, ta in enumerate(a) if j not in used_a and ta["date"] == tb["date"]
                    and abs(ta["amount"] - tb["amount"]) < 0.01),
                   key=lambda j: _sim(a[j]["description"], tb["description"]), default=None)
        if best is not None:
            used_a.add(best)
            out[i] = {**_line(tb, "both"), "description": a[best]["description"] or tb["description"],
                      "status": "matched", "claude": tb}
    agreed = sum(1 for x in out if x)
    if agreed < MIN_AGREEMENT * max(len(a), len(b)):
        return [{**_line(t, "claude"), "status": "single", "claude": t} for t in b], "claude_only"

    for i, tb in enumerate(b):                       # 2. same line, read differently
        if out[i]:
            continue
        best = max((j for j in range(len(a)) if j not in used_a and _days(a[j]["date"], tb["date"]) <= 3
                    and (_sim(a[j]["description"], tb["description"]) > 0.6 or a[j]["date"] == tb["date"])),
                   key=lambda j: (_sim(a[j]["description"], tb["description"]), -_days(a[j]["date"], tb["date"])),
                   default=None)
        if best is not None:
            used_a.add(best)
            out[i] = {**_line(tb, "claude"), "status": "mismatch", "alt": _line(a[best], "tesseract"), "claude": tb}
        else:
            out[i] = {**_line(tb, "claude"), "status": "only_claude", "claude": tb}
    for j, ta in enumerate(a):                       # 3. lines only Reader A found
        if j not in used_a:
            out.append({**_line(ta, "tesseract"), "status": "only_tesseract"})
    out.sort(key=lambda x: x["date"])
    return out, "both"


def compare_headers(ha: dict, hb: dict | None):
    """Header fields both readers have but read differently. Claude's value is the default."""
    if not hb:
        return dict(ha), []
    merged, diffs = {}, []
    for k in ("holder", "currency", "period_start", "period_end", "opening_balance", "closing_balance",
              "statement_type"):
        va, vb = ha.get(k), hb.get(k)
        merged[k] = vb if vb is not None else va
        if va is not None and vb is not None and (abs(va - vb) > 0.01 if isinstance(va, float | int)
                                                   and isinstance(vb, float | int) else str(va) != str(vb)):
            diffs.append({"field": k, "tesseract": va, "claude": vb})
    return merged, diffs
