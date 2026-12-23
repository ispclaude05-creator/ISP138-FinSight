"""Writes ACQUISITION.md, the readable acquisition manifest, from sources.json (the single source of truth).
Run from the knowledge folder:  python3 tools/manifest.py   (tests fail if ACQUISITION.md is out of date)."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
CAT = {"personal_finance": "Personal finance and budgeting", "banking_kyc": "Banking and KYC",
       "income_tax_salaried": "Income tax for salaried individuals", "savings_schemes": "Savings schemes (EPF, PPF, NPS, small savings)",
       "loans_emi": "Loans, interest rates and EMI", "deposit_insurance_protection": "Deposit insurance and consumer protection"}


def render(sources):
    got = sum(s["acquisition"]["status"] == "obtained" for s in sources)
    seen = sum(s["acquisition"]["url_confirmed"] for s in sources)
    out = ["# Source acquisition manifest", "",
           "Generated from `sources.json` by `tools/manifest.py`; edit the JSON, not this file.", "",
           f"**{len(sources)} documents, {got} obtained, {seen} with an exact URL confirmed on the authority's own website.** "
           "P1 = needed for V1. For the others, the entry names the official site and where to look: the Income Tax Department "
           "and EPFO sites refused automated access, and the NSI, Department of Economic Affairs and Gazette sites did not respond. "
           "RBI PDFs on rbidocs.rbi.org.in ask for a human check before download; the same text is on the rbi.org.in page given. "
           "Expected dates in the notes are unconfirmed and must be read off the document.", "",
           "## How to add a document", "",
           "1. Download the official PDF from the authority's own website (no third-party copies).",
           "2. Save it as `sources/files/<id>.pdf` (for a web page, print it to PDF).",
           "3. In `sources.json`, set `acquisition`: `status` = `obtained`, the exact `url`, `url_confirmed` = true, `file`, "
           "`sha256` (`sha256sum sources/files/<id>.pdf`), `retrieved_on`, `retrieved_by`. Correct `title`, `reference` and "
           "`publication_date` from the document itself.",
           "4. If it replaces an older document, say so in `notes` and obtain the replacement.",
           "5. Run `python3 tools/manifest.py`, commit both files.", ""]
    for cat, name in CAT.items():
        rows = [s for s in sources if cat == s["categories"][0]]
        out += [f"## {name}", "", "| Pri | ID | Authority | Document | Where to find it (official site) | Needed for | Status |", "|---|---|---|---|---|---|---|"]
        for s in sorted(rows, key=lambda s: (s["priority"], s["id"])):
            a = s["acquisition"]
            where = (f"**{a['url']}** (confirmed {a['url_checked_on']}). " if a["url_confirmed"] else f"{a['official_site']}: ") + a["where_to_find"]
            note = f" _{s['notes']}_" if s["notes"] else ""
            out.append(f"| {s['priority']} | `{s['id']}` | {s['authority']} | {s['title']}.{note} Check: {s['supersession_check']} | "
                       f"{where} | {'; '.join(s['needed_for'])} | {a['status']} |")
        out.append("")
    return "\n".join(out)


if __name__ == "__main__":
    (HERE / "ACQUISITION.md").write_text(render(json.loads((HERE / "sources.json").read_text())))
