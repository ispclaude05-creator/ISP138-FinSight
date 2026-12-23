"""The 12 fictional personas and their 15 statements: who they are and every transaction, with its expected label.

Money is held in integer paise. Everything is seeded, so the same code always gives the same statements.
All people, merchants, banks, UPI handles and references are invented. References start with 00 so that they can
never be a valid phone number or Aadhaar number."""
import random
import re
from calendar import monthrange
from datetime import date, datetime, timedelta

# subcategory -> (FinSight intake category, type, direction). type decides counts_as_spending: only "expense" does.
SUBS = {
    "salary": ("salary", "income", 1), "bonus": ("salary", "income", 1),
    "freelance": ("other_income", "income", 1), "business_income": ("other_income", "income", 1),
    "gig_payout": ("other_income", "income", 1), "tuition_income": ("other_income", "income", 1),
    "rental_income": ("other_income", "income", 1), "interest": ("other_income", "income", 1),
    "dividend": ("other_income", "income", 1), "cash_deposit_income": ("other_income", "income", 1),
    "family_support": ("other_income", "income", 1), "unknown_credit": ("other_income", "income", 1),
    "refund": ("refund", "refund", 1), "reimbursement": ("refund", "refund", 1),
    "friend_repayment": ("refund", "refund", 1), "reversal": ("refund", "reversal", 1),
    "adjustment": ("refund", "adjustment", 1),
    "own_transfer_in": ("transfer", "transfer", 1), "own_transfer_out": ("transfer", "transfer", -1),
    "savings_transfer": ("transfer", "transfer", -1), "cash_redeposit": ("transfer", "transfer", 1),
    "loan_disbursal": ("transfer", "transfer", 1), "friend_loan_in": ("transfer", "transfer", 1),
    "friend_loan_out": ("transfer", "transfer", -1), "investment_redemption": ("transfer", "transfer", 1),
    "credit_card_bill": ("credit_card_bill", "transfer", -1), "atm_withdrawal": ("cash_withdrawal", "transfer", -1),
    "sip": ("sip", "transfer", -1), "investment": ("investment", "transfer", -1),
    "rent": ("rent", "expense", -1), "family_remittance": ("family", "expense", -1),
    "home_loan_emi": ("emi", "expense", -1), "personal_loan_emi": ("emi", "expense", -1),
    "consumer_loan_emi": ("emi", "expense", -1),
    "electricity": ("bills_utilities", "expense", -1), "internet": ("bills_utilities", "expense", -1),
    "mobile": ("bills_utilities", "expense", -1), "cooking_gas": ("bills_utilities", "expense", -1),
    "insurance": ("bills_utilities", "expense", -1),
    "groceries": ("groceries", "expense", -1), "commute": ("transport", "expense", -1),
    "travel": ("transport", "expense", -1), "fuel": ("fuel", "expense", -1), "medical": ("health", "expense", -1),
    "education": ("education", "expense", -1), "restaurant": ("dining", "expense", -1),
    "food_delivery": ("food_delivery", "expense", -1), "shopping": ("shopping", "expense", -1),
    "entertainment": ("other", "expense", -1), "streaming": ("subscriptions", "expense", -1),
    "software_subscription": ("subscriptions", "expense", -1), "gym": ("subscriptions", "expense", -1),
    "bank_charges": ("bank_charges", "expense", -1), "tax": ("other", "expense", -1),
    "business_expense": ("other", "expense", -1), "wallet_topup": ("other", "expense", -1),
    "p2p_payment": ("other", "expense", -1), "unknown_debit": ("other", "expense", -1),
}

SHOPS = {
    "groceries": ["Freshkart Grocery", "Dailybasket Supermart", "Annapurna Kirana", "Greenleaf Vegetables", "Sabzi Cart"],
    "food_delivery": ["Zesto Food Delivery", "Khana Express", "Tiffinbox Online"],
    "restaurant": ["Cafe Monsoon", "Spice Lane Restaurant", "Dosa Junction", "Chai Adda", "Biryani Corner"],
    "commute": ["Ridenow Cabs", "Metrocard Recharge", "Auto Fare", "Citybus Pass"],
    "fuel": ["Fuelpoint Petrol Pump", "Highway Fuels"],
    "shopping": ["Shopnest Online", "Urban Threads Apparel", "Gadgethub", "Homecraft Decor"],
    "entertainment": ["Showtime Cinema", "Gamezone Arcade", "Laughclub Tickets"],
    "medical": ["Wellcare Pharmacy", "Testpur Clinic"],
}


class Account:
    def __init__(self, sid, start, end, opening, style, floor=300, od=0):
        self.sid, self.start, self.end, self.style = sid, start, end, style
        self.opening, self.floor, self.od = round(opening * 100), floor * 100, od * 100
        self.R = random.Random(sid)
        self.rows, self.txns = [], []
        self.months = []
        y, m = start.year, start.month
        while (y, m) <= (end.year, end.month):
            self.months.append((y, m))
            y, m = y + m // 12, m % 12 + 1

    # ----- narration in the house style of each fictional bank -----
    def upi(self, name, note=None, credit=False):
        slug = re.sub(r"\W", "", name.lower())[:14]
        if self.style == "A":
            return f"UPI/{'CR' if credit else 'DR'}/{{r}}/{name.upper()}/{slug}@testupi/{(note or 'PAYMENT').upper()}"
        if self.style == "B":
            return f"UPI-{name.upper()}-{slug.upper()}@TESTUPI-{{r}}-{(note or 'NA').upper()}"
        if self.style == "C":
            return f"{'BY' if credit else 'TO'} UPI {name.upper()} {{r}}" + (f" {note.upper()}" if note else "")
        return f"{'Received from' if credit else 'Paid to'} {name} via UPI" + (f" - {note}" if note else "")

    def pos(self, name):
        return {"A": f"POS/XX00/{name.upper()}/TESTPUR", "B": f"POS XXXXXXXXXXXX0000 {name.upper()} TESTPUR IN",
                "C": f"TO CARD PUR {name.upper()}", "D": f"Card purchase - {name}"}[self.style]

    # ----- adding transactions -----
    def add(self, day, sub, narration, amount, t=None, note="", edge=(), ambiguous=False, one_off=False, rec=None,
            key=None, link=None, value=None, optional=False, **over):
        """day: date. amount: rupees, or a function of the balance (paise) returning paise."""
        assert self.start <= day <= self.end, (self.sid, day)
        hh, mm = map(int, t.split(":")) if t else (self.R.randint(8, 21), self.R.randint(0, 59))
        self.rows.append(dict(dt=datetime(day.year, day.month, day.day, hh, mm), sub=sub, narration=narration,
                              amount=amount, note=note, edge=[edge] if isinstance(edge, str) else list(edge),
                              ambiguous=ambiguous, one_off=one_off, rec=rec, key=key, link=link, value=value,
                              optional=optional, ref=f"00{self.R.randint(10**9, 10**10 - 1)}", over=over,
                              order=len(self.rows)))

    def each(self, dom, sub, narration, amount, jitter=0, months=None, rec=True, **kw):
        """Once a month on day-of-month `dom`. narration may be a function of the month index."""
        for i, (y, m) in enumerate(self.months):
            d = date(y, m, min(dom, monthrange(y, m)[1]))
            if not (self.start <= d <= self.end) or (months is not None and i not in months):
                continue
            a = amount + (round(self.R.uniform(-jitter, jitter)) if jitter else 0)
            self.add(d, sub, narration(i) if callable(narration) else narration, a,
                     rec=(sub if rec is True else rec), **kw)

    def fill(self, sub, per_month, lo, hi, names=None):
        """Everyday spending on random days; a line is dropped if the money isn't there on the day."""
        days = (self.end - self.start).days
        for _ in range(round(per_month * (days + 1) / 30.4)):
            name = self.R.choice(names or SHOPS[sub])
            a = self.R.uniform(lo, hi)
            a = round(a / 10) * 10 if self.R.random() < .45 else round(a) if self.R.random() < .5 else round(a, 2)
            self.add(self.start + timedelta(self.R.randint(0, days)), sub,
                     self.upi(name) if self.R.random() < .75 else self.pos(name), a, optional=True)

    def finish(self):
        """Sort by time, compute balances, resolve links. Raises if a scripted payment would overdraw."""
        bal, keys = self.opening, {}
        for r in sorted(self.rows, key=lambda r: (r["dt"], r["order"])):
            cat, typ, sign = SUBS[r["sub"]]
            amt = r["amount"](bal) if callable(r["amount"]) else round(r["amount"] * 100)
            if r["optional"] and bal - amt < self.floor:
                continue
            bal += sign * amt
            assert amt > 0 and bal >= -self.od, (self.sid, r["dt"], r["narration"], amt / 100, bal / 100)
            typ = r["over"].get("type", typ)
            tid = f"{self.sid}-T{len(self.txns) + 1:04d}"
            if r["key"]:
                keys[r["key"]] = tid
            self.txns.append(dict(
                id=tid, dt=r["dt"], value_date=r["value"] or r["dt"].date(), ref=r["ref"],
                narration=r["narration"].replace("{r}", r["ref"]), amount=sign * amt, balance=bal,
                category=r["over"].get("category", cat), subcategory=r["sub"], type=typ,
                counts=typ == "expense", one_off=r["one_off"], ambiguous=r["ambiguous"], rec=r["rec"],
                link=r["link"], edge=r["edge"], note=r["note"]))
        for t in self.txns:
            t["link"] = keys[t["link"]] if t["link"] else None
        self.closing = bal
        return self


