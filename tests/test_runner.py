"""v0.4 (review 2, SF5): the live runner never sends a transaction twice. The EVM hash of the signed transaction is
known and logged before it is handed to the node; after the hand-over, the id is recovered from the receipt or the
step is recorded TAKEN_NO_ID. Fakes only: no network.

The live tools need genlayer-py 0.19.2 (requirements-live.txt), so this file runs in the live venv:
  /home/user/venv-live/bin/python -m pytest -q tests/test_runner.py
and is skipped in the contract venv (genlayer-test pins genlayer-py 0.16.3)."""
import sys

import pytest

pytest.importorskip("genlayer_py.transactions.fees")
from eth_utils import keccak

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT / "tools"))
import studio as S  # noqa: E402

RAW = "0x02f86b0180843b9aca00843b9aca0082520894000000000000000000000000000000000000000080c0"
EVM = "0x" + keccak(hexstr=RAW).hex().removeprefix("0x")


class Provider:
    def __init__(self, fail_send):
        self.fail_send, self.sent = fail_send, []

    def make_request(self, method, params):
        if method == "eth_sendRawTransaction":
            self.sent.append(params[0])
            if self.fail_send:
                raise RuntimeError("520 from the gateway")
            return {"result": EVM}
        raise AssertionError(method)


class Client:
    def __init__(self, fail_before=False, fail_send=False, fail_after=False, raws=1):
        self.provider = Provider(fail_send)
        self.fail_before, self.fail_after, self.raws = fail_before, fail_after, raws
        self.writes = 0

    def estimate_transaction_fees(self, *a, **k):
        return {"distribution": {}, "feeValue": 0}

    def write_contract(self, **kw):
        self.writes += 1
        if self.fail_before:
            raise RuntimeError("signing failed")
        for _ in range(self.raws):
            self.provider.make_request("eth_sendRawTransaction", [RAW])
        if self.fail_after:
            raise RuntimeError("receipt timed out")
        return "0xGENLAYER"


@pytest.fixture
def client(monkeypatch):
    def make(**kw):
        c = Client(**kw)
        monkeypatch.setitem(S.ACCTS, "doc", (c, type("A", (), {"address": "0xdoc"})()))
        return c
    return make


def test_the_hash_is_logged_before_the_hand_over(client, monkeypatch):
    c, seen = client(), []
    assert S.send_tx("doc", "0xc", "review", ["x"], on_raw=lambda h: seen.append((h, len(c.provider.sent)))) == "0xGENLAYER"
    assert seen == [(EVM, 0)]                      # logged while nothing had been sent yet
    assert c.provider.make_request.__self__ is c.provider     # the wrapper is removed after the send


def test_a_failure_before_the_hand_over_is_raised_as_it_is(client, monkeypatch):
    c, seen = client(fail_before=True), []
    with pytest.raises(RuntimeError, match="signing failed"):
        S.send_tx("doc", "0xc", "review", ["x"], on_raw=seen.append)
    assert seen == [] and c.provider.sent == []


@pytest.mark.parametrize("kw", [{"fail_send": True}, {"fail_after": True}])
def test_after_the_hand_over_the_id_is_recovered_from_the_receipt(client, monkeypatch, kw):
    c = client(**kw)
    monkeypatch.setattr(S, "_recover", lambda cl, h, seconds=900: "0xRECOVERED" if h == EVM else None)
    monkeypatch.setattr(S, "log", lambda m: None)
    assert S.send_tx("doc", "0xc", "review", ["x"]) == "0xRECOVERED"
    assert c.writes == 1 and len(c.provider.sent) == 1


def test_after_the_hand_over_with_no_receipt_it_is_taken(client, monkeypatch):
    c = client(fail_send=True)
    monkeypatch.setattr(S, "_recover", lambda cl, h, seconds=900: None)
    with pytest.raises(S.Taken) as e:
        S.send_tx("doc", "0xc", "review", ["x"])
    assert e.value.evm == EVM and c.writes == 1


def test_a_second_raw_transaction_in_one_send_is_refused(client, monkeypatch):
    c = client(raws=2)
    monkeypatch.setattr(S, "_recover", lambda cl, h, seconds=900: None)
    with pytest.raises(S.Taken):
        S.send_tx("doc", "0xc", "review", ["x"])
    assert len(c.provider.sent) == 1


def test_the_runner_never_sends_twice(monkeypatch):
    import live
    calls = []

    def taken(*a, **k):
        calls.append(1)
        k["on_raw"](EVM)
        raise S.Taken("no id", evm=EVM)
    monkeypatch.setattr(S, "send_tx", taken)
    monkeypatch.setattr(live, "log", lambda m: None)
    assert live.once("doc", "0xc", "review", ["x"], "case review") == ("TAKEN_NO_ID", None, EVM)
    assert calls == [1]


def test_the_old_resending_send_is_gone():
    assert not hasattr(S, "send")
