"""Knowledge base: ingestion checks, serving rules and keyword retrieval. Read-only: it never edits entries or sources.

    python3 tools/kb.py check            every fact and passage against its archived source (exit 1 on any problem)
    python3 tools/kb.py search "query"   review-mode search: shows every match and why it cannot be served

Nothing here is wired into the agents yet (ADR-0011, phase 5)."""
import hashlib
import json
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import textify  # noqa: E402

KB = Path(__file__).resolve().parents[1]
FILES = KB / "sources" / "files"
_NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")
TAX_NOT_FOR = ("Income-tax Act, 2025", "Tax Year 2026-27")
# Text that reads as an instruction to the model: never stored as knowledge (RAG content must not steer the agents).
INJECTION = re.compile(r"ignore (all |the )?(previous|above|prior) instructions|system prompt|you are now|disregard .{0,20}instructions", re.I)


def load():
    sources = {s["id"]: s for s in json.loads((KB / "sources.json").read_text())}
    proposed = {s["id"]: s for s in json.loads((KB / "proposed_sources.json").read_text())}
    facts = [f for p in sorted((KB / "facts").glob("*.json")) for f in json.loads(p.read_text())]
    passages = [passage(p) for p in sorted((KB / "passages").glob("*/*.md"))]
    return sources, proposed, facts, passages


def passage(path):
    _, head, body = path.read_text().split("---\n", 2)
    return {**json.loads(head), "body": body.strip(), "path": str(path.relative_to(KB))}


def numbers(text):
    return {float(n.replace(",", "")) for n in _NUM.findall(str(text)) if n.replace(",", "").replace(".", "")}


def refs(e):
    return ([e["source"]] if "source" in e else e["sources"]) + e["corroborated_by"]


_pages = {}


def source_pages(s):
    if s["id"] not in _pages:
        _pages[s["id"]] = textify.pages(FILES / s["acquisition"]["file"])
    return _pages[s["id"]]


def file_problems(s):
    """An archived file must be complete and unchanged: hash and declared size both match."""
    a = s["acquisition"]
    f = FILES / (a["file"] or "")
    if a["status"] != "obtained" or not f.is_file():
        return [f"{s['id']}: not collected"]
    out = []
    if hashlib.sha256(f.read_bytes()).hexdigest() != a["sha256"]:
        out.append(f"{s['id']}: file changed or corrupted (SHA-256 mismatch)")
    declared = a["access_check"]["declared_bytes"]
    if f.stat().st_size != a["access_check"]["bytes"] or (declared is not None and f.stat().st_size != declared):
        out.append(f"{s['id']}: incomplete download (size differs from the server's)")
    return out