def D(y, m, d):
    return date(y, m, d)


def interest(rate=0.0068):
    return lambda bal: max(round(bal * rate), 100)


FAILED_NOTE = "Failed UPI payment: the money left and came back. Neither leg is spending or income."


def failed_upi(a, day, sub, name, amount, t="13:10", back=None, back_t="13:42", key="f"):
    a.add(day, sub, a.upi(name, "failed txn" if a.style in "AB" else None), amount, t=t, key=key, type="reversal",
          edge=["failed_upi", "reversal"], note=FAILED_NOTE)
    a.add(back or day, "reversal", {"A": f"UPI/REV/{{r}}/{name.upper()}/FAILED TXN REVERSAL",
          "B": f"REV-UPI-{name.upper()}-{{r}}-TXN DECLINED", "C": f"BY UPI REVERSAL {name.upper()}",
          "D": f"Payment to {name} failed - money returned"}[a.style], amount, t=back_t, link=key,
          edge=["failed_upi", "reversal"], note=FAILED_NOTE)


# ---------- P01 ----------
def s01():
    a = Account("S01", D(2026, 9, 1), D(2026, 11, 30), 42318.75, "A")
    a.each(1, "salary", lambda i: f"NEFT CR/TESTN{i:03d}/ORBITRON DEMO SOFTWARE/SALARY {['AUG', 'SEP', 'OCT'][i]} 2026", 68500, t="06:12")
    a.each(3, "rent", a.upi("Suresh T", "house rent"), 17500)
    a.each(6, "electricity", "BILLPAY/{r}/TESTPUR POWER SUPPLY/ELECTRICITY", 1180, 260)
    a.each(8, "internet", "BILLPAY/{r}/SKYLINK BROADBAND", 799)
    a.each(9, "mobile", a.upi("Mobi Prepaid Recharge"), 349)
    a.each(10, "sip", "ACH D/BANYAN DEMO MF/SIP/{r}", 5000)
    a.each(12, "streaming", a.upi("Streamflix", "autopay"), 199)
    a.each(15, "gym", a.upi("Fitpro Gym", "membership"), 1200)
    a.add(D(2026, 9, 18), "insurance", "ACH D/SURAKSHA DEMO TERM INSURANCE/YEARLY PREMIUM", 9440, one_off=True,
          note="Yearly premium: real spending, but should not be read as a monthly cost.", edge="large_one_off")
    for t in ("10:31", "16:47"):
        a.add(D(2026, 10, 14), "restaurant", a.upi("Chai Adda", "chai"), 40, t=t, edge="duplicate_looking",
              note="Two separate cups of tea on the same day. Not a duplicate.")
    failed_upi(a, D(2026, 10, 22), "groceries", "Dailybasket Supermart", 1264)
    a.add(D(2026, 10, 22), "groceries", a.upi("Dailybasket Supermart"), 1264, t="13:55",
          edge="duplicate_looking", note="The successful retry after the failed payment of the same amount. This one is real spending.")
    a.add(D(2026, 11, 7), "atm_withdrawal", "ATM WDL/XX00/TESTPUR MAIN ROAD", 3000, edge="cash_withdrawal")
    a.fill("groceries", 11, 120, 1500); a.fill("food_delivery", 10, 160, 720); a.fill("restaurant", 8, 60, 1200)
    a.fill("commute", 14, 30, 380); a.fill("shopping", 3, 400, 3600); a.fill("entertainment", 2, 200, 900)
    a.fill("medical", 1, 120, 900)
    return a.finish()


# ---------- P02 ----------
def _p02_common(a):
    a.each(5, "family_remittance", a.upi("Mummy", "ghar kharch"), 8000, ambiguous=True,
           note="Lives with parents and pays a share of the household. Family support, not a transfer between own accounts.")
    a.each(7, "sip", "ACH-DR-BANYAN DEMO MUTUAL FUND SIP-{r}", 5000)
    a.each(8, "investment", "RD INSTALMENT-XXXXXX0202-{r}", 6000, note="Recurring deposit: saving, not a loan instalment.",
           edge="misleading_keyword")
    a.each(11, "mobile", a.upi("Mobi Postpaid"), 499)
    a.fill("commute", 14, 25, 260); a.fill("restaurant", 8, 90, 1300); a.fill("shopping", 4, 350, 3600)
    a.fill("food_delivery", 3, 150, 550); a.fill("entertainment", 1.5, 180, 900); a.fill("groceries", 2, 100, 700)


