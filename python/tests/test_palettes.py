import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import juneplot as jp


def test_palettes_load_and_ids_resolve():
    ids = jp.names()
    assert "convocation" in ids["categorical"]
    assert "varsity" in ids["sequential"]
    assert len(jp.colors("convocation")) == 7


def test_ramp_length_and_hex():
    cols = jp.colors("varsity", 7)
    assert len(cols) == 7
    assert all(c.startswith("#") and len(c) == 7 for c in cols)


def test_classed_returns_one_class_per_interval():
    cm, norm = jp.classed("varsity", [0, 10, 20, 30])
    assert cm.N == 3


def test_packaged_palettes_match_repo_data():
    root = Path(__file__).resolve().parents[2]
    packaged = json.loads((root / "python/src/juneplot/data/palettes.json").read_text())
    source = json.loads((root / "data/palettes.json").read_text())
    assert packaged == source
