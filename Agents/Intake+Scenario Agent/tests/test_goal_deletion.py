"""Deleted goals: the account's goal list is the source of truth, and an empty list is a real answer.
Synthetic FinBank statement only. Browser side (dashboard, refresh, log out/in, failed save): goal_deletion.test.js."""
import json
from pathlib import Path

import pytest

from explainer.pipeline import explain_checked
from intake import pipeline
from intake import web as intake_web
from scenario import web as scenario_web

PDF = Path(__file__).resolve().parents[1] / "01 Intake Agent/tests/data/finbank/S01_young_salaried.pdf"
TRAVEL = {"name": "Travel / international vacation", "target_amount": 100000, "target_date": "2027-03"}
CAR = {"name": "Car", "target_amount": 400000, "target_date": "2028-06"}


@pytest.fixture(autouse=True)
def no_ai(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)


@pytest.fixture(scope="module")
def draft():
    return pipeline.draft(PDF.read_bytes(), use_claude=False)


def snapshot(draft, **extra):
    lines = [{k: v for k, v in l.items() if k not in ("id", "claude", "why")} for l in draft["lines"]]
    for q in draft["questions"]:   # every question at its suggested answer, as on Confirm
        if q["kind"] == "category":
            for n in q.get("lines") or [q["line"]]:
                lines[n]["category"] = q.get("suggested") or q.get("default")
    status, out = intake_web.handle(json.dumps({"action": "snapshot", "header": draft["header"], "lines": lines, **extra}).encode())
    assert status == 200, out
    return out["profile"]


def run(profile, qtype="safe_to_spend", **params):
    body = {"action": "run", "profile": profile, "question": "q", "question_type": qtype, "params": params}
    status, out = scenario_web.handle(json.dumps(body).encode(), explain=explain_checked)
    assert status == 200, out
    return out


def test_an_empty_goal_list_is_kept_and_no_goal_is_invented(draft):
    assert snapshot(draft, goals=[])["goals"] == []
    # no account (no goal list sent at all): the suggested emergency fund is still offered, as before
    assert [g["name"] for g in snapshot(draft)["goals"]] == ["Emergency fund (6 months of expenses)"]


def test_the_last_goal_deleted_nothing_is_set_aside_and_the_rest_is_unchanged(draft):
    with_goal, none = snapshot(draft, goals=[TRAVEL]), snapshot(draft, goals=[])
    a, b = run(with_goal), run(none)
    ea, eb = a["engine"], b["engine"]
    # confirmed income, fixed costs, SIP, spending and balance are not touched by deleting a goal
    assert ea["breakdown"] == eb["breakdown"]
    assert {k: with_goal[k] for k in ("income", "fixed", "sip", "spending", "balances", "emergency_fund")} == \
           {k: none[k] for k in ("income", "fixed", "sip", "spending", "balances", "emergency_fund")}
    assert ea["extra"]["required_monthly_saving"] > 0 and eb["extra"]["required_monthly_saving"] == 0
    assert eb["extra"]["safe_to_spend"] == 68_500 - 17_500 - 5_000   # money in − fixed costs − SIP, no goal saving
    assert eb["baseline"]["goals"] == eb["scenario"]["goals"] == []
    assert "Travel" not in json.dumps(b)


def test_deleting_one_of_two_goals_leaves_the_other_alone(draft):
    both, left = run(snapshot(draft, goals=[TRAVEL, CAR])), run(snapshot(draft, goals=[CAR]))
    only_car = run(snapshot(draft, goals=[CAR]))
    assert [g["goal"] for g in left["engine"]["baseline"]["goals"]] == ["Car"]
    assert left["engine"]["extra"] == only_car["engine"]["extra"]
    assert left["engine"]["extra"]["required_monthly_saving"] < both["engine"]["extra"]["required_monthly_saving"]
    assert "Travel" not in json.dumps(left)


@pytest.mark.parametrize("qtype, params", [("home_loan", {"amount": 2_000_000, "start_in_months": 0}), ("pause_sip_for_ef", {}),
                                           ("job_switch", {"hike_pct": 15, "city": "bengaluru"})])
def test_what_ifs_work_with_no_goals_and_never_mention_a_deleted_one(draft, qtype, params):
    out = run(snapshot(draft, goals=[]), qtype, **params)
    assert out["engine"]["baseline"]["goals"] == [] and "Travel" not in json.dumps(out)


def test_chat_with_no_goals_does_not_bring_one_back(draft):
    p = snapshot(draft, goals=[])
    status, out = scenario_web.handle(json.dumps({"action": "chat", "profile": p, "lines": [], "message": "Am I on track?",
                                                  "meta": {}, "asked": []}).encode())
    assert status == 200, out
    assert "Travel" not in json.dumps(out) and "Emergency fund (6 months" not in json.dumps(out)


def test_more_than_eight_goals_is_still_refused(draft):
    lines = [{k: v for k, v in l.items() if k not in ("id", "claude", "why")} for l in draft["lines"]]
    body = {"action": "snapshot", "header": draft["header"], "lines": lines, "goals": [CAR] * 9}
    assert intake_web.handle(json.dumps(body).encode())[0] == 400