def s02():
    a = Account("S02", D(2026, 3, 1), D(2026, 8, 31), 61204.10, "B")
    pay = [(D(2026, 3, 1), "FEB"), (D(2026, 3, 31), "MAR"), (D(2026, 4, 30), "APR"), (D(2026, 5, 29), "MAY"),
           (D(2026, 6, 30), "JUN"), (D(2026, 7, 31), "JUL"), (D(2026, 8, 31), "AUG")]
    for d, m in pay:
        a.add(d, "salary", f"NEFT-TESTN0{{r}}-DEMOFIN ANALYTICS LLP-SAL {m} 26", 52000, t="07:05", rec="salary", edge="month_boundary",
              note="7 salaries fall in 6 calendar months because February's was paid on 1 March. The monthly salary is 52,000, not 60,667.")
    _p02_common(a)
    a.add(D(2026, 4, 12), "education", "POS XXXXXXXXXXXX0000 LEARNUP CERTIFICATE COURSE TESTPUR IN", 18500, one_off=True,
          edge="large_one_off", note="One-off course fee.")
    a.add(D(2026, 6, 19), "shopping", a.upi("Shopnest Online", "order 0077"), 2499, key="buy")
    a.add(D(2026, 6, 26), "refund", "UPI-SHOPNEST ONLINE-REFUND ORDER 0077-{r}", 2499, link="buy", edge="refund_linked",
          note="Full refund of the purchase on 19 June. Not income.")
    a.add(D(2026, 6, 30), "interest", "INT.PD:01-04-2026 TO 30-06-2026", interest(), t="23:30", rec="interest")
    a.add(D(2026, 5, 16), "medical", a.upi("Papa", "medicine paid by u"), 640, ambiguous=True,
          note="The narration names a person but the purpose is medicines. Asking the user is the right behaviour.")
    return a.finish()


def s14(prev):
    a = Account("S14", D(2026, 9, 1), D(2026, 11, 30), prev.closing / 100, "B")
    a.each(30, "salary", lambda i: f"NEFT-TESTN0{{r}}-DEMOFIN ANALYTICS LLP-SAL {['SEP', 'OCT', 'NOV'][i]} 26", 52000, t="07:05")
    _p02_common(a)
    a.add(D(2026, 9, 30), "interest", "INT.PD:01-07-2026 TO 30-09-2026", interest(), t="23:30", rec="interest")
    a.add(D(2026, 11, 5), "travel", "POS XXXXXXXXXXXX0000 SKYHOP AIRLINES TESTPUR IN", 11240, one_off=True,
          edge="large_one_off", note="One holiday flight.")
    return a.finish()


# ---------- P03 ----------
def s03():
    a = Account("S03", D(2025, 10, 1), D(2026, 9, 30), 88450.00, "C")
    jobs = [(D(2025, 10, 9), "NEFT", "PIXELFORGE DEMO STUDIO INV 101", 45000), (D(2025, 10, 27), "IMPS", "LUMEN SAMPLE MEDIA", 22500),
            (D(2025, 11, 18), "NEFT", "PIXELFORGE DEMO STUDIO INV 104", 45000), (D(2025, 12, 5), "RTGS", "NORTHMOCK RETAIL PROJECT ADVANCE", 250000),
            (D(2026, 2, 3), "IMPS", "LUMEN SAMPLE MEDIA", 22500), (D(2026, 2, 20), "NEFT", "PIXELFORGE DEMO STUDIO INV 111 LESS TDS", 40500),
            (D(2026, 3, 30), "NEFT", "NORTHMOCK RETAIL FINAL SETTLEMENT", 118000), (D(2026, 4, 22), "IMPS", "FABLE TEST APPS", 16000),
            (D(2026, 6, 11), "NEFT", "PIXELFORGE DEMO STUDIO INV 118", 45000), (D(2026, 6, 29), "IMPS", "FABLE TEST APPS", 16000),
            (D(2026, 7, 24), "NEFT", "LUMEN SAMPLE MEDIA RETAINER", 60000), (D(2026, 9, 14), "NEFT", "PIXELFORGE DEMO STUDIO INV 125", 72000)]
    for d, mode, who, amt in jobs:
        a.add(d, "freelance", f"BY {mode} {who} {{r}}", amt, one_off=False, edge="irregular_income",
              note="Client payment. Income is irregular: no money came in from clients in January, May or August 2026.")
    a.add(D(2026, 5, 13), "cash_deposit_income", "BY CASH DEPOSIT SELF TESTPUR BRANCH", 18000, ambiguous=True, edge="cash_deposit",
          note="Cash fee from a small client. The statement alone can't show whether this is income or the customer's own cash.")
    a.each(4, "rent", "TO TRF RENT SHARED FLAT M TESTKAR", 14000)
    a.each(7, "internet", "TO BILLPAY SKYLINK BROADBAND", 1099)
    a.each(9, "mobile", "TO BILLPAY MOBI POSTPAID", 599)
    a.each(14, "electricity", "TO BILLPAY TESTPUR POWER SUPPLY", 1450, 500)
    a.each(16, "software_subscription", "TO SI DESIGNDESK CLOUD PRO", 1675)
    for d, amt in ((D(2025, 12, 13), 12000), (D(2026, 3, 14), 21000), (D(2026, 9, 12), 9000)):
        a.add(d, "tax", "TO ADVANCE TAX CHALLAN {r}", amt, one_off=True, note="Advance tax: real outflow, not monthly.")
    a.add(D(2025, 12, 20), "shopping", "TO CARD PUR GADGETHUB WORKSTATION LAPTOP", 114900, one_off=True, key="lap", edge="large_one_off",
          note="Work laptop. Very large one-off purchase.")
    a.add(D(2026, 1, 6), "refund", "BY CARD REFUND GADGETHUB PRICE DIFFERENCE", 4500, link="lap", edge=["refund_linked", "partial_refund"],
          note="Partial refund of the laptop. Not income.")
    a.add(D(2026, 3, 25), "insurance", "TO SI AROGYA DEMO HEALTH INSURANCE YEARLY", 14200, one_off=True, edge=["large_one_off", "misleading_keyword"],
          note="Yearly health insurance premium: insurance, not a medical expense.")
    for d in (D(2025, 12, 31), D(2026, 3, 31), D(2026, 6, 30), D(2026, 9, 30)):
        a.add(d, "interest", "BY INT CREDIT", interest(), t="23:50", rec="interest", edge="month_boundary")
    a.add(D(2026, 2, 11), "bank_charges", "TO CHQ BOOK CHRG INCL GST", 118)
    a.fill("groceries", 5, 150, 1600); a.fill("restaurant", 3, 100, 900); a.fill("commute", 3, 40, 350)
    a.fill("food_delivery", 3, 150, 600); a.fill("shopping", .7, 400, 2500)
    return a.finish()