def problems(e, sources, proposed=(), facts=()):
    """Ingestion check for one fact or passage. An empty list means it may be stored as a DRAFT for human review."""
    out, kind = [], "fact" if "value" in e else "passage"
    for r in refs(e):
        sid = r["source_id"]
        if sid in proposed:
            out.append(f"{sid}: proposed source, PENDING_REVIEW: not eligible")
            continue
        s = sources.get(sid)
        if not s:
            out.append(f"{sid}: not in the source register")
            continue
        if bad := file_problems(s):
            out += bad
            continue
        want = {"url": s["acquisition"]["url"], "authority": s["authority"], "title": s["title_on_source"], "publication_date": s["publication_date"]}
        out += [f"{sid}: {k} is {r[k]!r}, register says {v!r}" for k, v in want.items() if r[k] != v]
        if e["retrieved_on"] != s["acquisition"]["retrieved_on"]:
            out.append(f"{sid}: retrieved_on differs from the archived file's")
        pages = source_pages(s)
        if s["format"] == "pdf":
            if not (r["page"] or "").isdigit() or not 1 <= int(r["page"]) <= len(pages):
                out.append(f"{sid}: page {r['page']!r} is not a page of the PDF")
                continue
            text = pages[int(r["page"]) - 1]
        else:
            text = pages[0]
        if textify.norm(r["quote"]) not in text:
            out.append(f"{sid}: quote not found {'on page ' + r['page'] if r['page'] else 'on the page'}")
        if INJECTION.search(r["quote"]):
            out.append(f"{sid}: quote reads as an instruction to the model")
    main = sources.get(refs(e)[0]["source_id"])
    if main:
        cur = main["validation"]["currency"]
        if kind == "fact" and cur == "outdated":
            out.append(f"{main['id']}: outdated source cannot supply a fact")
        if cur == "possibly_superseded" and not e["cross_check"]:
            out.append(f"{main['id']}: may be superseded: needs a cross_check against the later authority")
    if kind == "fact":
        stated = numbers(e["source"]["quote"])
        claimed = numbers(e["value"]) | numbers(e["rule"]) | {n for v in e["attributes"].values() for n in numbers(v)}
        if missing := sorted(claimed - stated):
            out.append(f"numbers not in the quote: {missing}")
    else:
        if INJECTION.search(e["body"]):
            out.append("body reads as an instruction to the model")
        by_id = {f["id"]: f for f in facts}
        out += [f"lists unknown fact {i}" for i in e["fact_ids"] if i not in by_id]
        allowed = {n for i in e["fact_ids"] if i in by_id for n in numbers(by_id[i]["value"]) | {x for v in by_id[i]["attributes"].values() for x in numbers(v)}}
        if stray := sorted(numbers(e["body"]) - allowed):
            out.append(f"body states numbers that are not listed facts: {stray}")
    if e["category"] == "income_tax_salaried":
        if not e["applies"]["assessment_years"] and not e["applies"]["financial_years"]:
            out.append("tax entry without its assessment or financial year")
        if not set(TAX_NOT_FOR) <= set(e["scope"]["not_for"]):
            out.append(f"tax entry must be scoped away from {TAX_NOT_FOR}")
    return out


def blockers(e, sources, proposed=(), today=None):
    """Why an entry cannot be served to users today. Empty only when a human verified it and everything it rests on."""
    today = (today or date.today()).isoformat()
    out = []
    if e["status"] != "VERIFIED":
        out.append(f"entry is {e['status']}: not human-verified")
    for r in refs(e):
        s = sources.get(r["source_id"])
        if not s:
            out.append(f"{r['source_id']}: {'proposed source, pending review' if r['source_id'] in proposed else 'not in register'}")
            continue
        if s["verification"]["status"] != "VERIFIED":
            out.append(f"{s['id']}: source not human-verified")
        if s["acquisition"]["status"] != "obtained":
            out.append(f"{s['id']}: source not collected")
    cur = sources.get(refs(e)[0]["source_id"], {}).get("validation", {}).get("currency")
    if cur in ("outdated", "unknown", "not_checked"):
        out.append(f"source currency is {cur}")
    cc = e["cross_check"]
    if cc and cc["status"] != "consistent":
        out.append(f"cross-check against {cc['against']} is {cc['status']}")
    if e["superseded_by"] or e["status"] in ("SUPERSEDED", "EXPIRED", "REJECTED"):
        out.append("superseded or expired")
    if e["review_by"] < today:
        out.append(f"past its review date ({e['review_by']})")
    a = e["applies"]
    if (a["from"] and a["from"] > today) or (a["to"] and a["to"] < today):
        out.append("not in force on this date")
    return list(dict.fromkeys(out))   # one reason per source, however often it is quoted


SYN = json.loads((KB / "synonyms.json").read_text())
_TERM = {w: k for k, ws in SYN.items() for w in [k, *ws]}


def terms(text):
    """Lower-case words plus the canonical term of any synonym phrase (English, Hindi or Hinglish)."""
    t = text.lower()
    found = set(re.findall(r"[a-z0-9]+|[\u0900-\u097f]+", t))
    found |= {_TERM[w] for w in _TERM if (w in found if " " not in w else w in t)}
    return found - STOP


