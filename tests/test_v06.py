"""v0.6: the steward's finding of 18 Dec 2026. A plan registered "BMI >= 35" against policy words that say "BMI 35 or
less"; v0.5.1 dropped the suffix bound at registration, so a note with BMI 40 was paid against the written rule.
Registration now reads the bound in the policy's own words with a strict reader of its own, and refuses an operator the
words do not state, a bound it cannot read, and a threshold written with no bound at all. Every note here is made up."""
import json

import pytest

from tests.common import BARI_ID, C, policy_raw
from tests.test_contract import call, env, setup_plan  # noqa: F401  (env is a fixture)

STEWARD_TEXT = "covered for Medicare beneficiaries who have a body-mass index 35 or less, have at least one co-morbidity"


def bari_with(text_words, op, quote=None):
    raw = policy_raw(BARI_ID)
    raw["id"] = "NCD-100.1-test"
    raw["text"] = raw["text"].replace("body-mass index ≥ 35", text_words)
    c1 = next(c for c in raw["criteria"] if c["id"] == "C1")
    c1["op"], c1["policy_quote"] = op, quote or text_words
    return raw


# ------------------------------------------------------------------ the steward's case


def test_the_stewards_case_is_refused():
    raw = bari_with("body-mass index 35 or less", ">=")
    with pytest.raises(ValueError, match="op must be the bound"):
        C.normalise_policy(raw)


def test_the_stewards_case_with_the_quote_cut_short_is_refused():
    raw = bari_with("body-mass index 35 or less", ">=", quote="body-mass index 35")
    with pytest.raises(ValueError, match="op must be the bound"):
        C.normalise_policy(raw)


def test_the_stewards_words_register_with_the_operator_they_write():
    p = C.normalise_policy(bari_with("body-mass index 35 or less", "<="))
    assert next(c for c in p["criteria"] if c["id"] == "C1")["op"] == "<="


def test_the_stewards_case_cannot_be_registered_on_the_contract(env):
    setup_plan(env, policies=())
    with env.vm.expect_revert("op must be the bound"):
        call(env, "add_policy", "demo-plan", json.dumps(bari_with("body-mass index 35 or less", ">=")))


# ------------------------------------------------------------------ the policy reader, one wording at a time

ACCEPT = [   # (policy words, the only operator they allow)
    ("body-mass index 35 or less", "<="), ("body-mass index 35 or lower", "<="), ("body-mass index 35 and under", "<="),
    ("body-mass index of 35 kg/m2 or less", "<="), ("body-mass index of 35 kg/m² or less", "<="),
    ("body-mass index not exceeding 35", "<="), ("body-mass index not over 35", "<="), ("body-mass index ≤ 35", "<="),
    ("body-mass index of at most 35", "<="), ("body-mass index of no more than 35", "<="), ("body-mass index up to 35", "<="),
    ("body-mass index under 35", "<"), ("body-mass index below 35", "<"), ("body-mass index less than 35", "<"),
    ("body-mass index 35 or more", ">="), ("body-mass index 35 or greater", ">="), ("body-mass index 35 and over", ">="),
    ("body-mass index of at least 35", ">="), ("body-mass index ≥ 35", ">="), ("body-mass index >= 35", ">="),
    ("body-mass index greater than or equal to 35", ">="), ("body-mass index not less than 35", ">="),
    ("body-mass index over 35", ">"), ("body-mass index above 35", ">"), ("body-mass index more than 35", ">"),
    ("body-mass index > 35", ">"),
]


@pytest.mark.parametrize("words,op", ACCEPT)
def test_each_bound_allows_only_its_own_operator(words, op):
    C.normalise_policy(bari_with(words, op))
    for other in (">=", ">", "<=", "<", "=="):
        if other != op:
            with pytest.raises(ValueError):
                C.normalise_policy(bari_with(words, other))


REFUSE = [   # wordings whose bound the reader does not read with certainty: no operator registers
    "body-mass index 35", "body-mass index of 35", "body-mass index 35, or less", "body-mass index at least 35 (or less)",
    "body-mass index at least 35 (but not more)", "body-mass index of approximately 35", "body-mass index approx. 35",
    "body-mass index not 35", "body-mass index 35+", "body-mass index between 35 and 40", "body-mass index at least 35 or less",
    "body-mass index greater than or equal to 35 or less", "body-mass index (at least) 35", "body-mass index at least (35)",
    "body-mass index more or less 35", "body-mass index of about 35", "body-mass index 35 or less than 40",
    "body-mass index of -35", "body-mass index never above 35",
]


@pytest.mark.parametrize("words", REFUSE)
def test_an_unread_or_missing_bound_refuses_every_operator(words):
    for op in (">=", ">", "<=", "<", "=="):
        with pytest.raises(ValueError):
            C.normalise_policy(bari_with(words, op))


def test_the_three_cms_policies_still_register_with_their_operators():
    for name in ("NCD-210.14-v2", "NCD-240.4-v2", "NCD-100.1-v2"):
        C.normalise_policy(policy_raw(name))
