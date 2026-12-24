"""One synthetic statement for the 2026-12 production bug audit (scenarios A-D, J). Synthetic data only.

Three months (Aug-Oct 2026), 46 lines: salary ₹68,500 a month, rent, a loan EMI, ₹8,000 a month to
"SHASHI SHAH/FAMILY", one unrelated smaller payment to the same person, an own-account transfer, and a failed UPI
payment with its reversal. Opening and closing balances are printed on the label's own line ("Opening Balance:
Rs. ..."), the layout the text reader used to miss. Run: python3 tools/make_audit_statement.py
"""
import random
from datetime import date
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

OUT = Path(__file__).resolve().parents[1] / "tests/data/audit_2026_12/family_transfers_reversal.pdf"
OPENING = 52_340.00
R = random.Random(2612)


def rows():
    t = []
    for m in (8, 9, 10):
        d = lambda day: date(2026, m, day)
        t += [(d(1), "NEFT/SAL/Lumen Retail Pvt Ltd/SALARY", 68_500.00), (d(2), "UPI/RENT/Sunrise Apartments", -18_000.00),
              (d(5), "ACH/Bike Loan EMI/Kestrel Finance", -6_500.00), (d(7), "UPI/SHASHI SHAH/FAMILY", -8_000.00)]
        for day, desc in ((3, "UPI/DailyBasket Mart"), (6, "UPI/Zesto Food Delivery"), (9, "UPI/RideNow Cabs"),
                          (12, "BILLPAY/Gujarat Power Dist."), (15, "UPI/FreshKart Groceries"), (18, "POS/Cafe Monsoon"),
                          (21, "UPI/ShopNest Online"), (24, "UPI/MetroCard Recharge"), (27, "BILLPAY/SkyNet Broadband"),
                          (29, "UPI/GreenLeaf Vegetables")):
            t.append((d(day), desc, -round(R.uniform(300, 2600), 2)))
    t += [(date(2026, 9, 14), "UPI/SHASHI SHAH/BOOKS", -1_200.00),                      # same person, unrelated
          (date(2026, 10, 10), "IMPS/SELF TRANSFER/To own a/c XX4411", -10_000.00),    # own account: not spending
          (date(2026, 10, 16), "UPI/GadgetHub/FAILED", -4_499.00),                       # failed, then returned
          (date(2026, 10, 17), "UPI REVERSAL/GadgetHub", 4_499.00)]
    return sorted(t, key=lambda r: r[0])


def inr(x):
    s = f"{abs(x):,.2f}"
    whole, dec = s.split(".")
    whole = whole.replace(",", "")
    if len(whole) > 3:
        head, tail, parts = whole[:-3], whole[-3:], []
        while len(head) > 2:
            parts.insert(0, head[-2:]); head = head[:-2]
        whole = ",".join(([head] if head else []) + parts + [tail])
    return f"{whole}.{dec}"


def main():
    t, bal, lines = rows(), OPENING, []
    for d, desc, amt in t:
        bal = round(bal + amt, 2)
        lines.append(f"{d:%d-%m-%Y}   {desc:<40}  {inr(-amt) if amt < 0 else '':>12}  {inr(amt) if amt > 0 else '':>12}  {inr(bal):>12}")
    assert len(lines) == 46
    OUT.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(OUT), pagesize=A4)
    head = ["KESTREL BANK", "SPECIMEN - SYNTHETIC TEST DATA - NOT A REAL BANK DOCUMENT", "",
            "Account Holder   Test Person A          Statement Period   01-08-2026 to 31-10-2026",
            "Currency   INR", "", f"Opening Balance: Rs. {inr(OPENING)}", f"Closing Balance: Rs. {inr(bal)}", "",
            f"{'Date':<10}   {'Description':<40}  {'Debit':>12}  {'Credit':>12}  {'Balance':>12}"]
    y = 800
    for i, text in enumerate(head + lines):
        if y < 40:
            c.showPage(); y = 800
        c.setFont("Courier", 7.2)
        c.drawString(24, y, text)
        y -= 14
    c.save()
    print(OUT, "closing", bal)


if __name__ == "__main__":
    main()