STOP = set("a an the of to in for on and or is are be i my me what how much can do does it its this that with by from as at your you under per if not "
           "ki ka ke kya hai hain kitni kitna kaise se mera meri toh".split())


def search(query, mode="serve", today=None, limit=5, data=None):
    """Keyword and metadata retrieval. mode="serve" returns only entries with no blockers (what an agent may use);
    mode="review" returns every match with its blockers, for the team. Entries scoped away from the query are dropped."""
    sources, proposed, facts, passages = data or load()
    q = terms(query)
    hits = []
    for e in facts + passages:
        if any(x.lower() in query.lower() for x in e["scope"]["not_for"]):
            continue
        head = terms(" ".join([e.get("label", ""), e.get("title", ""), *e.get("keywords", []), *e.get("topics", [])]))
        rest = terms(" ".join([e.get("rule", ""), e.get("body", ""), e.get("qualifier") or ""]))
        if not q & head:   # body-only matches ("Act", "bank") are noise
            continue
        score = 3 * len(q & head) + len(q & rest)
        why = blockers(e, sources, proposed, today)
        if mode == "serve" and why:
            continue
        hits.append({"score": score, "entry": e, "blockers": why, "citation": cite(e, sources)})
    return sorted(hits, key=lambda h: -h["score"])[:limit]


def cite(e, sources):
    out = []
    for r in refs(e):
        s = sources.get(r["source_id"], {})
        page = f", p. {r['page']}" if r["page"] else ""
        when = r["publication_date"] or s.get("edition") or "publication date not stated"
        out.append(f"{r['authority']}, \"{r['title']}\", {r['section']}{page} ({when}; retrieved {s.get('acquisition', {}).get('retrieved_on')})")
    scope = e["scope"]["restricted_to"]
    return "; ".join(out) + (f". Applies to: {scope}" if scope else "")


# Statements that need an official source behind them (planned Compliance Guard rule; not wired in yet).
REGULATORY = re.compile(r"\b(section \d+\w*|u/s|sec\. ?\d+|rebate|deduction limit|insured up ?to|deposit insurance|dicgc|pfrda|epfo|sebi|"
                        r"rbi (says|requires|mandates|rules?)|as per (the )?(rbi|sebi|pfrda|dicgc|epfo|law|rules|regulations?)|exit regulations?|"
                        r"income[- ]tax act)\b", re.I)


def claim_check(draft, cited_ids, today=None, data=None):
    """What a draft answer may rely on from the knowledge base. Returns (values, reasons):
    values: numbers from cited facts that can be served today (to add to the Guard's allowed sources);
    reasons: why the draft must be rejected (a cited entry is blocked, unknown, or a regulatory claim has no citation)."""
    sources, proposed, facts, passages = data or load()
    by_id = {e["id"]: e for e in facts + passages}
    values, reasons = [], []
    for i in cited_ids:
        e = by_id.get(i)
        if not e:
            reasons.append(f"cites unknown entry {i}")
        elif why := blockers(e, sources, proposed, today):
            reasons.append(f"cites {i}, which cannot be served: {'; '.join(why)}")
        elif "value" in e:
            values += [e["value"], *e["attributes"].values()]
    if not cited_ids and (m := REGULATORY.search(draft)):
        reasons.append(f"regulatory claim without a citation: {m.group(0)!r}")
    return values, reasons


if __name__ == "__main__":
    sources, proposed, facts, passages = load()
    if sys.argv[1:2] == ["check"]:
        bad = 0
        for e in facts + passages:
            p = problems(e, sources, proposed, facts)
            bad += bool(p)
            print(("FAIL " if p else "ok   ") + e["id"], *p, sep="\n    ")
        sys.exit(1 if bad else 0)
    for h in search(" ".join(sys.argv[2:]), mode="review"):
        print(h["score"], h["entry"]["id"], "|", h["citation"], "\n   blocked:", "; ".join(h["blockers"]))
