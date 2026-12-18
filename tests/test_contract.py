"""The contract in direct mode: plans, policies, cases, the vote, the money and the human reviewer.
Every note here is made up; none is a patient."""
import copy
import hashlib
import json
import re
from datetime import datetime, timedelta, timezone

import pytest

from tests.common import (BARI_ID, CONTRACT, CPAP_ID, CPAP_NOTE, LUNG_ID, REG_RE, C, bari_answer, bari_case, cpap_answer,
                          cpap_case, faithful_answer, lung_answer, lung_case, policy_raw)
from tests.conftest import to_hex

PROMPT_RE = r"(?s)You check one clinical note"
BASE_RE = r"(?s)You review a request for prior authorization"
DEPLOY = datetime(2026, 12, 16, 12, 0, tzinfo=timezone.utc)
G = 10**18


def iso(t):
    return t.strftime("%Y-%m-%dT%H:%M:%S.000000Z")


class Hook:
    """Records transfers the contract emits (withdraw)."""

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
    e.paid_in = 0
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
    e.paid_in += value
    t = e.c.totals()
    assert t["adds_up"] is True, t
    assert int(t["paid_out"]) == sum(v for _a, v in e.hook.sent), t
    return out


def say(e, answer, pattern=PROMPT_RE):
    e.vm.clear_mocks()
    e.vm.mock_llm(pattern, answer if isinstance(answer, str) else json.dumps(answer))


def mock_registration(e, raw, **kw):
    """The validators' check of a registration finds it faithful (or as given), for this policy id only."""
    e.vm.mock_llm(REG_RE + r".*Policy id: " + re.escape(raw["id"]) + r"\n", json.dumps(faithful_answer(raw, **kw)))


def setup_plan(e, pool=10 * G, policies=(BARI_ID, CPAP_ID, LUNG_ID)):
    call(e, "create_plan", "demo-plan", "Demo Health Plan", e.hex["rev"], value=pool)
    for pid in policies:
        mock_registration(e, policy_raw(pid))
        call(e, "add_policy", "demo-plan", json.dumps(policy_raw(pid)))
    call(e, "add_provider", "demo-plan", e.hex["doc"])


def open_case(e, policy=BARI_ID, raw=None, amount=2 * G):
    return call(e, "open_case", "demo-plan", policy, str(amount), json.dumps(raw or bari_case()), who="doc")


# ------------------------------------------------------------------ plans and policies


def test_plan_policy_and_provider(env):
    setup_plan(env)
    p = env.c.get_plan("demo-plan")
    assert p["owner"] == env.hex["plan"] and p["reviewer"] == env.hex["rev"] and p["providers"] == [env.hex["doc"]]
    assert p["pool"] == str(10 * G)
    got = env.c.get_policy("demo-plan", BARI_ID)
    assert got["text_sha256"] == hashlib.sha256(got["text"].encode()).hexdigest()


def test_policy_never_changes(env):
    setup_plan(env, policies=(BARI_ID,))
    with env.vm.expect_revert("never changed"):
        call(env, "add_policy", "demo-plan", json.dumps(policy_raw(BARI_ID)))


def test_only_plan_adds_policies_and_providers(env):
    setup_plan(env, policies=())
    with env.vm.expect_revert("only the plan"):
        call(env, "add_policy", "demo-plan", json.dumps(policy_raw(BARI_ID)), who="doc")
    with env.vm.expect_revert("only the plan"):
        call(env, "add_provider", "demo-plan", env.hex["rev"], who="doc")


def test_bad_policy_refused(env):
    setup_plan(env, policies=())
    p = policy_raw(BARI_ID)
    p["criteria"][0]["threshold"] = 30
    with env.vm.expect_revert("threshold must be written"):
        call(env, "add_policy", "demo-plan", json.dumps(p))


# ------------------------------------------------------------------ cases and money


def test_unregistered_provider_cannot_open(env):
    setup_plan(env)
    with env.vm.expect_revert("registered by the plan"):
        call(env, "open_case", "demo-plan", BARI_ID, str(G), json.dumps(bari_case()), who="rev")


def test_amount_must_fit_the_free_pool(env):
    setup_plan(env, pool=3 * G)
    open_case(env, amount=2 * G)
    with env.vm.expect_revert("free pool"):
        open_case(env, amount=2 * G)


def test_covered_pays_provider(env):
    setup_plan(env)
    r = open_case(env)
    say(env, bari_answer())
    out = call(env, "review", r["case_id"], who="doc")
    assert (out["verdict"], out["state"]) == ("COVERED", "PAID")
    assert env.vm.run_validator() is True
    assert env.c.get_credit(env.hex["doc"]) == str(2 * G)
    assert env.c.get_plan("demo-plan")["pool"] == str(8 * G) and env.c.get_plan("demo-plan")["held"] == "0"
    call(env, "withdraw", who="doc")
    assert env.hook.sent == [(env.hex["doc"], 2 * G)]


