"""Checks on the Gibson and Griffing 1994 Table 2 transcription and on the
first-success probabilities of the exotic acquisition rule."""
import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def rows():
    mod = _load(ROOT / "scripts" / "analysis" / "gibson_griffing_table2_shares.py",
                "gg_shares")
    return {r["site"]: r for r in mod.compute()}


def test_twelve_rows(rows):
    assert len(rows) == 12


def test_cell_sums_match_printed_totals_except_alexander_point(rows):
    mismatched = [s for s, r in rows.items() if not r["cells_match_printed_total"]]
    assert mismatched == ["Alexander Point"]
    assert rows["Alexander Point"]["cell_sum"] == 1089
    assert rows["Alexander Point"]["printed_total"] == 1119


def test_poverty_point_share(rows):
    pp = rows["Poverty Point"]
    assert (pp["nonlocal_count"], pp["cell_sum"]) == (1606, 3046)
    assert round(100 * pp["nonlocal_share"], 1) == 52.7


def test_shares_printed_by_the_source(rows):
    # Gibson and Griffing 1994:237 print these two.
    assert round(100 * rows["Terral Lewis"]["nonlocal_share"], 1) == 61.9
    assert round(100 * rows["Copes"]["nonlocal_share"], 1) == 54.9


def test_hinterland_range_and_sites_above_poverty_point(rows):
    hinter = {s: r for s, r in rows.items() if r["hinterland"]}
    assert len(hinter) == 9
    shares = [round(100 * r["nonlocal_share"], 1) for r in hinter.values()]
    assert min(shares) == 25.3 and max(shares) == 81.4
    pp = rows["Poverty Point"]["nonlocal_share"]
    above = sorted(s for s, r in hinter.items() if r["nonlocal_share"] > pp)
    assert above == ["Aaron", "Arledge", "Copes", "Terral Lewis"]


def test_most_common_nonlocal_class(rows):
    hinter = [r for r in rows.values() if r["hinterland"]]
    assert sum(r["most_common_nonlocal_class"] == "NGF" for r in hinter) == 5
    assert sum(r["most_common_nonlocal_class"] == "NOV" for r in hinter) == 4
    assert rows["Poverty Point"]["most_common_nonlocal_class"] == "NGF"


def test_first_success_probabilities_follow_the_rule():
    sys.path.insert(0, str(ROOT / "src"))
    import numpy as np
    from poverty_point.agents import EXOTIC_SOURCES
    from poverty_point.signaling_core import (
        exotic_signaling_cost, exotic_signal_value)

    def first_success(order):
        out, untried = {}, 1.0
        for m in order:
            d = EXOTIC_SOURCES[m]
            p = min(0.25 * np.exp(-d / 500.0)
                    * min(exotic_signal_value(d, 0.70)
                          / (exotic_signaling_cost(d) + 0.01), 2.0), 0.5)
            out[m] = untried * p
            untried *= 1.0 - p
        return out

    order = list(EXOTIC_SOURCES)
    assert order == ["novaculite", "crystal_quartz", "galena", "steatite", "copper"]
    fwd = first_success(order)
    expected = [0.29726, 0.192836, 0.069483, 0.066326, 0.007624]
    assert [round(float(fwd[m]), 6) for m in order] == expected
    # The ordering depends on the loop order: reversed, crystal quartz
    # comes ahead of novaculite.
    rev = first_success(order[::-1])
    assert rev["crystal_quartz"] > rev["novaculite"]
    assert round(float(rev["crystal_quartz"]), 3) == 0.197
    assert round(float(rev["novaculite"]), 3) == 0.155