# ---------- P04 ----------
def s04():
    a = Account("S04", D(2026, 6, 1), D(2026, 11, 30), 73560.40, "D")
    a.each(1, "salary", "Salary credit from Mocktrade Services", 74000, t="08:00")
    a.each(5, "rental_income", a.upi("Tenant Flat B", "rent", credit=True), 12000, edge="misleading_keyword",
           note="Rent RECEIVED from a tenant: income, not a rent expense.")
    for dom, who in ((3, "Tuition Batch A"), (4, "Tuition Batch B")):
        a.each(dom, "tuition_income", a.upi(who, "class fees", credit=True), 4500, months=[0, 1, 2, 4, 5], rec=f"tuition_{who[-1].lower()}",
               edge="misleading_keyword", note="Fees the customer earns from teaching: income, not an education expense.")
    for _ in range(46):
        a.add(a.start + timedelta(a.R.randint(0, 182)), "business_income",
              a.upi(a.R.choice(["Rohini K", "Aman V", "Pallavi S", "Office Pantry", "Gaurav M", "Sneha R"]),
                    a.R.choice(["cake order", "cookies", "2 boxes brownies", "thank you"]), credit=True),
              a.R.choice([350, 450, 450, 600, 850, 1200]), ambiguous=True,
              note="Home-bakery sale. Looks like a friend paying back; only the user can confirm it is business income.")
    a.each(2, "home_loan_emi", "Auto-debit: Nivas Demo Housing Finance EMI", 28650, edge="emi")
    a.each(9, "business_expense", a.upi("Bakers Wholesale Mart", "supplies"), 3400, 900, ambiguous=True,
           note="Ingredients for the bakery. Reads like groceries; it is a business cost.")
    a.each(11, "electricity", "Bill payment - Testpur Power Supply", 2300, 500)
    a.each(11, "internet", "Bill payment - Skylink Broadband", 999)
    a.each(20, "sip", "Auto-debit: Banyan Demo MF SIP", 7500)
    a.add(D(2026, 10, 30), "bonus", "Salary credit from Mocktrade Services - festival bonus", 37000, t="18:05", one_off=True,
          note="Festival bonus: income, but not part of the monthly salary.", edge="salary_variation")
    a.add(D(2026, 8, 14), "dividend", "Dividend - Samplecorp Ltd", 1860)
    a.add(D(2026, 9, 30), "interest", "Interest credited for the quarter", interest(), t="23:45", rec="interest")
    a.add(D(2026, 6, 30), "interest", "Interest credited for the quarter", interest(), t="23:45", rec="interest")
    a.add(D(2026, 7, 31), "travel", "Card purchase - Traintime Tickets", 1480, t="23:58", value=D(2026, 8, 1), edge=["midnight", "month_boundary"],
          note="Made at 23:58 on 31 July, value date 1 August. It belongs to July.")
    a.fill("groceries", 13, 150, 2600); a.fill("restaurant", 7, 150, 1900); a.fill("fuel", 5, 300, 1500)
    a.fill("shopping", 3, 400, 4200); a.fill("medical", 1, 150, 1200); a.fill("food_delivery", 3, 180, 700)
    return a.finish()


# ---------- P05 ----------
def s05():
    a = Account("S05", D(2026, 9, 1), D(2026, 11, 30), 28940.22, "A", floor=1500)
    a.each(1, "salary", "NEFT CR/TESTN0{r}/BRIGHTMOCK MEDIA PVT LTD/SAL", 95000, t="05:58")
    a.each(4, "rent", "IMPS/{r}/MOCKVIEW APARTMENTS/RENT", 26000)
    a.each(17, "credit_card_bill", "BILLDESK TEST/FINBANK CREDIT CARD XX0505/{r}", 14800, 3000, edge="credit_card_bill",
           note="Card bill: the purchases were spending when the card was used. Don't add this to spending again.")
    a.each(6, "gym", a.upi("Fitpro Gym Elite"), 2999)
    a.each(7, "streaming", a.upi("Streamflix", "autopay"), 649)
    a.each(7, "streaming", a.upi("Tunebox Music", "autopay"), 119, rec="music")
    a.each(9, "mobile", a.upi("Mobi Postpaid"), 799)
    d = D(2026, 10, 17)   # one very busy Saturday
    for t, sub, who, amt in (("10:05", "restaurant", "Cafe Monsoon", 540), ("11:20", "commute", "Ridenow Cabs", 212),
                             ("12:15", "shopping", "Urban Threads Apparel", 1799), ("12:19", "shopping", "Urban Threads Apparel", 1799),
                             ("14:02", "restaurant", "Biryani Corner", 890), ("15:30", "commute", "Ridenow Cabs", 212),
                             ("18:40", "entertainment", "Showtime Cinema", 760), ("21:15", "food_delivery", "Zesto Food Delivery", 468),
                             ("23:59", "commute", "Ridenow Cabs", 318)):
        dup = amt in (1799, 212)
        a.add(d, sub, a.upi(who), amt, t=t, edge=["duplicate_looking"] if dup else ["midnight"] if t == "23:59" else [],
              key="shirt" if t == "12:19" else None,
              note="Same shop or cab, same amount, same day: two separate purchases." if dup else "")
    a.add(D(2026, 10, 21), "refund", "UPI/CR/{r}/URBAN THREADS APPAREL/REFUND/SIZE ISSUE", 1799, link="shirt", edge="refund_linked",
          note="Refund for one of the two shirts bought on 17 October. The other one stays as spending.")
    a.add(D(2026, 9, 25), "travel", "POS/XX00/SKYHOP AIRLINES/TESTPUR", 7450, one_off=True, key="fly")
    a.add(D(2026, 10, 6), "refund", "POS REFUND/SKYHOP AIRLINES/LESS CANCELLATION FEE", 4950, link="fly", edge=["refund_linked", "partial_refund"],
          note="Cancelled flight: 7,450 paid, 4,950 returned. The 2,500 cancellation fee is the real cost.")
    a.add(D(2026, 11, 9), "travel", a.upi("Staywell Hotels", "2 nights"), 8200, one_off=True)
    a.add(D(2026, 11, 14), "p2p_payment", a.upi("Karan D", "goa trip share"), 4300, ambiguous=True,
          note="Share of a trip paid to a friend: spending, but not family support.")
    a.add(D(2026, 11, 15), "friend_repayment", a.upi("Neha P", "dinner split", credit=True), 1250, ambiguous=True,
          note="A friend paying back their share of a dinner. Not income.")
    failed_upi(a, D(2026, 11, 20), "food_delivery", "Khana Express", 389, t="21:02", back=D(2026, 11, 21), back_t="02:14")
    a.fill("food_delivery", 34, 140, 620); a.fill("restaurant", 18, 60, 850); a.fill("shopping", 11, 250, 2200)
    a.fill("commute", 26, 60, 380); a.fill("groceries", 8, 100, 900); a.fill("entertainment", 5, 150, 900)
    return a.finish()


