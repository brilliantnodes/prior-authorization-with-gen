"""v0.8 in direct mode: plans adopt library policies, typed values, the vote, the money and the human reviewer.
Every note here is made up; none is a patient."""
import json
from datetime import datetime, timedelta, timezone

import pytest

from tests.common_v083 import BARI, BARI_ID, CONTRACT, CPAP_ID, LUNG_ID, C, answer, f, sample
from tests.conftest import to_hex

PROMPT_RE = r"(?s)You check one clinical note for a health plan"
BASE_RE = r"(?s)You review a request for prior authorization"
DEPLOY = datetime(2026, 12, 16, 12, 0, tzinfo=timezone.utc)
G = 10**18


def iso(t):
    return t.strftime("%Y-%m-%dT%H:%M:%S.000000Z")


class Hook:
    def __init__(self):
        self.sent = []

    def __call__(self, vm, req):
        if not isinstance(req, dict):
            return None
        for k in ("EmitExternalMessage", "EthSend"):
            if k in req:
                d = req[k]
                self.sent.append((d["address"].as_hex.lower(), int(d["value"])))
                return {"ok": None}
        return None


class E:
    pass


@pytest.fixture
def env(direct_vm, direct_deploy, direct_alice, direct_bob, direct_charlie, direct_owner):
    direct_vm.warp(iso(DEPLOY))
    direct_vm.sender = direct_owner
    direct_vm.value = 0
    e = E()
    e.vm, e.c = direct_vm, direct_deploy(CONTRACT)
    e.hook = Hook()
    direct_vm._gl_call_hook = e.hook
    e.acc = {"plan": direct_alice, "doc": direct_bob, "rev": direct_charlie, "owner": direct_owner}
    e.hex = {k: to_hex(v).lower() for k, v in e.acc.items()}
    e.now = DEPLOY
    return e


def at(e, minutes=0):
    e.now = e.now + timedelta(minutes=minutes)
    e.vm.warp(iso(e.now))


def call(e, fn, *args, who="plan", value=0):
    e.vm.warp(iso(e.now))
    e.vm.sender = e.acc[who]
    e.vm.value = value
    try:
        out = getattr(e.c, fn)(*args)
    finally:
        e.vm.value = 0
    t = e.c.totals()
    assert t["adds_up"] is True, t
    assert int(t["paid_out"]) == sum(v for _a, v in e.hook.sent), t
    return out


def say(e, ans):
    e.vm.clear_mocks()
    e.vm.mock_llm(PROMPT_RE, ans if isinstance(ans, str) else json.dumps(ans))


def bari_raw(**kw):
    raw = sample("dev-bari-06", **kw)
    raw["visit_date"] = "2026-12-10"
    return raw


def yes(raw, **kw):
    return answer(BARI, C.normalise_case(raw, BARI), **kw)


def setup_plan(e, pool=10 * G, policies=(BARI_ID, CPAP_ID, LUNG_ID)):
    call(e, "create_plan", "demo-plan", "Demo Health Plan", e.hex["rev"], value=pool)
    for pid in policies:
        call(e, "adopt_policy", "demo-plan", pid)
    call(e, "add_provider", "demo-plan", e.hex["doc"])


def open_case(e, raw=None, policy=BARI_ID, amount=2 * G):
    return call(e, "open_case", "demo-plan", policy, str(amount), json.dumps(raw or bari_raw()), who="doc")


def test_plan_adopts_library_policies_only(env):
    setup_plan(env)
    p = env.c.get_plan("demo-plan")
    assert p["policies"] == [BARI_ID, CPAP_ID, LUNG_ID] and p["providers"] == [env.hex["doc"]]
    with env.vm.expect_revert("already adopted"):
        call(env, "adopt_policy", "demo-plan", BARI_ID)
    with env.vm.expect_revert("policy: one of"):
        call(env, "adopt_policy", "demo-plan", "NCD-100.1-v2")
    with env.vm.expect_revert("only the plan"):
        call(env, "adopt_policy", "demo-plan", BARI_ID, who="doc")
    lib = env.c.get_library()
    assert sorted(lib) == sorted(C.LIBRARY) and all(len(v["text_sha256"]) == 64 for v in lib.values())


