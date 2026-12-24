"""The FinSight chat: one conversation in front of the four agents.

Each message is routed to the step that can answer it, in this order:
  1. a reply to what the assistant just asked (a yes/no, a missing amount or date)   -> pending
  2. a request to pick a product                        -> Compliance Guard escalation (SEBI-registered adviser)
  3. facts about the user's own money ("my rent is 12k") -> Intake (intake.facts): panel updates
  4. a new goal ("I want to buy a car in two years")    -> goal draft, filled in over a few messages
  5. a what-if or a goal question                        -> Scenario agent (reader) + engine
  6. "am I spending too much?", "how much can I save?"   -> overview: the engine's monthly budget
  7. questions about transactions                        -> Intake (intake.ledger): sums in code
  8. anything else                                       -> a clarifying question with relevant suggestions
When an AI key is set, a message the rules can't place is rephrased by Claude into a plain question and routed
again; Claude never supplies a number. Every number in a reply comes from code (ledger, engine), and the
reply goes through the Explainer + Compliance Guard pipeline like every what-if answer.

The server keeps nothing: the page sends the snapshot, this tab's confirmed transactions, which fields are
confirmed (meta) and the conversation state (context) with every message, and gets back the reply, panel
updates and the new context. Hypothetical numbers never become updates."""
import contextvars
import copy
import re
from datetime import date

from guard.rules import asks_for_product
from guard import config as GC
from intake import facts as F
from intake import ledger as L

from . import agent, reader, sarvam
from .engine import _mi, _ym, monthly_budget, run_scenario
from .web import resolve_goal

PRIMARY = ["income.salary_monthly", "sip.status", "balances.closing"]   # asked about first, one per turn
OK = ("confirmed", "edited")                                            # statuses never asked about again

SUGGEST = {
    "ledger": ["How much did I spend on food last month?", "What are my biggest expenses?", "What are my recurring payments?"],
    "overview": ["Am I spending too much?", "How much can I save every month?", "Am I prepared for an emergency?"],
    "goal": ["Can I afford a vacation this December?", "How much should I save every month for my goals?"],
    "whatif": ["What if my salary increases by ₹10,000?", "What if I stop my SIP for six months?"],
}
# what a suggestion chip shows in Hindi; clicking it still sends the English question above, which the rules read exactly
SUGGEST_HI = {
    "How much did I spend on food last month?": "पिछले महीने मैंने खाने पर कितना खर्च किया?",
    "What are my biggest expenses?": "मेरे सबसे बड़े खर्च कौन-से हैं?",
    "What are my recurring payments?": "हर महीने कौन-से भुगतान दोहराते हैं?",
    "Am I spending too much?": "क्या मैं बहुत ज़्यादा खर्च कर रहा हूँ?",
    "How much can I save every month?": "मैं हर महीने कितना बचा सकता हूँ?",
    "Am I prepared for an emergency?": "क्या मैं इमरजेंसी के लिए तैयार हूँ?",
    "Can I afford a vacation this December?": "क्या मैं इस दिसंबर छुट्टी पर जा सकता हूँ?",
    "How much should I save every month for my goals?": "अपने लक्ष्यों के लिए मुझे हर महीने कितना बचाना चाहिए?",
    "What if my salary increases by ₹10,000?": "अगर मेरी सैलरी ₹10,000 बढ़ जाए तो?",
    "What if I stop my SIP for six months?": "अगर मैं छह महीने के लिए SIP रोक दूँ तो?",
}


def rs(n):
    return ("−" if n < 0 else "") + "₹" + agent.inr(abs(n))


# The reply is written in the language the user chose (profile.language), set once per turn in respond(). Both
# versions of a sentence are built from the same computed figures, so a Hindi reply can't carry a different number.
_LANG = contextvars.ContextVar("chat_lang", default="en")


def T(en, hi):
    return hi if _LANG.get() == "hi" else en


def mname(ym):
    return agent.month_name(ym, _LANG.get())


def day(d):
    x = date.fromisoformat(d)
    return T(L.nice(d), f"{x.day} {agent._MONTH_HI[x.month - 1]} {x.year}")


def span(a, b):
    return T(f"{day(a)} to {day(b)}", f"{day(a)} से {day(b)}")


CAT_HI = {"salary": "वेतन", "other_income": "दूसरी आय", "refund": "रिफ़ंड, वापसी और कार्ड भुगतान", "rent": "किराया",
          "emi": "EMI और लोन", "family": "घर भेजा गया पैसा", "sip": "SIP", "credit_card_bill": "क्रेडिट कार्ड बिल",
          "investment": "बचत और निवेश", "food_delivery": "खाना डिलीवरी", "groceries": "किराना", "dining": "बाहर खाना",
          "shopping": "शॉपिंग", "transport": "यात्रा", "fuel": "ईंधन", "bills_utilities": "बिल और यूटिलिटी",
          "subscriptions": "सब्सक्रिप्शन", "health": "स्वास्थ्य", "education": "शिक्षा", "cash_withdrawal": "नकद निकासी",
          "bank_charges": "बैंक ब्याज और शुल्क", "transfer": "अपने खातों के बीच ट्रांसफ़र और लोन क्रेडिट",
          "reversed": "असफल भुगतान और वापसी", "other": "अन्य"}
FIELD_HI = {"income.salary_monthly": "हाथ में आने वाला वेतन", "income.other_income_monthly": "दूसरी आय", "fixed.rent_monthly": "किराया",
            "fixed.emi_monthly_total": "लोन EMI", "fixed.family_monthly_total": "परिवार को भेजा", "fixed.credit_card_bill_monthly": "क्रेडिट कार्ड बिल",
            "spending.monthly_total": "रोज़ का खर्च", "balances.closing": "आज का बैंक बैलेंस", "sip.status": "SIP", "sip.monthly": "SIP की रकम",
            "investments.mf_total_value": "म्यूचुअल फंड की कीमत", "emergency_fund.amount": "इमरजेंसी बचत"}


def flabel(f):
    return T(F.FIELDS[f].lower(), FIELD_HI[f])


def _get(p, field):
    a, b = field.split(".")
    return p[a][b]


def _set(p, field, value):
    a, b = field.split(".")
    p[a][b] = value


# ---------- what the user is asking ----------
OVERVIEW = re.compile(
    r"too much|over ?spend|left (over|after)|money (do i have )?left|how much (can|do|should) i save|am i saving|"
    r"saving (every|each|per) month|savings? rate|save more|increase my (monthly )?savings?|emergency|"
    r"prepared|financial (health|situation|position)|how am i doing|my finances|budget\b|where can i cut|cut back", re.I)
LEDGER = re.compile(
    r"\b(spent|spend|spending|expenses?|paid|(?<!down )payments?|transactions?|bought)\b|\bbiggest\b|\blargest\b|"
    r"\bwhere (is|does|did) (most of )?my (salary|money|income)|\bsubscriptions?\b|\brecurring\b|"
    r"\b(total|my) income\b|\bhow much did i (earn|get|receive)\b|\bcredited\b|\bsalary (came|credited)\b", re.I)
NEW_GOAL = re.compile(
    r"\b(i want to|i'd like to|i would like to|i plan to|i'm planning to|i am planning to|planning to|i wish to|"
    r"my goal is to|i'm saving for|i am saving for|i need to save for)\b|\b(can|could) i afford (a|an|to buy|to go|my)\b", re.I)
GOAL_WORDS = {"car": "Buy a car", "bike": "Buy a two-wheeler", "scooter": "Buy a two-wheeler", "vacation": "Vacation",
              "holiday": "Vacation", "trip": "Vacation", "travel": "Vacation", "wedding": "Wedding expenses",
              "marriage": "Wedding expenses", "house": "Down payment for a house", "flat": "Down payment for a house",
              "home": "Down payment for a house", "laptop": "Buy electronics", "phone": "Buy electronics",
              "mba": "MBA / postgraduate studies", "study": "Higher education", "studies": "Higher education",
              "education": "Higher education", "business": "Start a business", "emergency": "Emergency fund"}
NUMBER_WORDS = {"one": 1, "a": 1, "an": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
                "eight": 8, "nine": 9, "ten": 10, "twelve": 12, "eighteen": 18, "half": 0.5}


def _n(w):
    return float(w) if re.fullmatch(r"\d+(\.\d+)?", w) else NUMBER_WORDS.get(w.lower())


def deadline_in(text, p, today):
    """A goal month from 'in two years', 'by December 2028', 'this December', 'next year'. None if none."""
    t = text.lower()
    m = re.search(r"\b(?:in|within|after)\s+(\w+(?:\.\d+)?)\s+(years?|months?)\b", t)
    if m and _n(m.group(1)) is not None:
        months = round(_n(m.group(1)) * (12 if m.group(2).startswith("y") else 1))
        return _ym(_mi(f"{today.year}-{today.month:02d}") + months)
    if d := reader.dates(t):
        return d[0]
    for i, name in enumerate(L.MONTHS):
        if re.search(rf"\b(this|coming|next)?\s*{name}\b", t):
            y = today.year + (1 if (i + 1 < today.month or "next " + name in t) else 0)
            return f"{y}-{i + 1:02d}"
    if "next year" in t:
        return f"{today.year + 1}-12"
    return None


