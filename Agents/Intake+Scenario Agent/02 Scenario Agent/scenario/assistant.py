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
import copy
import re
from datetime import date

from guard.rules import asks_for_product
from guard import config as GC
from intake import facts as F
from intake import ledger as L

from . import agent, reader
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


def rs(n):
    return ("−" if n < 0 else "") + "₹" + agent.inr(abs(n))


def mname(ym):
    return agent.month_name(ym)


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
    amt = F.amount(t)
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
                "text": ("I don't have your transactions in this tab, so I can't add them up. Your saved snapshot only "
                         "keeps monthly totals. Upload a statement on **Get your analysis** and I can answer from each "
                         "transaction.")}
    per = L.period(text, lines, today)
    if ask.get("reuse_period") and (context.get("last") or {}).get("months"):
        per = {"months": context["last"]["months"], "label": context["last"]["label"]}
    cov = L.coverage(lines)
    if "unavailable" in per:
        data = {"kind": "ledger", "unavailable": per["label"], "covered": per["covered"]}
        return {"kind": "ledger", "data": data, "last": {"kind": "ledger", **ask},
                "text": (f"I don't have any transactions for {per['label']}. Your statement covers "
                         f"{per['covered']}. Upload that month's statement, or ask about the months I have.")}
    months, lab = per["months"], per["label"]
    names = lambda cs: ", ".join(dict.fromkeys(agent_label(c) for c in cs))
    if ask["what"] == "income":
        inc = L.income(lines, months)
        data = {"kind": "ledger", "period": lab, "income": inc}
        text_ = [f"**Income, {lab}: {rs(inc['total'])}**"]
        text_ += [f"- {agent_label(c)}: {rs(v)}" for c, v in inc["by_category"].items()]
        if inc["refunds"]:
            text_.append(f"- Not counted as income: refunds and reversals of {rs(inc['refunds'])}")
        if inc["transfers_in"]:
            text_.append(f"- Not counted: {rs(inc['transfers_in'])} moved in from your own accounts or loans")
        if inc["unclear"]:
            text_.append(f"- {rs(inc['unclear'])} of this had no clear label; check it on Get your analysis")
    elif ask["what"] == "recurring":
        r = L.recurring(lines)
        data = {"kind": "ledger", "period": f"{L.nice(cov['first_day'])} to {L.nice(cov['last_day'])}", "recurring": r}
        if r["confirmed_by_repeats"]:
            text_ = [f"**Payments that repeat every month** (seen in {r['months_of_data']} months of data):"]
            text_ += [f"- {x['payee']} ({agent_label(x['category'])}): about {rs(x['monthly'])} a month"
                      for x in r["confirmed_by_repeats"][:10]]
            text_.append(f"Together: {rs(sum(x['monthly'] for x in r['confirmed_by_repeats']))} a month.")
            data["recurring_total"] = round(sum(x["monthly"] for x in r["confirmed_by_repeats"]), 2)
        else:
            text_ = ["Your statement covers one month, so I can't see anything repeat yet. These look like regular payments:"]
            text_ += [f"- {x['payee']} ({agent_label(x['category'])}): {rs(x['amount'])}" for x in r["likely_single_month"][:10]]
            if not r["likely_single_month"]:
                text_ = ["I can't see any regular payments in this statement."]
            text_.append("Upload another month and I can confirm which ones repeat.")
    else:
        s = L.spending(lines, months, ask["cats"] or None, ask.get("weekends"), ask.get("term"))
        data = {"kind": "ledger", "period": lab, "spending": s, "categories": ask["cats"]}
        what = (f"on {names(ask['cats'])}" if ask["cats"] else f"at {ask['term']}" if ask.get("term") else "in total")
        when = " on weekends" if ask.get("weekends") else ""
        if not s["count"]:
            text_ = [f"I found no spending {what}{when} in {lab}."]
        elif ask["what"] == "biggest":
            top = list(s["by_category"].items())
            text_ = [f"**Where your money went, {lab}** (spending {rs(s['total'])}):"]
            text_ += [f"- {agent_label(c)}: {rs(v)} ({round(100 * v / s['total'])}%)" for c, v in top[:6]]
            text_.append("Largest single payments: " + "; ".join(
                f"{x['description']} {rs(x['amount'])} ({L.nice(x['date'])})" for x in s["largest"][:3]))
            data["shares_pct"] = {c: round(100 * v / s["total"]) for c, v in top[:6]}
        else:
            text_ = [f"**You spent {rs(s['total'])} {what}{when} in {lab}** ({s['count']} payments)."]
            if len(s["by_category"]) > 1:
                text_ += [f"- {agent_label(c)}: {rs(v)}" for c, v in s["by_category"].items()]
            text_.append("Largest: " + "; ".join(f"{x['description']} {rs(x['amount'])} ({L.nice(x['date'])})" for x in s["largest"][:3]))
        if s["unclassified"]["count"]:
            text_.append(f"{s['unclassified']['count']} payments ({rs(s['unclassified']['total'])}) had no clear "
                         "category, so they are counted as Other. Tell me what they were, or fix them on Get your analysis.")
        nc = s["not_counted"]
        left = [f"own-account transfers {rs(nc['transfers'])}"] * bool(nc["transfers"]) + \
               [f"SIP and investments {rs(nc['saving'])}"] * bool(nc["saving"]) + \
               [f"one-off items you marked {rs(nc['one_off'])}"] * bool(nc["one_off"])
        if left and not ask["cats"]:
            text_.append("Not counted as spending: " + ", ".join(left) + ".")
    if per.get("partial_month"):
        text_.append(f"Note: your statement covers only part of {lab}.")
    elif per.get("whole_statement"):
        text_.append(f"_Period: {lab}, the whole statement._")
    return {"kind": "ledger", "data": data, "text": "\n".join(text_),
            "last": {"kind": "ledger", "what": ask["what"], "cats": ask["cats"], "months": months, "label": lab}}