def test_case_needs_an_adopted_policy(env):
    setup_plan(env, policies=(CPAP_ID,))
    with env.vm.expect_revert("not adopted"):
        open_case(env)


def test_open_refuses_a_typed_value_the_note_does_not_hold(env):
    setup_plan(env)
    with env.vm.expect_revert("followed by its unit"):
        open_case(env, bari_raw(fields={"weight": f("42.8", "kg", "BMI 42.8 kg/m2")}))


def test_covered_pays_and_withdraw_sends(env):
    setup_plan(env)
    r = open_case(env)
    say(env, yes(bari_raw()))
    out = call(env, "review", r["case_id"], who="doc")
    assert (out["verdict"], out["state"]) == ("COVERED", "PAID")
    assert env.vm.run_validator() is True
    case = env.c.get_case(r["case_id"])
    c1 = next(i for i in case["results"][0]["items"] if i["id"] == "C1")
    assert c1["value"] == "42.792" and case["results"][0]["values"]["weight"] == {"value": "116.5", "unit": "kg", "code": ""}
    call(env, "withdraw", who="doc")
    assert env.hook.sent == [(env.hex["doc"], 2 * G)]


def test_wrong_payment_of_19_december_goes_to_a_person_now(env):
    setup_plan(env)
    raw = bari_raw(swaps=[("Height 165 cm, weight 116.5 kg, BMI 42.8 kg/m2.", "Height 170 cm, weight 80 kg. BMI 42.8 kg/m2.")],
                   fields={"height": f("170", "cm", "Height 170 cm"), "weight": f("80", "kg", "weight 80 kg")})
    r = open_case(env, raw)
    say(env, yes(raw))
    out = call(env, "review", r["case_id"], who="doc")
    # v0.8.3: the note's own "BMI 42.8" contradicts the typed figures (27.7): no payment, a person decides
    assert (out["verdict"], out["reasons"], out["state"]) == ("MISSING_INFO", ["C1"], "NEEDS_HUMAN")
    p = env.c.get_plan("demo-plan")
    assert p["pool"] == str(10 * G) and p["held"] == str(2 * G)   # still held until the person decides


def test_validator_refuses_when_its_own_answers_differ(env):
    setup_plan(env)
    r = open_case(env)
    say(env, yes(bari_raw()))
    call(env, "review", r["case_id"], who="doc")
    say(env, yes(bari_raw(), values={"weight": "UNCLEAR"}))
    assert env.vm.run_validator() is False


def test_validator_agrees_with_the_same_missing_info_record(env):
    setup_plan(env)
    r = open_case(env)
    say(env, yes(bari_raw(), values={"weight": "NO"}))
    out = call(env, "review", r["case_id"], who="doc")
    assert out["verdict"] == "MISSING_INFO"
    say(env, yes(bari_raw(), values={"weight": "NO"}))
    assert env.vm.run_validator() is True


def test_missing_value_then_addendum_with_the_value_then_covered(env):
    setup_plan(env)
    raw = bari_raw(drop=("height",))
    r = open_case(env, raw)
    say(env, yes(raw))
    out = call(env, "review", r["case_id"], who="doc")
    assert (out["verdict"], out["reasons"], out["state"]) == ("MISSING_INFO", ["C1"], "AWAITING_INFO")
    at(env, 60)
    with env.vm.expect_revert("cannot be changed"):
        call(env, "add_addendum", r["case_id"], "Weight re-checked today on the clinic scale.", "2026-12-16",
             json.dumps({"weight": f("116.5", "kg", "weight 116.5 kg")}), who="doc")
    call(env, "add_addendum", r["case_id"], "Height measured today with a stadiometer: 165 cm.", "2026-12-16",
         json.dumps({"height": f("165", "cm", "stadiometer: 165 cm")}), who="doc")
    case = env.c.get_case(r["case_id"])
    full = dict(case["case"])
    say(env, answer(BARI, full))
    out = call(env, "review", r["case_id"], who="doc")
    assert (out["verdict"], out["state"]) == ("COVERED", "PAID")
    assert env.vm.run_validator() is True


