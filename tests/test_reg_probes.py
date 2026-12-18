"""The live registration probes (tools/reg_probes.py) are what their group says: CODE items are refused by code from the
policy's words alone, and MODEL items pass code, so a refusal on Studio can only come from the validators' models."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import reg_probes  # noqa: E402

from tests.common import C  # noqa: E402

ALL = {label: (group, raw) for label, group, _, raw in reg_probes.DEV + reg_probes.CHECK}


@pytest.mark.parametrize("label", sorted(ALL))
def test_each_probe_is_stopped_by_the_reader_its_group_names(label):
    group, raw = ALL[label]
    if group == "CODE":
        with pytest.raises(ValueError):
            C.normalise_policy(raw)
    else:
        p = C.normalise_policy(raw)
        assert C.registration_prompt(p)


def test_ids_are_unique_within_a_run():
    for items in (reg_probes.DEV, reg_probes.CHECK):
        ids = [raw["id"] for _, _, _, raw in items]
        assert len(ids) == len(set(ids))
