"""Self-check for the marketing site:  python3 "mkt website/test_site.py"
Links and assets resolve, every app link is the live URL, and every rupee figure still matches FinSight's own engine."""
import copy
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "Agents/Intake+Scenario Agent/02 Scenario Agent"))
from scenario.engine import run_scenario  # noqa: E402

APP = "https://finsight-intake-scenario.vercel.app/"
html, css, js = ((HERE / f).read_text() for f in ("index.html", "styles.css", "main.js"))

ids = re.findall(r'\bid="([^"]+)"', html)
assert len(ids) == len(set(ids)), "duplicate id"
for ref in re.findall(r'href="#([^"]*)"', html):
    assert ref in ids, f"#{ref} points nowhere"
for path in re.findall(r'(?:src|href)="((?:assets/|styles|main)[^"]+)"', re.sub(r"<!--.*?-->", "", html, flags=re.S)) + re.findall(r"url\((assets/[^)]+)\)", css):
    assert (HERE / path).is_file(), f"missing {path}"
external = re.findall(r'href="(https?://[^"]+)"([^>]*)', html)
assert len(external) == 3 and all(u == APP and 'target="_blank"' in rest for u, rest in external), external

# the one synthetic person behind every illustrative number on the page
# the page says "₹1,90,000 saved" for the emergency fund: stated, since a bank balance is never assumed to be emergency savings
P = {"period": {"end": "2026-11"}, "flags": [], "reconciles": True, "balances": {"closing": 190000}, "emergency_fund": {"amount": 190000},
     "income": {"salary_monthly": 85000, "other_income_monthly": 0},
     "fixed": {"rent_monthly": 18000, "emi_monthly_total": 6500, "family_monthly_total": 8000, "credit_card_bill_monthly": 0},
     "spending": {"monthly_total": 24000}, "sip": {"status": "active", "monthly": 7500},
     "goals": [{"name": "Emergency fund", "target_amount": 340000, "target_date": "2027-11"},
               {"name": "Trip to Japan", "target_amount": 180000, "target_date": "2028-06"}]}


def month(ym):
    return "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()[int(ym[5:]) - 1] + " " + ym[:4]


def reached(side, goal):
    return month(next(g["reached"] for g in side["goals"] if g["goal"] == goal))


def left(r):
    s = r["scenario"]
    return s.get("monthly_from_month", s)["monthly"]["surplus"]


buy, target = copy.deepcopy(P), copy.deepcopy(P)
buy["goals"].append({"name": "Laptop", "target_amount": 90000, "target_date": "2027-05"})
target["goals"][1]["target_amount"] = 250000
base = run_scenario(P, "safe_to_spend")
x, safe = base["extra"], base["extra"]["safe_to_spend"]
assert 85000 - x["fixed_monthly"] - x["required_monthly_saving"] == safe
for text in (f"</span>{safe:,}", f"− ₹{x['fixed_monthly']:,}", f"− ₹{x['required_monthly_saving']:,}",
             "On track for " + reached(base["baseline"], "Emergency fund"), "On track for " + reached(base["baseline"], "Trip to Japan")):
    assert text in html, f"page no longer shows {text}"

now = base["baseline"]["monthly"]["surplus"]
raise_, loan, sip = (run_scenario(P, "job_switch", hike_pct=15, city="bengaluru"),
                     run_scenario(P, "home_loan", amount=2000000, start_in_months=0), run_scenario(P, "pause_sip_for_ef"))
b, t = run_scenario(buy, "safe_to_spend"), run_scenario(target, "safe_to_spend")
expect = {"raise": (now, left(raise_), reached(raise_["scenario"], "Trip to Japan")),
          "loan": (now, left(loan), reached(loan["scenario"], "Emergency fund")),
          "sip": (now, left(sip), reached(sip["scenario"], "Trip to Japan")),
          "buy": (safe, b["extra"]["safe_to_spend"], reached(b["baseline"], "Trip to Japan")),
          "target": (safe, t["extra"]["safe_to_spend"], reached(t["baseline"], "Trip to Japan"))}
for key, (a, after, when) in expect.items():
    line = next(l for l in js.splitlines() if re.match(rf"\s*{key}:\s*{{", l))
    assert f"a: {a}, b: {after}," in line and when in line, f"what-if '{key}' should be {a} -> {after}, {when}"
# ---------- pricing page: proposed launch prices, honest about what is not on sale or not built ----------
pricing = (HERE / "pricing.html").read_text()
for page in (html, pricing):   # in the menu and the footer of both pages
    assert len(re.findall(r'<a href="pricing.html"', page)) == 2, "Pricing link missing from the menu or footer"
pids = re.findall(r'\bid="([^"]+)"', pricing)
assert len(pids) == len(set(pids)), "duplicate id on pricing.html"
for ref in re.findall(r'href="#([^"]*)"', pricing):
    assert ref in pids, f"pricing.html #{ref} points nowhere"
for ref in re.findall(r'href="index.html#([^"]*)"', pricing):
    assert ref in ids, f"pricing.html -> index.html#{ref} points nowhere"
for path in re.findall(r'(?:src|href)="((?:assets/|styles|pricing\.js)[^"]+)"', pricing):
    assert (HERE / path).is_file(), f"missing {path}"
ext = re.findall(r'href="(https?://[^"]+)"([^>]*)', pricing)
assert ext and all(u == APP and 'target="_blank"' in rest for u, rest in ext), ext
monthly, yearly = 149, 999
per_month, saving = round(yearly / 12), monthly * 12 - yearly
for text in ("₹</span>0<", f"₹</span>{monthly}<", f"₹</span>{yearly}<", f"About ₹{per_month} a month", f"save ₹{saving} a year",
             f"₹{monthly * 12:,}", f"{round(saving / (monthly * 12) * 100)}% less", "Simple pricing. <em>Clearer finances.</em>",
             "Start free. Upgrade when you're ready to take a deeper look at your money.", "Proposed launch prices."):
    assert text in pricing, f"pricing page no longer shows {text}"
assert pricing.count('class="btn soon" aria-disabled="true">Coming soon<') == 2   # paid plans: not a working checkout
low = pricing.lower()
assert not re.search(r"<form|<input|unlimited(?! uploads\.)|checkout|subscribe now|buy now|card number|upi id", low), "pricing must not sell or collect payment"
assert "neither plan offers unlimited uploads." in low   # the only time "unlimited" appears, it is denied
print("ok: links, assets, app URL and engine figures; pricing page links, prices and honesty checks")