def test_not_covered_releases_hold(env):
    setup_plan(env)
    note = bari_case()["note"].replace("BMI 41.2", "BMI 32.4")
    r = open_case(env, raw=bari_case(note, denial={"criteria": ["C1"], "text": "BMI below 35"}))
    say(env, bari_answer(C1={"status": "FOUND", "quote": "BMI 32.4 kg/m2", "value": "32.4", "reads": "EXACT"}))
    out = call(env, "review", r["case_id"], who="doc")
    assert (out["verdict"], out["reasons"], out["state"], out["denial_check"]) == ("NOT_COVERED", ["C1"], "RELEASED", "DENIAL_SUPPORTED")
    p = env.c.get_plan("demo-plan")
    assert p["pool"] == str(10 * G) and p["held"] == "0"


def test_denial_overturned_is_recorded(env):
    setup_plan(env)
    r = open_case(env, raw=bari_case(denial={"criteria": ["C3"], "text": "no documented prior weight loss attempt"}))
    say(env, bari_answer())
    out = call(env, "review", r["case_id"], who="doc")
    assert (out["verdict"], out["denial_check"]) == ("COVERED", "DENIAL_NOT_SUPPORTED")


def test_denial_citing_a_rule_not_in_policy(env):
    setup_plan(env)
    r = open_case(env, raw=bari_case(denial={"criteria": ["NOT_IN_POLICY"], "text": "requires 12 months of supervised diet"}))
    say(env, bari_answer())
    assert call(env, "review", r["case_id"], who="doc")["denial_check"] == "CITES_RULE_NOT_IN_POLICY"


def test_missing_info_then_addendum_then_covered(env):
    setup_plan(env)
    note = bari_case()["note"].replace(" Completed a 6-month medically supervised weight loss program without lasting weight loss.", "")
    r = open_case(env, raw=bari_case(note))
    say(env, bari_answer(C3={"status": "NOT_DOCUMENTED", "quote": ""}))
    out = call(env, "review", r["case_id"], who="doc")
    assert (out["verdict"], out["reasons"], out["state"]) == ("MISSING_INFO", ["C3"], "AWAITING_INFO")
    at(env, 60)
    with env.vm.expect_revert("only the provider"):
        call(env, "add_addendum", r["case_id"], "Completed a 6-month supervised diet program without success.", "2026-12-10", who="plan")
    call(env, "add_addendum", r["case_id"], "Completed a 6-month supervised diet program without success.", "2026-12-10", who="doc")
    say(env, bari_answer(C3={"status": "MET", "quote": "Completed a 6-month supervised diet program without success"}))
    out = call(env, "review", r["case_id"], who="doc")
    assert (out["verdict"], out["state"]) == ("COVERED", "PAID")
    case = env.c.get_case(r["case_id"])
    assert [x["round"] for x in case["results"]] == [1, 2]


def test_second_missing_info_goes_to_human(env):
    setup_plan(env)
    r = open_case(env)
    say(env, bari_answer(C3={"status": "NOT_DOCUMENTED", "quote": ""}))
    call(env, "review", r["case_id"], who="doc")
    call(env, "add_addendum", r["case_id"], "Patient states she tried dieting on her own.", "2026-12-10", who="doc")
    out = call(env, "review", r["case_id"], who="doc")
    assert out["state"] == "NEEDS_HUMAN"
    with env.vm.expect_revert("human reviewer"):
        call(env, "human_decide", r["case_id"], True, "a" * 64, who="plan")
    call(env, "human_decide", r["case_id"], False, "b" * 64, who="rev")
    assert env.c.get_case(r["case_id"])["state"] == "HUMAN_NOT_COVERED"
    assert env.c.get_plan("demo-plan")["held"] == "0"


def test_no_addendum_in_time_closes(env):
    setup_plan(env)
    r = open_case(env)
    say(env, bari_answer(C3={"status": "NOT_DOCUMENTED", "quote": ""}))
    call(env, "review", r["case_id"], who="doc")
    with env.vm.expect_revert("past its time"):
        call(env, "close_no_info", r["case_id"])
    at(env, C.ADDENDUM_WINDOW_MINUTES)
    with env.vm.expect_revert("has passed"):
        call(env, "add_addendum", r["case_id"], "late information about the diet program", "2026-12-30", who="doc")
    call(env, "close_no_info", r["case_id"])
    assert env.c.get_case(r["case_id"])["state"] == "CLOSED_NO_INFO" and env.c.get_plan("demo-plan")["held"] == "0"


def test_cannot_judge_goes_to_human_and_human_can_pay(env):
    setup_plan(env)
    r = open_case(env)
    say(env, "I cannot read this note")
    out = call(env, "review", r["case_id"], who="doc")
    assert (out["verdict"], out["state"]) == ("CANNOT_JUDGE", "NEEDS_HUMAN")
    call(env, "human_decide", r["case_id"], True, "c" * 64, who="rev")
    assert env.c.get_case(r["case_id"])["state"] == "HUMAN_COVERED"
    assert env.c.get_credit(env.hex["doc"]) == str(2 * G)


