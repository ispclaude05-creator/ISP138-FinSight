"""Generate 30 synthetic bank statement PDFs (fictional banks/people) as test data for the FinSight intake agent.

Usage: python3 scripts/generate_statements.py [out_dir]
Writes PDFs + manifest.json (ground truth per file) and zips them to sample_statements.zip.
"""
import json, os, random, shutil, subprocess, sys, tempfile, zipfile
from datetime import date, timedelta

from PIL import Image, ImageFilter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, TableStyle, Spacer

R = random.Random(138)
SS = getSampleStyleSheet()
SMALL = ParagraphStyle("s", parent=SS["Normal"], fontSize=7.5, leading=9)

# ---------- money / dates ----------
def inr(x):
    s = f"{abs(x):.2f}"; whole, dec = s.split(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        parts = []
        while len(head) > 2: parts.insert(0, head[-2:]); head = head[:-2]
        whole = ",".join([head] + parts + [tail]) if head else ",".join(parts + [tail])
    return whole + "." + dec

def money(x, cur):
    return inr(x) if cur == "INR" else f"{abs(x):,.2f}"

SYM = {"INR": "Rs.", "USD": "$", "EUR": "EUR ", "GBP": "GBP "}
DFMT = {"classic": "%d-%m-%Y", "signed": "%d %b %Y", "us": "%m/%d/%Y", "card": "%d/%m/%y", "minimal": "%d.%m.%Y"}

def days(start, end):
    d = start
    while d <= end: yield d; d += timedelta(1)

# ---------- transaction builders ----------
class T(list):
    def add(self, d, desc, amt, ref=None):
        self.append([d, desc, round(amt, 2), ref or f"{R.randint(10**9, 10**10-1)}"])
    def monthly(self, s, e, day, desc, amt, jitter=0):
        for d in days(s, e):
            if d.day == day: self.add(d, desc, amt + (R.uniform(-jitter, jitter) if jitter else 0))
    def spend(self, s, e, n, pool, lo, hi):
        span = (e - s).days
        for _ in range(n):
            self.add(s + timedelta(R.randint(0, span)), R.choice(pool), -R.uniform(lo, hi))

GROCERY = ["UPI/FreshKart Groceries", "UPI/DailyBasket Mart", "POS/Patel Provision Store", "UPI/GreenLeaf Vegetables"]
FOOD = ["UPI/Zesto Food Delivery", "UPI/TiffinBox", "POS/Cafe Monsoon", "UPI/Spice Route Restaurant"]
SHOP = ["UPI/ShopNest Online", "POS/Urban Threads Apparel", "UPI/GadgetHub", "POS/HomeCraft Decor"]
TRAVEL = ["UPI/RideNow Cabs", "UPI/MetroCard Recharge", "POS/FuelPoint Petrol", "UPI/RailYatri Tickets"]
UTIL = ["BILLPAY/Gujarat Power Dist.", "BILLPAY/AquaCity Water", "BILLPAY/SkyNet Broadband", "BILLPAY/Mobi Postpaid"]
SUBS = ["StreamFlix Subscription", "TuneBox Music", "CloudVault Storage", "FitPro Gym App", "NewsDaily Premium",
        "GameZone Pass", "LearnUp Courses", "VPNShield"]
US_POOL = ["CHECKCARD CornerMart", "CHECKCARD Bean&Brew Coffee", "ACH SunGrid Electric", "CHECKCARD QuickFuel",
           "CHECKCARD BigBox Store", "ONLINE PMT ShopNest"]

def everyday(t, s, e, scale=1.0, n=30):
    t.spend(s, e, int(n*0.35), GROCERY, 150*scale, 2200*scale)
    t.spend(s, e, int(n*0.25), FOOD, 120*scale, 900*scale)
    t.spend(s, e, int(n*0.2), TRAVEL, 60*scale, 1500*scale)
    t.spend(s, e, int(n*0.2), SHOP, 300*scale, 4000*scale)
    for i, u in enumerate(UTIL[:3]): t.monthly(s, e, 5 + i*3, u, -R.uniform(400, 2500)*scale)

def M(y, m, d=1): return date(y, m, d)
def end_of(y, m): return (date(y + m // 12, m % 12 + 1, 1) - timedelta(1))

# ---------- scenarios ----------
S = []
def scenario(fn): S.append(fn); return fn

@scenario
def salaried_stable():
    s, e = M(2026, 10), end_of(2026, 10); t = T()
    t.add(M(2026, 10, 1), "NEFT/SAL/Orbitron Software Pvt Ltd/OCT SALARY", 92500)
    t.monthly(s, e, 3, "ACH/HDLoans Home EMI", -21450)
    t.monthly(s, e, 7, "SIP/Banyan MF Flexicap", -10000)
    everyday(t, s, e, n=40)
    return dict(name="Aarav Mehta", bank="Kestrel Bank", tpl="classic", s=s, e=e, open=148230.55, t=t,
                profile="Salaried IT employee, stable income, home loan EMI, SIP savings", tags=["salaried", "healthy", "emi", "sip"])

@scenario
def freelancer_irregular():
    s, e = M(2026, 7), end_of(2026, 9); t = T()
    for d, a, c in [(M(2026,7,4),48000,"Lumen Studio"),(M(2026,7,29),12500,"Pixelcraft"),(M(2026,8,21),86000,"NorthStar Media"),
                    (M(2026,9,2),7500,"Pixelcraft"),(M(2026,9,27),31000,"Fable Apps Inc")]:
        t.add(d, f"IMPS/INV PAYMENT/{c}", a)
    t.add(M(2026,8,30), "SWIFT INWARD/Upwork-like Escrow/USD 640 @83.10", 53184)
    t.monthly(s, e, 1, "UPI/Rent/Kiran Desai", -18000)
    t.add(M(2026,9,15), "GST CHALLAN/CPIN 2609", -11340)
    t.add(M(2026,9,15), "ADVANCE TAX Q2", -9000)
    everyday(t, s, e, n=70)
    return dict(name="Neha Iyer", bank="Lotus Federal Bank", tpl="signed", s=s, e=e, open=41250.00, t=t,
                profile="Freelance designer, lumpy income incl. foreign inward remittance, GST + advance tax", tags=["freelancer", "irregular_income", "forex_inward", "tax"])

@scenario
def student_low_balance():
    s, e = M(2026, 11), end_of(2026, 11); t = T()
    t.add(M(2026,11,2), "UPI/From Rajesh Shah/pocket money", 6000)
    t.add(M(2026,11,18), "UPI/From Rajesh Shah/books", 2500)
    t.add(M(2026,11,10), "NEFT/Ahmedabad Campus Scholarship Trust", 4000)
    t.spend(s, e, 34, FOOD + ["UPI/Canteen Block C", "UPI/Xerox Point", "UPI/ShopNest Online"], 60, 650)
    t.add(M(2026,11,20), "StreamFlix Subscription (student)", -149)
    t.add(M(2026,11,25), "MIN BAL NON-MAINT CHARGES", -295)
    return dict(name="Krish Shah", bank="Narmada National Bank", tpl="minimal", s=s, e=e, open=812.40, t=t,
                profile="College student, parental transfers, scholarship, near-zero balance, min balance penalty", tags=["student", "low_balance", "penalty_fee"])

@scenario
def overdraft_negative():
    s, e = M(2026, 9), end_of(2026, 9); t = T()
    t.add(M(2026,9,1), "NEFT/SAL/Bright Retail Ltd", 28000)
    t.add(M(2026,9,2), "UPI/Rent/Landlord", -15000)
    t.add(M(2026,9,4), "ACH/QuickCash Personal Loan EMI", -7800)
    t.add(M(2026,9,5), "ACH/SwiftBuy Consumer Durable EMI", -3200)
    everyday(t, s, e, n=30, scale=0.45)
    t.add(M(2026,9,22), "OD INTEREST @ 18% p.a.", -412.60)
    t.add(M(2026,9,22), "OVERDRAFT USAGE FEE", -500)
    return dict(name="Rohit Verma", bank="Meridian Trust Bank", tpl="classic", s=s, e=e, open=2140.00, t=t, od_limit=25000,
                profile="Account goes into negative (overdraft), OD interest & fees, multiple EMIs", tags=["overdraft", "negative_balance", "debt_stress"])

@scenario
def heavy_emi_debt():
    s, e = M(2026, 10), end_of(2026, 10); t = T()
    t.add(M(2026,10,1), "NEFT/SAL/Coastal Logistics", 64000)
    for d, n, a in [(2,"Car Loan EMI",14200),(3,"Personal Loan EMI - QuickCash",9800),(4,"Personal Loan EMI - EasyFin App",6500),
                    (5,"Credit Card Min Due - Northwind",4300),(6,"BNPL - PayLater Instalment",2900),(10,"Gold Loan Interest",1850),
                    (12,"Education Loan EMI",7400)]:
        t.add(M(2026,10,d), f"ACH/{n}", -a)
    t.add(M(2026,10,8), "NACH RETURN CHARGES - insufficient funds", -590)
    everyday(t, s, e, n=25, scale=0.7)
    return dict(name="Sanjay Kulkarni", bank="Kestrel Bank", tpl="signed", s=s, e=e, open=9800.00, t=t,
                profile="7 concurrent loans/EMIs, debt-to-income > 70%, NACH return charge", tags=["high_dti", "multiple_loans", "bnpl", "debt_stress"])

@scenario
def gambling_betting():
    s, e = M(2026, 8), end_of(2026, 8); t = T()
    t.add(M(2026,8,1), "NEFT/SAL/Pinnacle Motors", 55000)
    for _ in range(26):
        d = s + timedelta(R.randint(0, 30))
        t.add(d, R.choice(["UPI/LuckyStrike Gaming Wallet", "UPI/BetArena Deposit", "UPI/FantasyXI Contest", "UPI/RoyalSpin Casino"]), -R.choice([500, 1000, 2000, 5000]))
    for _ in range(5):
        t.add(s + timedelta(R.randint(0, 30)), "UPI/BetArena Withdrawal winnings", R.choice([1500, 3800, 9000]))
    everyday(t, s, e, n=25)
    return dict(name="Vikram Joshi", bank="Lotus Federal Bank", tpl="classic", s=s, e=e, open=18400.00, t=t,
                profile="Frequent online betting/gaming deposits, occasional winnings - risk flag", tags=["gambling", "risk_flag"])

@scenario
def subscription_heavy():
    s, e = M(2026, 10), end_of(2026, 11); t = T()
    t.monthly(s, e, 1, "NEFT/SAL/Helix Analytics", 78000)
    for i, sub in enumerate(SUBS):
        t.monthly(s, e, 3 + i*3, f"CARD/{sub}", -R.choice([129, 199, 299, 499, 649, 999, 1499]))
    t.add(M(2026,11,14), "CARD/StreamFlix Subscription - duplicate plan", -649)
    everyday(t, s, e, n=50)
    return dict(name="Priya Nair", bank="Meridian Trust Bank", tpl="signed", s=s, e=e, open=56300.00, t=t,
                profile="8+ recurring subscriptions incl. a duplicate - savings opportunity", tags=["subscriptions", "recurring", "duplicate_charge"])

@scenario
def business_current_account():
    s, e = M(2026, 11), end_of(2026, 11); t = T()
    for d in days(s, e):
        if d.weekday() < 6:
            for _ in range(R.randint(1, 3)):
                t.add(d, f"UPI COLLECT/Customer {R.randint(1000,9999)}", R.uniform(800, 26000))
    t.add(M(2026,11,7), "RTGS/Wholesale Textiles Surat/Inv 4471", -412000)
    t.add(M(2026,11,20), "RTGS/Wholesale Textiles Surat/Inv 4502", -286500)
    t.add(M(2026,11,1), "NEFT/Shop Rent - Navrangpura", -65000)
    t.add(M(2026,11,20), "GST PMT/GSTIN 24ABCDE1234F1Z5", -48210)
    for n in ["Payroll/Ramesh", "Payroll/Sunita", "Payroll/Imran", "Payroll/Deepa"]:
        t.add(M(2026,11,30), f"NEFT/{n}", -R.choice([18000, 21000, 24000]))
    t.add(M(2026,11,15), "POS TERMINAL RENTAL + MDR", -3890)
    t.add(M(2026,11,30), "CASH DEPOSIT - BRANCH", 150000)
    return dict(name="Shree Hari Textiles (Prop. Hari Patel)", bank="Kestrel Bank", tpl="classic", s=s, e=e, open=386000.00, t=t,
                acct_type="Current Account", profile="SME current account, high-volume UPI collections, supplier RTGS, payroll, GST", tags=["business", "high_volume", "gst", "payroll"])

@scenario
def retiree_pension():
    s, e = M(2026, 7), end_of(2026, 9); t = T()
    t.monthly(s, e, 1, "PENSION/State Treasury Pension Credit", 38400)
    t.monthly(s, e, 15, "FD INTEREST/FD No 77120045", 6125)
    t.add(M(2026,9,30), "SCSS QTRLY INTEREST", 20500)
    t.monthly(s, e, 6, "BILLPAY/Gujarat Power Dist.", -1450, 300)
    t.monthly(s, e, 12, "POS/Wellness Pharmacy", -3200, 800)
    t.monthly(s, e, 20, "ATM WDL/Satellite Rd", -10000)
    t.add(M(2026,8,18), "HEALTH INSURANCE PREMIUM - SeniorCare", -32800)
    t.add(M(2026,9,5), "TDS ON INTEREST", -1263)
    return dict(name="Mrs. Kamala Raghavan", bank="Narmada National Bank", tpl="classic", s=s, e=e, open=412800.00, t=t,
                acct_type="Senior Citizen Savings", profile="Retiree: pension + FD/SCSS interest, medical & insurance spends, TDS", tags=["retiree", "pension", "interest_income", "tds"])

@scenario
def bounced_cheques():
    s, e = M(2026, 10), end_of(2026, 10); t = T()
    t.add(M(2026,10,1), "NEFT/SAL/Delta Pharma", 41000)
    t.add(M(2026,10,3), "CHQ DEP 004512 - Mahesh Traders", 25000)
    t.add(M(2026,10,5), "CHQ DEP RETURN 004512 - FUNDS INSUFFICIENT", -25000)
    t.add(M(2026,10,5), "CHQ RETURN CHARGES (INWARD)", -354)
    t.add(M(2026,10,9), "CHQ 000231 - Sun Realty Rent", -22000)
    t.add(M(2026,10,11), "CHQ 000232 - Kumar Furniture", -18000)
    t.add(M(2026,10,11), "REV CHQ 000232 - INSUFFICIENT BALANCE", 18000)
    t.add(M(2026,10,11), "CHQ BOUNCE CHARGES (OUTWARD) + GST", -590)
    t.add(M(2026,10,19), "ECS RETURN - LIC PREMIUM", 0.0)
    t.add(M(2026,10,19), "ECS RETURN CHARGES", -295)
    everyday(t, s, e, n=20)
    t[:] = [x for x in t if x[2] != 0]
    return dict(name="Anil Desai", bank="Meridian Trust Bank", tpl="classic", s=s, e=e, open=6200.00, t=t,
                profile="Cheque bounces (inward & outward), ECS return, penalty charges", tags=["bounced_cheque", "penalty_fee", "risk_flag"])

@scenario
def windfall_large_deposit():
    s, e = M(2026, 3), end_of(2026, 4); t = T()
    t.monthly(s, e, 1, "NEFT/SAL/Vertex Consulting", 120000)
    t.add(M(2026,3,28), "NEFT/ANNUAL BONUS FY26/Vertex Consulting", 450000)
    t.add(M(2026,4,9), "RTGS/Estate of Late S. Gupta/Inheritance", 2500000)
    t.add(M(2026,4,12), "RTGS/Banyan MF Lumpsum Investment", -1500000)
    t.add(M(2026,4,15), "FD BOOKING/FD No 88019331", -800000)
    everyday(t, s, e, n=45, scale=1.5)
    return dict(name="Ishaan Gupta", bank="Lotus Federal Bank", tpl="signed", s=s, e=e, open=231000.00, t=t,
                profile="Large one-off inflows (bonus + inheritance) then deployed to MF/FD", tags=["windfall", "large_deposit", "investments"])

@scenario
def nri_usd_account():
    s, e = M(2026, 10), end_of(2026, 10); t = T()
    t.add(M(2026,10,1), "DIRECT DEP Cascade Robotics PAYROLL", 4820.55)
    t.add(M(2026,10,15), "DIRECT DEP Cascade Robotics PAYROLL", 4820.55)
    t.add(M(2026,10,2), "ACH Maple Ridge Apartments RENT", -2150)
    t.add(M(2026,10,5), "WIRE OUT to INDIA NRE A/C - fee incl.", -3025)
    t.add(M(2026,10,5), "INTL WIRE FEE", -45)
    t.add(M(2026,10,20), "ACH AutoDrive Lease", -489)
    t.add(M(2026,10,22), "ZELLE FROM A. Rao (split dinner)", 62)
    for _ in range(30): t.add(s + timedelta(R.randint(0, 30)), R.choice(US_POOL), -R.uniform(4, 180))
    return dict(name="Arjun Rao", bank="Harbor Point Credit Union", tpl="us", s=s, e=e, open=6380.12, t=t, cur="USD",
                profile="US checking account of NRI, USD, MM/DD dates, outbound wire to India", tags=["foreign_currency", "usd", "remittance_out", "us_format"])

@scenario
def dormant_no_activity():
    s, e = M(2026, 1), end_of(2026, 6); t = T()
    t.add(M(2026,3,31), "SAVINGS INTEREST CREDIT", 41.20)
    t.add(M(2026,6,30), "SAVINGS INTEREST CREDIT", 40.85)
    return dict(name="Meera Pillai", bank="Narmada National Bank", tpl="classic", s=s, e=e, open=4210.00, t=t,
                note="ACCOUNT STATUS: INOPERATIVE - No customer-induced transaction in 24 months. Please complete KYC to reactivate.",
                profile="Dormant/inoperative account, only interest credits", tags=["dormant", "sparse"])

@scenario
def empty_zero_txn():
    s, e = M(2026, 11), end_of(2026, 11); t = T()
    return dict(name="Kabir Malhotra", bank="Meridian Trust Bank", tpl="signed", s=s, e=e, open=0.00, t=t,
                note="No transactions during this period.", profile="Newly opened, zero balance, zero transactions", tags=["empty", "zero_txn", "edge_case"])

@scenario
def long_multipage():
    s, e = M(2026, 1), end_of(2026, 6); t = T()
    t.monthly(s, e, 1, "NEFT/SAL/Quantum Health Systems", 105000)
    t.monthly(s, e, 4, "ACH/HDLoans Home EMI", -32800)
    t.monthly(s, e, 10, "SIP/Banyan MF Index", -15000)
    everyday(t, s, e, n=330)
    return dict(name="Dr. Ananya Bose", bank="Kestrel Bank", tpl="classic", s=s, e=e, open=210500.00, t=t,
                profile="6-month statement, ~400 transactions across many pages", tags=["multipage", "high_volume", "salaried"])

@scenario
def credit_card_statement():
    s, e = M(2026, 10, 16), M(2026, 11, 15); t = T()
    t.add(M(2026,10,20), "PAYMENT RECEIVED - THANK YOU", 38250)
    t.spend(s, e, 30, SHOP + FOOD + TRAVEL + ["SkyHigh Airlines", "Grand Palms Hotel"], 200, 5200)
    t.add(M(2026,11,2), "EMI CONVERSION - GadgetHub Phone 3/12", -6250)
    t.add(M(2026,11,5), "FX TXN - CloudVault Storage USD 9.99", -861)
    t.add(M(2026,11,5), "FOREIGN CURRENCY MARKUP 3.5%", -30.14)
    t.add(M(2026,11,9), "REFUND - Urban Threads Apparel", 2199)
    t.add(M(2026,11,15), "FINANCE CHARGES", -1120.40)
    return dict(name="Pooja Agarwal", bank="Northwind Card Services", tpl="card", s=s, e=e, open=38250.00, t=t, credit_limit=200000,
                profile="Credit card statement (not bank account): limit, min due, EMI conversion, FX markup, refund, finance charges", tags=["credit_card", "fx_markup", "refund", "finance_charges"])

@scenario
def joint_account():
    s, e = M(2026, 9), end_of(2026, 10); t = T()
    t.monthly(s, e, 1, "NEFT/SAL/Indigo Steel Ltd - Rahul S", 88000)
    t.monthly(s, e, 2, "NEFT/SAL/St. Xavier School - Sneha S", 46000)
    t.monthly(s, e, 5, "ACH/Home Loan EMI (joint)", -38500)
    t.monthly(s, e, 8, "UPI/Little Stars Daycare", -9500)
    t.monthly(s, e, 15, "LIC PREMIUM", -6200)
    everyday(t, s, e, n=70, scale=1.2)
    return dict(name="Rahul Sharma & Sneha Sharma", bank="Lotus Federal Bank", tpl="signed", s=s, e=e, open=97400.00, t=t,
                acct_type="Joint Savings (Either or Survivor)", profile="Joint account, two salaries, childcare, family expenses", tags=["joint", "dual_income", "family"])

@scenario
def gig_worker():
    s, e = M(2026, 11), end_of(2026, 11); t = T()
    for d in days(s, e):
        if R.random() < 0.85:
            t.add(d, R.choice(["IMPS/ZoomRide Driver Payout", "IMPS/Zesto Partner Payout"]), R.uniform(450, 1900))
    t.spend(s, e, 26, ["POS/FuelPoint Petrol", "UPI/CNG Station"], 200, 700)
    t.add(M(2026,11,6), "ACH/Two-Wheeler Loan EMI", -3100)
    t.add(M(2026,11,12), "UPI/Phone Repair", -1800)
    t.spend(s, e, 15, GROCERY + FOOD, 80, 600)
    return dict(name="Mohammed Salim", bank="Narmada National Bank", tpl="minimal", s=s, e=e, open=3150.00, t=t,
                profile="Gig worker: many small daily payouts, fuel costs, no fixed salary", tags=["gig_worker", "irregular_income", "daily_credits"])

@scenario
def investor_heavy():
    s, e = M(2026, 10), end_of(2026, 10); t = T()
    t.add(M(2026,10,1), "NEFT/SAL/Apex Capital Advisors", 210000)
    for d, n, a in [(5,"SIP/Banyan MF Smallcap",25000),(5,"SIP/Banyan MF Index",25000),(7,"NPS Tier I Contribution",50000),
                    (10,"PPF Deposit",12500),(12,"Sovereign Gold Bond Subscription",31800),(18,"Fund transfer to Tradewise Demat",80000)]:
        t.add(M(2026,10,d), n, -a)
    t.add(M(2026,10,22), "DIVIDEND/Coastal Power Ltd", 4380)
    t.add(M(2026,10,26), "Tradewise Demat - payout of sale proceeds", 46200)
    t.add(M(2026,10,28), "RD INSTALMENT", -10000)
    everyday(t, s, e, n=30, scale=1.3)
    return dict(name="Siddharth Menon", bank="Kestrel Bank", tpl="classic", s=s, e=e, open=183900.00, t=t,
                profile="High saver/investor: SIPs, NPS, PPF, SGB, equity trading, dividends", tags=["investor", "high_savings", "dividends"])

@scenario
def paycheck_to_paycheck():
    s, e = M(2026, 8), end_of(2026, 9); t = T()
    t.monthly(s, e, 1, "NEFT/SAL/CityMart Hypermarket", 32000)
    t.monthly(s, e, 2, "UPI/Rent/PG Accommodation", -14000)
    t.monthly(s, e, 6, "ACH/EasyFin App Loan", -4200)
    everyday(t, s, e, n=40, scale=0.4)
    t.add(M(2026,8,27), "UPI/InstaCash Salary Advance", 5000)
    t.add(M(2026,9,1), "ACH/InstaCash Advance Repay + fee", -5400)
    return dict(name="Pooja Rathod", bank="Meridian Trust Bank", tpl="signed", s=s, e=e, open=1240.00, t=t,
                profile="Lives paycheck to paycheck: rent ~45% of income, salary-advance app, near-zero before payday", tags=["paycheck_to_paycheck", "low_savings", "payday_loan"])

@scenario
def cash_heavy():
    s, e = M(2026, 10), end_of(2026, 10); t = T()
    t.add(M(2026,10,1), "NEFT/SAL/Bharat Construction", 47000)
    for d in [2, 4, 7, 11, 14, 18, 21, 25, 28]:
        t.add(M(2026,10,d), f"ATM WDL/{R.choice(['Maninagar','CG Road','Vastrapur','Bopal'])}", -R.choice([2000, 3000, 5000, 10000]))
    t.add(M(2026,10,9), "CASH DEP CDM", 18000)
    t.add(M(2026,10,23), "CASH DEP CDM", 49000)
    t.add(M(2026,10,31), "ATM DECLINE CHARGE - INSUFF FUNDS", -25)
    t.add(M(2026,10,31), "EXCESS ATM TXN CHARGES (6 x 21)", -126)
    return dict(name="Ramesh Thakor", bank="Narmada National Bank", tpl="classic", s=s, e=e, open=5400.00, t=t,
                profile="Cash-heavy: frequent ATM withdrawals, large cash deposits just under 50k, ATM fees", tags=["cash_heavy", "aml_flag", "atm_fees"])

@scenario
def job_loss_midway():
    s, e = M(2026, 6), end_of(2026, 9); t = T()
    t.add(M(2026,6,1), "NEFT/SAL/Nimbus Startups", 72000)
    t.add(M(2026,7,1), "NEFT/SAL/Nimbus Startups", 72000)
    t.add(M(2026,7,31), "NEFT/F&F SETTLEMENT + 2M SEVERANCE/Nimbus", 158000)
    t.add(M(2026,8,20), "NEFT/PF WITHDRAWAL/EPFO", 64000)
    t.monthly(s, e, 3, "ACH/Car Loan EMI", -12400)
    t.monthly(s, e, 2, "UPI/Rent", -20000)
    t.add(M(2026,9,12), "NEFT/Freelance - Orbit Labs (part time)", 15000)
    everyday(t, s, e, n=90)
    return dict(name="Karan Bhatt", bank="Lotus Federal Bank", tpl="signed", s=s, e=e, open=64300.00, t=t,
                profile="Salary stops after July (layoff): severance, PF withdrawal, then small freelance income", tags=["job_loss", "income_drop", "severance"])

@scenario
def medical_emergency():
    s, e = M(2026, 9), end_of(2026, 10); t = T()
    t.monthly(s, e, 1, "NEFT/SAL/Riverbend Bank Ops", 58000)
    t.add(M(2026,9,14), "POS/LifeLine Multispeciality Hospital - Advance", -150000)
    t.add(M(2026,9,19), "POS/LifeLine Multispeciality Hospital - Final", -86400)
    t.spend(s, e, 12, ["POS/Wellness Pharmacy", "UPI/CarePlus Diagnostics"], 400, 6000)
    t.add(M(2026,9,16), "NEFT/Loan from Suresh (brother)", 100000)
    t.add(M(2026,10,8), "NEFT/HEALTH CLAIM REIMB/SecureLife Insurance", 132000)
    t.add(M(2026,9,25), "FD PREMATURE CLOSURE FD 66120913", 120500)
    everyday(t, s, e, n=30)
    return dict(name="Lakshmi Reddy", bank="Meridian Trust Bank", tpl="classic", s=s, e=e, open=48700.00, t=t,
                profile="Medical emergency: large hospital bills, FD broken, family loan, insurance reimbursement", tags=["medical", "emergency", "fd_break", "insurance_claim"])

@scenario
def fraud_disputed():
    s, e = M(2026, 11), end_of(2026, 11); t = T()
    t.add(M(2026,11,1), "NEFT/SAL/Zenith Telecom", 69000)
    for i in range(4):
        t.add(M(2026,11,13), f"INTL POS/UNKNOWN MERCH LAGOS NG/USD {120+i*35}", -(120+i*35)*83.4)
    t.add(M(2026,11,13), "UPI/Collect request - 'KYC update' 9xxxx21", -24999)
    t.add(M(2026,11,20), "CHARGEBACK CREDIT - TEMP (dispute DSP77812)", 47121.6)
    t.add(M(2026,11,27), "CYBER FRAUD - UPI REVERSAL (complaint NCRP)", 24999)
    everyday(t, s, e, n=30)
    return dict(name="Divya Kapoor", bank="Kestrel Bank", tpl="classic", s=s, e=e, open=37800.00, t=t,
                profile="Suspicious foreign card txns + UPI scam, card blocked, chargeback & reversal credits", tags=["fraud", "disputed", "reversal", "risk_flag"])

@scenario
def scanned_image_only():
    s, e = M(2026, 10), end_of(2026, 10); t = T()
    t.add(M(2026,10,1), "NEFT/SAL/Sunrise Ceramics", 36500)
    t.add(M(2026,10,3), "UPI/Rent", -12000)
    everyday(t, s, e, n=25, scale=0.8)
    return dict(name="Gopal Chauhan", bank="Narmada National Bank", tpl="classic", s=s, e=e, open=8900.00, t=t, scan=True,
                profile="Scanned/photocopied statement: image-only PDF, slight skew + noise, no text layer (needs OCR)", tags=["scanned", "image_only", "ocr_required"])

@scenario
def password_protected():
    s, e = M(2026, 10), end_of(2026, 10); t = T()
    t.add(M(2026,10,1), "NEFT/SAL/Polaris Insurance", 61000)
    t.monthly(s, e, 4, "ACH/Personal Loan EMI", -8800)
    everyday(t, s, e, n=35)
    return dict(name="Tanvi Saxena", bank="Lotus Federal Bank", tpl="signed", s=s, e=e, open=27300.00, t=t, password="TANV1505",
                profile="Encrypted PDF (password = first 4 letters of name + DDMM of DOB: TANV1505), as banks commonly email", tags=["encrypted", "password_protected", "edge_case"])

@scenario
def us_style_signed_amounts():
    s, e = M(2026, 9), end_of(2026, 9); t = T()
    t.monthly(s, e, 15, "PAYROLL Brightwater Labs", 3950)
    t.add(M(2026,9,30), "PAYROLL Brightwater Labs", 3950)
    t.add(M(2026,9,1), "ACH Elmwood Mortgage Co", -1875)
    t.add(M(2026,9,8), "ACH StudentAid Servicer", -312)
    t.add(M(2026,9,19), "NSF FEE - item returned", -35)
    t.add(M(2026,9,19), "OVERDRAFT PROTECTION XFER FROM SAVINGS", 500)
    for _ in range(28): t.add(s + timedelta(R.randint(0, 29)), R.choice(US_POOL), -R.uniform(5, 220))
    return dict(name="Emily Carter", bank="Harbor Point Credit Union", tpl="us", s=s, e=e, open=842.17, t=t, cur="USD",
                profile="US checking: semi-monthly payroll, mortgage, student loan, NSF fee & overdraft transfer", tags=["us_format", "usd", "nsf", "overdraft_protection"])

@scenario
def balance_mismatch():
    s, e = M(2026, 10), end_of(2026, 10); t = T()
    t.add(M(2026,10,1), "NEFT/SAL/Garnet Foods", 52000)
    everyday(t, s, e, n=35)
    return dict(name="Harsh Vyas", bank="Meridian Trust Bank", tpl="classic", s=s, e=e, open=15600.00, t=t, tamper=True,
                profile="Inconsistent data: one running balance and the printed closing balance do not reconcile - validation test / possible tampering", tags=["inconsistent", "tampered", "validation_test"])

@scenario
def partial_statement_missing_fields():
    s, e = M(2026, 8), end_of(2026, 8); t = T()
    t.add(M(2026,8,1), "NEFT/SAL/Indus Agro", 44000)
    everyday(t, s, e, n=30)
    return dict(name=None, bank="Kestrel Bank", tpl="classic", s=s, e=e, open=12000.00, t=t, partial=True,
                profile="Partial upload: 'Page 2 of 3', no holder name / account no. / summary, transactions only", tags=["partial", "missing_fields", "edge_case"])

@scenario
def gbp_international_student():
    s, e = M(2026, 10), end_of(2026, 11); t = T()
    t.add(M(2026,10,3), "INTL TRANSFER IN - from INR a/c (Parent)", 4200)
    t.add(M(2026,11,4), "INTL TRANSFER IN - from INR a/c (Parent)", 1500)
    t.monthly(s, e, 1, "SO Thamesview Student Halls", -780)
    t.monthly(s, e, 20, "BACS Campus Cafe Part-time Wages", 410, 60)
    t.add(M(2026,10,6), "University Tuition Instalment", -3100)
    for _ in range(40): t.add(s + timedelta(R.randint(0, 60)), R.choice(["CARD Tesco-like Superstore", "CARD Tube Oyster TopUp", "CARD Pret Corner", "CARD BookNook"]), -R.uniform(2, 45))
    return dict(name="Riya Patel", bank="Albion Student Bank", tpl="signed", s=s, e=e, open=650.00, t=t, cur="GBP",
                profile="Indian student abroad: GBP account, parental remittances, tuition, part-time wages", tags=["foreign_currency", "gbp", "student", "remittance_in"])

# ---------- rendering ----------
def compute(d):
    t = sorted(d["t"], key=lambda x: x[0]); bal = d["open"]; rows = []
    for x in t:
        bal = round(bal + x[2], 2); rows.append(x + [bal])
    if d.get("tamper") and len(rows) > 10:
        rows[len(rows)//2][4] += 5000   # one printed running balance off by 5,000
    closing = bal + (5000 if d.get("tamper") else 0)
    return rows, closing

def build(d, path):
    cur = d.get("cur", "INR"); sym = SYM[cur]; tpl = d["tpl"]; df = DFMT[tpl]
    rows, closing = compute(d)
    cr = sum(r[2] for r in rows if r[2] > 0); dr = -sum(r[2] for r in rows if r[2] < 0)
    accent = {"Kestrel Bank": "#0b3d91", "Lotus Federal Bank": "#7b1fa2", "Narmada National Bank": "#00695c",
              "Meridian Trust Bank": "#b71c1c", "Harbor Point Credit Union": "#1a237e", "Northwind Card Services": "#263238",
              "Albion Student Bank": "#33691e"}[d["bank"]]
    acc = colors.HexColor(accent)
    page = letter if tpl == "us" else A4
    doc = SimpleDocTemplate(path, pagesize=page, leftMargin=14*mm, rightMargin=14*mm, topMargin=14*mm, bottomMargin=16*mm,
                            title=f"{d['bank']} Statement", author=d["bank"], encrypt=d.get("password"))
    H = ParagraphStyle("h", parent=SS["Title"], textColor=acc, alignment=0, fontSize=17)
    el = [Paragraph(d["bank"].upper(), H),
          Paragraph("SPECIMEN - SYNTHETIC TEST DATA - NOT A REAL BANK DOCUMENT", ParagraphStyle("w", parent=SMALL, textColor=colors.red))]
    acct_no = "XXXXXXXX" + str(R.randint(1000, 9999))
    ifsc = "" if cur != "INR" else f"IFSC: {d['bank'][:4].upper()}0{R.randint(100000, 999999)}"
    if d.get("partial"):
        el += [Spacer(1, 4), Paragraph("Statement of Account (continued)", SS["Heading4"])]
    else:
        title = "Credit Card Statement" if tpl == "card" else ("Account Statement" if tpl != "us" else "Checking Account Statement")
        info = [["Account Holder", d["name"], "Statement Period", f"{d['s'].strftime(df)} to {d['e'].strftime(df)}"],
                ["Account Number" if tpl != "card" else "Card Number", acct_no if tpl != "card" else "4XXX XXXX XXXX " + acct_no[-4:],
                 "Account Type", d.get("acct_type", "Credit Card" if tpl == "card" else ("Checking" if tpl == "us" else "Savings Account"))],
                ["Branch / Address", f"{R.randint(12,240)}, {R.choice(['Ashram Road','SG Highway','Satellite','Navrangpura','Paldi'])}, Ahmedabad 3800{R.randint(10,99)}" if cur == "INR" else "Main Office", "Currency", cur],
                ["Customer ID", str(R.randint(10**7, 10**8)), "", ifsc]]
        it = Table(info, colWidths=[30*mm, 62*mm, 30*mm, 58*mm])
        it.setStyle(TableStyle([("FONTSIZE", (0, 0), (-1, -1), 8), ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"), ("BOX", (0, 0), (-1, -1), 0.6, acc),
                                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f5f7fa"))]))
        el += [Paragraph(title, SS["Heading3"]), it, Spacer(1, 6)]
        if tpl == "card":
            due = closing = round(d["open"] - cr + dr, 2)  # card: closing = amount owed
            summ = [["Previous Balance", "Payments & Credits", "Purchases & Charges", "Total Amount Due", "Minimum Due", "Payment Due Date", "Credit Limit", "Available Limit"],
                    [money(d["open"], cur), money(cr, cur), money(dr, cur), money(due, cur), money(max(due*0.05, 200), cur),
                     (d["e"] + timedelta(20)).strftime(df), money(d["credit_limit"], cur), money(d["credit_limit"] - due, cur)]]
        else:
            summ = [["Opening Balance", "Total Credits", "Total Debits", "Closing Balance", "No. of Cr", "No. of Dr"],
                    [f"{sym} {'-' if d['open']<0 else ''}{money(d['open'], cur)}", f"{sym} {money(cr, cur)}", f"{sym} {money(dr, cur)}",
                     f"{sym} {'-' if closing<0 else ''}{money(closing, cur)}", str(sum(1 for r in rows if r[2] > 0)), str(sum(1 for r in rows if r[2] < 0))]]
            if d.get("od_limit"): summ[0].append("OD Limit"); summ[1].append(money(d["od_limit"], cur))
        st = Table(summ)
        st.setStyle(TableStyle([("FONTSIZE", (0, 0), (-1, -1), 7.5), ("BACKGROUND", (0, 0), (-1, 0), acc),
                                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                                ("ALIGN", (0, 0), (-1, -1), "CENTER")]))
        el += [st, Spacer(1, 8)]
    if d.get("note"): el += [Paragraph(f"<b>{d['note']}</b>", SS["Normal"]), Spacer(1, 6)]

    def amt(r): return money(r[2], cur)
    if tpl == "classic":
        hdr = ["Date", "Description", "Ref / Chq No", "Debit", "Credit", "Balance"]
        body = [[r[0].strftime(df), Paragraph(r[1], SMALL), r[3], amt(r) if r[2] < 0 else "", amt(r) if r[2] > 0 else "",
                 ("-" if r[4] < 0 else "") + money(r[4], cur) + (" Dr" if r[4] < 0 else "")] for r in rows]
        cw = [20*mm, 66*mm, 24*mm, 23*mm, 23*mm, 26*mm]
    elif tpl == "signed":
        hdr = ["Txn Date", "Value Date", "Particulars", "Amount", "Balance"]
        body = [[r[0].strftime(df), (r[0] + timedelta(R.choice([0, 0, 0, 1]))).strftime(df), Paragraph(r[1], SMALL),
                 ("-" if r[2] < 0 else "+") + amt(r), ("-" if r[4] < 0 else "") + money(r[4], cur)] for r in rows]
        cw = [22*mm, 22*mm, 78*mm, 30*mm, 30*mm]
    elif tpl == "us":
        hdr = ["Date", "Description", "Withdrawals", "Deposits", "Balance"]
        body = [[r[0].strftime(df), Paragraph(r[1], SMALL), amt(r) if r[2] < 0 else "", amt(r) if r[2] > 0 else "",
                 ("-" if r[4] < 0 else "") + money(r[4], cur)] for r in rows]
        cw = [22*mm, 80*mm, 28*mm, 28*mm, 28*mm]
    elif tpl == "card":
        hdr = ["Txn Date", "Post Date", "Transaction Details", "Amount (INR)"]
        body = [[r[0].strftime(df), (r[0] + timedelta(1)).strftime(df), Paragraph(r[1].replace("UPI/", "").replace("POS/", ""), SMALL),
                 amt(r) + (" Cr" if r[2] > 0 else "")] for r in rows]
        cw = [22*mm, 22*mm, 100*mm, 36*mm]
    else:  # minimal
        hdr = ["Date", "Narration", "Amount", "Dr/Cr", "Balance"]
        body = [[r[0].strftime(df), Paragraph(r[1], SMALL), amt(r), "Dr" if r[2] < 0 else "Cr", money(r[4], cur)] for r in rows]
        cw = [22*mm, 90*mm, 26*mm, 14*mm, 28*mm]
    if body:
        tt = Table([hdr] + body, colWidths=cw, repeatRows=1)
        style = [("FONTSIZE", (0, 0), (-1, -1), 7.5), ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                 ("ALIGN", (-3 if tpl != "card" else -1, 0), (-1, -1), "RIGHT"), ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]
        if tpl == "minimal":
            style += [("LINEBELOW", (0, 0), (-1, 0), 0.8, colors.black)]
        else:
            style += [("BACKGROUND", (0, 0), (-1, 0), acc), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                      ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f2f4f7")]),
                      ("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.HexColor("#cfd8dc"))]
        tt.setStyle(TableStyle(style)); el.append(tt)
    el += [Spacer(1, 10), Paragraph("This is a computer-generated statement and does not require a signature. "
                                    "Synthetic sample produced for software testing; all names, banks and numbers are fictitious.", SMALL)]

    def footer(c, doc_):
        c.saveState(); c.setFont("Helvetica", 7)
        n = doc_.page + (1 if d.get("partial") else 0)
        c.drawRightString(page[0] - 14*mm, 9*mm, f"Page {n}" + (" of 3" if d.get("partial") else ""))
        c.drawString(14*mm, 9*mm, f"{d['bank']} | Customer care 1800-000-0000 | Generated 2026-12-01")
        c.restoreState()
    doc.build(el, onFirstPage=footer, onLaterPages=footer)
    return rows, closing, cr, dr

def rasterize_scan(pdf):
    with tempfile.TemporaryDirectory() as td:
        subprocess.run(["pdftoppm", "-r", "110", "-gray", pdf, f"{td}/p"], check=True)
        imgs = []
        for f in sorted(os.listdir(td)):
            im = Image.open(f"{td}/{f}").convert("L").rotate(R.uniform(-1.6, 1.6), expand=True, fillcolor=235)
            im = im.filter(ImageFilter.GaussianBlur(0.6)).point(lambda p: min(255, p + R.randint(-3, 3) + 8))
            imgs.append(im.convert("RGB"))
        imgs[0].save(pdf, save_all=True, append_images=imgs[1:], resolution=110)

def main(out):
    os.makedirs(out, exist_ok=True); manifest = []
    for i, fn in enumerate(S, 1):
        d = fn(); name = f"{i:02d}_{fn.__name__}.pdf"; path = os.path.join(out, name)
        rows, closing, cr, dr = build(d, path)
        if d.get("scan"): rasterize_scan(path)
        manifest.append(dict(file=name, scenario=fn.__name__, profile=d["profile"], tags=d["tags"], bank=d["bank"],
                             holder=d["name"], layout=d["tpl"], currency=d.get("cur", "INR"),
                             period=[d["s"].isoformat(), d["e"].isoformat()], opening_balance=d["open"],
                             closing_balance=round(closing, 2), total_credits=round(cr, 2), total_debits=round(dr, 2),
                             txn_count=len(rows), password=d.get("password")))
    assert len(manifest) == 30, len(manifest)
    with open(os.path.join(out, "manifest.json"), "w") as f: json.dump(manifest, f, indent=2)
    zp = os.path.join(os.path.dirname(os.path.abspath(out)), "sample_statements.zip")
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(os.listdir(out)): z.write(os.path.join(out, f), f"sample_statements/{f}")
    print("wrote", zp)

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "data/sample_statements")