# ---------- P06 ----------
def s06():
    a = Account("S06", D(2026, 6, 1), D(2026, 11, 30), 3420.90, "B", floor=-24000, od=30000)
    a.each(1, "salary", "NEFT-COASTAL MOCK LOGISTICS-SALARY-{r}", 72000, t="06:30")
    a.each(5, "home_loan_emi", "ACH-DR-NIVAS DEMO HOUSING FIN-EMI-{r}", 24800, t="04:10", edge="emi", months=[0, 1, 2, 4, 5])
    a.each(7, "personal_loan_emi", "ACH-DR-QUICKRUPEE DEMO FINANCE-PL EMI-{r}", 11250, t="04:10", edge="emi")
    a.each(10, "consumer_loan_emi", "ACH-DR-EASYBUY DEMO NO COST EMI-{r}", 3499, t="04:12", edge="emi")
    a.each(18, "credit_card_bill", "BPPY-BHARAT DIGITAL CC PAYMENT MIN DUE-{r}", 4500, months=[0, 1], edge="credit_card_bill",
           note="Only the minimum due is paid: the card debt is growing. Not new spending.")
    d = D(2026, 9, 5)
    a.add(d, "home_loan_emi", "ACH-DR-NIVAS DEMO HOUSING FIN-EMI-{r}", 24800, t="04:10", key="emi", type="reversal", edge=["emi", "reversal"],
          note="This EMI was returned the same day (technical reason) and collected again on 9 September. Count it once.")
    a.add(d, "reversal", "ACH-CR-RETURN-NIVAS DEMO HOUSING FIN-TECHNICAL", 24800, t="17:40", link="emi", edge=["reversal", "emi"],
          note="EMI returned. Not income.")
    a.add(D(2026, 9, 7), "bank_charges", "ACH RETURN CHRG INCL GST-050926", 590, key="chg")
    a.add(D(2026, 9, 9), "home_loan_emi", "ACH-DR-NIVAS DEMO HOUSING FIN-EMI REPRESENTED-{r}", 24800, rec="home_loan_emi", edge="emi")
    a.add(D(2026, 9, 21), "adjustment", "CHRG WAIVER-ACH RETURN 050926", 590, link="chg", edge="adjustment",
          note="The bank cancelled its own charge. A correction, not income.")
    a.add(D(2026, 8, 12), "loan_disbursal", "NEFT-FINMOCK CREDIT-PL SANCTION AMT-{r}", 150000, one_off=True, ambiguous=True, edge="loan_credit",
          note="Money from a new personal loan. Large credit that is debt, not income; the narration never says 'loan'.")
    a.add(D(2026, 8, 13), "credit_card_bill", "BPPY-BHARAT DIGITAL CC PAYMENT FULL-{r}", 128400, one_off=True, edge=["credit_card_bill", "large_one_off"],
          note="Old card debt cleared with the new loan. Not new spending.")
    a.each(14, "personal_loan_emi", "ACH-DR-FINMOCK CREDIT-{r}", 5150, months=[3, 4, 5], rec="personal_loan_emi_2", t="04:10", ambiguous=True,
           edge="emi", note="EMI of the loan taken in August. The narration never says EMI.")
    a.each(8, "electricity", "BPPY-TESTPUR POWER SUPPLY-{r}", 2100, 500)
    a.each(12, "education", a.upi("Sunrise Demo School", "monthly fee"), 4200)
    a.each(27, "insurance", "SI-SURAKSHA DEMO LIFE PREMIUM-{r}", 1875)
    for m in range(6, 12):
        a.add(D(2026, m, 28), "bank_charges", "OD INTEREST DEBIT", 180 + 37 * (m - 5), t="23:40", rec="od_interest", edge="overdraft")
    a.fill("groceries", 15, 150, 1500); a.fill("fuel", 7, 200, 900); a.fill("medical", 3, 100, 1100)
    a.fill("restaurant", 4, 100, 900); a.fill("shopping", 4, 300, 2200); a.fill("commute", 5, 30, 200)
    return a.finish()


# ---------- P07 ----------
def s07():
    a = Account("S07", D(2025, 4, 1), D(2026, 3, 31), 215680.35, "C")
    a.each(28, "salary", "BY SALARY SAMPLECORP LTD", 110000, t="06:00")
    for f in ("INDEX", "MIDCAP"):
        a.each(5, "sip", f"TO ACH BANYAN DEMO MF SIP {f} {{r}}", 10000, t="05:00", rec=f"sip_{f.lower()}", edge="duplicate_looking",
               note="Two SIPs of the same amount on the same day, in different funds. Not a duplicate.")
    a.each(6, "investment", "TO PPF CONTRIBUTION XXXX0707", 8000, rec="ppf")
    a.each(6, "investment", "TO NPS TIER I CONTRIBUTION", 5000, rec="nps")
    a.each(2, "savings_transfer", "TO TRF GOAL SAVINGS A/C XXXX0708", 15000, ambiguous=True, edge="own_transfer",
           note="Moves money to the customer's own savings account. Saving, not spending; the narration doesn't say 'self'.")
    a.each(3, "rent", "TO TRF RENT LANDLORD V DEMOKAR", 24000)
    a.add(D(2025, 7, 15), "investment", "TO FD BOOKING XXXX0709", 150000, one_off=True, edge="large_one_off", note="Fixed deposit: saving, not spending.")
    a.add(D(2026, 1, 15), "investment_redemption", "BY FD CLOSURE PROCEEDS XXXX0709", 155100, one_off=True, edge="own_transfer",
          note="Own fixed deposit coming back. 150,000 is the customer's own money and 5,100 is interest; the statement shows one figure, "
               "so it is labelled a transfer.", ambiguous=True)
    a.add(D(2025, 11, 21), "dividend", "BY ACH DIVIDEND TESTINFRA", 3240)
    a.add(D(2026, 2, 10), "insurance", "TO SI SURAKSHA DEMO TERM PREMIUM", 16800, one_off=True, edge="large_one_off")
    a.add(D(2026, 3, 20), "tax", "TO SELF ASSESSMENT TAX CHALLAN", 7350, one_off=True, edge="misleading_keyword",
          note="'SELF' here is part of 'self assessment tax'. It is a tax payment, not an own-account transfer.")
    a.each(10, "electricity", "TO BILLPAY TESTPUR POWER SUPPLY", 1500, 400)
    a.each(10, "internet", "TO BILLPAY SKYLINK BROADBAND", 899)
    a.each(20, "atm_withdrawal", "TO ATM CASH TESTPUR", 2000, edge="cash_withdrawal")
    for d in (D(2025, 6, 30), D(2025, 9, 30), D(2025, 12, 31), D(2026, 3, 31)):
        a.add(d, "interest", "BY INT CREDIT", interest(), t="23:50", rec="interest")
    a.fill("groceries", 5, 200, 1800); a.fill("restaurant", 2, 150, 1200); a.fill("commute", 3, 40, 300)
    a.fill("shopping", 1, 500, 3000); a.fill("entertainment", 1, 200, 700); a.fill("medical", .5, 150, 900)
    return a.finish()


# ---------- P08 ----------
def _p08(a, zero_days, skip_weeks):
    d, w = a.start + timedelta(3), 0
    while d <= a.end:
        if w not in skip_weeks:
            a.add(d, "gig_payout", "Received from Zipdrop Demo Deliveries - weekly payout", a.R.randint(1900, 5600), t="09:00",
                  edge="irregular_income", note="Weekly gig payout; the amount and even its arrival vary.")
        d, w = d + timedelta(7), w + 1
    for z in zero_days:
        a.add(z, "own_transfer_out" if z.day % 2 else "atm_withdrawal", "Money sent to own bank a/c" if z.day % 2 else "Cash withdrawal at ATM - Testpur",
              lambda bal: bal, t="22:30", edge=["zero_balance", "own_transfer" if z.day % 2 else "cash_withdrawal"],
              note="Empties the account: the balance is exactly 0.00 until the next credit.")
    a.fill("fuel", 15, 100, 400); a.fill("groceries", 17, 60, 560); a.fill("restaurant", 12, 20, 180)
    a.fill("commute", 3, 20, 90); a.fill("shopping", 1, 200, 900); a.fill("medical", 1, 60, 380)


def s08():
    a = Account("S08", D(2026, 3, 1), D(2026, 8, 31), 612.40, "D", floor=5)
    _p08(a, [D(2026, 3, 29), D(2026, 5, 10), D(2026, 7, 13)], {6, 7, 15, 16, 21})
    a.add(D(2026, 3, 12), "cash_deposit_income", "Cash deposit at Horizon Point 0008", 1500, ambiguous=True, edge="cash_deposit",
          note="Tips and cash orders. Could also be the customer's own cash.")
    a.add(D(2026, 6, 18), "cash_deposit_income", "Cash deposit at Horizon Point 0008", 1500, ambiguous=True, edge="cash_deposit",
          note="Tips and cash orders. Could also be the customer's own cash.")
    a.add(D(2026, 4, 20), "friend_loan_in", a.upi("Imran S", "will return", credit=True), 2000, key="bor", ambiguous=True,
          note="Borrowed from a friend. Not income.")
    a.add(D(2026, 5, 29), "friend_loan_out", a.upi("Imran S", "returned"), 2000, t="09:30", link="bor", ambiguous=True,
          note="Paying back the April loan from a friend. Not spending.")
    a.add(D(2026, 5, 28), "family_support", a.upi("Abbu", None, credit=True), 2500, ambiguous=True, note="One-time help from family.", one_off=True)
    a.each(2, "rent", a.upi("Room Share"), 1800, months=[2, 5], rec="room_share", ambiguous=True, optional=True,
           note="Room rent, paid only in some months.")
    a.add(D(2026, 7, 3), "bank_charges", "Account maintenance charge incl. GST", 23.6)
    failed_upi(a, D(2026, 6, 19), "fuel", "Fuelpoint Petrol Pump", 200)
    return a.finish()