def change_from(text, p):
    """A monthly_change what-if in the message: ({field: delta}, for_months) or None."""
    t = text.lower().replace("₹", " ₹")
    up = r"(increases?|rises?|goes up|go up|raised?|hike[sd]?|up|more)"
    down = r"(decreases?|drops?|falls?|goes down|go down|cut|reduced?|less|lower)"
    amt = F.amount(re.sub(r"\bfor\s+\w+\s+months?\b", " ", t))   # "for 6 months ... by 5000": the amount is 5000, not 6
    pct = re.search(r"(\d+(?:\.\d+)?)\s*(%|percent)", t)
    for_m = re.search(r"\bfor\s+(\w+)\s+months?\b", t)
    for_months = int(_n(for_m.group(1))) if for_m and _n(for_m.group(1)) else None
    if re.search(r"\b(salary|income|pay|take[- ]home)\b", t) and re.search(up + "|" + down, t) and not re.search(r"\b(loan|emi)\b", t):
        if pct:
            v = round(p["income"]["salary_monthly"] * float(pct.group(1)) / 100)
        elif amt:
            v = amt
        else:
            return None
        return {"income": -v if re.search(down, t) else v}, for_months
    if re.search(r"\b(loan|emi|emis)\b", t) and amt and re.search(r"\bmore\b|extra|prepay|additional|increase", t):
        return {"emis": amt}, for_months
    if re.search(r"\brent\b", t) and amt:
        if re.search(r"\bby\b", t):
            return {"rent": -amt if re.search(down, t) else amt}, for_months
        return {"rent": amt - p["fixed"]["rent_monthly"]}, for_months            # "an apartment with rent 25k"
    if re.search(r"\b(stop|pause|skip)\b.{0,15}\bsips?\b", t):
        return {"sip": -(p["sip"]["monthly"] if p["sip"]["status"] == "active" else 0)}, for_months
    if re.search(r"\bspend\b", t) and amt and re.search(up + "|" + down, t):
        return {"spending": -amt if re.search(down, t) else amt}, for_months
    return None


def ledger_ask(text, context):
    """What a transaction question asks for, or None. Short follow-ups ('and shopping?') reuse the last one."""
    t = text.lower()
    cats = []
    for k in sorted(L.GROUPS, key=len, reverse=True):
        if re.search(rf"\b{k}\b", t) and not any(c in cats for c in L.GROUPS[k]):
            cats += L.GROUPS[k]
    term = None
    if m := re.search(r"\b(?:at|on)\s+([A-Z][\w&]+(?:\s[A-Z][\w&]+)?)", text):   # a payee named with capitals
        if m.group(1).lower() not in L.GROUPS and m.group(1).lower() not in L.MONTHS:
            term = m.group(1)
    if LEDGER.search(t):
        what = ("income" if re.search(r"\bincome\b|\bearn|\breceive|credited|salary came", t)
                else "recurring" if re.search(r"recurring|subscriptions?\b(?!.*\bspen)|regular payments|every month", t) and not cats[:1] == ["subscriptions"]
                else "biggest" if re.search(r"biggest|largest|top|most|where (is|does|did)", t) and not cats
                else "spending")
        return {"what": what, "cats": cats, "term": term, "weekends": bool(re.search(r"weekends?", t))}
    last = (context or {}).get("last") or {}
    if last.get("kind") == "ledger" and len(t.split()) <= 6 and (cats or any(re.search(rf"\b{m}", t) for m in L.MONTHS)):
        return {"what": last.get("what", "spending"), "cats": cats or last.get("cats", []), "term": None,
                "weekends": False, "reuse_period": not any(re.search(rf"\b{m}", t) for m in L.MONTHS)}
    return None


# ---------- answers ----------
def answer_ledger(ask, text, lines, profile, context, today):
    if not lines:
        return {"kind": "ledger", "data": {"kind": "ledger", "unavailable": "no_transactions"},
                "text": T("I don't have your transactions in this tab, so I can't add them up. Your saved snapshot only "
                          "keeps monthly totals. Upload a statement on **Get your analysis** and I can answer from each "
                          "transaction.",
                          "इस टैब में आपके लेन-देन नहीं हैं, इसलिए मैं उन्हें जोड़ नहीं सकता। सेव की गई तस्वीर में सिर्फ़ महीने के कुल "
                          "आँकड़े हैं। **अपना विश्लेषण पाएँ** पर स्टेटमेंट अपलोड करें, फिर मैं हर लेन-देन से जवाब दूँगा।")}
    per = L.period(text, lines, today, profile.get("period"))
    if ask.get("reuse_period") and (context.get("last") or {}).get("months"):
        per = {"months": context["last"]["months"], "label": context["last"]["label"]}
    cov = L.coverage(lines, profile.get("period"))
    covered = span(cov["first_day"], cov["last_day"])
    if "unavailable" in per:
        data = {"kind": "ledger", "unavailable": per["label"], "covered": per["covered"]}
        return {"kind": "ledger", "data": data, "last": {"kind": "ledger", **ask},
                "text": T(f"I don't have any transactions for {per['label']}. Your statement covers "
                          f"{covered}. Upload that month's statement, or ask about the months I have.",
                          f"{mname(per['unavailable'][0])} के कोई लेन-देन मेरे पास नहीं हैं। आपका स्टेटमेंट {covered} तक का है। "
                          "उस महीने का स्टेटमेंट अपलोड करें, या जो महीने मेरे पास हैं उनके बारे में पूछें।")}
    months = per["months"]
    lab = covered if per.get("whole_statement") else per["label"] if ask.get("reuse_period") else mname(months[0])
    names = lambda cs: ", ".join(dict.fromkeys(agent_label(c) for c in cs))
    if ask["what"] == "income":
        inc = L.income(lines, months)
        data = {"kind": "ledger", "period": lab, "income": inc}
        text_ = [T(f"**Income, {lab}: {rs(inc['total'])}**", f"**आमदनी, {lab}: {rs(inc['total'])}**")]
        text_ += [f"- {agent_label(c)}: {rs(v)}" for c, v in inc["by_category"].items()]
        if inc["refunds"]:
            text_.append(T(f"- Not counted as income: refunds and reversals of {rs(inc['refunds'])}",
                           f"- आमदनी में नहीं गिना: रिफ़ंड और वापसी {rs(inc['refunds'])}"))
        if inc["transfers_in"]:
            text_.append(T(f"- Not counted: {rs(inc['transfers_in'])} moved in from your own accounts or loans",
                           f"- नहीं गिना: आपके अपने खातों या लोन से आए {rs(inc['transfers_in'])}"))
        if inc["unclear"]:
            text_.append(T(f"- {rs(inc['unclear'])} of this had no clear label; check it on Get your analysis",
                           f"- इसमें से {rs(inc['unclear'])} का साफ़ लेबल नहीं था; ‘अपना विश्लेषण पाएँ’ पर जाँचें"))
    elif ask["what"] == "recurring":
        r = L.recurring(lines)
        data = {"kind": "ledger", "period": f"{L.nice(cov['first_day'])} to {L.nice(cov['last_day'])}", "recurring": r}
        if r["confirmed_by_repeats"]:
            text_ = [T(f"**Payments that repeat every month** (seen in {r['months_of_data']} months of data):",
                       f"**हर महीने दोहराए जाने वाले भुगतान** ({r['months_of_data']} महीनों के आँकड़ों में दिखे):")]
            text_ += [T(f"- {x['payee']} ({agent_label(x['category'])}): about {rs(x['monthly'])} a month",
                        f"- {x['payee']} ({agent_label(x['category'])}): लगभग {rs(x['monthly'])} हर महीने")
                      for x in r["confirmed_by_repeats"][:10]]
            tot = rs(sum(x['monthly'] for x in r['confirmed_by_repeats']))
            text_.append(T(f"Together: {tot} a month.", f"कुल: {tot} हर महीने।"))
            data["recurring_total"] = round(sum(x["monthly"] for x in r["confirmed_by_repeats"]), 2)
        else:
            text_ = [T("Your statement covers one month, so I can't see anything repeat yet. These look like regular payments:",
                       "आपका स्टेटमेंट एक ही महीने का है, इसलिए अभी कुछ दोहराता नहीं दिखता। ये नियमित भुगतान लगते हैं:")]
            text_ += [f"- {x['payee']} ({agent_label(x['category'])}): {rs(x['amount'])}" for x in r["likely_single_month"][:10]]
            if not r["likely_single_month"]:
                text_ = [T("I can't see any regular payments in this statement.", "इस स्टेटमेंट में मुझे कोई नियमित भुगतान नहीं दिखता।")]
            text_.append(T("Upload another month and I can confirm which ones repeat.",
                           "एक और महीने का स्टेटमेंट अपलोड करें, तो मैं बता पाऊँगा कि कौन से भुगतान दोहराते हैं।"))
    else:
        s = L.spending(lines, months, ask["cats"] or None, ask.get("weekends"), ask.get("term"))
        data = {"kind": "ledger", "period": lab, "spending": s, "categories": ask["cats"]}
        what = (T(f"on {names(ask['cats'])}", f"{names(ask['cats'])} पर") if ask["cats"] else
                T(f"at {ask['term']}", f"{ask['term']} पर") if ask.get("term") else T("in total", "कुल"))
        when = T(" on weekends", " वीकेंड पर") if ask.get("weekends") else ""
        big3 = "; ".join(f"{x['description']} {rs(x['amount'])} ({day(x['date'])})" for x in s["largest"][:3])
        if not s["count"]:
            text_ = [T(f"I found no spending {what}{when} in {lab}.", f"{lab} में{when} {what} कोई खर्च नहीं मिला।")]
        elif ask["what"] == "biggest":
            top = list(s["by_category"].items())
            text_ = [T(f"**Where your money went, {lab}** (spending {rs(s['total'])}):",
                       f"**आपका पैसा कहाँ गया, {lab}** (खर्च {rs(s['total'])}):")]
            text_ += [f"- {agent_label(c)}: {rs(v)} ({round(100 * v / s['total'])}%)" for c, v in top[:6]]
            text_.append(T("Largest single payments: ", "सबसे बड़े भुगतान: ") + big3)
            data["shares_pct"] = {c: round(100 * v / s["total"]) for c, v in top[:6]}
        else:
            text_ = [T(f"**You spent {rs(s['total'])} {what}{when} in {lab}** ({s['count']} payments).",
                       f"**{lab} में आपने{when} {what} {rs(s['total'])} खर्च किए** ({s['count']} भुगतान)।")]
            if len(s["by_category"]) > 1:
                text_ += [f"- {agent_label(c)}: {rs(v)}" for c, v in s["by_category"].items()]
            text_.append(T("Largest: ", "सबसे बड़े: ") + big3)
        if s["unclassified"]["count"]:
            n, tot = s["unclassified"]["count"], rs(s["unclassified"]["total"])
            text_.append(T(f"{n} payments ({tot}) had no clear category, so they are counted as Other. Tell me what they were, "
                           "or fix them on Get your analysis.",
                           f"{n} भुगतानों ({tot}) की साफ़ श्रेणी नहीं थी, इसलिए वे ‘अन्य’ में गिने गए। बताइए वे क्या थे, या "
                           "‘अपना विश्लेषण पाएँ’ पर ठीक करें।"))
        nc = s["not_counted"]
        left = [T(f"own-account transfers {rs(nc['transfers'])}", f"अपने खातों के बीच ट्रांसफ़र {rs(nc['transfers'])}")] * bool(nc["transfers"]) + \
               [T(f"SIP and investments {rs(nc['saving'])}", f"SIP और निवेश {rs(nc['saving'])}")] * bool(nc["saving"]) + \
               [T(f"one-off items you marked {rs(nc['one_off'])}", f"आपके चिह्नित एक-बार के खर्च {rs(nc['one_off'])}")] * bool(nc["one_off"])
        if left and not ask["cats"]:
            text_.append(T("Not counted as spending: ", "खर्च में नहीं गिना: ") + ", ".join(left) + T(".", "।"))
    if per.get("partial_month"):
        text_.append(T(f"Note: your statement covers only part of {lab}.", f"ध्यान दें: आपका स्टेटमेंट {lab} का सिर्फ़ कुछ हिस्सा दिखाता है।"))
    elif per.get("whole_statement"):
        text_.append(T(f"_Period: {lab}, the whole statement._", f"_अवधि: {lab}, पूरा स्टेटमेंट।_"))
    return {"kind": "ledger", "data": data, "text": "\n".join(text_),
            "last": {"kind": "ledger", "what": ask["what"], "cats": ask["cats"], "months": months, "label": lab}}


