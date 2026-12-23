"""Engine result -> Explainer draft -> Compliance Guard -> answer.
reject: one rewrite with the guard's reasons, then the fixed template. escalate: template + SEBI adviser note.
The writer never checks itself; the guard never rewrites (ADR-0009).

Every answer says where it came from (`source`: ai | engine_template) and what each step did (`status`):
explainer: not_run | drafted | not_configured | error;  guard: not_run | passed | rejected | escalated | error.
A guard that could not run is an error, not a rejection. Diagnostics hold error class names only, never text
from the profile, the question or the API response."""
import anthropic

from guard import config as GC
from guard import rules
from guard.agent import review
from guard.rules import asks_for_product
from scenario.agent import NotConfigured, template_answer, unavailable

from . import agent
from . import config as C

GUARD_STATE = {"approve": "passed", "reject": "rejected", "escalate": "escalated"}


def _template(out, engine, profile, question, lang, text=None, extra=""):
    """The deterministic engine wording (or the chat's own fixed wording, text). Still checked by the guard's
    deterministic rules (numbers, language, products, advice) so a fallback is never shown unchecked."""
    base = template_answer(engine, lang) if text is None else text
    out.update(answer=base + extra, source="engine_template")
    out["template_check"] = rules.check(base, engine, profile, question, lang) if "error" not in engine else []
    return out


def explain_checked(profile, question, engine, client=None, template=None):
    """engine: an engine result, or for the chat any data dict the answer is built from (transactions summed in
    code, the monthly budget). template: the fixed wording for that data; None means the engine's own."""
    lang = profile["language"]
    out = {"answer": None, "source": "ai", "regenerated": False, "fallback": None,
           "guard": {"verdict": None, "reasons": [], "drafts": 0},
           "status": {"explainer": "not_run", "guard": "not_run"}, "diagnostics": {}}
    if "error" in engine:  # missing inputs: fixed wording, nothing to check
        out["guard"] = {"verdict": "skipped", "reasons": ["missing inputs"], "drafts": 0}
        return _template(out, engine, profile, question, lang, template)
    if asks_for_product(question):  # no draft can answer this: refer to a SEBI-registered adviser
        out.update(fallback="escalated", guard={"verdict": "escalate", "reasons": ["the question asks which product to choose"],
                                                 "drafts": 0, "checked_by": "rules"})
        out["status"]["guard"] = "escalated"
        return _template(out, engine, profile, question, lang, template, "\n\n" + GC.ESCALATION[lang])
    try:
        cl = client or agent.client()
        messages = [agent.first_message(profile, question, engine)]
        for n in range(1, C.MAX_DRAFTS + 1):
            text, content = agent.draft(messages, cl)
            out["status"]["explainer"] = "drafted"
            verdict = review(text, engine, profile, question, lang, cl)
            out["guard"] = {**verdict, "drafts": n}
            if verdict.get("unavailable"):   # the guard itself failed: fail closed, and say it was an error
                out["status"]["guard"] = "error"
                out["diagnostics"]["guard_error"] = verdict.get("error") or "unavailable"
                out["fallback"] = "guard_error"
                return _template(out, engine, profile, question, lang, template)
            out["status"]["guard"] = GUARD_STATE[verdict["verdict"]]
            if verdict["verdict"] == "approve":
                out["answer"] = text
                return out
            if verdict["verdict"] == "escalate":
                out["fallback"] = "escalated"
                return _template(out, engine, profile, question, lang, template, "\n\n" + GC.ESCALATION[lang])
            out["regenerated"] = True
            messages += [{"role": "assistant", "content": content}, {"role": "user", "content": (
                "The Compliance Guard rejected this draft: " + "; ".join(verdict["reasons"]) +
                f". Rewrite it in {lang}, copying every number exactly from the engine result.")}]
        out["fallback"] = "guard_rejected"
        return _template(out, engine, profile, question, lang, template)
    except (anthropic.APIError, RuntimeError) as e:   # includes NotConfigured (no API key on the server)
        out["fallback"] = unavailable(e)
        out["status"]["explainer"] = "not_configured" if isinstance(e, NotConfigured) else "error"
        out["diagnostics"]["explainer_error"] = "not_configured" if isinstance(e, NotConfigured) else type(e).__name__
        if not out["guard"]["verdict"]:
            out["guard"] = {"verdict": "skipped", "reasons": ["the AI was unavailable, so there was no draft to check"], "drafts": 0}
        return _template(out, engine, profile, question, lang, template)
