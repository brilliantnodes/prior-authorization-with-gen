"""Run the try page's 18 samples once each on the public try contract (the address in web/src/config.js).

  python tools/try_live.py TAG

Protocol in eval/PREREGISTRATION-v071-try.md. One lane per policy, each with its own throwaway accounts (plan owner,
provider, human reviewer) and its own plan on the try contract. In a lane: create the plan with a pool, register the
policy (the try page's own copy, word for word, so the accepted check of the deployer's "library" plan is reused),
add the provider, then for every sample: open it and send ONE review. A transaction is never sent again once it has
a hash, whatever its result (tools/live.py once()). After the review window, every case still OPEN is escalated.
Everything is logged to /mnt/project-files/pa/runs/<TAG>.json as it happens. Only test GEN moves.
"""
import hashlib
import json
import re
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))
import studio as S  # noqa: E402
from studio import log  # noqa: E402
from live import once, ok, rec, LOCK, RUNS, G  # noqa: E402
from tests.common import C  # noqa: E402

CODE = (ROOT / "contracts" / "prior_authorization.py").read_text()
ADDR = re.search(r'TRY_ADDRESS = "(0x[0-9a-fA-F]{40})"', (ROOT / "web" / "src" / "config.js").read_text()).group(1)
DATA = json.loads((ROOT / "web" / "src" / "data.json").read_text())
POLICIES = json.loads((ROOT / "web" / "src" / "policies.json").read_text())
EXPECTED = {c["id"]: c["expected"] for c in json.loads((ROOT / "eval" / "cases-dev.json").read_text())}
LANES = {"lung": "NCD-210.14-v3", "cpap": "NCD-240.4-v3", "bari": "NCD-100.1-v2"}
POOL, AMOUNT = 20 * G, G


class State:
    def __init__(self, tag):
        self.path = RUNS / f"{tag}.json"
        if self.path.exists():
            raise SystemExit(f"{self.path} exists: a run is never resumed or repeated under the same tag")
        self.d = {"tag": tag, "network": "studionet", "contract": ADDR, "version": C.VERSION,
                  "code_sha256": hashlib.sha256(CODE.encode()).hexdigest(),
                  "data_sha256": hashlib.sha256((ROOT / "web" / "src" / "data.json").read_bytes()).hexdigest(),
                  "policies_sha256": hashlib.sha256((ROOT / "web" / "src" / "policies.json").read_bytes()).hexdigest(),
                  "lanes": {}, "steps": [], "started": S.utc()}

    def save(self):
        with LOCK:
            RUNS.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.d, indent=1))
            tmp.replace(self.path)

    def step(self, r):
        with LOCK:
            self.d["steps"].append(r)
        self.save()


def run_lane(st, lane, policy_id, samples):
    roles = [f"{lane}-plan", f"{lane}-doc", f"{lane}-rev"]
    S.make_accounts(st.d["tag"], roles, fund=100)
    plan, doc, rev = roles
    plan_id = f"check-{st.d['tag']}-{lane}"
    st.d["lanes"][lane] = {"plan": plan_id, "policy": policy_id,
                           "accounts": {r: S.ACCTS[r][1].address for r in roles}, "case_ids": {}}
    st.save()
    setup = [("create_plan", [plan_id, "Try page check (synthetic)", S.ACCTS[rev][1].address], POOL),
             ("add_policy", [plan_id, json.dumps(POLICIES[policy_id])], 0),
             ("add_provider", [plan_id, S.ACCTS[doc][1].address], 0)]
    for fn, args, value in setup:
        t0 = time.time()
        tx, r, evm = once(plan, ADDR, fn, args, f"{lane} {fn}", value=value)
        rec(st, lane, fn, "", tx, r, t0, evm)
        if not ok(r):
            raise RuntimeError(f"{lane} {fn} failed: {tx} {r and r['status']} {r and str(r['result'])[:200]}")
        if fn == "add_policy":
            log(f"{lane}: registered {policy_id}: {str(r['result'])[:300]}")
    for s in samples:
        raw = {"service": s["service"], "visit_date": s["visit_date"], "note": s["note"], "ref": s["id"]}
        t0 = time.time()
        tx, r, evm = once(doc, ADDR, "open_case", [plan_id, policy_id, str(AMOUNT), json.dumps(raw)], f"{s['id']} open")
        rec(st, lane, "open_case", s["id"], tx, r, t0, evm)
        if not ok(r):
            log(f"{s['id']}: open failed ({r and r['status']} {r and str(r['result'])[:160]})")
            continue
        cid = r["result"]["case_id"]
        st.d["lanes"][lane]["case_ids"][s["id"]] = cid
        t0 = time.time()
        tx, r, evm = once(doc, ADDR, "review", [cid], f"{s['id']} review")
        x = rec(st, lane, "review", s["id"], tx, r, t0, evm)
        e = EXPECTED[s["id"]]
        got = (r["result"] or {}).get("verdict") if ok(r) and isinstance(r["result"], dict) else f"not accepted ({x['status']})"
        log(f"{s['id']} {cid}: {got} {(r['result'] or {}).get('reasons') if ok(r) and isinstance(r['result'], dict) else ''} "
            f"(expected {e['verdict']} {e['reasons']}) {x['seconds']} s")
    time.sleep(5)
    opened = []
    for cid in st.d["lanes"][lane]["case_ids"].values():
        case = S.view(ADDR, "get_case", [cid])
        if case["state"] == "OPEN":
            opened.append((cid, case))
    if opened:
        last = max(int(c["window_from"]) for _cid, c in opened)
        log(f"{lane}: {len(opened)} case(s) still OPEN; waiting for the review window")
        S.until(last * 60 + (C.REVIEW_WINDOW_MINUTES + 1) * 60)
        for cid, _c in opened:
            t0 = time.time()
            tx, r, evm = once(plan, ADDR, "escalate", [cid], f"{cid} escalate")
            rec(st, lane, "escalate", cid, tx, r, t0, evm)


