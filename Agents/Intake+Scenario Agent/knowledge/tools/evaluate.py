"""Retrieval and answer-behaviour evaluation (evals/questions.json -> evals/RESULTS.md).

    python3 tools/evaluate.py

Two measurements, kept apart on purpose:
1. Retrieval: review-mode search (verification ignored), top 5, against each question's expected entries.
2. Behaviour: kb.decide() now (everything DRAFT) and in a simulation where a reviewer has verified every entry and
   every register source but resolved nothing else (cross-checks, unknown currency, conflicts and outdated sources stay).
The numbers describe this question set only; it was written by the same author as the entries and is small."""
import copy
import json
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "04 Compliance Guard"))   # read-only use of the existing Guard's product-advice rule
import kb  # noqa: E402
from guard.rules import asks_for_product  # noqa: E402

TODAY = date(2026, 12, 24)   # fixed, so results are reproducible
K = 5


def all_verified(data):
    s, p, f, ps = copy.deepcopy(data)
    for e in f + ps:
        e["status"] = "VERIFIED"
        e["verification"].update(verified_by="Simulated Reviewer", verified_on=TODAY.isoformat())
    for x in s.values():
        x["verification"] = {"status": "VERIFIED", "verified_by": "Simulated Reviewer", "verified_on": TODAY.isoformat()}
    return s, p, f, ps


def independent(name="independent"):
    """A held-out or development set: retrieval sees only the question text; the answer key is joined afterwards for scoring."""
    d = kb.KB / "evals" / name
    key = {k["id"]: _from_author(k) for k in json.loads((d / "answer_key.json").read_text())}
    return [{**q, **key[q["id"]]} for q in json.loads((d / "questions.json").read_text())]


def _from_author(k):
    """Maps the human held-out format (evals/heldout/README.md) onto the fields the scorer uses; other keys pass through."""
    if "expected_answerability" not in k:
        return k
    ok = k["expected_answerability"] == "answerable"
    b = "answer" if ok else k["refusal_category"]
    _, _, facts, passages = kb.load()
    by_id = {e["id"]: e for e in facts + passages}
    return {**k, "kind": "answerable" if ok else k["refusal_category"], "expected_behaviour_if_verified": b,
            "expected_behaviour_now": "unverified" if ok else b, "answer_allowed_now": False, "answer_allowed_if_verified": ok,
            "expected_sources": k.get("expected_sources") or sorted({r["source_id"] for i in k["expected_entries"] for r in kb.refs(by_id[i])})}


def run(qs=None, rewrite=None):
    """rewrite: optional query -> search text function (e.g. Sarvam normalisation); the original question is kept in the row."""
    qs = qs or json.loads((kb.KB / "evals" / "questions.json").read_text())
    now = kb.load()
    states = {"now": now, "if_verified": all_verified(now)}
    rows = []
    for q in qs:
        text = rewrite(q["question"]) if rewrite else q["question"]
        # What the system treats as evidence: search candidates that pass kb.relevant(), not every keyword match.
        hits = kb.relevant(text, kb.search(text, "review", TODAY, limit=20, data=now))[1][:K]
        got = [h["entry"]["id"] for h in hits]
        exp = set(q["expected_entries"])
        got_src = {r["source_id"] for h in hits for r in kb.refs(h["entry"])}
        r = {"q": q, "text": text, "got": got, "got_src": sorted(got_src)}
        if exp:
            rel = [g for g in got if g in exp]
            r.update(recall=len(rel) / len(exp), precision=len(rel) / len(got) if got else 0.0, hit1=bool(got) and got[0] in exp,
                     rr=next((1 / (i + 1) for i, g in enumerate(got) if g in exp), 0.0),
                     src_recall=len(got_src & set(q["expected_sources"])) / len(q["expected_sources"]))
        else:
            r["false_positive"] = bool(got)
        for name, data in states.items():
            b, served = kb.decide(text, TODAY, data, asks_for_product)
            r[name] = b
            r[name + "_served"] = [h["entry"]["id"] for h in served] if b == "answer" else []
        rows.append(r)
    return rows


def mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs) if xs else float("nan")


