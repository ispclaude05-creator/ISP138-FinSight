"""Engine result -> Explainer draft -> Compliance Guard -> answer.
reject: one rewrite with the guard's reasons, then the fixed template. escalate: template + SEBI adviser note.
The writer never checks itself; the guard never rewrites (ADR-0009)."""
import anthropic

from guard import config as GC
from guard.agent import review
from guard.rules import asks_for_product
from scenario.agent import template_answer

from . import agent
from . import config as C


def explain_checked(profile, question, engine, client=None):
    lang = profile["language"]
    out = {"answer": None, "regenerated": False, "fallback": None, "guard": {"verdict": None, "reasons": [], "drafts": 0}}
    if "error" in engine:  # missing inputs: fixed wording, nothing to check
        out.update(answer=template_answer(engine, lang), guard={"verdict": "skipped", "reasons": ["missing inputs"], "drafts": 0})
        return out
    if asks_for_product(question):  # no draft can answer this: refer to a SEBI-registered adviser
        out.update(answer=template_answer(engine, lang) + "\n\n" + GC.ESCALATION[lang], fallback="escalated",
                   guard={"verdict": "escalate", "reasons": ["the question asks which product to choose"], "drafts": 0, "checked_by": "rules"})
        return out
    try:
        cl = client or agent.client()
        messages = [agent.first_message(profile, question, engine)]
        for n in range(1, C.MAX_DRAFTS + 1):
            text, content = agent.draft(messages, cl)
            verdict = review(text, engine, profile, question, lang, cl)
            out["guard"] = {**verdict, "drafts": n}
            if verdict["verdict"] == "approve":
                out["answer"] = text
                return out
            if verdict["verdict"] == "escalate":
                out.update(answer=template_answer(engine, lang) + "\n\n" + GC.ESCALATION[lang], fallback="escalated")
                return out
            if verdict.get("unavailable"):
                break
            out["regenerated"] = True
            messages += [{"role": "assistant", "content": content}, {"role": "user", "content": (
                "The Compliance Guard rejected this draft: " + "; ".join(verdict["reasons"]) +
                f". Rewrite it in {lang}, copying every number exactly from the engine result.")}]
        out.update(answer=template_answer(engine, lang), fallback="guard_rejected")
    except (anthropic.APIError, RuntimeError, TypeError) as e:  # TypeError: no API key
        out.update(answer=template_answer(engine, lang), fallback=f"claude_unavailable: {type(e).__name__}")
        if not out["guard"]["verdict"]:
            out["guard"] = {"verdict": "skipped", "reasons": ["the AI was unavailable, so there was no draft to check"], "drafts": 0}
    return out