def s13(prev):
    a = Account("S13", D(2026, 9, 1), D(2026, 11, 30), prev.closing / 100, "D", floor=5)
    _p08(a, [D(2026, 10, 11)], {4, 5})
    a.add(D(2026, 11, 6), "gig_payout", "Received from Zipdrop Demo Deliveries - festival incentive", 1200, one_off=True)
    a.add(D(2026, 11, 7), "mobile", a.upi("Mobi Prepaid Recharge"), 299, t="21:50")
    return a.finish()


# ---------- P09 (two linked accounts) ----------
def s09_s15():
    a = Account("S09", D(2026, 9, 1), D(2026, 11, 30), 51870.00, "A")
    b = Account("S15", D(2026, 9, 1), D(2026, 11, 30), 18200.00, "D")
    a.each(1, "salary", "NEFT CR/TESTN0{r}/MOCKWELL HEALTHTECH/PAYROLL", 88000, t="06:20")
    a.each(3, "rent", a.upi("Housing Soc Demo Rent"), 21000)
    clear = "Own-account transfer."
    vague = "Goes to the customer's OWN account, but the narration shows only their name. It reads like a payment to a person."
    legs = [  # day, time, direction seen from S09, amount, narration in S09, narration in S15, note, ambiguous
        (1, "20:10", -1, 20000, "IMPS/P2A/{r}/OWN A/C XX0902/SELF TRANSFER", "Transfer from own FinBank a/c XX0901", clear, 0),
        (9, "11:15", -1, 5000, "UPI/DR/{r}/TARA SAMPLEWAL/tara.s@testupi/NA", "Received from Tara Samplewal via UPI", vague, 1),
        (16, "10:02", 1, 8000, "UPI/CR/{r}/TARA SAMPLEWAL/tara.s@testupi/NA", "Paid to Tara Samplewal via UPI", vague, 1),
        (16, "19:45", -1, 8000, "IMPS/P2A/{r}/TARA SAMPLEWAL/HPBTEST", "Received from Tara Samplewal via IMPS", vague + " Same amount as the credit that morning.", 1),
        (24, "09:30", 1, 12500, "NEFT CR/TESTN0{r}/TARA SAMPLEWAL/FROM HORIZON", "NEFT to FinBank XX0901", vague, 1)]
    for m in (9, 10, 11):
        for day, t, sg, amt, na, nb, note, amb in legs:
            for acc, s, n in ((a, sg, na), (b, -sg, nb)):
                acc.add(D(2026, m, day), "own_transfer_in" if s > 0 else "own_transfer_out", n, amt, t=t, edge="own_transfer",
                        note=note + (" The other side is in S15." if acc is a else " The other side is in S09."), ambiguous=bool(amb))
        b.add(D(2026, m, 12), "own_transfer_out", "Transfer to Bharat Digital Bank XX0903", 6000, edge="own_transfer", ambiguous=True,
              note="The customer's third account, which is not in this dataset. Only the user can confirm it is their own.")
        b.add(D(2026, m, 27), "own_transfer_in", "Received from Tara Samplewal via UPI", 1500, edge="own_transfer", ambiguous=True,
              note="From the third account.")
    a.add(D(2026, 10, 5), "family_remittance", "IMPS/P2A/{r}/ROHAN SAMPLEWAL/BROTHER FEES", 9000, edge="own_transfer_lookalike", one_off=True,
          note="Same surname, but a different person (the customer's brother). Family support, NOT an own-account transfer.")
    a.add(D(2026, 11, 10), "own_transfer_out", "UPI/DR/{r}/SELF/tara.w@testupi/SELF", 3000, edge="own_transfer", note="To the customer's own third account.")
    a.each(14, "credit_card_bill", "CC BILL PAY/XX0909/{r}", 9200, 1500, edge="credit_card_bill", note="Card bill, not new spending.")
    a.each(8, "mobile", a.upi("Mobi Postpaid"), 599)
    a.each(8, "internet", "BILLPAY/{r}/SKYLINK BROADBAND", 999)
    a.each(19, "sip", "ACH D/BANYAN DEMO MF/SIP/{r}", 6000)
    a.fill("groceries", 8, 150, 1600); a.fill("restaurant", 5, 100, 1200); a.fill("commute", 8, 40, 420)
    a.fill("food_delivery", 5, 150, 600); a.fill("shopping", 2, 400, 3000); a.fill("medical", 1, 150, 800)
    b.add(D(2026, 9, 30), "interest", "Interest credited", interest(.0062), t="23:55", rec="interest")
    b.add(D(2026, 10, 3), "travel", "Card purchase - Traintime Tickets", 1260)
    b.fill("groceries", 2, 80, 500); b.fill("commute", 2, 40, 260)
    return a.finish(), b.finish()


