"""Writes ACQUISITION.md from sources.json (the single source of truth): the validated source registry, then the
acquisition manifest of everything not yet collected. Run from the knowledge folder:  python3 tools/manifest.py
(tests fail if ACQUISITION.md is out of date)."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
CAT = {"personal_finance": "Personal finance and budgeting", "banking_kyc": "Banking and KYC",
       "income_tax_salaried": "Income tax for salaried individuals", "savings_schemes": "Savings schemes (EPF, PPF, NPS, small savings)",
       "loans_emi": "Loans, interest rates and EMI", "deposit_insurance_protection": "Deposit insurance and consumer protection"}
WHY = {"blocked_by_site": "the site refused automated access", "no_response": "the site did not respond",
       "blocked_by_network": "not allowed by the build environment's network", "human_check_required": "the site asks for a human check"}


def cell(x):
    return str(x).replace("|", "/").replace("\n", " ") if x not in (None, "") else "—"


def dated(s):
    bits = [s["edition"], s["publication_date"] and f"published {s['publication_date']}", s["effective_period"] and f"applies: {s['effective_period']}"]
    return "; ".join(b for b in bits if b) or "—"


def render(sources):
    got = [s for s in sources if s["acquisition"]["status"] == "obtained"]
    todo = [s for s in sources if s["acquisition"]["status"] != "obtained"]
    reg = [s for s in sources if s["origin"]]
    out = ["# Validated source registry and acquisition manifest", "",
           "Generated from `sources.json` by `tools/manifest.py`; edit the JSON, not this file.", "",
           f"**{len(sources)} sources: {len(reg)} from the team register (`{reg[0]['origin']['register'] if reg else '—'}`), "
           f"{len(sources) - len(reg)} proposed by Claude and pending team review. {len(got)} collected, {len(todo)} to obtain. "
           "Verification: every source is DRAFT; only a named team member may set VERIFIED.**", "",
           "\"Collected\" means the file is archived in `sources/files/` with its SHA-256 (a web page is archived as the HTML fetched). "
           "\"Official\" and \"Currency\" are automated checks of the source, not human verification.", "",
           "## Part 1: validated source registry", ""]
    for cat, name in CAT.items():
        rows = [s for s in sources if cat == s["categories"][0]]
        if not rows:
            continue
        out += [f"### {name}", "", "| Row | ID | Authority | Document | Edition / date / period | Format | Access | Collected | Official | Currency | Findings | Verification |",
                "|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for s in sorted(rows, key=lambda s: (s["origin"] is None, (s["origin"] or {}).get("row") or 0, s["priority"], s["id"])):
            a, v, o = s["acquisition"], s["validation"], s["origin"]
            row = ("found" if o["row"] is None else o["row"]) if o else "Claude"
            acc = a["access_check"]["result"] + (f" ({a['access_check']['http_status']})" if a["access_check"]["http_status"] else "") if a["access_check"] else "not fetched"
            col = f"yes: `{a['file']}`" if a["status"] == "obtained" else "no"
            off = {True: "yes", False: "no", None: "not checked"}[v["official"]]
            out.append(f"| {row} | `{s['id']}` | {s['authority']} | {cell(s['title'])} | {cell(dated(s))} | {cell(s['format'])} | {acc} | {col} | {off} | "
                       f"{v['currency']} | {cell(v['findings'])} | {s['verification']['status']} |")
        out.append("")
    out += ["## Part 2: acquisition manifest (not yet collected)", "",
            "Download each document from the official site, save it as `sources/files/<id>.pdf` (print a web page to PDF), then in "
            "`sources.json` set `acquisition`: `status` = `obtained`, the exact `url`, `url_confirmed` = true, `url_checked_on`, `file`, "
            "`sha256` (`sha256sum sources/files/<id>.pdf`), `retrieved_on`, `retrieved_by`. Read `title`, `edition`, `publication_date` and "
            "`effective_period` off the document itself. Run `python3 tools/manifest.py` and commit.", "",
            "| Pri | ID | Authority | Document | URL or where to find it | Why not collected | Check on download |", "|---|---|---|---|---|---|---|"]
    for s in sorted(todo, key=lambda s: (s["priority"], s["origin"] is None, s["authority"], s["id"])):
        a = s["acquisition"]
        where = f"{a['url']}" if a["url"] else f"{a['official_site']}: {a['where_to_find']}"
        why = WHY.get((a["access_check"] or {}).get("result"), "not downloaded yet" if a["url_confirmed"] else "exact URL not yet found")
        if (s["notes"] or "").count("rbidocs"):
            why += "; the RBI PDF server asks for a human check (text is on the rbi.org.in page)"
        out.append(f"| {s['priority']} | `{s['id']}` | {s['authority']} | {cell(s['title'])} | {cell(where)} | {why} | {cell(s['supersession_check'])} |")
    out.append("")
    return "\n".join(out)


if __name__ == "__main__":
    (HERE / "ACQUISITION.md").write_text(render(json.loads((HERE / "sources.json").read_text())))