def test_review_window_then_only_escalation(env):
    setup_plan(env)
    r = open_case(env)
    with env.vm.expect_revert("15 minutes or more"):
        call(env, "escalate", r["case_id"])
    at(env, C.REVIEW_WINDOW_MINUTES)
    with env.vm.expect_revert("window"):
        call(env, "review", r["case_id"], who="doc")
    out = call(env, "escalate", r["case_id"])
    assert out["state"] == "NEEDS_HUMAN" and env.c.get_case(r["case_id"])["verdict"] == "NO_CONSENSUS"


def test_reviewed_case_cannot_be_reviewed_again(env):
    setup_plan(env)
    r = open_case(env)
    say(env, bari_answer())
    call(env, "review", r["case_id"], who="doc")
    with env.vm.expect_revert("only an OPEN case"):
        call(env, "review", r["case_id"], who="doc")


# ------------------------------------------------------------------ the vote


def test_validator_with_other_reasons_rejects(env):
    setup_plan(env)
    note = bari_case()["note"].replace("BMI 41.2", "BMI 32.4")
    r = open_case(env, raw=bari_case(note))
    say(env, bari_answer(C1={"status": "FOUND", "quote": "BMI 32.4 kg/m2", "value": "32.4", "reads": "EXACT"}))
    call(env, "review", r["case_id"], who="doc")
    say(env, bari_answer(C1={"status": "FOUND", "quote": "BMI 32.4 kg/m2", "value": "32.4"},
                         C3={"status": "NOT_MET", "quote": "without lasting weight loss"}))
    assert env.vm.run_validator() is False       # same verdict, other reasons: refused


def test_validator_same_verdict_other_quotes_accepts(env):
    setup_plan(env)
    r = open_case(env)
    say(env, bari_answer())
    call(env, "review", r["case_id"], who="doc")
    say(env, bari_answer(C2={"status": "MET", "quote": "hypertension"}))
    assert env.vm.run_validator() is True


def test_validator_refuses_doctored_leader(env):
    setup_plan(env)
    r = open_case(env)
    say(env, bari_answer())
    call(env, "review", r["case_id"], who="doc")
    lead = copy.deepcopy(json.loads(json.dumps(env.vm._captured_validators[-1][0])))
    lead["items"][0]["quote"] = "BMI 45 kg/m2"
    assert env.vm.run_validator(leader_result=lead) is False
    assert env.vm.run_validator(leader_error=Exception("boom")) is False


def test_operator_flip_in_leader_is_caught(env):
    """A leader that drops the '<' from 'AHI <5' cannot pass: the stored interval must be what code reads in the note."""
    setup_plan(env)
    note = CPAP_NOTE.replace("AHI 22 events per hour", "AHI <5 events per hour")
    r = open_case(env, policy=CPAP_ID, raw=cpap_case(note))
    say(env, cpap_answer("5", "AHI <5 events per hour", reads="LESS_THAN"))
    out = call(env, "review", r["case_id"], who="doc")
    assert out["verdict"] == "NOT_COVERED"
    lead = copy.deepcopy(json.loads(json.dumps(env.vm._captured_validators[-1][0])))
    for it in lead["items"]:
        if it["interval"]:
            it["interval"] = ["5.0", True, "5.0", True]
    assert env.vm.run_validator(leader_result=lead) is False


# ------------------------------------------------------------------ baseline and views


def test_baseline_is_recorded_once_and_moves_no_money(env):
    setup_plan(env)
    r = open_case(env)
    say(env, json.dumps({"verdict": "NOT_COVERED", "why": "no"}), BASE_RE)
    out = call(env, "baseline_review", r["case_id"], who="plan")
    assert out["baseline"] == "NOT_COVERED"
    assert env.c.get_case(r["case_id"])["state"] == "OPEN" and env.c.get_plan("demo-plan")["held"] == str(2 * G)
    with env.vm.expect_revert("already has a baseline"):
        call(env, "baseline_review", r["case_id"], who="plan")


def test_pool_withdrawal_only_free_part(env):
    setup_plan(env, pool=3 * G)
    open_case(env, amount=2 * G)
    with env.vm.expect_revert("not held by open cases"):
        call(env, "withdraw_pool", "demo-plan", str(2 * G))
    call(env, "withdraw_pool", "demo-plan", str(G))
    call(env, "withdraw", who="plan")
    assert env.hook.sent == [(env.hex["plan"], G)]


def test_stats_and_lists(env):
    setup_plan(env)
    a = open_case(env)
    say(env, bari_answer())
    call(env, "review", a["case_id"], who="doc")
    open_case(env, policy=LUNG_ID, raw=lung_case())
    s = env.c.get_stats()
    assert s["cases"] == 2 and s["states"] == {"PAID": 1, "OPEN": 1} and s["verdicts"] == {"COVERED": 1}
    assert [c["case_id"] for c in env.c.list_cases(0, 10)] == ["PA-000001", "PA-000002"]
    assert env.c.get_events(0, 100)[0]["kind"] == "CREATE_PLAN"