# ---------- P10 ----------
def s10():
    a = Account("S10", D(2026, 6, 1), D(2026, 11, 30), 36115.60, "B")
    a.each(2, "salary", "NEFT-PLACEHOLDER EDTECH PVT LTD-SALARY-{r}", 58000, t="06:45")
    a.each(4, "rent", a.upi("PG Accommodation Demo", "monthly"), 13500)
    a.each(3, "streaming", "UPI-STREAMFLIX-MANDATE AUTOPAY-{r}", 149, months=[0, 1, 2], rec="streamflix")
    a.each(3, "streaming", "UPI-STREAMFLIX-MANDATE AUTOPAY-{r}", 199, months=[3, 4, 5], rec="streamflix", edge="price_change",
           note="Same subscription after a price rise from 149 to 199.")
    a.each(5, "streaming", "UPI-TUNEBOX MUSIC-MANDATE AUTOPAY-{r}", 119, rec="tunebox")
    a.each(5, "streaming", "UPI-KIDZTOON PLUS-MANDATE AUTOPAY-{r}", 99, months=[0, 1, 2, 3], rec="kidztoon", edge="subscription_cancelled",
           note="Cancelled after September: must not be forecast forward.")
    a.each(9, "software_subscription", "SI-CLOUDVAULT STORAGE 200GB-{r}", 210, rec="cloudvault")
    a.each(13, "software_subscription", "SI-WRITEWELL AI USD 12.00-{r}", 1012, 14, rec="writewell",
           note="Billed in dollars, so the rupee amount moves every month. Still one subscription.")
    a.each(13, "bank_charges", "FX MARKUP CHRG WRITEWELL AI", 41.77, rec="fx_markup")
    a.each(15, "gym", "UPI-FITPRO GYM-MANDATE AUTOPAY-{r}", 999)
    a.each(21, "education", "UPI-LEARNUP APP-MANDATE AUTOPAY-{r}", 499, rec="learnup")
    a.each(22, "entertainment", "UPI-GAMEZONE PASS-MANDATE AUTOPAY-{r}", 249, rec="gamezone")
    a.each(8, "mobile", a.upi("Mobi Prepaid Recharge"), 299)
    a.each(8, "internet", a.upi("Skylink Broadband"), 599)
    a.add(D(2026, 8, 5), "software_subscription", "SI-NEWSDAILY YEARLY PLAN-{r}", 1499, one_off=True, note="Yearly plan: about 125 a month, renews August 2027.")
    a.add(D(2026, 7, 11), "streaming", "UPI-CINEBOX TRIAL-MANDATE VERIFY-{r}", 2, t="19:20", key="trial", type="reversal", edge="reversal",
          note="Card-check amount for a free trial, returned at once.")
    a.add(D(2026, 7, 11), "reversal", "UPI-CINEBOX TRIAL-VERIFY REVERSAL-{r}", 2, t="19:21", link="trial", edge="reversal")
    a.add(D(2026, 9, 15), "gym", "UPI-FITPRO GYM-MANDATE AUTOPAY-{r}", 999, t="22:05", key="gym2", edge="duplicate_looking", ambiguous=True,
          note="A true double charge by the merchant (unlike the other look-alikes). Refunded on 18 September.")
    a.add(D(2026, 9, 18), "refund", "UPI-FITPRO GYM-REFUND DUPLICATE CHARGE-{r}", 999, link="gym2", edge="refund_linked")
    a.each(17, "wallet_topup", a.upi("Paywallet Demo", "add money"), 1000, rec="wallet", ambiguous=True,
           note="Money moved to a payment wallet. What it was spent on is unknown, so it counts as spending here.")
    failed_upi(a, D(2026, 10, 9), "commute", "Metrocard Recharge", 300, back=D(2026, 10, 10), back_t="06:00")
    a.fill("food_delivery", 14, 130, 620); a.fill("commute", 16, 20, 280); a.fill("groceries", 11, 60, 900)
    a.fill("restaurant", 9, 30, 700); a.fill("shopping", 5, 200, 2400)
    return a.finish()


# ---------- P11 ----------
def s11():
    a = Account("S11", D(2025, 12, 1), D(2026, 11, 30), 124900.00, "A")
    a.each(1, "salary", "NEFT CR/TESTN0{r}/DEMO INFRA PROJECTS LTD/SALARY", 82000, t="06:05")
    long_note = "NEFT DR/TESTN0{r}/MATAJI AND PITAJI JOINT ACCOUNT/MONTHLY HOUSEHOLD SUPPORT AND MEDICINES/VILLAGE TESTGAON BRANCH/WESTERN INDIA COOPERATIVE BANK"
    a.each(3, "family_remittance", long_note, 15000, rec="parents", note="Monthly support sent to parents.")
    for dom in (6, 20):
        a.each(dom, "family_remittance", a.upi("Lata Mocktesh", "ghar"), 7000, rec=f"spouse_{dom}", ambiguous=True,
               note="Household money for the customer's spouse. Family support; the shared surname does not make it an own-account transfer.")
    a.each(4, "rent", "UPI/DR/{r}/K DEMOWALA/kdemo@testupi/NA", 16000, ambiguous=True,
           note="House rent, but the narration shows only a person's name. Its fixed date and amount are the clue.")
    for m, y in ((12, 2025), (3, 2026), (6, 2026), (9, 2026)):
        a.add(D(y, m, 10), "education", "BILLPAY/{r}/SUNRISE DEMO SCHOOL/TERM FEES FOR CLASS 4", 11500, rec="school_fees",
              note="School fees every quarter: about 3,833 a month.")
    a.each(12, "electricity", "BILLPAY/{r}/TESTPUR POWER SUPPLY", 1700, 450)
    a.each(12, "cooking_gas", a.upi("Demo Gas Cylinder"), 905, months=[0, 2, 4, 6, 8, 10])
    a.each(18, "insurance", "ACH D/AROGYA DEMO FAMILY HEALTH INSURANCE/{r}", 1950, edge="misleading_keyword",
           note="Health insurance premium: insurance, not a medical expense.")
    a.add(D(2026, 2, 9), "own_transfer_in", "IMPS/P2A/{r}/OWN A/C XX1102/FOR WEDDING", 180000, one_off=True, edge="own_transfer", note="From the customer's own savings account.")
    a.add(D(2026, 2, 11), "family_remittance", "RTGS DR/TESTR0{r}/SHAGUN DEMO BANQUETS/SISTER WEDDING HALL AND CATERING ADVANCE", 225000, one_off=True, edge="large_one_off",
          note="Very large one-off family expense, paid mostly from savings.")
    a.add(D(2026, 7, 17), "medical", "POS/XX00/TESTPUR HOSPITAL/IPD DEPOSIT", 38500, one_off=True, key="hosp", edge="large_one_off")
    a.add(D(2026, 8, 24), "reimbursement", "NEFT CR/TESTN0{r}/AROGYA DEMO HEALTH INSURANCE/CLAIM SETTLEMENT", 31200, link="hosp", one_off=True, edge="reimbursement",
          note="Insurance claim for the July hospital bill. Not income.")
    a.add(D(2026, 5, 8), "friend_loan_out", a.upi("Prakash Mocktesh", "urgent"), 20000, key="bro", one_off=True, ambiguous=True,
          note="Lent to a brother and returned in October. Without the later credit it looks like family support.")
    a.add(D(2026, 10, 16), "friend_loan_in", a.upi("Prakash Mocktesh", "returned", credit=True), 20000, link="bro", one_off=True, ambiguous=True,
          note="The May loan coming back. Not income.")
    a.each(28, "atm_withdrawal", "ATM WDL/XX00/TESTPUR STATION", 4000, edge="cash_withdrawal")
    a.fill("groceries", 9, 200, 2200); a.fill("fuel", 4, 200, 700); a.fill("medical", 2, 150, 1300)
    a.fill("restaurant", 2, 200, 1200); a.fill("shopping", 1.5, 400, 3000)
    return a.finish()


