"""Every setting and keyword rule the Intake agent uses. Change values here, nowhere else."""

MODEL = "claude-opus-5-5"
EFFORT = "low"                 # reading a statement is transcription, not reasoning
MAX_PDF_BYTES = 3_000_000      # Vercel caps request bodies at 4.5 MB; base64 adds a third
MAX_OCR_CHARS = 400_000

# Categories. Spending ones match the Scenario agent's profile (scenario/profile.py SPEND_CATEGORIES).
INCOME = ["salary", "other_income", "refund"]                      # refund: not counted as income
TRANSFER = ["transfer"]                  # own-account moves and loan credits, in or out: neither income nor spending
REVERSED = ["reversed"]                  # a failed payment and the credit that returned it: neither income nor spending
FIXED = ["rent", "emi", "family", "sip", "credit_card_bill"]
SAVINGS = ["investment"]                                           # FD, MF lump sum, PPF...: not spending
SPEND = ["food_delivery", "groceries", "dining", "shopping", "transport", "fuel", "bills_utilities",
         "subscriptions", "health", "education", "cash_withdrawal", "bank_charges", "other"]
CATEGORIES = INCOME + TRANSFER + REVERSED + FIXED + SAVINGS + SPEND
BOTH_WAYS = TRANSFER + REVERSED                    # categories a line can have whether money came in or went out

# One-off lines: a spending line or a non-salary credit of at least this much is asked about, so a one-time
# purchase or bonus is not averaged into every month. The user decides; nothing is excluded silently.
ONE_OFF_MIN = 10_000

# Paid once a month: averaged per month paid (see snapshot.per), not per day of the statement.
RECURRING = ("salary", "rent", "emi", "family", "sip", "credit_card_bill")


LABELS = {
    "salary": "Salary", "other_income": "Other income", "refund": "Refunds, reversals & card payments", "rent": "Rent",
    "emi": "EMIs & loans", "family": "Money sent home", "sip": "SIP", "credit_card_bill": "Credit card bill",
    "investment": "Savings & investments", "food_delivery": "Food delivery", "groceries": "Groceries",
    "dining": "Eating out", "shopping": "Shopping", "transport": "Travel", "fuel": "Fuel",
    "bills_utilities": "Bills & utilities", "subscriptions": "Subscriptions", "health": "Health",
    "education": "Education", "cash_withdrawal": "Cash withdrawals", "bank_charges": "Bank interest & charges",
    "transfer": "Own-account transfers & loan credits",
    "reversed": "Failed payments & reversals", "other": "Other",
}

# Keyword rules, checked in order; the first match wins. Matched on the upper-cased description.
CREDIT_RULES = [
    ("transfer", ["OWN A/C", "OWN ACCOUNT", "SELF TRANSFER", "TO SELF", "FROM SELF", "/SELF", "SWEEP",
                  "LOAN DISB", "DISBURSAL", "DISBURSEMENT"]),
    ("refund", ["REFUND", "PAYMENT RECEIVED", "REVERSAL", "REV CHQ", "CHARGEBACK", "RETURN 0", "OVERDRAFT PROTECTION"]),
    ("salary", ["SALARY", "/SAL/", " SAL ", "PAYROLL", "PENSION", "DIRECT DEP"]),
]
DEBIT_RULES = [
    ("transfer", ["OWN A/C", "OWN ACCOUNT", "SELF TRANSFER", "TO SELF", "/SELF", "SWEEP"]),
    ("bank_charges", ["OD INTEREST", "OVERDRAFT", "INTEREST DEBIT", "DR INTEREST", "BOUNCE CHARGE", "RETURN CHARGE",
                      "PENALTY", "SMS CHARGE", "MIN BAL", "SERVICE CHARGE", "LATE FEE", "ANNUAL FEE"]),
    ("sip", ["SIP/", " SIP", "SYSTEMATIC INV"]),
    ("credit_card_bill", ["CREDIT CARD", "CARD BILL", "CC BILL", "MIN DUE"]),
    ("emi", [" EMI", "/EMI", "EMI/", "LOAN",   # not bare "EMI": it is inside "PREMIUM"
             "BNPL", "PAYLATER", "INSTALMENT", "LEASE", "MORTGAGE", "STUDENTAID",
             "ADVANCE REPAY"]),
    ("rent", [" RENT", "/RENT", "-RENT", "PG ACCOMMODATION", "HALLS", "APARTMENTS"]),   # not bare "RENT": "PARENTS", "CURRENT"
    ("investment", ["FD BOOKING", "LUMPSUM", "PPF", "NPS ", "RD INSTALMENT", "DEMAT", "GOLD BOND",
                    "MUTUAL FUND"]),
    ("cash_withdrawal", ["ATM WDL", "ATM CASH", "CASH WDL", "CASH WITHDRAWAL"]),
    ("fuel", ["FUEL", "PETROL", "CNG", "DIESEL"]),
    ("food_delivery", ["FOOD DELIVERY", "TIFFIN", "SWIGGY", "ZOMATO"]),
    ("groceries", ["GROCER", "MART", "PROVISION", "VEGETABLE", "BASKET", "SUPERMARKET", "SUPERSTORE"]),
    ("dining", ["CAFE", "RESTAURANT", "COFFEE", "CANTEEN", "PRET", "DINER", "BREW"]),
    ("transport", ["CAB", "RIDE", "METRO", "RAIL", "TUBE", "OYSTER", "AIRLINE", "UBER", "OLA "]),
    ("health", ["HOSPITAL", "PHARMA", "MEDIC", "CLINIC", "DIAGNOSTIC", "HEALTH", "DOCTOR"]),
    ("education", ["TUITION", "SCHOOL", "COLLEGE", "UNIVERSITY", "COURSE", "BOOK", "XEROX", "DAYCARE"]),
    ("subscriptions", ["SUBSCRIPTION", "MUSIC", "CLOUD", "VPN", "GYM", "PREMIUM NEWS", "NEWSDAILY"]),
    ("bills_utilities", ["BILLPAY", "POWER", "ELECTRIC", "WATER", "BROADBAND", "POSTPAID", "MOBILE",
                         "INSURANCE", "LIC ", "PREMIUM"]),
    ("shopping", ["SHOP", "APPAREL", "GADGET", "DECOR", "STORE", "FURNITURE", "HOTEL"]),
    ("other", ["CHARGE", "FEE", "PENALTY", "INTEREST", "TDS", "TAX", "GST", "CHALLAN", "CHQ", "MARKUP"]),
]
