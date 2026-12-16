"""Deploy the public try contract on Studio (visitors create their own plans on it). Prints the address."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import studio as S  # noqa: E402

if __name__ == "__main__":
    S.make_accounts("try", ["deployer"], fund=10)
    tx, addr, res = S.deploy("deployer", (ROOT / "contracts" / "prior_authorization.py").read_text(), [])
    print(tx, addr, res["status"])