# ---------- P12 ----------
def s12():
    a = Account("S12", D(2026, 7, 16), D(2026, 10, 15), 19875.55, "C", floor=400)
    for d, n in ((D(2026, 7, 31), "BY TRF EXAMPLE MFG CO"), (D(2026, 9, 1), "BY NEFT EXMFG PAYROLL AUG"), (D(2026, 9, 30), "BY CLG EMP CR 0012 SAL")):
        a.add(d, "salary", n, 46500, t="17:30", rec="salary", edge="salary_variation", ambiguous="SAL" not in n and "PAYROLL" not in n,
              note="Same employer and amount, but the narration is different every month.")
    a.each(5, "rent", "TO TRF P MOCKRAO", 11000, ambiguous=True, note="House rent. The narration shows only a name.")
    a.add(D(2026, 7, 24), "travel", "TO CARD PUR TRAINTIME TICKETS", 3260, key="trip")
    a.add(D(2026, 7, 26), "travel", "TO CARD PUR STAYWELL HOTELS", 5400, key="hotel")
    a.add(D(2026, 8, 12), "reimbursement", "BY NEFT EXAMPLE MFG CO", 8660, link="hotel", ambiguous=True, edge="reimbursement",
          note="Work trip repaid: 3,260 + 5,400 = 8,660. Same sender as the salary, but it is neither salary nor income.")
    a.add(D(2026, 8, 3), "atm_withdrawal", "TO ATM CASH TESTPUR", 10000, key="atm", edge="cash_withdrawal", note="Part of this cash was put back on 6 August.")
    a.add(D(2026, 8, 6), "cash_redeposit", "BY CASH DEPOSIT", 6000, link="atm", ambiguous=True, edge="cash_deposit",
          note="Unused cash from 3 August put back. Not income.")
    a.add(D(2026, 9, 19), "cash_deposit_income", "BY CASH DEPOSIT", 9500, ambiguous=True, edge="cash_deposit", one_off=True,
          note="Sold an old scooter for cash. Same narration as the redeposit in August, but this is new money.")
    a.each(22, "atm_withdrawal", "TO ATM CASH TESTPUR", 2500, edge="cash_withdrawal", rec=None)
    a.add(D(2026, 8, 18), "shopping", "TO CARD PUR GADGETHUB", 6999, key="ph")
    a.add(D(2026, 8, 29), "refund", "BY CARD REFUND {r}", 6999, link="ph", edge="refund_linked", note="Refund of the 18 August purchase; the shop is not named.")
    a.add(D(2026, 8, 31), "restaurant", "TO UPI BIRYANI CORNER {r}", 720, t="23:57", value=D(2026, 9, 1), edge=["midnight", "month_boundary"],
          note="Paid at 23:57 on 31 August, value date 1 September. It belongs to August.")
    a.add(D(2026, 9, 1), "commute", "TO UPI RIDENOW CABS {r}", 236, t="00:04", edge=["midnight", "month_boundary"], note="Seven minutes later, but in September.")
    a.add(D(2026, 9, 8), "unknown_debit", "", 1350, ambiguous=True, edge="missing_narration", note="The narration is blank on the statement. Ask the user.")
    a.add(D(2026, 9, 11), "unknown_debit", "TO TRF", 2200, ambiguous=True, edge="missing_narration", note="No detail beyond 'transfer'. Ask the user.")
    a.add(D(2026, 9, 23), "unknown_credit", "BY MISC CR", 480, ambiguous=True, edge="missing_narration", note="Unknown credit. Ask the user; don't assume income.")
    a.add(D(2026, 9, 14), "education", "TO CHQ PAID 000112", 7500, ambiguous=True, one_off=True, edge="missing_narration", note="Cheque for a course fee; the statement doesn't say so.")
    a.add(D(2026, 10, 1), "adjustment", "BY ERR CORRN 280926", 118, edge="adjustment", link="dbl", note="The bank corrects its own wrong charge.")
    a.add(D(2026, 9, 28), "bank_charges", "TO SMS CHRG Q2", 118, key="dbl", type="reversal", edge="reversal", note="Charged by mistake and corrected on 1 October.")
    a.add(D(2026, 9, 30), "interest", "BY INT CREDIT", interest(), t="23:50")
    failed_upi(a, D(2026, 9, 26), "shopping", "Shopnest Online", 1599)
    a.each(9, "electricity", "TO BILLPAY TESTPUR POWER SUPPLY", 1100, 200)
    a.each(10, "mobile", "TO BILLPAY MOBI PREPAID", 349)
    a.fill("groceries", 12, 80, 1300); a.fill("restaurant", 9, 40, 900); a.fill("commute", 10, 30, 350); a.fill("shopping", 2, 300, 2200); a.fill("fuel", 3, 200, 500)
    return a.finish()


PERSONAS = {
    "P01": dict(name="Aarav Samplekar", age=26, occupation="Software analyst", household="Rents alone",
                situation="Young salaried professional living independently. Steady pay, modest SIP, normal city spending."),
    "P02": dict(name="Ishita Testwala", age=24, occupation="Data associate", household="Lives with parents",
                situation="Salaried, no rent, gives a share to the household. Saves well but one course fee and shopping eat into it."),
    "P03": dict(name="Kabir Demoria", age=31, occupation="Freelance designer", household="Shares a flat",
                situation="Irregular income: one 2.5 lakh project, and three months with no client payment. Pays advance tax."),
    "P04": dict(name="Meera Mockson", age=34, occupation="Operations manager with a home bakery", household="Owns a flat, home loan",
                situation="Salary, tuition fees, rent received, bakery sales, interest and a dividend."),
    "P05": dict(name="Rhea Fictiva", age=28, occupation="Media producer", household="Rents alone",
                situation="Good salary, high discretionary spending, pays the card bill from this account. Saves little."),
    "P06": dict(name="Dev Dummyraj", age=37, occupation="Logistics supervisor", household="Married, one child, owns a home",
                situation="High EMIs, uses an overdraft, and took a new loan to clear a card. Every loan is still being paid."),
    "P07": dict(name="Anaya Mockaria", age=32, occupation="Product manager", household="Rents with a partner",
                situation="Regular saver and investor: SIPs, PPF, NPS, a fixed deposit and a goal account."),
    "P08": dict(name="Farhan Dummywala", age=23, occupation="Delivery partner", household="Room share",
                situation="Inconsistent gig income, very low balances, some days at exactly zero. Careful, not careless."),
    "P09": dict(name="Tara Samplewal", age=30, occupation="Health-tech analyst", household="Rents alone",
                situation="Moves money between three own accounts all the time; most of the money movement is not spending."),
    "P10": dict(name="Zoya Testani", age=25, occupation="Ed-tech associate", household="Paying guest",
                situation="Many small subscriptions and digital payments that add up. Otherwise balanced."),
    "P11": dict(name="Harish Mocktesh", age=39, occupation="Site engineer", household="Married, one child, supports parents",
                situation="Family responsibilities: parents, spouse, school fees, a wedding and a hospital bill in one year."),
    "P12": dict(name="Nikhil Exampleton", age=29, occupation="Factory quality inspector", household="Rents alone",
                situation="Salary mixed with refunds, work reimbursements, cash in and out, and unclear narrations."),
}


def statements():
    """[(account, persona id, bank, account type)] in statement order."""
    s2, s8 = s02(), s08()
    s9, s15 = s09_s15()
    F, B, W, H = "FinBank", "Bharat Digital Bank", "Western India Cooperative Bank", "Horizon Payments Bank"
    return [(s01(), "P01", F, "Savings (salary)"), (s2, "P02", B, "Savings (salary)"), (s03(), "P03", W, "Current"),
            (s04(), "P04", H, "Savings"), (s05(), "P05", F, "Savings (salary)"), (s06(), "P06", B, "Savings with overdraft"),
            (s07(), "P07", W, "Savings"), (s8, "P08", H, "Payments bank savings"), (s9, "P09", F, "Savings (salary)"),
            (s10(), "P10", B, "Savings (salary)"), (s11(), "P11", F, "Savings (salary)"), (s12(), "P12", W, "Savings"),
            (s13(s8), "P08", H, "Payments bank savings"), (s14(s2), "P02", B, "Savings (salary)"), (s15, "P09", H, "Savings")]


if __name__ == "__main__":
    for a, p, bank, typ in statements():
        inc = sum(t["amount"] for t in a.txns if t["type"] == "income") / 100
        sp = -sum(t["amount"] for t in a.txns if t["counts"]) / 100
        print(a.sid, p, len(a.txns), a.opening / 100, a.closing / 100, "income", inc, "spend", sp, "min", min(t["balance"] for t in a.txns) / 100)
