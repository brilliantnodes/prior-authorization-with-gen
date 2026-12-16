"""Read back, for every review and baseline transaction of a live run, how many leader rotations the network used and
how many it allowed (Studio's eth_getTransactionByHash fields). Writes eval/runs/<TAG>-rotations.json, which
tools/report.py reads. Resumable: transactions already read are kept.

  /home/user/venv-live/bin/python tools/rotations.py heldout-1
"""
import json
import sys
import time
from pathlib import Path

from genlayer_py import create_client
from genlayer_py.chains import studionet

ROOT = Path(__file__).resolve().parent.parent
FIELDS = ("rotation_count", "config_rotation_rounds", "num_of_rounds", "appealed")


def main(tag):
    run = json.loads((ROOT / "eval" / "runs" / f"{tag}.json").read_text())
    out_path = ROOT / "eval" / "runs" / f"{tag}-rotations.json"
    out = json.loads(out_path.read_text()) if out_path.exists() else {}
    c = create_client(chain=studionet)
    for st in run["steps"]:
        tx = st.get("tx")
        if st.get("what") not in ("review", "baseline") or not (isinstance(tx, str) and tx.startswith("0x")) or tx in out:
            continue
        for i in range(8):     # a read has no side effect, so a retry after a gateway error is safe
            try:
                r = c.provider.make_request(method="eth_getTransactionByHash", params=[tx])
                t = (r.get("result") if isinstance(r, dict) else r) or {}
                break
            except Exception:
                if i == 7:
                    raise
                time.sleep(10)
        out[tx] = dict({"case": st.get("case"), "what": st["what"]}, **{k: t.get(k) for k in FIELDS},
                       status=t.get("status_name") or t.get("status"))
        out_path.write_text(json.dumps(out, indent=1))
    used = [v["rotation_count"] for v in out.values()]
    print(f"{len(out)} transactions; rotations used: " + json.dumps({str(k): used.count(k) for k in sorted(set(map(str, used)))}) +
          "; allowed: " + json.dumps(sorted({str(v['config_rotation_rounds']) for v in out.values()})))


if __name__ == "__main__":
    main(sys.argv[1])
