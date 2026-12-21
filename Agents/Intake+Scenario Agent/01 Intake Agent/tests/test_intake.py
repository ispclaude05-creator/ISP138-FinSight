import base64
import copy
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT.parent / "02 Scenario Agent"))

from intake import pipeline, web                              # noqa: E402
from intake.categorize import by_rules, categorize            # noqa: E402
from intake.reader_text import PasswordRequired, check_balances, open_pdf, parse  # noqa: E402
from intake.reconcile import reconcile                       # noqa: E402

DATA = ROOT / "tests" / "data"
SAMPLES = DATA / "sample_statements"
MANIFEST = json.loads((SAMPLES / "manifest.json").read_text())
TEXT_PDFS = [m for m in MANIFEST if "scanned" not in m["file"]]


def read(m):
    return parse(open_pdf((SAMPLES / m["file"]).read_bytes(), m["password"])[1])


# ---------- Reader A ----------
@pytest.mark.parametrize("m", TEXT_PDFS, ids=lambda m: m["file"][:2])
def test_reader_matches_manifest(m):
    r = read(m)
    tx = r["transactions"]
    assert len(tx) == m["txn_count"]
    assert sum(t["amount"] for t in tx if t["amount"] > 0) == pytest.approx(m["total_credits"], abs=0.02)
    assert -sum(t["amount"] for t in tx if t["amount"] < 0) == pytest.approx(m["total_debits"], abs=0.02)
    if r["header"]["closing_balance"] is not None:
        assert r["header"]["closing_balance"] == pytest.approx(m["closing_balance"], abs=0.02)
    assert r["header"]["currency"] == m["currency"]
    assert r["header"]["statement_type"] == ("credit_card" if m["layout"] == "card" else "bank")
    # only the deliberately tampered statement fails the balance checks
    assert bool(check_balances(r["header"], tx)) == ("tampered" in m["tags"])


def test_reader_on_real_tesseract_output():
    tx = parse((DATA / "ocr_25_tesseract.txt").read_text())["transactions"]
    assert len(tx) >= 27
    assert tx[0]["description"].endswith("Sunrise Ceramics") and tx[0]["amount"] == 36500


def test_password_and_scan_are_detected():
    enc = (SAMPLES / "26_password_protected.pdf").read_bytes()
    with pytest.raises(PasswordRequired):
        open_pdf(enc)
    assert open_pdf((SAMPLES / "25_scanned_image_only.pdf").read_bytes())[1] == ""


# ---------- comparing the two readers ----------
def _claude_version(tx):
    b = copy.deepcopy(tx)
    b[3]["amount"] -= 100                       # read differently
    removed = b.pop(5)                          # missed by Claude
    b.append({"date": b[-1]["date"], "description": "UPI/Extra line", "amount": -42.0, "balance": None})
    return b, removed


def test_reconcile_statuses():
    a = read(MANIFEST[0])["transactions"]
    b, removed = _claude_version(a)
    lines, mode = reconcile(a, b)
    assert mode == "both"
    status = [l["status"] for l in lines]
    assert status.count("mismatch") == 1 and status.count("only_claude") == 1 and status.count("only_tesseract") == 1
    assert status.count("matched") == len(a) - 2
    mm = next(l for l in lines if l["status"] == "mismatch")
    assert mm["amount"] == a[3]["amount"] - 100 and mm["alt"]["amount"] == a[3]["amount"]   # Claude is the default


def test_reconcile_falls_back_when_reader_a_fails():
    b = read(MANIFEST[0])["transactions"]
    assert reconcile([], b)[1] == "claude_only"
    assert reconcile(b[:3], b)[1] == "claude_only"         # too little agreement to ask about every line
    assert reconcile(b, None)[1] == "tesseract_only"


# ---------- categories ----------
@pytest.mark.parametrize("desc,amount,cat", [
    ("NEFT/SAL/Orbitron Software Pvt Ltd/OCT SALARY", 92500, "salary"),
    ("ACH/HDLoans Home EMI", -21450, "emi"), ("SIP/Banyan MF Flexicap", -10000, "sip"),
    ("UPI/Rent/Kiran Desai", -18000, "rent"), ("ATM WDL/CG Road", -2000, "cash_withdrawal"),
    ("UPI/Zesto Food Delivery", -300, "food_delivery"), ("POS/FuelPoint Petrol", -900, "fuel"),
    ("CHARGEBACK CREDIT - TEMP", 4700, "refund"), ("FD BOOKING/FD No 88019331", -800000, "investment"),
])
def test_rules(desc, amount, cat):
    assert by_rules(desc, amount) == (cat, True)


def test_person_transfer_asks_family_question():
    line = {"description": "UPI/Suresh Patel", "amount": -8000}
    q = categorize(line)
    assert q["text"] == "Is this money you send home?" and {o["value"] for o in q["options"]} == {"family", "other"}


def test_claude_category_used_only_when_rules_unsure():
    line = {"description": "CARD/GameZone Pass", "amount": -199, "claude": {"category": "subscriptions"}}
    assert categorize(line) is None and line["category"] == "subscriptions"
    line = {"description": "POS/FuelPoint Petrol", "amount": -500, "claude": {"category": "shopping"}}
    categorize(line)
    assert line["category"] == "fuel"