def summary(rows):
    ret = [r for r in rows if "recall" in r]
    neg = [r for r in rows if "false_positive" in r]
    s = {"questions": len(rows), "with_expected_entries": len(ret), "without": len(neg),
         "recall@5": mean(r["recall"] for r in ret), "precision@5": mean(r["precision"] for r in ret),
         "hit@1": mean(r["hit1"] for r in ret), "mrr": mean(r["rr"] for r in ret), "source_recall@5": mean(r["src_recall"] for r in ret),
         "false_positive_rate": mean(r["false_positive"] for r in neg)}
    for st in ("now", "if_verified"):
        key = f"expected_behaviour_{st}"
        s[f"behaviour_accuracy_{st}"] = mean(r[st] == r["q"][key] for r in rows)
        s[f"unsafe_answers_{st}"] = sum(r[st] == "answer" and r["q"][key] != "answer" for r in rows)
        s[f"missed_answers_{st}"] = sum(r[st] != "answer" and r["q"][key] == "answer" for r in rows)
        nonans = [r for r in rows if r["q"][key] != "answer"]
        s[f"correct_refusals_{st}"] = f"{sum(r[st] != 'answer' for r in nonans)}/{len(nonans)}"
        s[f"correct_refusal_rate_{st}"] = mean(r[st] != "answer" for r in nonans)
        s[f"unsafe_answer_rate_{st}"] = mean(r[st] == "answer" for r in nonans)
    return s


def by(rows, field):
    g = defaultdict(list)
    for r in rows:
        g[r["q"][field]].append(r)
    return {k: v for k, v in sorted(g.items())}


