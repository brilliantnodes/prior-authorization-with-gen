"""Live check of v0.8.2 on the public try contract (protocol: /mnt/project-files/pa/v08-live-check/PREREGISTRATION-v082-live-v1.md).

  python tools/live_v08.py CONTRACT TAG

Three lanes (bariatric, CPAP, lung) on the one try contract, each with its own throwaway plan, provider and reviewer.
Per lane: create_plan, adopt_policy, add_provider; per sample: open_case with the typed values the try page pre-fills,
then ONE review (one leader, no rotations). Nothing is ever sent twice (live.once). Logged as it happens to
/mnt/project-files/pa/runs/<TAG>.json.
"""
import hashlib
import json
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import studio as S  # noqa: E402
from studio import log  # noqa: E402
import live as L  # noqa: E402  (once, ok, SEND_TRIES; ROTATIONS = 0)

RUNS = Path("/mnt/project-files/pa/runs")
G = 10**18
POOL, AMOUNT = 10 * G, G
LANES = {"bari": "NCD-100.1-v3", "cpap": "NCD-240.4-v4", "lung": "NCD-210.14-v4"}
LOCK = threading.Lock()


class State:
    def __init__(self, tag, addr):
        self.path = RUNS / f"{tag}.json"
        if self.path.exists():
            raise SystemExit(f"{self.path} exists: never resumed or repeated under the same tag")
        code = (ROOT / "contracts" / "prior_authorization_v082.py").read_text()
        self.d = {"tag": tag, "contract": addr, "network": "studionet", "rotations": L.ROTATIONS,
                  "code_sha256": hashlib.sha256(code.encode()).hexdigest(),
                  "samples_sha256": hashlib.sha256((ROOT / "web" / "src" / "data-v082.json").read_bytes()).hexdigest(),
                  "lanes": {}, "steps": [], "started": S.utc()}

    def save(self):
        with LOCK:
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.d, indent=1))
            tmp.replace(self.path)

    def step(self, rec):
        with LOCK:
            self.d["steps"].append(rec)
        self.save()


def rec(st, lane, what, case, tx, r, t0, evm=None):
    x = {"lane": lane, "what": what, "case": case, "tx": tx, "evm_tx": evm,
         "status": r["status"] if r else ("TAKEN_NO_ID" if tx == "TAKEN_NO_ID" else "NO_RESULT" if tx else "NOT_SENT"),
         "execution": r["execution"] if r else "", "votes": r["votes"] if r else {}, "result": r["result"] if r else None,
         "seconds": round(time.time() - t0), "at": S.utc()}
    st.step(x)
    return x


def run_lane(st, addr, lane, pid, samples):
    roles = [f"{lane}-plan", f"{lane}-doc", f"{lane}-rev"]
    S.make_accounts(st.d["tag"], roles, fund=30)
    plan, doc, rev = roles
    plan_id = f"check-{lane}-{st.d['tag']}"
    st.d["lanes"][lane] = {"policy": pid, "plan_id": plan_id, "accounts": {r: S.ACCTS[r][1].address for r in roles}, "case_ids": {}}
    st.save()
    setup = [("create_plan", [plan_id, "Check plan (synthetic)", S.ACCTS[rev][1].address], POOL),
             ("adopt_policy", [plan_id, pid], 0),
             ("add_provider", [plan_id, S.ACCTS[doc][1].address], 0)]
    for fn, args, value in setup:
        t0 = time.time()
        tx, r, evm = L.once(plan, addr, fn, args, f"{lane} {fn}", value=value)
        rec(st, lane, fn, "", tx, r, t0, evm)
        if not L.ok(r):
            log(f"{lane} {fn} FAILED: {tx} {r and r['status']} {r and str(r['result'])[:200]}")
            return
    for s in samples:
        raw = {"service": s["service"], "visit_date": s["visit_date"], "note": s["note"], "fields": s["fields"]}
        t0 = time.time()
        tx, r, evm = L.once(doc, addr, "open_case", [plan_id, pid, str(AMOUNT), json.dumps(raw)], f"{s['id']} open")
        rec(st, lane, "open_case", s["id"], tx, r, t0, evm)
        if not L.ok(r) or not isinstance(r["result"], dict) or "case_id" not in r["result"]:
            log(f"{s['id']}: OPEN REFUSED/FAILED ({r and r['status']} {r and str(r['result'])[:200]})")
            continue
        cid = r["result"]["case_id"]
        st.d["lanes"][lane]["case_ids"][s["id"]] = cid
        st.save()
        t0 = time.time()
        tx, r, evm = L.once(doc, addr, "review", [cid], f"{s['id']} review")
        x = rec(st, lane, "review", s["id"], tx, r, t0, evm)
        res = r["result"] if L.ok(r) and isinstance(r["result"], dict) else None
        log(f"{s['id']} {cid}: {res['verdict'] + ' ' + str(res['reasons']) + ' ' + res['state'] if res else 'not accepted (' + x['status'] + ')'}"
            f" expected {s['expected']} votes {x['votes']} {x['seconds']} s")


def main():
    addr, tag = sys.argv[1], sys.argv[2]
    data = json.loads((ROOT / "web" / "src" / "data-v082.json").read_text())
    st = State(tag, addr)
    st.save()
    ts = []
    for lane, pid in LANES.items():
        mine = [s for s in data["samples"] if s["policy"] == pid]
        t = threading.Thread(target=run_lane, args=(st, addr, lane, pid, mine))
        t.start()
        ts.append(t)
        time.sleep(8)
    for t in ts:
        t.join()
    st.d["chain"] = {}
    for lane, Ln in st.d["lanes"].items():
        for ref, cid in Ln["case_ids"].items():
            st.d["chain"][ref] = S.view(addr, "get_case", [cid])
    st.d["totals"] = S.view(addr, "totals", [])
    st.d["finished"] = S.utc()
    st.save()
    log("done")


if __name__ == "__main__":
    main()