def agent_label(cat):
    return T(L.C.LABELS.get(cat, cat), CAT_HI.get(cat, L.C.LABELS.get(cat, cat)))


def answer_overview(text, profile, meta, today, lines=()):
    b = monthly_budget(profile)
    r = run_scenario(profile, "safe_to_spend")
    ef = r["baseline"]["emergency_fund"]
    x = r["extra"]
    fixed = b["rent"] + b["emis"] + b["family"] + b["credit_card_bill"]
    rate = round(100 * b["surplus"] / b["income"]) if b["income"] else None
    data = {"kind": "overview", "monthly": {k: round(v) for k, v in b.items()}, "fixed": round(fixed),
            "savings_rate_pct": rate, "emergency_fund": ef, "safe_to_spend": x["safe_to_spend"],
            "required_monthly_saving": x["required_monthly_saving"], "goals": r["baseline"]["goals"]}
    unsure = [T(F.FIELDS[f], FIELD_HI[f]) for f in ("income.salary_monthly", "fixed.rent_monthly", "spending.monthly_total")
              if (meta.get(f) or {}).get("status") not in OK]
    t = text.lower()
    if not b["income"]:
        return {"kind": "overview", "data": data, "text": T("I don't know your take-home pay yet, so I can't tell how your month adds up. "
                "What is your monthly take-home salary?", "मुझे अभी आपका हाथ में आने वाला वेतन नहीं पता, इसलिए महीने का हिसाब नहीं बता सकता। "
                "आपका महीने का हाथ में आने वाला वेतन कितना है?"), "pending": {"type": "ask_field", "field": "income.salary_monthly"}}
    named = ", ".join(f"{T(n, h)} {rs(b[k])}" for k, n, h in (("rent", "rent", "किराया"), ("emis", "loan EMIs", "लोन EMI"),
                                                               ("family", "money sent home", "घर भेजे पैसे"),
                                                               ("credit_card_bill", "card bill", "कार्ड बिल")) if round(b[k]))
    out = [T(f"**Your month:** {rs(b['income'])} comes in. " + (f"Fixed payments ({named}) take {rs(fixed)}, "
             if fixed else "There are no fixed payments like rent or EMIs in your numbers; ") + f"day-to-day spending is about {rs(b['spending'])}" + (f" and your SIP {rs(b['sip'])}" if b["sip"] else "") +
             f". That leaves **{rs(b['surplus'])} a month**" + (f", {rate}% of what comes in." if rate is not None else "."),
             f"**आपका महीना:** {rs(b['income'])} आते हैं। " + (f"तय भुगतान ({named}) में {rs(fixed)} जाते हैं, "
             if fixed else "आपके आँकड़ों में किराया या EMI जैसे तय भुगतान नहीं हैं; ") + f"रोज़ का खर्च लगभग {rs(b['spending'])} है" + (f" और SIP {rs(b['sip'])}" if b["sip"] else "") +
             f"। इससे **हर महीने {rs(b['surplus'])}** बचते हैं" + (f", यानी आमदनी का {rate}%।" if rate is not None else "।"))]
    if "emergency" in t or "prepared" in t:
        target = (T(f"your goal is {rs(ef['target'])} (6 months of costs would be {rs(ef['guide'])})",
                    f"आपका लक्ष्य {rs(ef['target'])} है (6 महीने का खर्च {rs(ef['guide'])} होगा)") if ef["target_basis"]["from"] == "goal"
                  else T(f"6 months of costs would be {rs(ef['target'])}", f"6 महीने का खर्च {rs(ef['target'])} होगा"))
        if ef["current"] is None:   # never a bank balance: the user hasn't said, so ask
            out.append(T(f"**Emergency fund:** {target}. You haven't told me how much you have set aside for emergencies, so "
                         "I can't say how many months it covers; until you do, plans count it from ₹0. How much do you have "
                         "set aside, across all your accounts?",
                         f"**इमरजेंसी फंड:** {target}। आपने नहीं बताया कि इमरजेंसी के लिए कितना अलग रखा है, इसलिए मैं नहीं बता सकता कि "
                         "वह कितने महीने चलेगा; जब तक आप नहीं बताते, योजनाएँ इसे ₹0 से गिनती हैं। आपने सभी खातों को मिलाकर कितना अलग रखा है?"))
            return {"kind": "overview", "data": data, "text": "\n\n".join(out),
                    "pending": {"type": "ask_field", "field": "emergency_fund.amount"}}
        out.append(T(f"**Emergency fund:** {rs(ef['current'])} set aside covers {ef['cover_months']} months of your costs; {target}.",
                     f"**इमरजेंसी फंड:** अलग रखे {rs(ef['current'])} से {ef['cover_months']} महीने का खर्च चलेगा; {target}।"))
        if ef["current"] < ef["target"] and b["surplus"] > 0:
            gap = ef["target"] - ef["current"]
            n = f"{-(-gap // b['surplus']):.0f}"
            out.append(T(f"At {rs(b['surplus'])} a month it would take about {n} months to close the {rs(gap)} gap.",
                         f"हर महीने {rs(b['surplus'])} से {rs(gap)} की कमी पूरी करने में लगभग {n} महीने लगेंगे।"))
            data["ef_gap"], data["ef_months_to_close"] = round(gap), -(-gap // b["surplus"])
    else:
        if b["surplus"] < 0:
            out.append(T("You are spending more than comes in each month, so savings or credit are covering the gap.",
                         "आप हर महीने आमदनी से ज़्यादा खर्च कर रहे हैं, इसलिए कमी बचत या उधार से पूरी हो रही है।"))
        elif rate is not None and rate < 10:
            out.append(T("That is a thin margin: one unexpected bill would use up the month's savings.",
                         "यह बहुत कम गुंजाइश है: एक अचानक आया बिल महीने की पूरी बचत खा जाएगा।"))
        if x["required_monthly_saving"]:
            out.append(T(f"Your goals need about {rs(x['required_monthly_saving'])} a month to stay on time, so you can "
                         f"spend about **{rs(x['safe_to_spend'])}** a month day to day and still reach them"
                         + (f"; you now spend {rs(x['current_spending'])}." if x["current_spending"] else "."),
                         f"समय पर लक्ष्य पूरे करने के लिए हर महीने लगभग {rs(x['required_monthly_saving'])} बचाने होंगे, इसलिए आप "
                         f"रोज़ के खर्च पर हर महीने लगभग **{rs(x['safe_to_spend'])}** खर्च कर सकते हैं"
                         + (f"; अभी आप {rs(x['current_spending'])} खर्च करते हैं।" if x["current_spending"] else "।")))
        late = [g["goal"] for g in r["baseline"]["goals"] if g["status"] != "on_track"]
        if late:
            out.append(T("At this pace these goals are not on time: ", "इस रफ़्तार से ये लक्ष्य समय पर नहीं होंगे: ") + ", ".join(late) + T(".", "।"))
        cov = L.coverage(lines)   # the latest month of transactions, else the snapshot's monthly averages
        cats = (L.spending(lines, cov["months"][-1:])["by_category"] if cov else profile["spending"].get("by_category") or {})
        big = sorted(((k, v) for k, v in cats.items() if v and k not in L.FIXED), key=lambda kv: -kv[1])[:3]
        if big and ("too much" in t or "cut" in t or "save more" in t or "increase" in t):
            out.append(T("Your largest day-to-day categories" + (f" in {mname(cov['months'][-1])}" if cov else " each month") + ": ",
                         "रोज़ के खर्च की सबसे बड़ी श्रेणियाँ" + (f" ({mname(cov['months'][-1])})" if cov else " (हर महीने)") + ": ")
                       + ", ".join(f"{agent_label(k)} {rs(v)}" for k, v in big) +
                       T(". These are where a change would show up fastest.", "। बदलाव का असर यहीं सबसे जल्दी दिखेगा।"))
            data["top_spending"] = dict(big)
    if unsure:
        out.append(T(f"_Based on figures you haven't confirmed yet: {', '.join(unsure)}._",
                     f"_इन आँकड़ों पर आधारित, जिनकी आपने अभी पुष्टि नहीं की: {', '.join(unsure)}।_"))
    return {"kind": "overview", "data": data, "text": "\n\n".join(out)}


MISSING_Q = {"amount": ("How much, in rupees?", "कितने रुपये?"),
             "hike_pct": ("By what percentage would your pay change?", "आपकी तनख़्वाह कितने प्रतिशत बदलेगी?"),
             "city": ("Which city would you move to?", "आप किस शहर में जाएँगे?"),
             "saved": ("How much have you already saved for it? Say 0 if nothing yet.", "इसके लिए आपने कितना बचा लिया है? कुछ नहीं तो 0 कहें।"),
             "deadline": ("By when? A month and year is enough.", "कब तक? महीना और साल काफ़ी है।"),
             "target_amount": ("Roughly how much will it cost?", "लगभग कितना खर्च होगा?"),
             "contribution": ("How much do you put towards it each month now?", "अभी आप हर महीने इसमें कितना डालते हैं?"),
             "extra_contribution": ("How much more each month?", "हर महीने कितना और?"),
             "missed_months": ("How many months would you miss?", "कितने महीने छूटेंगे?"),
             "changes": ("By how much, in rupees?", "कितने रुपये से?")}


def missing_q(k, default=None):
    return T(*MISSING_Q[k]) if k in MISSING_Q else default


def run_whatif(qtype, params, profile, message):
    if qtype == "goal_plan":
        params, info = resolve_goal(profile, message, params)
        if info.get("choose_goal") and not params.get("goal"):
            return {"kind": "clarify", "text": T("Which goal do you mean: " + " or ".join(info["choose_goal"]) + "?",
                                                 "आप किस लक्ष्य की बात कर रहे हैं: " + " या ".join(info["choose_goal"]) + "?"),
                    "pending": {"type": "slot", "qtype": qtype, "params": params, "need": ["goal"], "choices": info["choose_goal"]}}
    engine = run_scenario(profile, qtype, **{k: v for k, v in params.items() if v is not None})
    if "error" in engine:
        need = [m for m in engine.get("missing", []) if m in MISSING_Q] or engine.get("missing", [])
        if need == ["city_cost_data"]:
            return {"kind": "clarify", "text": T("I don't have living-cost data for that city. I know: ", "उस शहर के रहने के खर्च का डेटा मेरे पास नहीं है। मेरे पास ये हैं: ")
                    + ", ".join(engine["known_cities"]) + T(".", "।")}
        q = {("family_increase", "amount"): T("How much more would you send home each month?", "आप हर महीने घर कितना ज़्यादा भेजेंगे?"),
             ("home_loan", "amount"): T("How big a loan, in rupees?", "कितने रुपये का लोन?"),
             ("restart_sip", "amount"): T("How much a month would the SIP be?", "SIP हर महीने कितनी होगी?")}.get((qtype, need[0])) or \
            missing_q(need[0], T(f"I need {need[0]} to work this out.", f"इसका हिसाब लगाने के लिए मुझे {need[0]} चाहिए।"))
        return {"kind": "clarify", "text": q, "pending": {"type": "slot", "qtype": qtype, "params": params, "need": need}}
    return {"kind": "scenario", "engine": engine}


def fill_slot(pending, message, profile, today):
    """Puts the user's reply into the missing input; returns params or None if the reply doesn't fit."""
    params, need = dict(pending["params"]), pending["need"][0]
    t = message.lower()
    if need == "goal":
        hit = [c for c in pending.get("choices", []) if c.lower() in t] or reader.match_goal(message, [{"name": c, "target_amount": 0} for c in pending.get("choices", [])])
        if len(hit) != 1:
            return None
        params["goal"] = hit[0]
    elif need == "deadline":
        d = deadline_in(message, profile, today)
        if not d:
            return None
        params["deadline"] = d
    elif need == "city":
        params["city"] = message.strip()
    elif need == "hike_pct":
        m = re.search(r"(\d+(?:\.\d+)?)", t)
        if not m:
            return None
        params["hike_pct"] = float(m.group(1))
    elif need == "saved" and re.search(r"\b(nothing|none|zero|no savings|not yet|haven'?t)\b", t):
        params["saved"] = 0
    elif need == "changes":
        v = F.amount(t)
        if v is None:
            return None
        if pending.get("absolute"):   # "the new rent would be 25k": the change is the difference from today
            f = pending["absolute"]
            now = monthly_budget(profile)[{"rent": "rent", "spending": "spending", "family": "family", "emis": "emis"}[f]]
            params["changes"] = {f: v - now}
        else:
            params["changes"] = {k: (v if d > 0 else -v) for k, d in pending.get("direction", {"income": 1}).items()}
    else:
        v = F.amount(t)
        if v is None:
            return None
        params[need] = v
    return params


# ---------- goals mentioned in the chat ----------
def goal_named(text):
    return next((n for w, n in GOAL_WORDS.items() if re.search(rf"\b{w}\b", text.lower())), None)


def goal_draft_from(message, profile, today):
    t = message.lower()
    name = goal_named(t)
    amts = F.amounts(re.sub(r"\b(in|within|after|for)\s+\w+\s+(years?|months?)\b", " ", t))
    saved = None
    if m := re.search(r"(already|have|saved)\D{0,25}" + r"(₹?\s*\d[\d,.]*\s*(k|l|lakh|lakhs|lac|cr|crore|thousand)?)", t):
        saved = F.amount(m.group(2))
    target = next((a for a in amts if a != saved and a >= 1000), None)
    if not name and target and re.search(r"\bsave\b", t):
        name = "Savings goal"
    return {"name": name, "target_amount": target, "target_date": deadline_in(message, profile, today),
            "saved_amount": saved}


GOAL_Q = {"name": ("What is the goal for? (for example a car, a trip, a wedding)", "यह लक्ष्य किस लिए है? (जैसे कार, यात्रा, शादी)"),
          "target_amount": ("What is your approximate budget for it?", "इसका अनुमानित बजट कितना है?"),
          "target_date": ("By when would you like to have it? A month and year is enough.", "यह आपको कब तक चाहिए? महीना और साल काफ़ी है।"),
          "saved_amount": ("Do you already have savings set aside for it? Say 0 if not.", "क्या इसके लिए आपने पहले से कुछ बचाया है? नहीं तो 0 कहें।")}


def goal_step(draft, profile, message, today):
    """Asks for the next missing piece, or works the goal out and offers to save it."""
    need = [k for k in ("name", "target_amount", "target_date", "saved_amount") if draft.get(k) is None]
    if need:
        return {"kind": "goal", "text": T(*GOAL_Q[need[0]]), "pending": {"type": "goal_draft", "goal": draft, "need": need}}
    if _mi(draft["target_date"]) <= _mi(profile["period"]["end"]):
        draft["target_date"] = None
        return {"kind": "goal", "text": T("That date has already passed for planning. ", "योजना के लिए वह तारीख़ निकल चुकी है। ") + T(*GOAL_Q["target_date"]),
                "pending": {"type": "goal_draft", "goal": draft, "need": ["target_date"]}}
    existing = reader.match_goal(draft["name"], profile["goals"])
    engine = run_scenario(profile, "goal_plan", target_amount=draft["target_amount"], deadline=draft["target_date"],
                          saved=draft["saved_amount"])
    if "error" in engine:
        return {"kind": "clarify", "text": missing_q(engine["missing"][0], T("I need a little more to work this out.", "हिसाब के लिए मुझे थोड़ी और जानकारी चाहिए।"))}
    g = {"name": draft["name"], "target_amount": draft["target_amount"], "target_date": draft["target_date"],
         "saved_amount": draft["saved_amount"]}
    plan = engine["extra"]["goal_plan"]   # a goal that isn't saved yet: named, and not a change to a saved goal
    plan.update(goal=g["name"], hypothetical=False, proposed=[], new_goal=True)
    ask = (T(f"\n\nYou already have a goal called **{existing[0]}**, so I haven't added a new one. Ask me to change it if "
             "these numbers should replace it.",
             f"\n\n**{existing[0]}** नाम का लक्ष्य पहले से है, इसलिए मैंने नया नहीं जोड़ा। अगर ये आँकड़े उसकी जगह लेने चाहिए तो मुझसे बदलने को कहें।")
           if len(existing) == 1 else
           T(f"\n\nShall I add **{g['name']}** to your goals: {rs(g['target_amount'])} by {mname(g['target_date'])}, with "
             f"{rs(g['saved_amount'])} already saved? (yes / no)",
             f"\n\nक्या मैं **{g['name']}** को आपके लक्ष्यों में जोड़ दूँ: {mname(g['target_date'])} तक {rs(g['target_amount'])}, "
             f"{rs(g['saved_amount'])} पहले से जमा? (हाँ / नहीं)"))
    return {"kind": "goal", "engine": engine, "after": ask,
            "pending": None if len(existing) == 1 else {"type": "confirm_goal", "goal": g}}


# ---------- follow-up questions ----------
def next_question(profile, meta, context):
    asked = set((context or {}).get("asked") or [])
    for f in PRIMARY:
        st = (meta.get(f) or {}).get("status")
        if st in OK or f in asked:
            continue
        if f == "income.salary_monthly":
            v = profile["income"]["salary_monthly"]
            return ((T(f"I can see regular income in your statement. Is {rs(v)} your monthly take-home salary? (yes / no)",
                       f"आपके स्टेटमेंट में नियमित आमदनी दिख रही है। क्या {rs(v)} आपका महीने का हाथ में आने वाला वेतन है? (हाँ / नहीं)"),
                     {"type": "confirm_field", "field": f, "value": v}) if v else
                    (T("What is your monthly take-home salary?", "आपका महीने का हाथ में आने वाला वेतन कितना है?"), {"type": "ask_field", "field": f}))
        if f == "sip.status":
            s = profile["sip"]
            return ((T(f"I can see a SIP of {rs(s['monthly'])} a month. Is it still running? (yes / no)",
                       f"मुझे हर महीने {rs(s['monthly'])} की SIP दिख रही है। क्या यह अभी चल रही है? (हाँ / नहीं)"),
                     {"type": "confirm_sip", "value": s["monthly"]}) if s["status"] == "active" and s["monthly"] else
                    (T("Are you currently investing through a SIP? If yes, how much each month?",
                       "क्या आप अभी SIP से निवेश कर रहे हैं? अगर हाँ, तो हर महीने कितना?"), {"type": "ask_sip"}))
        if f == "balances.closing":
            return (T("Roughly how much is in your bank account today? Your statement's closing balance is "
                      f"{rs(profile['balances']['closing'])}, which may be out of date.",
                      f"आज आपके बैंक खाते में लगभग कितना है? स्टेटमेंट का अंतिम बैलेंस {rs(profile['balances']['closing'])} है, "
                      "जो पुराना हो सकता है।"), {"type": "ask_field", "field": f})
    if not profile["goals"] and "goals" not in asked:
        return (T("What are you saving for? For example a car, a trip or a down payment, with a rough amount and date.",
                  "आप किस चीज़ के लिए बचत कर रहे हैं? जैसे कार, यात्रा या घर का डाउन पेमेंट, अनुमानित रकम और तारीख़ के साथ।"),
                {"type": "goal_draft", "goal": {"name": None, "target_amount": None, "target_date": None, "saved_amount": None},
                 "need": ["name"], "soft": True})
    f = "emergency_fund.amount"   # never assume the bank balance is all set aside for emergencies: ask once
    if profile["emergency_fund"]["amount"] is None and (meta.get(f) or {}).get("status") not in OK and f not in asked:
        return (T("How much do you have set aside for emergencies, across all your accounts? I don't count your bank balance "
                  "as emergency savings, so until you tell me it shows as not confirmed and plans count it from ₹0.",
                  "आपने सभी खातों को मिलाकर इमरजेंसी के लिए कितना अलग रखा है? मैं आपके बैंक बैलेंस को इमरजेंसी बचत नहीं मानता, "
                  "इसलिए जब तक आप नहीं बताते, यह ‘पुष्टि नहीं’ दिखेगा और योजनाएँ इसे ₹0 से गिनेंगी।"),
                {"type": "ask_field", "field": f})
    return None


def asked_key(pending):
    return pending.get("field") or {"confirm_sip": "sip.status", "ask_sip": "sip.status"}.get(pending["type"]) or "goals"


def updates_for(items, source="conversation"):
    return [{"field": u["field"], "value": u["value"], "label": T(F.FIELDS[u["field"]], FIELD_HI[u["field"]]), "source": source,
             "status": "confirmed"} for u in items]


def apply(profile, updates):
    p = copy.deepcopy(profile)
    for u in updates:
        _set(p, u["field"], u["value"])
    return p


def got_it(field, v):
    return T(f"Got it: {flabel(field)} is {rs(v)}. I've updated your numbers.", f"समझ गया: {flabel(field)} {rs(v)} है। मैंने आपके आँकड़े अपडेट कर दिए।")


def handle_pending(pending, message, profile, meta, today):
    """A reply to the assistant's own question. None: the message is something else; route it normally."""
    yn = F.yes_no(message)
    kind = pending["type"]
    if kind in ("confirm_field", "ask_field", "confirm_sip", "ask_sip") and (F.HYPOTHETICAL.search(message) or F.QUESTION.search(message)):
        return None   # "What if my salary goes up by 10k?" is a new question, never the answer to "is this your salary?"
    if kind == "confirm_field":
        if yn == "yes":   # the statement's figure, confirmed: its source stays the statement, never "you told me"
            u = updates_for([{"field": pending["field"], "value": pending["value"]}], source="statement")
            return {"kind": "facts", "updates": u, "text": T(f"Thanks, I've marked {flabel(pending['field'])} {rs(pending['value'])} as confirmed.",
                                                             f"धन्यवाद, {flabel(pending['field'])} {rs(pending['value'])} पक्का कर दिया।")}
        v = F.amount(message)
        if v is not None:
            u = updates_for([{"field": pending["field"], "value": v}])
            return {"kind": "facts", "updates": u, "text": got_it(pending["field"], v)}
        if yn == "no":
            return {"kind": "facts", "text": T(f"What is your {flabel(pending['field'])} then?", f"तो आपका {flabel(pending['field'])} कितना है?"),
                    "pending": {"type": "ask_field", "field": pending["field"]}}
        return None
    if kind == "ask_field":
        said = F.extract(message)
        if said and all(x["field"] != pending["field"] for x in said):
            return None   # "I pay 15k rent" while I asked for the balance: a different fact, not the answer
        v = 0 if re.search(r"\b(nothing|none|zero|nil)\b", message.lower()) else F.amount(message)
        if v is None:
            return None if yn is None else {"kind": "facts", "text": T("Okay, I'll leave it as it is for now.", "ठीक है, अभी इसे ऐसे ही छोड़ देता हूँ।")}
        u = updates_for([{"field": pending["field"], "value": v}])
        return {"kind": "facts", "updates": u, "text": got_it(pending["field"], v)}
    if kind in ("confirm_sip", "ask_sip"):
        said = F.extract(message)
        if said and all(not x["field"].startswith("sip.") for x in said):
            return None   # "my take-home is 80k" while I asked about the SIP: a different fact, not a SIP amount
        v = F.amount(message)
        if yn == "no" or re.search(r"\b(no sip|don'?t have|stopped|not investing)\b", message.lower()):
            u = updates_for([{"field": "sip.status", "value": "none"}, {"field": "sip.monthly", "value": 0}])
            return {"kind": "facts", "updates": u, "text": T("Noted: no SIP running. I've set your SIP to none.", "नोट किया: कोई SIP नहीं चल रही। मैंने SIP को ‘कोई नहीं’ कर दिया।")}
        if v is not None:
            u = updates_for([{"field": "sip.status", "value": "active"}, {"field": "sip.monthly", "value": v}])
            return {"kind": "facts", "updates": u, "text": T(f"Noted: a SIP of {rs(v)} a month. I've updated your savings.", f"नोट किया: हर महीने {rs(v)} की SIP। मैंने आपकी बचत अपडेट कर दी।")}
        if yn == "yes":
            if kind == "confirm_sip":
                u = updates_for([{"field": "sip.status", "value": "active"}, {"field": "sip.monthly", "value": pending["value"]}], source="statement")
                return {"kind": "facts", "updates": u, "text": T(f"Thanks, your SIP of {rs(pending['value'])} is confirmed.", f"धन्यवाद, आपकी {rs(pending['value'])} की SIP पक्की हो गई।")}
            return {"kind": "facts", "text": T("How much do you invest through it each month?", "इसमें हर महीने कितना निवेश करते हैं?"), "pending": {"type": "ask_sip"}}
        return None
    if kind == "slot":
        params = fill_slot(pending, message, profile, today)
        return None if params is None else run_whatif(pending["qtype"], params, profile, message)
    if kind == "goal_draft":
        d = dict(pending["goal"])
        need = pending["need"][0]
        got = goal_draft_from(message, profile, today)
        if need == "name" and not got["name"]:
            if pending.get("soft") or yn or F.amount(message) is not None or LEDGER.search(message) or OVERVIEW.search(message) or "?" in message:
                return None
            got["name"] = message.strip()[:60].capitalize()
        if need == "saved_amount" and (yn == "no" or re.search(r"\b(nothing|none|zero|not yet)\b", message.lower())):
            got["saved_amount"] = 0
        if need == "target_amount" and got["target_amount"] is None:
            got["target_amount"] = F.amount(message)
        if need == "saved_amount" and got["saved_amount"] is None:
            got["saved_amount"] = F.amount(message)
        for k, v in got.items():
            if v is not None and (d.get(k) is None or (k == "name" and d[k] == "Savings goal")):
                d[k] = v
        if all(d.get(k) == pending["goal"].get(k) for k in d):
            return None   # nothing new: not an answer to the goal question
        return goal_step(d, profile, message, today)
    if kind == "confirm_goal":
        if yn == "yes":
            g = pending["goal"]
            return {"kind": "goal", "goal_update": {"action": "add", "goal": g},
                    "text": T(f"Done: **{g['name']}** ({rs(g['target_amount'])} by {mname(g['target_date'])}, "
                              f"{rs(g['saved_amount'])} saved) is now in your goals. Every answer from now on takes it into account.",
                              f"हो गया: **{g['name']}** ({mname(g['target_date'])} तक {rs(g['target_amount'])}, {rs(g['saved_amount'])} जमा) "
                              "अब आपके लक्ष्यों में है। अब से हर जवाब में यह गिना जाएगा।")}
        if yn == "no":
            return {"kind": "goal", "text": T("Okay, I haven't added it. Tell me what to change, or ask something else.",
                                              "ठीक है, मैंने इसे नहीं जोड़ा। बताइए क्या बदलना है, या कुछ और पूछिए।"),
                    "pending": {"type": "goal_draft", "goal": {**pending["goal"], "target_amount": None}, "need": ["target_amount"]}}
        return None
    return None


# Common Hindi and Hinglish phrasings, turned into the English words the rules read. Used whatever the page language,
# and when no translation service is set up (web.chat uses Sarvam for Hindi only if SARVAM_API_KEY is set).
# shortcut: a word list covers the usual phrasings only; widen it from real questions the rules miss.
# Whole phrases first, so the word list below never splits them. Each phrase becomes the English the rules already read;
# numbers are captured and put back unchanged. (\b is avoided around Hindi: Python doesn't treat vowel signs as letters.)
_N = r"((?:₹\s?)?\d[\d,.]*(?:\s?(?:k|lakh|लाख|हज़ार|हजार|hazaa?r|thousand)\b)?)"
HINGLISH_PHRASES = [
    # questions about the month
    (r"(?:कितना|kitna|kitne)\s+(?:पैसे\s+|paise\s+)?(?:बचा|bacha)\s+(?:सकता|सकती|sakta|sakti)", "how much can i save"),
    (r"(?:कितना|kitna)\s+(?:safely\s+|सुरक्षित\s+|aaram se\s+)?(?:खर्च|ख़र्च|kharch[ae]?)\s+(?:कर|kar)\s+(?:सकता|सकती|sakta|sakti)",
     "how much can i safely spend"),
    (r"(?:बहुत\s+|bahut\s+)?(?:ज़्यादा|ज्यादा|zyada|jyada)\s+(?:खर्च|ख़र्च|kharch[ae]?)\s+(?:कर|kar)\s+(?:रहा|रही|raha|rahi)", "am i spending too much"),
    (r"(?:खर्च|ख़र्च|खर्चा|kharch[ae]?)\s+(?:बहुत\s+|bahut\s+)?(?:ज़्यादा|ज्यादा|zyada|jyada)", "am i spending too much"),
    (r"(?:कितना|kitna)\s+(?:खर्च|ख़र्च|kharch[ae]?)\s+(?:करना|karna)\s+(?:सुरक्षित|safe)", "how much can i safely spend"),
    (r"(?:कितनी|कितना|kitni|kitna)\s+(?:बचत|bachat)\s+(?:हो|ho)\s+(?:सकती|सकता|sakti|sakta)", "how much can i save"),
    (r"(?:इमरजेंसी|emergency)\s+(?:fund|फंड)\s+(?:काफ़ी|काफी|kaafi|kafi)", "am i prepared for an emergency"),
    (r"(?:कौन\s?-?\s?से|kaun\s?se|konse|kaunse)\s+(?:भुगतान|payments?)\s+(?:होते|hote|दोहराते)|(?:हर महीने|har mahine)\s+(?:कौन\s?-?\s?से|kaun se|konse)\s+(?:भुगतान|payments?)",
     "what are my recurring payments"),
    (r"(?:सबसे|sabse)\s+(?:बड़े|बड़ा|बड़ी|bade|bada|badi)", "biggest"),
    # facts the user states
    (r"(?:मुझे|mujhe)\s+(?:हर महीने\s+|har mahine\s+|every month\s+)?" + _N + r"\s+(?:मिलते|मिलती|मिलता|milte|milti|milta)", r"my salary is \1"),
    (r"(?:कोई|koi)\s+sip\s+(?:नहीं|nahi[n]?)(?:\s+(?:करता|करती|चल रही|karta|karti|chal rahi))?", "i don't have a sip"),
    (r"(?:इमरजेंसी|emergency|आपात)\s+(?:के लिए|ke liye|ke liy)", "for emergencies"),
    (r"(?:मम्मी-पापा|मम्मी पापा|माँ-बाप|मां-बाप|माता-पिता|mummy[- ]papa|maa[- ]baap|parents?\s+ko\b)(?:\s+(?:को|ko))?", "home"),
    (r"(?:घर|ghar)(?:\s+(?:पर|को|pe|par|ko))?", "home"),
    (r"(?:भेजता|भेजती|भेजते|भेजूँ|भेजूं|भेजू|भेजना|bhejta|bhejti|bhejte|bhejun|bhejoon|bhejna)", "send"),
    (r"(?:रखे|रखा|बचाए|बचाये|जमा किए|rakhe|rakha|bachaye|bachae|jama kiye)(?:\s+(?:हुए|hue))?", "saved"),
    (r"(\d+)\s+(?:महीने|महीनों|mahine|mahino)\s+(?:में|mein|me)\b", r"in \1 months"),   # a deadline, not a duration
    (r"(\d+)\s+(?:महीने|महीनों|mahine|mahino)(?:\s+(?:के लिए|ke liye|tak|तक))?|(\d+)\s+months?\s+(?:के लिए|ke liye)", r"for \1\2 months"),
    # Hindi puts the amount before the verb: "5000 बढ़ जाए" is "increases by 5000"
    (_N + r"\s+(?:बढ़|बढ|badh)\S*(?:\s+(?:जाए|जाये|जाती|जाता|jaye|jaaye|jae|jata|jati))?", r" increases by \1"),
    (_N + r"\s+(?:घट|कम हो|ghat|kam ho)\S*(?:\s+(?:जाए|जाये|jaye|jaaye|jae))?", r" decreases by \1"),
    (r"^(?:मैं|main)\s|\sमैं\s", " i "),
    (r"अपने\s|अपनी\s|\bapne\s|\bapni\s", ""), (r"परिवार|\bparivaa?r\b", "family"),
    (_N + r"\s+(?:और|\baur\b)", r"\1 more"),
    (r"(?:रोक|बंद कर|rok|band kar)\s+(?:दूँ|दूं|दू|doon|dun|du|deta|dena)", "stop"),
    (r"(?:अगर|agar)", "what if"),
    # goals
    (r"(?:लक्ष्यों|लक्ष्य|goals?)\s+(?:के लिए|ke liye)", "for my goals"),
    (r"(?:कितना|kitna)\s+(?:बचाना|bachana)\s+(?:चाहिए|chahiye)", "how much should i save"),
    (r"(?:खरीदना|खरीदनी|लेना|लेनी|kharidna|kharidni|lena|leni)\s+(?:चाहता|चाहती|चाहते|chahta|chahti|chahte)", "i want to buy"),
    (r"(?:दो|do)\s+(?:साल|saal)", "two years"), (r"(\d+)\s+(?:साल|saal)", r"\1 years"), (r"साल|saal", "years"),
    # products, tax and insurance: read as the English the Compliance Guard and the rules check
    (r"(?:लेना|लेनी|लूँ|लूं|खरीदूँ|खरीदूं|खरीदना|खरीदनी|kharidun|kharidu|kharidna|kharidni|lena|leni|loon|lun)\s+(?:चाहिए|chahiye)", "should i buy"),
    (r"(?:निवेश|invest)\s+(?:करना|करूँ|करूं|karna|karu|karun)\s+(?:चाहिए|chahiye)", "should i invest"),
    (r"कौन सा|कौन सी|कौनसा|kaun ?sa|kaun ?si|konsa|konsi|kaunsa", "which"),
    (r"म्यूचुअल फंड|म्यूचुअल फ़ंड", "mutual fund"), (r"शेयर", "share"), (r"स्टॉक", "stock"), (r"फंड|फ़ंड", "fund"),
    (r"टर्म इंश्योरेंस|टर्म बीमा", "term insurance"), (r"इंश्योरेंस|बीमा|\bbima\b", "insurance"), (r"पॉलिसी", "policy"),
    (r"टैक्स", "tax"), (r"(?:कैसे|kaise)\s+(?:बचाऊँ|बचाऊं|bachaun|bachau)", "how do i save"), (r"निवेश|invest karna", "invest"),
    (r"होम लोन", "home loan"), (r"लोन", "loan"), (r"कार", "car"),
    (r"(?:लूँ|लूं|\bloon\b|\blun\b)", "take"), (r"(?:हर महीने|har mahine)", "every month"),
    (r"(?:ज़्यादा|ज्यादा|zyada|jyada)", "more"),
]
HINGLISH = HINGLISH_PHRASES + [
    (r"पिछले महीने|pichh?le mahine|last mahine", "last month"), (r"इस महीने|is mahine", "this month"),
    (r"कितना (खर्च|ख़र्च)(ा)? (किया|हुआ)|kitna kharch(a)? (kiya|hua)|kitne paise (kharch|lage)", "how much did i spend"),
    (r"(खर्च|ख़र्च)(ा)? (किया|हुआ)|kharch(a)? (kiya|hua)", "spent"), (r"खर्चे?|ख़र्च|kharch[ae]?", "spending"),
    (r"खाने|खाना|khane|khana", "food"), (r"किराने|किराना|राशन|\bkirane\b|\bkirana\b|\bration\b", "groceries"), (r"किराया|kiraya", "rent"), (r"सैलरी|वेतन|तनख़्वाह|तनख्वाह|पगार|tankhwah|pagaar|salary", "salary"),
    (r"इमरजेंसी|आपात", "emergency"), (r"तैयार|taiyaa?r", "prepared"), (r"बढ़(े|ती|ता|ा)?|badh(e|ti|ta|a)?\b", "increases"),
    (r"हज़ार|हजार|hazaa?r", "thousand"), (r"लाख", "lakh"), (r"मेरा|मेरी|मेरे|\bmer[aie]\b", "my"),
    (r"\b(pe|par)\b|\sपर(?=[\s?।,]|$)", " on"), (r"\sमें(?=[\s?।,]|$)|\bmein\b", " in"), (r"हाँ|हां|\bhaan?\b|\bji\b", "yes"), (r"नहीं|\bnahi[n]?\b", "no"),
    (r"क्या|\bkya\b", ""), (r"\b(hai|hain|hoon|hu)\b|हैं|है|हूँ|हूं", ""),
]


HINGLISH += [(h, e) for h, e in zip(agent._MONTH_HI, agent._MONTH_EN)]   # "अक्टूबर" -> "October"
HINGLISH += [   # Hindi word order, once the words above are English: "घर 8000 भेजता" -> "send 8000 home"
    (r"home\s+(every month\s+)?" + _N + r"\s+send", r"send \2 home \1"), (_N + r"\s+home\s+send", r"send \1 home"),
    (r"\bwhat if main\s", "what if i "),
    (r"(\S+(?:\s+\S+){0,2})\s+in\s+should i invest", r"should i invest in \1"),   # "ELSS में निवेश करना चाहिए"
    (r"(?:my\s+)?sip\s+(for \d+ months\s+)?stop", r"stop my sip \1"),
]


def plain(text):
    for a, b in HINGLISH:
        text = re.sub(a, b, text, flags=re.I)
    return " ".join(text.split())


def route(message, profile, lines, meta, context, today):
    """The step that answers the message (see the module docstring)."""
    said = message.strip()
    if not said:
        return welcome(profile, lines, meta)
    t = plain(said)
    if (pending := context.get("pending")) and (out := handle_pending(pending, t, profile, meta, today)):
        return out
    if asks_for_product(said) or asks_for_product(t):
        return {"kind": "advice", "text": T("I can't recommend or compare specific funds, stocks, policies or other products. ",
                                            "मैं किसी फंड, शेयर, पॉलिसी या दूसरे प्रोडक्ट की सलाह या तुलना नहीं कर सकता। ")
                + GC.ESCALATION[_LANG.get()] + T(" I can show what any amount you choose to invest would do to your month and goals.",
                                                 " आप जो भी रकम निवेश करना चुनें, उसका आपके महीने और लक्ष्यों पर असर मैं दिखा सकता हूँ।")}
    if re.search(reader._UNSUPPORTED, t.lower()) and not re.search(r"\b(spent|spend|paid|pay|payments?)\b", t, re.I):
        return None   # tax, stocks, insurance...: clarify says what it can't do (a payment for one is still a statement question)
    if ups := F.extract(t):
        u = updates_for(ups)
        after = monthly_budget(apply(profile, u))
        return {"kind": "facts", "updates": u, "data": {"surplus_after": round(after["surplus"])},
                "text": T("Thanks, I've updated: ", "धन्यवाद, मैंने अपडेट किया: ")
                        + ", ".join(f"{flabel(x['field'])} {rs(x['value']) if isinstance(x['value'], (int, float)) else T(x['value'], 'कोई नहीं')}"
                                    for x in u if x["field"] != "sip.status" or x["value"] == "none")
                        + T(f". With these numbers you have about **{rs(after['surplus'])}** left over each month.",
                            f"। इन आँकड़ों से हर महीने लगभग **{rs(after['surplus'])}** बचते हैं।")}
    ledger = ledger_ask(t, context)
    whatif = reader.read(t)
    if NEW_GOAL.search(t) and not (whatif.get("question_type") == "goal_plan" and whatif["params"].get("mode") == "feasibility"):
        d = goal_draft_from(t, profile, today)
        if d["name"] and (hit := reader.match_goal(d["name"], profile["goals"])) and len(hit) == 1 and d["target_amount"] is None:
            return run_whatif("goal_plan", {"goal": hit[0], "mode": "required"}, profile, t)
        if d["name"] or d["target_amount"]:
            return goal_step(d, profile, t, today)
    if (ch := change_from(t, profile)) and not ledger:
        changes, for_months = ch
        if not any(changes.values()):
            return {"kind": "clarify", "text": T("You don't have a SIP running in your numbers, so there is nothing to pause. "
                    "If you do have one, tell me how much it is.", "आपके आँकड़ों में कोई SIP नहीं चल रही, इसलिए रोकने को कुछ नहीं है। "
                    "अगर है, तो बताइए कितनी है।")}
        if changes.get("emis", 0) > 0 and not profile["fixed"]["emi_monthly_total"]:
            return {"kind": "clarify", "text": T("I don't see a loan EMI in your numbers yet, so I can't tell what paying more would "
                    "change. What is your current monthly EMI?", "आपके आँकड़ों में अभी कोई लोन EMI नहीं है, इसलिए ज़्यादा भरने का असर "
                    "नहीं बता सकता। आपकी अभी की महीने की EMI कितनी है?"), "pending": {"type": "ask_field", "field": "fixed.emi_monthly_total"}}
        return run_whatif("monthly_change", {"changes": changes, "for_months": for_months}, profile, t)
    if re.search(r"(more expensive|bigger|new) (apartment|flat|house|place)", t, re.I) and not F.amount(t):
        now = profile["fixed"]["rent_monthly"]
        return {"kind": "clarify", "text": T("What would the new monthly rent be? ", "नया महीने का किराया कितना होगा? ")
                + (T(f"You pay {rs(now)} now.", f"अभी आप {rs(now)} देते हैं।") if now else T("Your numbers show no rent now.", "आपके आँकड़ों में अभी किराया नहीं है।")),
                "pending": {"type": "slot", "qtype": "monthly_change", "params": {"changes": None},
                            "need": ["changes"], "direction": {"rent": 1}, "absolute": "rent"}}
    named = goal_named(t)
    if whatif.get("question_type") == "goal_plan" and named and not reader.match_goal(named, profile["goals"]) \
            and whatif["params"].get("mode") != "feasibility":
        # a goal that isn't saved ("for a house down payment" with no such goal): never plan it as another goal
        return goal_step({**goal_draft_from(t, profile, today), "name": named}, profile, t, today)
    if whatif.get("question_type") and not (ledger and whatif["question_type"] == "safe_to_spend" and not re.search(r"\bsafe", t, re.I)):
        if whatif["question_type"] != "goal_plan" or not OVERVIEW.search(t) or named:
            return run_whatif(whatif["question_type"], whatif["params"], profile, t)
    if OVERVIEW.search(t) and not (ledger and ledger["what"] != "spending") and not re.search(r"\b(spent|did i)\b", t, re.I):
        return answer_overview(t, profile, meta, today, lines)
    if ledger:
        return answer_ledger(ledger, t, lines, profile, context, today)
    return None


def clarify(message, profile, lines):
    tp = reader.topic(reader.fix_spelling(message.lower()))
    if tp.get("topic") == "unsupported":
        return {"kind": "clarify", "text": T("That's outside what I can work out. I can answer questions about your own spending, income, "
                "savings and goals, and show what a change would do to your month.", "यह मेरे हिसाब के दायरे से बाहर है। मैं आपके अपने "
                "खर्च, आमदनी, बचत और लक्ष्यों के सवालों के जवाब दे सकता हूँ, और दिखा सकता हूँ कि किसी बदलाव से आपके महीने पर क्या असर होगा।"),
                "suggestions": SUGGEST["ledger"][:1] + SUGGEST["overview"][:1] + SUGGEST["whatif"][:1]}
    about = {"goal": T("a goal", "किसी लक्ष्य"), "loan": T("a loan", "लोन"), "income": T("your income", "आपकी आमदनी"),
             "sip": T("your SIP", "आपकी SIP"), "family": T("money for your family", "परिवार के लिए पैसे"),
             "spending": T("your spending", "आपके खर्च")}.get(tp.get("topic"))
    kind = {"goal": "goal", "loan": "whatif", "income": "overview", "sip": "whatif", "family": "whatif", "spending": "ledger"}.get(tp.get("topic"))
    return {"kind": "clarify",
            "text": (T(f"I think this is about {about}, but I'm not sure what you'd like me to work out. Could you say a bit more?",
                       f"मुझे लगता है यह {about} के बारे में है, पर मुझे साफ़ नहीं कि आप क्या हिसाब चाहते हैं। थोड़ा और बताएँगे?")
                     if about else T("I'm not sure what you'd like me to work out. Could you put it another way? For example:",
                                     "मुझे साफ़ नहीं कि आप क्या हिसाब चाहते हैं। क्या आप दूसरे तरीके से पूछेंगे? जैसे:")),
            "suggestions": SUGGEST[kind] if kind else SUGGEST["ledger"][:1] + SUGGEST["overview"][:1] + SUGGEST["goal"][:1]}


def welcome(profile, lines, meta):
    cov = L.coverage(lines, profile.get("period"))
    if cov:
        text = T("Hi! I've reviewed your financial information. You can ask me anything about your spending, savings, goals or "
                 "financial decisions. I'll use your uploaded statement and the information you've shared to give you answers "
                 f"relevant to your situation.\n\n_Your statement covers {span(cov['first_day'], cov['last_day'])}._",
                 "नमस्ते! मैंने आपकी वित्तीय जानकारी देख ली है। आप अपने खर्च, बचत, लक्ष्यों या पैसों से जुड़े फ़ैसलों के बारे में कुछ भी "
                 "पूछ सकते हैं। मैं आपके अपलोड किए स्टेटमेंट और आपकी बताई जानकारी से आपकी स्थिति के हिसाब से जवाब दूँगा।"
                 f"\n\n_आपका स्टेटमेंट {span(cov['first_day'], cov['last_day'])} तक का है।_")
    elif profile["income"]["salary_monthly"] or profile["spending"]["monthly_total"]:
        text = T("Hi! I have the monthly totals from your saved snapshot and your goals. Ask me about your savings, goals or a "
                 "decision you're weighing. To ask about individual transactions, upload a statement on **Get your analysis**.",
                 "नमस्ते! मेरे पास आपकी सेव की गई तस्वीर से महीने के कुल आँकड़े और आपके लक्ष्य हैं। अपनी बचत, लक्ष्यों या किसी फ़ैसले के "
                 "बारे में पूछिए। अलग-अलग लेन-देन के बारे में पूछने के लिए **अपना विश्लेषण पाएँ** पर स्टेटमेंट अपलोड करें।")
    else:
        text = T("Hi! I don't have your numbers yet. Upload a bank statement on **Get your analysis**, or just tell me your "
                 "take-home salary, rent and other regular payments, and I'll fill them in as we talk.",
                 "नमस्ते! मेरे पास अभी आपके आँकड़े नहीं हैं। **अपना विश्लेषण पाएँ** पर बैंक स्टेटमेंट अपलोड करें, या बस अपना हाथ में "
                 "आने वाला वेतन, किराया और दूसरे नियमित भुगतान बताइए, मैं बात करते-करते भर दूँगा।")
    return {"kind": "welcome", "text": text, "suggestions": [SUGGEST["ledger"][0], SUGGEST["overview"][0], SUGGEST["goal"][0]] if cov
            else [SUGGEST["overview"][0], SUGGEST["goal"][0]]}


def rephrase_with_ai(message, context):
    """When the rules can't place a message: Claude restates it as a plain question the router understands.
    Returns the restated question, or None. Claude's output is never used as data."""
    try:
        cl = agent.client(timeout=30)
        resp = agent._call(cl, [{"role": "user", "content": (
            "Restate the user's message to a personal-finance assistant as ONE short plain-English question, in the "
            "style of: 'How much did I spend on dining in October 2026?', 'Am I spending too much?', 'What if my salary "
            "increases by ₹10,000?', 'I want to buy a car in two years', 'My rent is ₹12,000'. Keep every amount and "
            "date exactly as the user gave it; never add numbers. Reply with the question only.\n\n"
            f"Previous topic: {((context or {}).get('last') or {}).get('kind', 'none')}\nMessage: {message}")}])
        out = agent._text(resp).strip().strip('"')
        return out if 0 < len(out) <= 300 and set(F.amounts(out)) <= set(F.amounts(message)) else None
    except (agent.anthropic.APIError, RuntimeError, AttributeError, TypeError):
        return None


def respond(profile, lines, meta, context, message, today=None, explain=None, translate=None):
    """One chat turn. Returns {reply, kind, updates, goal_update, engine, data, context, suggestions, check, translation}.
    Readers in order: the rules on the user's own words; then, only if they can't read them, Sarvam's translation
    (translate: text -> (english or None, status)); then Claude's rephrasing. The product-advice check runs on every text
    tried, and the Explainer and Guard always get the user's original question."""
    today = today or date.today()
    context = dict(context or {})
    _LANG.set("hi" if profile.get("language") == "hi" else "en")
    out = route(message, profile, lines, meta, context, today)
    reader_used, translation = "rules", None
    if out is None and translate and sarvam.needed(message):
        english, status = translate(message)
        translation = {"status": status, **({"text": english} if english else {})}
        if english and (out := route(english, profile, lines, meta, context, today)):
            reader_used = "sarvam"
    if out is None and (again := rephrase_with_ai(message, context)):
        out, reader_used = route(again, profile, lines, meta, {**context, "pending": None}, today), "claude"
    out = out or clarify(message, profile, lines)
    new_ctx = {"asked": list(context.get("asked") or []), "last": out.get("last") or context.get("last"),
               "pending": out.get("pending")}
    # explanation: engine results and retrieved data both go through the Explainer + Compliance Guard pipeline
    reply, check = out.get("text", ""), None
    if out.get("engine") and explain:
        ex = explain(profile, message, out["engine"])
        reply, check = (ex["answer"] or "") + out.get("after", ""), {k: ex.get(k) for k in ("source", "status", "guard", "template_check", "fallback")}
    elif out.get("engine"):
        reply = agent.template_answer(out["engine"], _LANG.get()) + out.get("after", "")
    elif out.get("data") and explain and out["kind"] in ("ledger", "overview"):
        ex = explain(profile, message, out["data"], template=reply)
        reply, check = ex["answer"] or reply, {k: ex.get(k) for k in ("source", "status", "guard", "template_check", "fallback")}
    # then, at most one follow-up question, never on top of a question already asked
    meta2 = {**meta, **{u["field"]: {"status": "confirmed"} for u in out.get("updates") or []}}
    prof2 = apply(profile, out.get("updates") or [])
    ignored = bool(context.get("pending")) and out["kind"] not in ("facts",)   # the user moved on: don't ask again now
    if not new_ctx["pending"] and not ignored and out["kind"] in ("welcome", "facts", "ledger", "overview") and \
            (nq := next_question(prof2, meta2, new_ctx)):
        q, pend = nq
        reply += "\n\n" + q
        new_ctx["pending"] = pend
        new_ctx["asked"].append(asked_key(pend))
    return {"reply": reply, "kind": out["kind"], "updates": out.get("updates") or [], "goal_update": out.get("goal_update"),
            "engine": out.get("engine"), "data": out.get("data"), "context": new_ctx, "reader": reader_used,
            "suggestions": out.get("suggestions") or [], "check": check, "translation": translation,
            "suggestions_shown": [T(q, SUGGEST_HI.get(q, q)) for q in out.get("suggestions") or []]}
