"""v0.3 in direct mode: dates against the chain's clock, who may ask for a review, service checks before any model,
an addendum that may not overturn round 1. Every note here is made up."""
import json

from tests.common import BARI_ID, LUNG_ID, bari_answer, bari_case, lung_answer, lung_case
from tests.test_contract import G, at, call, env, open_case, say, setup_plan  # noqa: F401  (env is a fixture)


def test_visit_date_must_be_recent_and_not_in_the_future(env):
    setup_plan(env)
    for d in ("2017-06-01", "2025-12-15", "2026-12-17", "2099-01-01"):
        with env.vm.expect_revert("visit_date"):
            open_case(env, raw=bari_case(visit_date=d))
    open_case(env, raw=bari_case(visit_date="2025-12-17"))
    open_case(env, raw=bari_case(visit_date="2026-12-16"))


def test_only_provider_or_plan_asks_for_review(env):
    setup_plan(env)
    r = open_case(env)
    say(env, bari_answer())
    with env.vm.expect_revert("only the provider or the plan"):
        call(env, "review", r["case_id"], who="rev")
    out = call(env, "review", r["case_id"], who="plan")
    assert out["verdict"] == "COVERED"


def test_service_not_in_policy_is_decided_without_a_model(env):
    setup_plan(env)
    r = open_case(env, raw=bari_case(service="GASTRIC_BALLOON"))
    env.vm.clear_mocks()   # no model answer exists: none may be asked
    out = call(env, "review", r["case_id"], who="doc")
    assert (out["verdict"], out["reasons"], out["state"]) == ("NOT_COVERED", ["SERVICE"], "RELEASED")


def test_addendum_date_and_no_overturn(env):
    setup_plan(env)
    note = lung_case()["note"].replace("quit in 2014", "quit some years ago")
    r = call(env, "open_case", "demo-plan", LUNG_ID, str(2 * G), json.dumps(lung_case(note)), who="doc")
    say(env, lung_answer(C6={"status": "NOT_DOCUMENTED", "quote": ""}))
    out = call(env, "review", r["case_id"], who="doc")
    assert (out["verdict"], out["reasons"]) == ("MISSING_INFO", ["C6"])
    at(env, 30)
    for d in ("2020-01-01", "2026-12-31", "2026-13-01"):
        with env.vm.expect_revert("addendum_date"):
            call(env, "add_addendum", r["case_id"], "Correction: current smoker, 1 pack a day.", d, who="doc")
    with env.vm.expect_revert("addendum"):
        call(env, "add_addendum", r["case_id"], "Correction: current smoker⁣, 1 pack a day.", "2026-12-16", who="doc")
    call(env, "add_addendum", r["case_id"], "Correction: current smoker, 1 pack a day.", "2026-12-16", who="doc")
    say(env, lung_answer(C5={"status": "MET", "quote": "Correction: current smoker"}, C6={"status": "NOT_DOCUMENTED", "quote": ""}))
    out = call(env, "review", r["case_id"], who="doc")
    assert out["verdict"] == "MISSING_INFO" and out["state"] == "NEEDS_HUMAN"
    c5 = [i for i in env.c.get_case(r["case_id"])["results"][-1]["items"] if i["id"] == "C5"][0]
    assert c5["code"] == "A_CONFLICT"


def test_withdrawals_are_logged(env):
    setup_plan(env)
    call(env, "withdraw_pool", "demo-plan", str(G))
    call(env, "withdraw", who="plan")
    kinds = [e["kind"] for e in env.c.get_events(0, 100)]
    assert "WITHDRAW_POOL" in kinds and "WITHDRAW" in kinds