def finish(tag):
    """For a run whose process stopped after the reviews: send the escalations it did not reach (each once, never a
    review again), read the cases back and close the record. The record notes when and how this was done."""
    st = State.__new__(State)
    st.path = RUNS / f"{tag}.json"
    st.d = json.loads(st.path.read_text())
    sent = {(x["what"], x["case"]) for x in st.d["steps"]}
    st.d["finished_by"] = f"tools/try_live.py {tag} --finish, started {S.utc()} (the run's process stopped during the review-window wait)"
    for lane, L in st.d["lanes"].items():
        for role in L["accounts"]:
            S.load_account(tag, role)
    # a case opened, or a review handed to the node, after the last save: read it back, never send it again
    log_lines = Path(sys.argv[3]).read_text().splitlines() if len(sys.argv) > 3 else []
    for x in list(st.d["steps"]):
        if x["what"] == "open_case" and x["status"] == "ACCEPTED" and isinstance(x["result"], dict):
            st.d["lanes"][x["lane"]]["case_ids"].setdefault(x["case"], x["result"]["case_id"])
    for lane, L in st.d["lanes"].items():
        for ref, cid in L["case_ids"].items():
            if ("review", ref) in sent:
                continue
            evm = [ln.split("signed EVM tx ")[1].split()[0] for ln in log_lines if f" {ref} review: signed EVM tx " in ln]
            t0 = time.time()
            c, _a = S.ACCTS[f"{lane}-doc"]
            tx = S._recover(c, evm[0], seconds=120) if evm else None
            r = S.wait_result(f"{lane}-doc", tx) if tx else None
            rec(st, lane, "review", ref, tx or "TAKEN_NO_ID", r, t0, evm[0] if evm else None)
            st.d["steps"][-1]["recovered"] = "sent by the run before its process stopped; result read back, not sent again"
            log(f"{ref} {cid}: review recovered {tx} {r and r['status']} {r and str(r['result'])[:120]}")
    for lane, L in st.d["lanes"].items():
        for ref, cid in L["case_ids"].items():
            case = S.view(ADDR, "get_case", [cid])
            if case["state"] != "OPEN" or ("escalate", cid) in sent:
                continue
            S.until(int(case["window_from"]) * 60 + (C.REVIEW_WINDOW_MINUTES + 1) * 60)
            t0 = time.time()
            tx, r, evm = once(f"{lane}-plan", ADDR, "escalate", [cid], f"{cid} escalate")
            rec(st, lane, "escalate", cid, tx, r, t0, evm)
            log(f"{ref} {cid}: escalated {r and r['status']} {r and str(r['result'])[:120]}")
    st.d["chain"] = {}
    for lane, L in st.d["lanes"].items():
        for ref, cid in L["case_ids"].items():
            st.d["chain"][ref] = S.view(ADDR, "get_case", [cid])
    st.d["stats"] = S.view(ADDR, "get_stats", [])
    st.d["finished"] = S.utc()
    st.save()
    log("done")


def main():
    tag = sys.argv[1]
    if sys.argv[2:3] == ["--finish"]:
        return finish(tag)
    st = State(tag)
    ts = []
    for lane, pid in LANES.items():
        mine = [s for s in DATA["samples"] if s["policy"] == pid]
        t = threading.Thread(target=run_lane, args=(st, lane, pid, mine))
        t.start()
        ts.append(t)
        time.sleep(8)
    for t in ts:
        t.join()
    st.d["chain"] = {}
    for lane, L in st.d["lanes"].items():
        for ref, cid in L["case_ids"].items():
            st.d["chain"][ref] = S.view(ADDR, "get_case", [cid])
    st.d["stats"] = S.view(ADDR, "get_stats", [])
    st.d["finished"] = S.utc()
    st.save()
    log("done")


if __name__ == "__main__":
    main()
