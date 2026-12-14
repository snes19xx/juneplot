import matplotlib

matplotlib.use("Agg")

import pytest

from juneplot.cli import main


def test_no_command_prints_help(capsys):
    assert main([]) == 0
    assert "usage: juneplot" in capsys.readouterr().out


def test_help_exits_zero(capsys):
    with pytest.raises(SystemExit) as exit_info:
        main(["--help"])
    assert exit_info.value.code == 0
    assert "palettes" in capsys.readouterr().out


def test_palettes_lists_kinds(capsys):
    assert main(["palettes"]) == 0
    assert "categorical:" in capsys.readouterr().out


def test_colors_formats(capsys):
    assert main(["colors", "convocation", "-n", "3"]) == 0
    assert capsys.readouterr().out.split() == ["#1e3765", "#990000", "#2d5b3f"]
    assert main(["colors", "varsity", "-n", "5", "-f", "d3"]) == 0
    assert capsys.readouterr().out.startswith("d3.scaleQuantize().range([")


def test_unknown_palette_exits_nonzero(capsys):
    assert main(["colors", "nope"]) == 2
    assert "no palette" in capsys.readouterr().err