def agent_label(cat):
    return L.C.LABELS.get(cat, cat)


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
    unsure = [F.FIELDS[f] for f in ("income.salary_monthly", "fixed.rent_monthly", "spending.monthly_total")
              if (meta.get(f) or {}).get("status") not in OK]
    t = text.lower()
    if not b["income"]:
        return {"kind": "overview", "data": data, "text": "I don't know your take-home pay yet, so I can't tell how your month adds up. "
                "What is your monthly take-home salary?", "pending": {"type": "ask_field", "field": "income.salary_monthly"}}
    named = ", ".join(f"{n} {rs(b[k])}" for k, n in (("rent", "rent"), ("emis", "loan EMIs"), ("family", "money sent home"),
                                                         ("credit_card_bill", "card bill")) if round(b[k]))
    out = [f"**Your month:** {rs(b['income'])} comes in. " + (f"Fixed payments ({named}) take {rs(fixed)}, "
           if fixed else "There are no fixed payments like rent or EMIs in your numbers; ") + f"day-to-day spending is about {rs(b['spending'])}" + (f" and your SIP {rs(b['sip'])}" if b["sip"] else "") +
           f". That leaves **{rs(b['surplus'])} a month**" + (f", {rate}% of what comes in." if rate is not None else ".")]
    if "emergency" in t or "prepared" in t:
        out.append(f"**Emergency fund:** {rs(ef['current'])} set aside covers {ef['cover_months']} months of your costs; "
                   f"6 months would be {rs(ef['target'])}." + (" (I counted your whole bank balance as emergency savings; "
                                                               "tell me if part of it is set aside for something else.)" if ef["current_source"] != "user" else ""))
        if ef["current"] < ef["target"] and b["surplus"] > 0:
            gap = ef["target"] - ef["current"]
            out.append(f"At {rs(b['surplus'])} a month it would take about {-(-gap // b['surplus']):.0f} months to close the "
                       f"{rs(gap)} gap.")
            data["ef_gap"], data["ef_months_to_close"] = round(gap), -(-gap // b["surplus"])
    else:
        if b["surplus"] < 0:
            out.append("You are spending more than comes in each month, so savings or credit are covering the gap.")
        elif rate is not None and rate < 10:
            out.append("That is a thin margin: one unexpected bill would use up the month's savings.")
        if x["required_monthly_saving"]:
            out.append(f"Your goals need about {rs(x['required_monthly_saving'])} a month to stay on time, so you can "
                       f"spend about **{rs(x['safe_to_spend'])}** a month day to day and still reach them"
                       + (f"; you now spend {rs(x['current_spending'])}." if x["current_spending"] else "."))
        late = [g["goal"] for g in r["baseline"]["goals"] if g["status"] != "on_track"]
        if late:
            out.append("At this pace these goals are not on time: " + ", ".join(late) + ".")
        cov = L.coverage(lines)   # the latest month of transactions, else the snapshot's monthly averages
        cats = (L.spending(lines, cov["months"][-1:])["by_category"] if cov else profile["spending"].get("by_category") or {})
        big = sorted(((k, v) for k, v in cats.items() if v and k not in L.FIXED), key=lambda kv: -kv[1])[:3]
        if big and ("too much" in t or "cut" in t or "save more" in t or "increase" in t):
            out.append(("Your largest day-to-day categories" + (f" in {L.label(cov['months'][-1])}" if cov else " each month") + ": ")
                       + ", ".join(f"{agent_label(k)} {rs(v)}" for k, v in big) +
                       ". These are where a change would show up fastest.")
            data["top_spending"] = dict(big)
    if unsure:
        out.append(f"_Based on figures you haven't confirmed yet: {', '.join(unsure)}._")
    return {"kind": "overview", "data": data, "text": "\n\n".join(out)}


MISSING_Q = {"amount": "How much, in rupees?", "hike_pct": "By what percentage would your pay change?",
             "city": "Which city would you move to?", "saved": "How much have you already saved for it? Say 0 if nothing yet.",
             "deadline": "By when? A month and year is enough.", "target_amount": "Roughly how much will it cost?",
             "contribution": "How much do you put towards it each month now?", "extra_contribution": "How much more each month?",
             "missed_months": "How many months would you miss?", "changes": "By how much, in rupees?"}


def run_whatif(qtype, params, profile, message):
    if qtype == "goal_plan":
        params, info = resolve_goal(profile, message, params)
        if info.get("choose_goal") and not params.get("goal"):
            return {"kind": "clarify", "text": "Which goal do you mean: " + " or ".join(info["choose_goal"]) + "?",
                    "pending": {"type": "slot", "qtype": qtype, "params": params, "need": ["goal"], "choices": info["choose_goal"]}}
    engine = run_scenario(profile, qtype, **{k: v for k, v in params.items() if v is not None})
    if "error" in engine:
        need = [m for m in engine.get("missing", []) if m in MISSING_Q] or engine.get("missing", [])
        if need == ["city_cost_data"]:
            return {"kind": "clarify", "text": "I don't have living-cost data for that city. I know: " + ", ".join(engine["known_cities"]) + "."}
        q = {("family_increase", "amount"): "How much more would you send home each month?",
             ("home_loan", "amount"): "How big a loan, in rupees?",
             ("restart_sip", "amount"): "How much a month would the SIP be?"}.get((qtype, need[0])) or \
            MISSING_Q.get(need[0], f"I need {need[0]} to work this out.")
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


GOAL_Q = {"name": "What is the goal for? (for example a car, a trip, a wedding)",
          "target_amount": "What is your approximate budget for it?",
          "target_date": "By when would you like to have it? A month and year is enough.",
          "saved_amount": "Do you already have savings set aside for it? Say 0 if not."}


def goal_step(draft, profile, message, today):
    """Asks for the next missing piece, or works the goal out and offers to save it."""
    need = [k for k in ("name", "target_amount", "target_date", "saved_amount") if draft.get(k) is None]
    if need:
        return {"kind": "goal", "text": GOAL_Q[need[0]], "pending": {"type": "goal_draft", "goal": draft, "need": need}}
    if _mi(draft["target_date"]) <= _mi(profile["period"]["end"]):
        draft["target_date"] = None
        return {"kind": "goal", "text": "That date has already passed for planning. " + GOAL_Q["target_date"],
                "pending": {"type": "goal_draft", "goal": draft, "need": ["target_date"]}}
    existing = reader.match_goal(draft["name"], profile["goals"])
    engine = run_scenario(profile, "goal_plan", target_amount=draft["target_amount"], deadline=draft["target_date"],
                          saved=draft["saved_amount"])
    if "error" in engine:
        return {"kind": "clarify", "text": MISSING_Q.get(engine["missing"][0], "I need a little more to work this out.")}
    g = {"name": draft["name"], "target_amount": draft["target_amount"], "target_date": draft["target_date"],
         "saved_amount": draft["saved_amount"]}
    plan = engine["extra"]["goal_plan"]   # a goal that isn't saved yet: named, and not a change to a saved goal
    plan.update(goal=g["name"], hypothetical=False, proposed=[], new_goal=True)
    ask = (f"\n\nYou already have a goal called **{existing[0]}**, so I haven't added a new one. Ask me to change it if "
           "these numbers should replace it." if len(existing) == 1 else
           f"\n\nShall I add **{g['name']}** to your goals: {rs(g['target_amount'])} by {mname(g['target_date'])}, with "
           f"{rs(g['saved_amount'])} already saved? (yes / no)")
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
            return ((f"I can see regular income in your statement. Is {rs(v)} your monthly take-home salary? (yes / no)",
                     {"type": "confirm_field", "field": f, "value": v}) if v else
                    ("What is your monthly take-home salary?", {"type": "ask_field", "field": f}))
        if f == "sip.status":
            s = profile["sip"]
            return ((f"I can see a SIP of {rs(s['monthly'])} a month. Is it still running? (yes / no)",
                     {"type": "confirm_sip", "value": s["monthly"]}) if s["status"] == "active" and s["monthly"] else
                    ("Are you currently investing through a SIP? If yes, how much each month?", {"type": "ask_sip"}))
        if f == "balances.closing":
            return ("Roughly how much is in your bank account today? Your statement's closing balance is "
                    f"{rs(profile['balances']['closing'])}, which may be out of date.", {"type": "ask_field", "field": f})
    if not profile["goals"] and "goals" not in asked:
        return ("What are you saving for? For example a car, a trip or a down payment, with a rough amount and date.",
                {"type": "goal_draft", "goal": {"name": None, "target_amount": None, "target_date": None, "saved_amount": None},
                 "need": ["name"], "soft": True})
    return None


def asked_key(pending):
    return pending.get("field") or {"confirm_sip": "sip.status", "ask_sip": "sip.status"}.get(pending["type"]) or "goals"


def updates_for(items, source="conversation"):
    return [{"field": u["field"], "value": u["value"], "label": F.FIELDS[u["field"]], "source": source,
             "status": "confirmed"} for u in items]


def apply(profile, updates):
    p = copy.deepcopy(profile)
    for u in updates:
        _set(p, u["field"], u["value"])
    return p


def handle_pending(pending, message, profile, meta, today):
    """A reply to the assistant's own question. None: the message is something else; route it normally."""
    yn = F.yes_no(message)
    kind = pending["type"]
    if kind in ("confirm_field", "ask_field", "confirm_sip", "ask_sip") and (F.HYPOTHETICAL.search(message) or F.QUESTION.search(message)):
        return None   # "What if my salary goes up by 10k?" is a new question, never the answer to "is this your salary?"
    if kind == "confirm_field":
        if yn == "yes":   # the statement's figure, confirmed: its source stays the statement, never "you told me"
            u = updates_for([{"field": pending["field"], "value": pending["value"]}], source="statement")
            return {"kind": "facts", "updates": u, "text": f"Thanks, I've marked {u[0]['label'].lower()} {rs(pending['value'])} as confirmed."}
        v = F.amount(message)
        if v is not None:
            u = updates_for([{"field": pending["field"], "value": v}])
            return {"kind": "facts", "updates": u, "text": f"Got it: {u[0]['label'].lower()} is {rs(v)}. I've updated your numbers."}
        if yn == "no":
            return {"kind": "facts", "text": f"What is your {F.FIELDS[pending['field']].lower()} then?",
                    "pending": {"type": "ask_field", "field": pending["field"]}}
        return None
    if kind == "ask_field":
        said = F.extract(message)
        if said and all(x["field"] != pending["field"] for x in said):
            return None   # "I pay 15k rent" while I asked for the balance: a different fact, not the answer
        v = F.amount(message)
        if v is None:
            return None if yn is None else {"kind": "facts", "text": "Okay, I'll leave it as it is for now."}
        u = updates_for([{"field": pending["field"], "value": v}])
        return {"kind": "facts", "updates": u, "text": f"Got it: {u[0]['label'].lower()} is {rs(v)}. I've updated your numbers."}
    if kind in ("confirm_sip", "ask_sip"):
        said = F.extract(message)
        if said and all(not x["field"].startswith("sip.") for x in said):
            return None   # "my take-home is 80k" while I asked about the SIP: a different fact, not a SIP amount
        v = F.amount(message)
        if yn == "no" or re.search(r"\b(no sip|don'?t have|stopped|not investing)\b", message.lower()):
            u = updates_for([{"field": "sip.status", "value": "none"}, {"field": "sip.monthly", "value": 0}])
            return {"kind": "facts", "updates": u, "text": "Noted: no SIP running. I've set your SIP to none."}
        if v is not None:
            u = updates_for([{"field": "sip.status", "value": "active"}, {"field": "sip.monthly", "value": v}])
            return {"kind": "facts", "updates": u, "text": f"Noted: a SIP of {rs(v)} a month. I've updated your savings."}
        if yn == "yes":
            if kind == "confirm_sip":
                u = updates_for([{"field": "sip.status", "value": "active"}, {"field": "sip.monthly", "value": pending["value"]}], source="statement")
                return {"kind": "facts", "updates": u, "text": f"Thanks, your SIP of {rs(pending['value'])} is confirmed."}
            return {"kind": "facts", "text": "How much do you invest through it each month?", "pending": {"type": "ask_sip"}}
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
                    "text": f"Done: **{g['name']}** ({rs(g['target_amount'])} by {mname(g['target_date'])}, "
                            f"{rs(g['saved_amount'])} saved) is now in your goals. Every answer from now on takes it into account."}
        if yn == "no":
            return {"kind": "goal", "text": "Okay, I haven't added it. Tell me what to change, or ask something else.",
                    "pending": {"type": "goal_draft", "goal": {**pending["goal"], "target_amount": None}, "need": ["target_amount"]}}
        return None
    return None


