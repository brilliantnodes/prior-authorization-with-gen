"""Write the policy library (policies/library-v08.json) into contracts/prior_authorization_v08.py, between its
library markers. Run after any change to the library; the tests check that the two agree."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "contracts" / "prior_authorization_v08.py"
LIB = ROOT / "policies" / "library-v08.json"
BEGIN, END = "# ==== library: begin", "# ==== library: end ===="


def block(lib: dict) -> str:
    text = json.dumps(lib, indent=1, ensure_ascii=False, sort_keys=True)
    assert '"""' not in text and "\\" not in text.replace("\\n", "").replace('\\"', "").replace("\\u", ""), "library text needs escaping"
    return ("# ==== library: begin (generated from policies/library-v08.json by tools/build_v08.py; do not edit by hand) ====\n"
            'LIBRARY_JSON = r"""' + text + '"""\n' + END)


def main():
    src = SRC.read_text()
    a, b = src.index(BEGIN), src.index(END) + len(END)
    out = src[:a] + block(json.loads(LIB.read_text())) + src[b:]
    SRC.write_text(out)
    print("library written:", len(out), "characters")


if __name__ == "__main__":
    main()