# ---------- full pipeline with a stand-in for Claude ----------
class FakeClaude:
    def __init__(self, result=None, error=None):
        self.result, self.error = result, error
        self.beta = SimpleNamespace(messages=SimpleNamespace(stream=self.stream))

    def stream(self, **kw):
        assert kw["model"] and kw["output_config"]["format"]["type"] == "json_schema"
        if self.error:
            raise self.error
        msg = SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text=json.dumps(self.result))])
        return _Ctx(msg)


class _Ctx:
    def __init__(self, msg):
        self.msg = msg

    def __enter__(self):
        return SimpleNamespace(get_final_message=lambda: self.msg)

    def __exit__(self, *a):
        return False


def _claude_json(m):
    r = read(m)
    b, _ = _claude_version(r["transactions"])
    for t in b:
        t.update(category="other" if t["amount"] < 0 else "other_income", needs_user_check=False, question=None)
    return {**r["header"], "transactions": b}


def test_pipeline_uses_claude_as_the_only_reader():
    m = MANIFEST[0]
    claude = _claude_json(m)
    d = pipeline.draft((SAMPLES / m["file"]).read_bytes(), client=FakeClaude(claude))
    assert d["readers"] == {"source": "claude", "claude": True, "mode": "claude_only"}
    assert not [q for q in d["questions"] if q["kind"] in ("reading", "header")]
    assert len(d["lines"]) == len(claude["transactions"]) and all(l["status"] == "single" for l in d["lines"])


def test_pipeline_falls_back_to_statement_text_quietly():
    import anthropic
    m = MANIFEST[0]
    d = pipeline.draft((SAMPLES / m["file"]).read_bytes(),
                       client=FakeClaude(error=anthropic.APIConnectionError(request=None)))
    assert d["readers"] == {"source": "pdf_text", "claude": False, "mode": "tesseract_only"}
    assert len(d["lines"]) == m["txn_count"] and not d["questions"]


# ---------- web API ----------
def post(body):
    return web.handle(json.dumps(body).encode())


def b64(name):
    return base64.b64encode((SAMPLES / name).read_bytes()).decode()


def test_web_password_flow(monkeypatch):
    monkeypatch.setattr(pipeline.reader_claude, "read", lambda *a: (_ for _ in ()).throw(TypeError()))
    assert post({"action": "read", "pdf": b64("26_password_protected.pdf")}) == (200, {"need_password": True})
    s, out = post({"action": "read", "pdf": b64("26_password_protected.pdf"), "password": "nope"})
    assert out["error"] == "wrong password"
    s, out = post({"action": "read", "pdf": b64("26_password_protected.pdf"), "password": "TANV1505"})
    assert s == 200 and len(out["lines"]) == 39


def test_web_scan_asks_browser_for_ocr(monkeypatch):
    monkeypatch.setattr(pipeline.reader_claude, "read", lambda *a: (_ for _ in ()).throw(TypeError()))
    monkeypatch.setattr(pipeline, "tesseract_text", lambda d: "")
    assert post({"action": "read", "pdf": b64("25_scanned_image_only.pdf")}) == (200, {"need_ocr": True})
    s, out = post({"action": "read", "pdf": b64("25_scanned_image_only.pdf"),
                   "ocr_text": (DATA / "ocr_25_tesseract.txt").read_text()})
    assert s == 200 and out["readers"]["source"] == "tesseract" and len(out["lines"]) >= 27


def test_web_rejects_bad_input():
    assert post({"action": "read", "pdf": base64.b64encode(b"hello").decode()})[0] == 400
    assert post({"action": "snapshot", "lines": [{"date": "2026-10-01", "amount": 1, "category": "nope"}]})[0] == 400
    assert web.handle(b"x" * (web.MAX_BODY + 1))[0] == 413


@pytest.mark.parametrize("m", MANIFEST[:24], ids=lambda m: m["file"][:2])
def test_snapshot_is_accepted_by_scenario_agent(m, monkeypatch):
    if "scanned" in m["file"]:
        pytest.skip("needs OCR")
    from scenario.web import clean_profile
    monkeypatch.setattr(pipeline.reader_claude, "read", lambda *a: (_ for _ in ()).throw(TypeError()))
    _, d = post({"action": "read", "pdf": b64(m["file"]), "password": m["password"]})
    s, out = post({"action": "snapshot", "header": d["header"], "lines": d["lines"]})
    assert s == 200, out
    p = out["profile"]
    clean_profile(p)                                 # raises if the Scenario agent wouldn't accept it
    if m["file"].startswith("01"):
        assert p["income"]["salary_monthly"] == 92500 and p["fixed"]["emi_count"] == 1
        assert p["sip"] == {"status": "active", "monthly": 10000}
        assert p["balances"]["closing"] == m["closing_balance"]


def test_user_added_line_counts_but_does_not_break_balance_check(monkeypatch):
    monkeypatch.setattr(pipeline.reader_claude, "read", lambda *a: (_ for _ in ()).throw(TypeError()))
    _, d = post({"action": "read", "pdf": b64("01_salaried_stable.pdf")})
    cash = {"date": d["header"]["period_end"], "description": "Cash to maid", "amount": -3000.0, "balance": None,
            "category": "other", "manual": True}
    s, out = post({"action": "snapshot", "header": d["header"], "lines": d["lines"] + [cash]})
    assert s == 200 and out["problems"] == [] and out["profile"]["flags"] == []
    _, before = post({"action": "snapshot", "header": d["header"], "lines": d["lines"]})
    assert out["profile"]["spending"]["monthly_total"] == before["profile"]["spending"]["monthly_total"] + 3000