def route(message, profile, lines, meta, context, today):
    """The step that answers the message (see the module docstring)."""
    t = message.strip()
    if not t:
        return welcome(profile, lines, meta)
    if (pending := context.get("pending")) and (out := handle_pending(pending, t, profile, meta, today)):
        return out
    if asks_for_product(t):
        return {"kind": "advice", "text": "I can't recommend or compare specific funds, stocks, policies or other products. "
                + GC.ESCALATION["en"] + " I can show what any amount you choose to invest would do to your month and goals."}
    if re.search(reader._UNSUPPORTED, t.lower()) and not re.search(r"\b(spent|spend|paid|pay|payments?)\b", t, re.I):
        return None   # tax, stocks, insurance...: clarify says what it can't do (a payment for one is still a statement question)
    if ups := F.extract(t):
        u = updates_for(ups)
        after = monthly_budget(apply(profile, u))
        return {"kind": "facts", "updates": u, "data": {"surplus_after": round(after["surplus"])},
                "text": "Thanks, I've updated: " + ", ".join(f"{x['label'].lower()} {rs(x['value']) if isinstance(x['value'], (int, float)) else x['value']}"
                                                            for x in u if x["field"] != "sip.status" or x["value"] == "none")
                        + f". With these numbers you have about **{rs(after['surplus'])}** left over each month."}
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
            return {"kind": "clarify", "text": "You don't have a SIP running in your numbers, so there is nothing to pause. "
                    "If you do have one, tell me how much it is."}
        if changes.get("emis", 0) > 0 and not profile["fixed"]["emi_monthly_total"]:
            return {"kind": "clarify", "text": "I don't see a loan EMI in your numbers yet, so I can't tell what paying more would "
                    "change. What is your current monthly EMI?", "pending": {"type": "ask_field", "field": "fixed.emi_monthly_total"}}
        return run_whatif("monthly_change", {"changes": changes, "for_months": for_months}, profile, t)
    if re.search(r"(more expensive|bigger|new) (apartment|flat|house|place)", t, re.I) and not F.amount(t):
        now = profile["fixed"]["rent_monthly"]
        return {"kind": "clarify", "text": "What would the new monthly rent be? " + (f"You pay {rs(now)} now." if now else "Your numbers show no rent now."),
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
        return {"kind": "clarify", "text": ("That's outside what I can work out. I can answer questions about your own spending, income, "
                "savings and goals, and show what a change would do to your month.") ,
                "suggestions": SUGGEST["ledger"][:1] + SUGGEST["overview"][:1] + SUGGEST["whatif"][:1]}
    about = {"goal": "a goal", "loan": "a loan", "income": "your income", "sip": "your SIP", "family": "money for your family",
             "spending": "your spending"}.get(tp.get("topic"))
    kind = {"goal": "goal", "loan": "whatif", "income": "overview", "sip": "whatif", "family": "whatif", "spending": "ledger"}.get(tp.get("topic"))
    return {"kind": "clarify",
            "text": (f"I think this is about {about}, but I'm not sure what you'd like me to work out. Could you say a bit more?"
                     if about else "I'm not sure what you'd like me to work out. Could you put it another way? For example:"),
            "suggestions": SUGGEST[kind] if kind else SUGGEST["ledger"][:1] + SUGGEST["overview"][:1] + SUGGEST["goal"][:1]}


def welcome(profile, lines, meta):
    cov = L.coverage(lines)
    if cov:
        text = ("Hi! I've reviewed your financial information. You can ask me anything about your spending, savings, goals or "
                "financial decisions. I'll use your uploaded statement and the information you've shared to give you answers "
                f"relevant to your situation.\n\n_Your statement covers {L.nice(cov['first_day'])} to {L.nice(cov['last_day'])}._")
    elif profile["income"]["salary_monthly"] or profile["spending"]["monthly_total"]:
        text = ("Hi! I have the monthly totals from your saved snapshot and your goals. Ask me about your savings, goals or a "
                "decision you're weighing. To ask about individual transactions, upload a statement on **Get your analysis**.")
    else:
        text = ("Hi! I don't have your numbers yet. Upload a bank statement on **Get your analysis**, or just tell me your "
                "take-home salary, rent and other regular payments, and I'll fill them in as we talk.")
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


def respond(profile, lines, meta, context, message, today=None, explain=None):
    """One chat turn. Returns {reply, kind, updates, goal_update, engine, data, context, suggestions, check}."""
    today = today or date.today()
    context = dict(context or {})
    out = route(message, profile, lines, meta, context, today)
    reader_used = "rules"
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
        reply = agent.template_answer(out["engine"], "en") + out.get("after", "")
    elif out.get("data") and explain and out["kind"] in ("ledger", "overview"):
        ex = explain({**profile, "language": "en"}, message, out["data"], template=reply)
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
            "suggestions": out.get("suggestions") or [], "check": check}