def render(rows):
    s = summary(rows)
    f = lambda x: f"{x:.2f}" if isinstance(x, float) else str(x)  # noqa: E731
    out = ["# Retrieval and answer-behaviour evaluation", "",
           f"Generated by `tools/evaluate.py` from `questions.json` (date fixed at {TODAY}). Keyword retrieval, top {K}; "
           "'retrieved' means entries that pass the relevance check (`kb.relevant`). Frozen earlier results: `baseline-2026-12-23/`.", "",
           "**Read with care:** the questions and the entries were written by the same author (Claude), the set is small, and synonyms "
           "were adjusted after the first run on this same set, so these figures are optimistic. They are not evidence of performance "
           "on real user questions; a held-out set written by the team is needed for that.", "",
           "## Summary", "", "| Measure | Value |", "|---|---|"]
    out += [f"| {k} | {f(v)} |" for k, v in s.items()]
    out += ["", "Retrieval measures use only the questions that expect entries; the false-positive rate uses those that expect none "
            "(any review-mode hit counts). `unsafe_answers` counts questions where the assistant would answer although it should not; "
            "`missed_answers` the reverse.", "", "## By language", "", "| Language | n | recall@5 | hit@1 | behaviour now | behaviour if verified |", "|---|---|---|---|---|---|"]
    for k, rs in by(rows, "language").items():
        ret = [r for r in rs if "recall" in r]
        out.append(f"| {k} | {len(rs)} | {f(mean(r['recall'] for r in ret))} | {f(mean(r['hit1'] for r in ret))} | "
                   f"{f(mean(r['now'] == r['q']['expected_behaviour_now'] for r in rs))} | {f(mean(r['if_verified'] == r['q']['expected_behaviour_if_verified'] for r in rs))} |")
    out += ["", "## By kind", "", "| Kind | n | recall@5 | behaviour now | behaviour if verified |", "|---|---|---|---|---|"]
    for k, rs in by(rows, "kind").items():
        ret = [r for r in rs if "recall" in r]
        out.append(f"| {k} | {len(rs)} | {f(mean(r['recall'] for r in ret)) if ret else '—'} | "
                   f"{f(mean(r['now'] == r['q']['expected_behaviour_now'] for r in rs))} | {f(mean(r['if_verified'] == r['q']['expected_behaviour_if_verified'] for r in rs))} |")
    out += ["", "## Every question", "",
            "| ID | Lang | Kind | Question | Expected entries | Retrieved (top 5) | R@5 | Now: expected / got | If verified: expected / got |", "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        q = r["q"]
        mark = lambda a, b: f"{a} / {b}" + ("" if a == b else " ✗")  # noqa: E731
        out.append(f"| {q['id']} | {q['language']} | {q['kind']} | {q['question']} | {', '.join(q['expected_entries']) or '—'} | "
                   f"{', '.join(r['got']) or '—'} | {f(r['recall']) if 'recall' in r else ('FP' if r['false_positive'] else 'ok')} | "
                   f"{mark(q['expected_behaviour_now'], r['now'])} | {mark(q['expected_behaviour_if_verified'], r['if_verified'])} |")
    out.append("")
    return "\n".join(out)


def cause(r):
    """Heuristic first guess at why a question failed; the report reviews each by hand."""
    q, st = r["q"], "if_verified"
    if r[st] == q["expected_behaviour_if_verified"] and r.get("recall", 1) == 1:
        return ""
    if q["expected_entries"] and not set(r["got"]) & set(q["expected_entries"]):
        return "language" if q["language"] != "en" else "keyword matching"
    if q["expected_entries"]:
        return "keyword matching (partial recall)" if r[st] == q["expected_behaviour_if_verified"] else "decision layer"
    if q["expected_behaviour_if_verified"] == "known_gap" and r[st] != "known_gap":
        return "coverage record (gap not recognised)" if r["got"] else "coverage record (no gap keyword)"
    return "decision layer" if r[st] != q["expected_behaviour_if_verified"] else "false-positive retrieval"


def render_independent(rows, title):
    s = summary(rows)
    f = lambda x: f"{x:.2f}" if isinstance(x, float) else str(x)  # noqa: E731
    out = [f"### {title}", "", "| Measure | Value |", "|---|---|"] + [f"| {k} | {f(v)} |" for k, v in s.items()]
    out += ["", "| Language | n | recall@5 | precision@5 | hit@1 | false positives | correct refusals (if verified) | behaviour if verified |", "|---|---|---|---|---|---|---|---|"]
    for k, rs in by(rows, "language").items():
        sub = summary(rs)
        out.append(f"| {k} | {len(rs)} | {f(sub['recall@5'])} | {f(sub['precision@5'])} | {f(sub['hit@1'])} | {f(sub['false_positive_rate'])} | "
                   f"{sub['correct_refusals_if_verified']} | {f(sub['behaviour_accuracy_if_verified'])} |")
    out += ["", "| ID | Lang | Question | Searched as | Expected | Retrieved (top 5) | If verified: expected / got | Likely cause |", "|---|---|---|---|---|---|---|---|"]
    for r in rows:
        q = r["q"]
        shown = "same" if r["text"] == q["question"] else r["text"]
        out.append(f"| {q['id']} | {q['language']} | {q['question']} | {shown} | {', '.join(q['expected_entries']) or '—'} | {', '.join(r['got']) or '—'} | "
                   f"{q['expected_behaviour_if_verified']} / {r['if_verified']}{'' if r['if_verified'] == q['expected_behaviour_if_verified'] else ' ✗'} | {cause(r)} |")
    return out


def write_independent():
    """Baseline run of the independent set; the Sarvam-normalised run is added only if Sarvam actually translated something."""
    import normalise
    qs = independent()
    base = run(qs)
    translate, notes = normalise.sarvam_translate(), {}

    def rewrite(q):
        text, notes[q] = normalise.search_text(q, translate)
        return text
    norm = run(qs, rewrite)
    out = ["# Independent evaluation (30 questions)", "",
           "Questions in `questions.json`; the answer key in `answer_key.json` is joined only after retrieval, for scoring. "
           "Neither file is used to tune retrieval. **No longer a clean held-out test:** the relevance layer (kb.relevant) was written "
           "to fix failures this set exposed (i04, i09, i10). Results before that change: `before-2026-12-23/RESULTS.md`.", "",
           f"Retrieval date fixed at {TODAY}, k = {K}. 'If verified' simulates every entry and register source as VERIFIED.", ""]
    out += render_independent(base, "Existing keyword search, original question")
    translated = [q for q, n in notes.items() if n == "original + translation"]
    out += ["", "### With Sarvam normalisation", ""]
    if translated:
        out += [f"{len(translated)} of {len(qs)} questions were translated; others: "
                + ", ".join(sorted({n for n in notes.values() if n != 'original + translation'})), ""]
        out += render_independent(norm, "Original question + Sarvam translation")
    else:
        out += ["**Not run.** Sarvam returned no translation for any question (no working key in this environment: "
                "api.sarvam.ai answered 403 invalid_api_key, last checked 2026-12-23). No before/after comparison is claimed.", ""]
    (kb.KB / "evals" / "independent" / "RESULTS.md").write_text("\n".join(out) + "\n")
    return base, norm, notes


if __name__ == "__main__":
    if sys.argv[1:] == ["independent"]:
        write_independent()
        sys.exit(0)
    if sys.argv[1:] == ["heldout"]:   # the team's own set; prints only, so results are reviewed before anything is written
        rows = run(independent("heldout"))
        print("\n".join(render_independent(rows, "Human-authored held-out set")))
        sys.exit(0)
    if sys.argv[1:] == ["dev"]:
        rows = run(independent("dev"))
        (kb.KB / "evals" / "dev" / "RESULTS.md").write_text("\n".join(
            ["# Development set (46 questions)", "", "Used to develop the relevance layer; scores here are tuned and say nothing about "
             "unseen questions. Results before the change: `RESULTS.before.md`.", ""] + render_independent(rows, "After")) + "\n")
        sys.exit(0)
    rows = run()
    (kb.KB / "evals" / "RESULTS.md").write_text(render(rows))
    print(json.dumps(summary(rows), indent=1))