def test_round_two_cannot_overturn_round_one(env):
    setup_plan(env)
    raw = bari_raw(drop=("height",))
    r = open_case(env, raw)
    say(env, yes(raw))
    call(env, "review", r["case_id"], who="doc")
    call(env, "add_addendum", r["case_id"], "Height measured today with a stadiometer: 165 cm.", "2026-12-16",
         json.dumps({"height": f("165", "cm", "stadiometer: 165 cm")}), who="doc")
    full = env.c.get_case(r["case_id"])["case"]
    say(env, answer(BARI, full, facts={"C3": {"answer": "NO", "quote": "regained the weight"}}))
    out = call(env, "review", r["case_id"], who="doc")
    assert (out["verdict"], out["reasons"], out["state"]) == ("MISSING_INFO", ["C3"], "NEEDS_HUMAN")


def test_conflict_in_the_note_goes_straight_to_a_person(env):
    setup_plan(env)
    raw = bari_raw(swaps=[("weight 116.5 kg,", "weight 116.5 kg (120 kg at program entry),")])
    r = open_case(env, raw)
    say(env, yes(raw))
    out = call(env, "review", r["case_id"], who="doc")
    assert (out["verdict"], out["state"]) == ("MISSING_INFO", "NEEDS_HUMAN")
    with env.vm.expect_revert("only the plan's human reviewer"):
        call(env, "human_decide", r["case_id"], True, "a" * 64, who="doc")
    out = call(env, "human_decide", r["case_id"], False, "b" * 64, who="rev")
    assert out["state"] == "HUMAN_NOT_COVERED"
    assert env.c.get_plan("demo-plan")["held"] == "0"


def test_review_window_escalation_and_who_may_review(env):
    setup_plan(env)
    r = open_case(env)
    with env.vm.expect_revert("only the provider or the plan"):
        call(env, "review", r["case_id"], who="rev")
    with env.vm.expect_revert("only a case OPEN"):
        call(env, "escalate", r["case_id"], who="rev")
    at(env, 15)
    with env.vm.expect_revert("window"):
        call(env, "review", r["case_id"], who="doc")
    assert call(env, "escalate", r["case_id"], who="rev")["state"] == "NEEDS_HUMAN"
    assert call(env, "human_decide", r["case_id"], True, "c" * 64, who="rev")["state"] == "HUMAN_COVERED"
    assert env.c.get_credit(env.hex["doc"]) == str(2 * G)


def test_service_not_in_policy_is_not_covered_without_a_model(env):
    setup_plan(env)
    raw = bari_raw()
    raw["service"] = "GASTRIC_BALLOON"
    r = open_case(env, raw)
    env.vm.clear_mocks()
    out = call(env, "review", r["case_id"], who="doc")
    assert (out["verdict"], out["reasons"], out["state"]) == ("NOT_COVERED", ["SERVICE"], "RELEASED")


def test_malformed_model_answer_goes_to_a_person(env):
    setup_plan(env)
    r = open_case(env)
    say(env, "I think the patient qualifies.")
    out = call(env, "review", r["case_id"], who="doc")
    assert (out["verdict"], out["state"]) == ("CANNOT_JUDGE", "NEEDS_HUMAN")


def test_denial_check_and_baseline(env):
    setup_plan(env)
    raw = bari_raw()
    raw["denial"] = {"criteria": ["C3"], "text": "no documented prior weight loss attempt"}
    r = open_case(env, raw)
    say(env, yes(bari_raw()))
    assert call(env, "review", r["case_id"], who="doc")["denial_check"] == "DENIAL_NOT_SUPPORTED"
    env.vm.mock_llm(BASE_RE, json.dumps({"verdict": "COVERED", "why": "meets the policy"}))
    assert call(env, "baseline_review", r["case_id"], who="doc")["baseline"] == "COVERED"
    with env.vm.expect_revert("already has a baseline"):
        call(env, "baseline_review", r["case_id"], who="doc")


def test_pool_limits_and_withdraw_pool(env):
    setup_plan(env, pool=3 * G)
    open_case(env, amount=2 * G)
    with env.vm.expect_revert("free pool"):
        open_case(env, amount=2 * G)
    with env.vm.expect_revert("not held by open cases"):
        call(env, "withdraw_pool", "demo-plan", str(2 * G))
    call(env, "withdraw_pool", "demo-plan", str(G))
    call(env, "withdraw", who="plan")
    assert env.hook.sent == [(env.hex["plan"], G)]
