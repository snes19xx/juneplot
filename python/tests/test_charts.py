import matplotlib

matplotlib.use("Agg")

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest

import juneplot as june
from juneplot import charts, core

rng = np.random.default_rng(1)
DF = pd.DataFrame({
    "cat": np.repeat(["Alpha", "Beta", "Gamma", "Delta"], 20),
    "grp": np.tile(["North", "South"], 40),
    "val": rng.normal(20, 4, 80),
    "num": rng.normal(50, 10, 80),
    "year": np.tile(np.arange(2001, 2021), 4),
})


@pytest.fixture(autouse=True)
def fresh_style():
    june.use()
    yield
    plt.close("all")


CASES = [
    lambda: june.bar(DF, "cat", "val", error="sd", title="Values by category"),
    lambda: june.bar(DF, "cat", "val", orient="h", title="Values by category"),
    lambda: june.bar(DF, "cat", "val", colour="grp", error="se", title="Values by category"),
    lambda: june.bar(DF, "cat", "val", color="grp", stack=True, title="Values by category"),
    lambda: june.line(DF, "year", "val", colour="cat", title="Values over time"),
    lambda: june.line(DF, "year", "val", band="ci", title="Values over time"),
    lambda: june.scatter(DF, "num", "val", fit="linear", title="Values against numbers"),
    lambda: june.scatter(DF, "num", "val", colour="grp", title="Values against numbers"),
    lambda: june.histogram(DF, "val", title="Values"),
    lambda: june.histogram(DF, "val", colour="grp", title="Values"),
    lambda: june.box(DF, "cat", "val", title="Values by category"),
    lambda: june.heatmap(DF, "cat", "grp", "val", labels=True, title="Mean value"),
    lambda: june.raincloud(DF, "cat", "val", title="Values by category"),
    lambda: june.raincloud(DF, "cat", "val", orient="h", title="Values by category"),
]


@pytest.mark.parametrize("make", CASES)
def test_every_chart_has_a_clean_layout(make):
    f = make()
    assert isinstance(f, june.Figure)
    assert core.check(f.fig, allow_on_data=f.allow_on_data) == []


def test_dumbbell_is_clean():
    wide = DF.groupby("cat", as_index=False).agg(before=("val", "min"), after=("val", "max"))
    f = june.dumbbell(wide, "cat", "before", "after", title="Range by category")
    assert core.check(f.fig) == []


def test_save_writes_the_current_figure(tmp_path):
    june.bar(DF, "cat", "val", title="Values by category")
    june.save(tmp_path / "bar.png", dpi=72)
    assert (tmp_path / "bar.png").exists()


def test_save_still_takes_a_matplotlib_figure(tmp_path):
    fig, ax = plt.subplots(figsize=(4, 3))
    ax.plot([0, 1], [0, 1])
    june.save(fig, tmp_path / "old.png", dpi=72)
    assert (tmp_path / "old.png").exists()


def test_unknown_column_suggests_the_nearest():
    with pytest.raises(june.JuneError, match="Did you mean 'val'"):
        june.bar(DF, "cat", "vals")


def test_column_must_be_a_name():
    with pytest.raises(june.JuneError, match="column name"):
        june.bar(DF, "cat", DF["val"])


def test_orient_accepts_long_and_short_names():
    for o in ("h", "hor", "horizontal"):
        f = june.bar(DF, "cat", "val", orient=o)
        assert f.ax.get_yticklabels()[0].get_text() == "Alpha"
    with pytest.raises(june.JuneError, match="orient"):
        june.bar(DF, "cat", "val", orient="sideways")


def test_stacked_bars_refuse_error_lines():
    with pytest.raises(june.JuneError, match="stacked"):
        june.bar(DF, "cat", "val", colour="grp", stack=True, error="sd")


def test_use_sets_default_palettes():
    june.use(colours={"Categorical": "botanical", "sequential": "sage", "diverging": ""})
    f = june.bar(DF, "cat", "val")
    first = matplotlib.colors.to_hex(f.ax.patches[0].get_facecolor())
    assert first == june.colours("botanical")[0]
    with pytest.raises(june.JuneError, match="sequential palette, not categorical"):
        june.use(colours={"categorical": "sage"})


def test_palette_dict_pins_entities():
    f = june.bar(DF, "cat", "val", colour="grp", palette={"South": "#990000"})
    cols = {matplotlib.colors.to_hex(p.get_facecolor()) for p in f.ax.patches}
    assert "#990000" in cols


def test_list_returns_names(capsys):
    assert "bar" in june.list("charts")
    assert "senate" in june.list("colours", kind="diverging")
    assert june.list("colors") == june.list("palettes")
    assert "direct" in june.list("legends")
    with pytest.raises(june.JuneError):
        june.list("fonts")


def test_unit_is_italic_after_the_label():
    f = june.bar(DF, "cat", "val", ylabel="Value", unit="per cent")
    assert f.ax.get_ylabel() == r"Value, $\mathit{per\ cent}$"


def test_numbers_use_separators_and_true_minus():
    fmt = june.charts._Numbers()
    fmt.set_locs([-2000, 0, 2000])
    assert fmt(-2000) == "−2,000"


def test_star_import_leaves_builtin_list_alone():
    ns = {}
    exec("from juneplot import *", ns)
    assert "list" not in ns


def test_horizontal_labels_follow_the_screen():
    f = june.bar(DF, "cat", "val", orient="h", xlabel="Value", unit="per cent", ylabel="Category")
    assert f.ax.get_xlabel() == r"Value, $\mathit{per\ cent}$"
    assert f.ax.get_ylabel() == "Category"
    f = june.box(DF, "cat", "val", orient="h", xlim=(0, 40))
    assert f.ax.get_xlim() == (0, 40)


def test_limits_on_the_category_axis_are_refused():
    with pytest.raises(june.JuneError, match="set the values with xlim="):
        june.bar(DF, "cat", "val", orient="h", ylim=(0, 40))
    with pytest.raises(june.JuneError, match="set the values with ylim="):
        june.bar(DF, "cat", "val", xlim=(0, 40))


def test_size_accepts_text():
    june.use(size="11")
    assert matplotlib.rcParams["font.size"] == 11
    with pytest.raises(june.JuneError, match="size="):
        june.use(size="big")


def test_colour_by_x_gives_each_bar_its_own_colour():
    f = june.bar(DF, "cat", "val", colour="cat", error="sd")
    cols = [matplotlib.colors.to_hex(p.get_facecolor()) for p in f.ax.patches]
    assert cols == june.colours("convocation", 4)
    assert f.ax.get_legend() is None and not f.fig.legends


def test_colour_by_x_refuses_stacking():
    with pytest.raises(june.JuneError, match="second column"):
        june.bar(DF, "cat", "val", colour="cat", stack=True)


def test_error_bars_have_caps():
    f = june.bar(DF, "cat", "val", error="sd")
    caps = [l for l in f.ax.lines if l.get_marker() in ("_", "|")]
    assert caps


def test_box_colours_each_box():
    f = june.box(DF, "cat", "val", colour="cat")
    assert core.check(f.fig) == []
    with pytest.raises(june.JuneError, match="each box"):
        june.box(DF, "cat", "val", colour="grp")


def test_use_sets_the_save_dpi(tmp_path):
    june.use(dpi=150)
    june.bar(DF, "cat", "val", title="Values")
    june.save(tmp_path / "bar.png")
    from PIL import Image
    w, _ = Image.open(tmp_path / "bar.png").size
    assert w == round(7.2 * 150)


def test_dot_zooms_in_and_bar_refuses_to():
    f = june.dot(DF, "cat", "val", colour="grp", error="se", title="Mean values")
    assert core.check(f.fig) == []
    assert f.ax.get_ylim()[0] > 0
    with pytest.raises(june.JuneError, match="june.dot"):
        june.bar(DF, "cat", "val", orient="v", ylim=(10, 30))


def test_inline_key_is_the_default_for_groups():
    f = june.bar(DF, "cat", "val", colour="grp", title="Values by category")
    leg = f.ax.get_legend()
    assert leg is not None and leg.get_title().get_text() == ""
    assert core.check(f.fig) == []


@pytest.mark.parametrize("style", ["inline", "keybox", "plate", "Key box", "inline key"])
def test_category_legend_styles(style):
    f = june.bar(DF, "cat", "val", colour="grp", legend=style, legend_title="Group", title="Values by category")
    assert core.check(f.fig) == []


def test_direct_labels_on_lines():
    f = june.line(DF, "year", "val", colour="cat", legend="direct", title="Values over time")
    assert {t.get_text() for t in f.ax.texts} == {"Alpha", "Beta", "Gamma", "Delta"}
    assert core.check(f.fig) == []


@pytest.mark.parametrize("style", ["classbar", "ladder"])
def test_class_legends(style):
    f = june.heatmap(DF, "cat", "grp", "val", legend=style, title="Mean value")
    assert core.check(f.fig) == []


def test_size_gets_nested_circles():
    f = june.scatter(DF, "num", "val", size="year", title="Values against numbers")
    assert any(a.get_label() == "juneplot-legend" for a in f.fig.axes)
    assert core.check(f.fig) == []


def test_legend_names_are_checked():
    with pytest.raises(june.JuneError, match="'inline'"):
        june.bar(DF, "cat", "val", colour="grp", legend="keys")


# notebook bars whose gap beside Architecture drew the key box in
NOTCH = pd.DataFrame({
    "programme": np.repeat(["Data Science", "Computer Science", "Economics", "Architecture", "Social Work"], 2),
    "school": np.tile(["Toronto", "Penn"], 5),
    "admitted": [100, 43, 29, 51, 77, 100, 73, 74, 94, 92],
})


def _clearance_pt(f, leg):
    f.fig.canvas.draw()
    mask = core.data_mask(f.fig, f.ax)
    bb = leg.get_window_extent()
    ys, xs = np.nonzero(mask)
    dx = np.maximum(0, np.maximum(bb.x0 - xs, xs - bb.x1))
    dy = np.maximum(0, np.maximum(bb.y0 - ys, ys - bb.y1))
    return np.hypot(dx, dy).min() * 72 / f.fig.dpi


def test_title_is_three_points_above_body():
    june.use(size=11)
    assert plt.rcParams["axes.titlesize"] == 14


@pytest.mark.parametrize("size", [9, 13])
@pytest.mark.parametrize("style", ["keybox", "plate"])
def test_framed_legend_keeps_clear_of_the_bars(style, size):
    june.use(size=size)
    f = june.bar(NOTCH, "programme", "admitted", colour="school", orient="h", legend=style,
                 title="Admission rate by programme")
    leg = f.ax.get_legend()
    assert f.ax.bbox.contains(*leg.get_window_extent().get_points().mean(axis=0))  # inside, not below
    assert _clearance_pt(f, leg) >= june.charts._clear_pt() - 0.5
    plain = june.bar(NOTCH, "programme", "admitted", colour="school", orient="h", legend=None)
    assert f.ax.get_xlim() == plain.ax.get_xlim()  # the value axis is not stretched
    assert core.check(f.fig) == []


def test_room_for_a_legend_keeps_the_bars_their_size():
    june.use(size=13)
    plain = june.bar(NOTCH, "programme", "admitted", colour="school", orient="h", legend=None)
    boxed = june.bar(NOTCH, "programme", "admitted", colour="school", orient="h", legend="keybox")
    slot = lambda f: f.ax.bbox.height / abs(np.diff(f.ax.get_ylim())[0])  # noqa: E731
    assert slot(boxed) == pytest.approx(slot(plain), rel=0.02)
    assert boxed.fig.get_figheight() > plain.fig.get_figheight()


def test_inline_key_clears_the_title_at_large_sizes():
    june.use(size=13)
    f = june.bar(NOTCH, "programme", "admitted", colour="school", orient="h",
                 title="Admission rate by programme")
    assert core.check(f.fig) == []


def test_raincloud_colours_each_category_and_has_no_legend():
    f = june.raincloud(DF, "cat", "val", title="Values by category")
    assert f.ax.get_legend() is None
    fills = {tuple(np.round(c.get_facecolor()[0][:3], 3)) for c in f.ax.collections if c.get_alpha() == 0.5}
    assert len(fills) == 4


def test_raincloud_refuses_another_colour_column():
    with pytest.raises(june.JuneError, match="colour='cat'"):
        june.raincloud(DF, "cat", "val", colour="grp")


def test_raincloud_is_listed(capsys):
    assert "raincloud" in june.list("charts")


@pytest.mark.parametrize("style", ["classbar", "ladder"])
def test_class_legends_fit_at_large_sizes(style):
    june.use(size=13)
    f = june.heatmap(DF, "cat", "grp", "val", legend=style, unit="per cent", title="Mean value")
    assert core.check(f.fig) == []


def test_heatmap_labels_never_show_minus_zero():
    d = pd.DataFrame({"a": ["p", "q", "r", "s"], "b": ["u"] * 4, "v": [-0.3, 4.0, -6.0, 2.0]})
    f = june.heatmap(d, "a", "b", "v", center=0, labels=True, format="{:.0f}")
    assert "−0" not in [t.get_text() for t in f.ax.texts]


def test_half_width_line_keeps_corner_labels_apart():
    d = pd.DataFrame({"year": np.tile(np.arange(2010, 2025), 2), "mode": np.repeat(["A", "B"], 15),
                      "v": np.r_[np.linspace(0, 1500, 15), np.linspace(200, 900, 15)]})
    f = june.line(d, "year", "v", colour="mode", width="half", title="Boardings")
    assert core.check(f.fig) == []


@pytest.mark.parametrize("off", [None, ""])
def test_none_or_empty_leaves_an_axis_untitled(off):
    f = june.bar(DF, "cat", "val", orient="v", xlabel=off, title="Values by category")
    assert f.ax.get_xlabel() == ""
    assert f.ax.get_ylabel() == "val"  # left out: the column name


def test_untitled_axis_still_shows_its_unit():
    f = june.scatter(DF, "num", "val", ylabel=None, yunit="per cent")
    assert "per" in f.ax.get_ylabel() and "val" not in f.ax.get_ylabel()


def test_list_errors(capsys):
    names = june.list("errors")
    out = capsys.readouterr().out
    assert {"column", "zero", "on data"} <= set(names)
    assert "JuneError" in out and "LayoutError" in out
    assert june.list("error") == names


@pytest.mark.parametrize("stat", ["count", "sum"])
def test_spread_is_refused_on_counts_and_sums(stat):
    with pytest.raises(june.JuneError, match=f"says nothing about a {stat}"):
        june.bar(DF, "cat", "val", stat=stat, error="ci")
    with pytest.raises(june.JuneError, match="band="):
        june.line(DF, "year", "val", stat=stat, band="sd")


def test_spread_still_works_on_means_and_medians():
    june.bar(DF, "cat", "val", stat="median", error="se")
    june.dot(DF, "cat", "val", error="sd")


def _stats_text(f):
    cax = [a for a in f.fig.axes if a.get_label() == "juneplot-legend"][-1]
    return [t.get_text() for t in cax.texts]


def test_linear_fit_always_shows_r2_and_nothing_else_by_default():
    f = june.scatter(DF, "num", "val", fit="linear", title="Values against numbers")
    r = np.corrcoef(DF["num"], DF["val"])[0, 1]
    assert f.stats[0]["r2"] == pytest.approx(r * r)
    (text,) = _stats_text(f)
    assert text.startswith("R² = ") and "n =" not in text and "p" not in text
    assert core.check(f.fig) == []


def test_n_and_p_are_options():
    f = june.scatter(DF, "num", "val", fit="linear", show_n=True, show_p=True)
    (text,) = _stats_text(f)
    assert "n = 80" in text and "p " in text


def test_exponential_fit_is_on_log_y_and_needs_positive_y():
    d = pd.DataFrame({"x": np.arange(30.0), "y": 5 * np.exp(0.1 * np.arange(30.0))})
    f = june.scatter(d, "x", "y", fit="exponential")
    assert f.stats[0]["r2"] == pytest.approx(1.0) and "(log y)" in _stats_text(f)[0]
    with pytest.raises(june.JuneError, match="above zero"):
        june.scatter(d.assign(y=d["y"] - 10), "x", "y", fit="exponential")


def test_logistic_fit_needs_two_outcomes_and_shows_pseudo_r2():
    rng = np.random.default_rng(5)
    x = rng.uniform(2, 4, 300)
    d = pd.DataFrame({"gpa": x, "admitted": np.where(rng.uniform(size=300) < 1 / (1 + np.exp(-3 * (x - 3))), 100, 0)})
    f = june.scatter(d, "gpa", "admitted", fit="logistic")
    assert 0 < f.stats[0]["pseudo_r2"] < 1 and f.stats[0]["slope"] > 0
    assert _stats_text(f)[0].startswith("pseudo R² = ")
    assert f.ax.get_ylim()[0] > -10  # hugs the outcomes
    with pytest.raises(june.JuneError, match="exactly two values"):
        june.scatter(DF, "num", "val", fit="logistic")


def test_fit_by_group_gives_one_line_and_statistic_per_group():
    f = june.scatter(DF, "num", "val", colour="grp", fit="linear", fit_by_group=True)
    assert [r["group"] for r in f.stats] == ["North", "South"]
    assert [t.split(":")[0] for t in _stats_text(f)] == ["North", "South"]
    with pytest.raises(june.JuneError, match="fit_by_group"):
        june.scatter(DF, "num", "val", fit="linear", fit_by_group=True)


def test_spearman_shows_rho_without_a_line():
    f = june.scatter(DF, "num", "val", corr="spearman")
    assert _stats_text(f)[0].startswith("ρ = ") and not f.ax.lines
    with pytest.raises(june.JuneError, match="R², which is r squared"):
        june.scatter(DF, "num", "val", corr="pearson")
    with pytest.raises(june.JuneError, match="'linear', 'exponential', 'logistic'"):
        june.scatter(DF, "num", "val", fit="loess")


def test_list_fits(capsys):
    names = june.list("fit")
    assert names[:3] == ["linear", "exponential", "logistic"] and "spearman" in names
    assert june.list("fits") == names


def test_bars_never_end_on_the_axis_limit():
    d = pd.DataFrame({"k": ["a", "b", "c"], "v": [50.0, 20.0, 35.0]})
    f = june.bar(d, "k", "v", orient="v")
    assert f.ax.get_ylim()[1] > 50


def test_x_axis_ends_on_a_minor_grid_line_a_whole_cell_out():
    d = pd.DataFrame({"x": np.linspace(0, 90, 40), "y": np.linspace(-3, 3, 40)})
    f = june.scatter(d, "x", "y", title="Edges")
    lo, hi = f.ax.get_xlim()
    majors = f.ax.xaxis.get_majorticklocs()
    step = majors[1] - majors[0]
    assert lo < 0 and (0 - lo) == pytest.approx(step / 2)  # one whole minor cell before 0
    assert ((hi - majors[0]) / (step / 2)) % 1 == pytest.approx(0, abs=1e-9)
    assert core.check(f.fig) == []


def test_long_names_break_into_lines_and_bars_stay_vertical(tmp_path):
    names = ["Reading a novel by the window", "Baking bread from scratch", "Watching an old film series",
             "Doing a large jigsaw puzzle", "Calling a friend for a long chat"]
    f = june.bar(pd.DataFrame({"k": names, "v": [64, 18, 41, 77, 29]}), "k", "v", ylabel="Share")
    assert f.ax.get_ylabel() == "Share" and len(f.ax.get_xticklabels()) == 5  # categories on x
    breaks = [t.get_text().count("\n") for t in f.ax.get_xticklabels()]
    assert 1 <= max(breaks) <= 2  # a name that fits stays on one line
    assert {t.get_rotation() for t in f.ax.get_xticklabels()} == {0}
    f.save(tmp_path / "long.png")


def test_names_that_do_not_break_are_turned_and_too_many_are_refused(tmp_path):
    f = june.bar(pd.DataFrame({"k": [f"neighbourhood-{i}" for i in range(12)], "v": range(1, 13)}), "k", "v")
    assert {t.get_rotation() for t in f.ax.get_xticklabels()} == {45}
    f.save(tmp_path / "turned.png")
    f = june.bar(pd.DataFrame({"k": [f"category {i}" for i in range(70)], "v": 1}), "k", "v")
    with pytest.raises(core.LayoutError, match="orient='h'"):
        f.save(tmp_path / "many.png")


def test_ink_follows_dark_paper():
    june.use(paper="dark")
    light = mpl.colors.to_rgb(plt.rcParams["text.color"])
    f = june.line(DF, "year", "val", colour="grp", legend="direct")
    assert all(mpl.colors.to_rgb(t.get_color()) == light for t in f.ax.texts)
    f = june.bar(DF, "cat", "val", error="sd")
    caps = [c for c in f.ax.lines if c.get_marker() not in (None, "None", "")]
    assert caps and all(mpl.colors.to_rgb(c.get_markeredgecolor()) == light for c in caps)


def _bar_texts(f):
    return [t.get_text() for t in f.ax.texts]


@pytest.mark.parametrize("barlabels", [True, "top", (True, "top"), "center", "bottom", "outside"])
def test_barlabels_vertical(barlabels):
    d = pd.DataFrame({"k": ["a", "b", "c"], "v": [12.0, 30.0, 21.0]})
    f = june.bar(d, "k", "v", barlabels=barlabels, title="Values")
    assert _bar_texts(f) == ["12", "30", "21"]
    assert core.check(f.fig, allow_on_data=f.allow_on_data) == []


def test_barlabels_horizontal_and_format():
    d = pd.DataFrame({"k": ["a", "b"], "v": [21.44, 33.33]})
    f = june.bar(d, "k", "v", orient="h", barlabels="right", label_format="{:.1f}%")
    assert _bar_texts(f) == ["21.4%", "33.3%"]


def test_barlabels_false_or_tuple_false_draws_nothing():
    for off in (False, (False, "top")):
        assert _bar_texts(june.bar(DF, "cat", "val", barlabels=off)) == []


def test_barlabels_places_follow_the_orientation():
    with pytest.raises(june.JuneError, match="for horizontal bars; with orient='v'"):
        june.bar(DF, "cat", "val", barlabels="left")
    with pytest.raises(june.JuneError, match="for vertical bars; with orient='h'"):
        june.bar(DF, "cat", "val", orient="h", barlabels="top")


def test_barlabels_refused_with_error_bars_and_on_dots():
    with pytest.raises(june.JuneError, match="error bars"):
        june.bar(DF, "cat", "val", error="sd", barlabels=True)
    with pytest.raises(june.JuneError, match="june.bar"):
        june.dot(DF, "cat", "val", barlabels=True)


def test_outside_labels_stay_inside_the_chart():
    d = pd.DataFrame({"k": ["a", "b"], "v": [100.0, 40.0]})
    f = june.bar(d, "k", "v", barlabels="outside", height=2.4)
    f.fig.canvas.draw()
    top = max(t.get_window_extent().y1 for t in f.ax.texts)
    assert top <= f.ax.bbox.y1
    assert core.check(f.fig, allow_on_data=f.allow_on_data) == []


def test_histogram_gaps_kde_mean_median():
    f = june.histogram(DF, "val", gaps=False, kde=True, mean=True, median=True, title="Values")
    assert all(p.get_linewidth() == 0 for p in f.ax.patches)
    leg = f.ax.get_legend()
    assert [t.get_text() for t in leg.get_texts()] == ["Mean", "Median"]
    assert len(f.ax.lines) == 3  # the kde curve and two vertical lines
    assert core.check(f.fig) == []


def test_keybox_prefers_one_row_and_the_axis_line_stops_at_the_data():
    june.use(size=13)
    f = june.bar(NOTCH, "programme", "admitted", colour="school", orient="h", legend="keybox")
    leg = f.ax.get_legend()
    assert leg._ncols == 2  # both keys side by side
    lo, hi = f.ax.spines["left"].get_bounds()
    assert sorted((lo, hi)) == sorted((-0.6, 4.6))  # the band above the bars has no axis line


def test_a_refused_call_leaves_no_figure_open():
    before = len(plt.get_fignums())
    with pytest.raises(june.JuneError):
        june.bar(DF, "cat", "val", legend="keys")
    assert len(plt.get_fignums()) == before


def _grid_ends_px(ax, axis):
    """Low and high pixel where the axis's grid lines are cut, one pair per drawn line."""
    out = []
    for t in axis.get_major_ticks() + axis.get_minor_ticks():
        box, line = t.gridline.get_clip_box(), t.gridline.get_window_extent()
        out.append((max(box.y0, line.y0), min(box.y1, line.y1)) if axis is ax.xaxis
                   else (max(box.x0, line.x0), min(box.x1, line.x1)))
    return out


@pytest.mark.parametrize("style", ["keybox", "plate"])
def test_grid_lines_stop_at_the_data_below_a_legend_band(style):
    june.use(size=13)
    f = june.bar(NOTCH, "programme", "admitted", colour="school", orient="h", legend=style)
    f.fig.canvas.draw()
    lo, hi = sorted(f.ax.transData.transform([(0, v) for v in f.ax.spines["left"].get_bounds()])[:, 1])
    assert hi < f.ax.bbox.y1 - 10
    ends = _grid_ends_px(f.ax, f.ax.xaxis)
    assert ends and all(abs(b - hi) < 1 and abs(a - lo) < 1 for a, b in ends)


def test_grid_lines_run_full_height_without_a_band():
    f = june.bar(NOTCH, "programme", "admitted", colour="school", orient="h", legend="inline")
    f.fig.canvas.draw()
    assert all(abs(b - f.ax.bbox.y1) < 1 for _, b in _grid_ends_px(f.ax, f.ax.xaxis))


def test_a_second_band_keeps_the_axis_line_at_the_data():
    f = june.bar(NOTCH, "programme", "admitted", colour="school", orient="h", legend=None)
    ax, lim = f.ax, f.ax.get_ylim()
    for _ in range(2):
        x, y = june.charts._room_for(ax, 0.9 * ax.bbox.width, 40)
        cax = f.fig.add_axes([*f.fig.transFigure.inverted().transform(ax.transAxes.transform((x, y))),
                              0.5, 40 / f.fig.bbox.height])
        cax.set_label("juneplot-legend")
    assert sorted(ax.spines["left"].get_bounds()) == pytest.approx(sorted(lim))


@pytest.mark.parametrize("size", [9, 13])
def test_crowded_direct_labels_keep_the_checked_gap(size):
    june.use(size=size)
    df = pd.DataFrame({"year": [2000, 2001] * 6, "name": np.repeat(list("ABCDEF"), 2),
                       "v": [1, 50, 2, 50.2, 3, 50.4, 4, 50.6, 90, 50.8, 80, 51]})
    f = june.line(df, "year", "v", colour="name", legend="direct")
    assert core.check(f.fig) == []


def test_a_notebook_chart_is_shown_and_can_still_be_saved(monkeypatch, tmp_path):
    monkeypatch.setattr(june.charts, "_in_notebook", lambda: True)
    f = june.bar(DF, "cat", "val", title="Values")
    assert f.shown
    assert f.save(tmp_path / "bar.png").exists()


HEAT = pd.DataFrame({"r": np.repeat(list("ABCDE"), 6), "c": np.tile(range(6), 5), "v": np.linspace(-30, 42, 30)})


def _legend_axes(f):
    return next(a for a in f.fig.axes if a.get_label() == "juneplot-legend")


def _assert_text_apart(f):
    boxes = [t.get_window_extent() for t in _legend_axes(f).texts if t.get_text()]
    assert not any(a.overlaps(b) for i, a in enumerate(boxes) for b in boxes[i + 1:])


@pytest.mark.parametrize("size", [9, 13])
@pytest.mark.parametrize("style", ["colourbar", "ruler", "histogram", "dotstrip", "wedge", "ledger", "polarity", "sigma"])
def test_value_legends_on_a_heatmap(style, size):
    june.use(size=size)
    f = june.heatmap(HEAT, "c", "r", "v", center=0, legend=style, title="Values")
    assert core.check(f.fig) == []
    _assert_text_apart(f)


@pytest.mark.parametrize("style", ["Hairline colourbar", "colorbar", "ruler", "histogram legend", "dot strip", "wedge",
                                   "ledger"])
def test_value_legends_on_a_scatter(style):
    f = june.scatter(DF, "num", "val", colour="num", legend=style, title="Values")
    assert core.check(f.fig) == []
    _assert_text_apart(f)


def test_ledger_counts_every_value():
    f = june.heatmap(HEAT, "c", "r", "v", legend="ledger")
    texts = [t.get_text() for t in _legend_axes(f).texts]
    assert sum(int(t) for t in texts if t.isdigit()) == len(HEAT)


def test_smooth_legends_make_the_colours_continuous():
    many = june.heatmap(HEAT, "c", "r", "v", legend="colourbar").ax.collections[0]
    few = june.heatmap(HEAT, "c", "r", "v").ax.collections[0]
    shades = [len(np.unique(m.to_rgba(m.get_array().ravel()), axis=0)) for m in (many, few)]
    assert shades[0] == len(HEAT) and shades[1] <= 9
    with pytest.raises(june.JuneError, match="breaks="):
        june.heatmap(HEAT, "c", "r", "v", legend="ruler", breaks=[-30, 0, 30, 60])


def test_sigma_classes_are_one_standard_deviation_wide():
    f = june.heatmap(HEAT, "c", "r", "v", center=6, legend="sigma")
    assert np.diff(f.ax.collections[0].norm.boundaries) == pytest.approx(HEAT["v"].std())


@pytest.mark.parametrize("style", ["polarity", "sigma"])
def test_diverging_legends_need_a_centre(style):
    with pytest.raises(june.JuneError, match="center="):
        june.heatmap(HEAT, "c", "r", "v", legend=style)
    with pytest.raises(june.JuneError, match="center="):
        june.scatter(DF, "num", "val", colour="num", legend=style)


# june.multipanel

EARLY, LATE = DF[DF["year"] < 2011], DF[(DF["year"] >= 2011) & (DF["cat"] != "Alpha")]


def _pair(**kw):
    return (june.line(EARLY, "year", "val", colour="cat", title="Before", **kw),
            june.line(LATE, "year", "val", colour="cat", title="After", **kw))


def _part(m, name):
    return [p for p, _, _ in m.parts if getattr(p, "name", None) == name]


def _line_colours(f):
    return [mpl.colors.to_hex(ln.get_color()) for ln in f.ax.lines]


def _places(m):
    return [(round(x, 2), round(y, 2)) for p, x, y in m.parts if p in m.panels]


def test_multipanel_lays_out_rows():
    a, b = _pair()
    c = june.histogram(DF, "val")
    across, down, mixed = june.multipanel(a, b, c), june.multipanel([a], [b], [c]), june.multipanel([a, b], c)
    assert len({y for _, y in _places(across)}) == 1 and len({x for x, _ in _places(across)}) == 3
    assert len({x for x, _ in _places(down)}) == 1 and len({y for _, y in _places(down)}) == 3
    first, second, third = _places(mixed)
    assert first[1] == second[1] < third[1] and third[0] == first[0]
    assert mixed.panels[2].fig.get_figwidth() > 1.9 * mixed.panels[0].fig.get_figwidth()


@pytest.mark.parametrize("size", [9, 13])
def test_multipanel_lines_up_the_plot_areas(size):
    june.use(size=size)
    m = june.multipanel(june.bar(DF, "cat", "val", title="Bars"), june.histogram(DF, "val"), title="Both")
    assert m.check() == []
    a, b = (june.multipanel.__globals__["_margins"](f) for f in m.panels)
    assert a[2:] == pytest.approx(b[2:], abs=0.02)


def test_one_legend_for_all_and_one_colour_per_category():
    a, b = _pair()
    m = june.multipanel(a, b, legend="inline", title="Values")
    assert all(f.ax.get_legend() is None for f in m.panels)
    leg = _part(m, "the shared legend")[0].fig.axes[0].get_legend()
    assert [t.get_text() for t in leg.get_texts()] == ["Alpha", "Beta", "Gamma", "Delta"]
    assert _line_colours(m.panels[1]) == _line_colours(m.panels[0])[1:]  # After has no Alpha
    assert m.check() == []


def test_automatic_legend_is_shared_only_for_the_same_column():
    a, b = _pair()
    other = june.histogram(DF, "val", colour="grp")
    assert len(_part(june.multipanel(a, b), "the shared legend")) == 1
    apart = june.multipanel(a, other)
    assert not _part(apart, "the shared legend") and all(f.ax.get_legend() for f in apart.panels)
    own = june.line(EARLY, "year", "val", colour="cat", legend="keybox")
    assert not _part(june.multipanel(own, b), "the shared legend")


def test_multipanel_legend_each_and_none():
    a, b = _pair()
    assert all(f.ax.get_legend() for f in june.multipanel(a, b, legend="each").panels)
    none = june.multipanel(a, b, legend=None)
    assert not any(f.ax.get_legend() for f in none.panels) and not _part(none, "the shared legend")


def test_one_legend_names_different_groups_in_different_colours():
    a, _ = _pair()
    m = june.multipanel(a, june.histogram(DF, "val", colour="grp", mean=True), legend="plate")
    leg = _part(m, "the shared legend")[0].fig.axes[0].get_legend()
    assert [t.get_text() for t in leg.get_texts()] == ["Alpha", "Beta", "Gamma", "Delta", "North", "South", "Mean"]
    assert len({mpl.colors.to_hex(h.get_color()) for h in leg.legend_handles[:6]}) == 6


@pytest.mark.parametrize("style", ["auto", "classbar", "ladder", "ruler", "ledger", "histogram"])
def test_panels_share_one_number_scale(style):
    low, high = HEAT[HEAT["v"] < 0], HEAT[HEAT["v"] >= 0]
    m = june.multipanel(june.heatmap(low, "c", "r", "v"), june.heatmap(high, "c", "r", "v"), legend=style)
    one, two = (f.ax.collections[0].norm for f in m.panels)
    assert one is two and one.vmin <= HEAT["v"].min() and one.vmax >= HEAT["v"].max()
    assert len(_part(m, "the shared legend")) == 1 and m.check() == []


def test_multipanel_titles_letters_and_shared_axis_title():
    a, b = _pair()
    m = june.multipanel(a, b, title="Values", ylabel="Mass", unit="kg", letters=True)
    assert [f.ax.get_title() for f in m.panels] == ["(a) Before", "(b) After"]
    assert [f.ax.get_ylabel() for f in m.panels] == ["", ""]
    assert _part(m, "the main title") and _part(m, "the shared y title")


def test_narrow_panels_keep_every_category_name():
    long = DF.assign(cat=DF["cat"] + " something colony")
    m = june.multipanel(*[june.bar(long, "cat", "val") for _ in range(3)])
    assert m.check() == []
    assert [t.get_text() for t in m.panels[0].ax.get_xticklabels()] == list(long["cat"].unique())


def test_multipanel_saves_at_size_and_leaves_the_charts_alone(tmp_path):
    from PIL import Image
    a, b = _pair()
    before = a.fig.get_size_inches().tolist()
    m = june.multipanel(a, b, height=3.5)
    june.save(tmp_path / "both.png", dpi=100)
    assert m.size == pytest.approx((7.2, 3.5), abs=0.02)
    assert Image.open(tmp_path / "both.png").size == tuple(round(s * 100) for s in m.size)
    assert a.fig.get_size_inches().tolist() == before and a.ax.get_legend()


@pytest.mark.parametrize("call, words", [
    (lambda a, b: june.multipanel(), "charts in every row"),
    (lambda a, b: june.multipanel(a, DF), "takes june charts, not DataFrame"),
    (lambda a, b: june.multipanel(june.multipanel(a, b), a), "inside another"),
    (lambda a, b: june.multipanel(a, b, legend="direct"), "belongs to one chart"),
    (lambda a, b: june.multipanel(a, b, legend="classbar"), "coloured by a number"),
    (lambda a, b: june.multipanel(a, b, legend="fancy"), "june.list"),
    (lambda a, b: june.multipanel(june.histogram(DF, "val"), legend="inline"), "nothing to name"),
    (lambda a, b: june.multipanel(june.scatter(DF, "num", "val", colour="num"),
                                  june.scatter(DF, "num", "val", colour="val"), legend="ruler"), "one variable"),
    (lambda a, b: june.multipanel([a], [b], height=2), "too short"),
])
def test_multipanel_refusals_say_what_to_do(call, words):
    a, b = _pair()
    with pytest.raises(june.JuneError, match=words):
        call(a, b)


def _title_offset(leg):
    """Title centre minus key centre, in points, inside a legend."""
    leg.figure.canvas.draw()
    keys = [t.get_window_extent() for t in leg.get_texts()] + [h.get_window_extent() for h in leg.legend_handles]
    title = leg.get_title().get_window_extent()
    mid = (min(k.x0 for k in keys) + max(k.x1 for k in keys)) / 2
    return ((title.x0 + title.x1) / 2 - mid) * 72 / leg.figure.dpi


@pytest.mark.parametrize("style", ["inline", "keybox", "plate"])
def test_legend_title_is_centred_unless_placed(style):
    def leg(title):
        return june.bar(DF, "cat", "val", colour="grp", legend=style, legend_title=title).ax.get_legend()
    assert abs(_title_offset(leg("Site"))) < 3
    assert _title_offset(leg(("Site", "left"))) < -8 and _title_offset(leg(("Site", "right"))) > 8
    a, b = _pair()
    shared = [june.multipanel(a, b, legend=style, legend_title=t) for t in ("Site", ("Site", "left"))]
    mid, left = (_title_offset(_part(m, "the shared legend")[0].fig.axes[0].get_legend()) for m in shared)
    assert abs(mid) < 3 and left < -8


def test_legend_title_place_refusals():
    with pytest.raises(june.JuneError, match="'left', 'center' or 'right'"):
        june.bar(DF, "cat", "val", colour="grp", legend_title=("Site", "top"))
    with pytest.raises(june.JuneError, match="legends of groups"):
        june.heatmap(HEAT, "c", "r", "v", legend_title=("Value", "left"))


@pytest.mark.parametrize("call", [
    lambda df: june.bar(df, "cat", "val", error="sd"),
    lambda df: june.dot(df, "cat", "val", error="ci"),
    lambda df: june.line(df, "cat", "val", band="se"),
])
def test_a_spread_of_single_rows_is_refused(call):
    one = DF.drop_duplicates("cat")
    with pytest.raises(june.JuneError, match="only one of each"):
        call(one)
    with pytest.raises(june.JuneError, match="give it another name"):
        call(one.assign(sd=1, ci=1, se=1))


@pytest.mark.parametrize("engine", ["constrained", "tight"])
def test_the_check_works_under_a_layout_engine(engine):
    fig, ax = plt.subplots(figsize=(4, 3), layout=engine)
    ax.bar(["a", "b"], [3, 4])
    ax.set_xlabel("Categories")
    ax.set_ylabel("Values")
    assert core.check(fig) == []
    before = ax.get_position().bounds
    core.data_mask(fig, ax)
    fig.canvas.draw()
    assert ax.get_position().bounds == pytest.approx(before)
    assert type(fig.get_layout_engine()).__name__.lower().startswith(engine)


def test_map_furniture_shows_outside_the_map():
    fig, ax = plt.subplots(figsize=(4, 4))
    fig.subplots_adjust(bottom=0.25)
    ax.set_axis_off()
    fig.canvas.draw()
    blank = np.asarray(fig.canvas.buffer_rgba()).copy()
    core.scalebar(ax, 0.4, "10 km", xy=(0.05, -0.12))
    fig.canvas.draw()
    below = int(fig.bbox.height * 0.8)
    assert (np.asarray(fig.canvas.buffer_rgba())[below:] != blank[below:]).sum() > 200


@pytest.mark.parametrize("draw", [
    lambda d: june.bar(d, x="k", y="v", barlabels=True), lambda d: june.heatmap(d, x="k", y="j", value="v"),
    lambda d: june.scatter(d, x="v", y="w", colour="w", fit="linear"), lambda d: june.bar(d, x="k", y="v", colour="k", legend="plate"),
    lambda d: june.multipanel(june.bar(d, x="k", y="v"), june.heatmap(d, x="k", y="j", value="v"))])
def test_charts_work_before_june_use(draw):
    d = pd.DataFrame({"k": list("abcd"), "j": list("xyxy"), "v": [1.0, 2.5, 3.0, 4.5], "w": [2.0, 2.2, 3.9, 4.0]})
    mpl.rcdefaults()
    assert draw(d).check() == []
    assert mpl.rcParams["legend.fontsize"] == 8


def test_a_chart_keeps_the_style_already_set():
    june.use(size=12, paper="cream")
    before = dict(mpl.rcParams)
    june.bar(pd.DataFrame({"k": list("ab"), "v": [1, 2]}), x="k", y="v")
    assert dict(mpl.rcParams) == before


def test_error_caps_stay_small():
    d = pd.DataFrame({"k": list("ab"), "v": [10.0, 12.0], "e": [2.0, 3.0]})
    for width in ("full", "half"):
        caps = [c for c in june.bar(d, x="k", y="v", error="e", width=width).ax.lines if c.get_marker() in ("_", "|")]
        assert caps and all(c.get_markersize() <= 6 and c.get_markeredgewidth() < 1 for c in caps)


GAPPY = pd.DataFrame({"k": list("abc"), "v": [3.0, np.nan, 5.0], "w": [1.0, 2.0, 3.0]})
BY_CHART = {
    "bar": lambda d: june.bar(d, x="k", y="v"),
    "dot": lambda d: june.dot(d, x="k", y="v"),
    "line": lambda d: june.line(d, x="w", y="v"),
    "scatter": lambda d: june.scatter(d, x="w", y="v"),
    "histogram": lambda d: june.histogram(d, x="v"),
    "box": lambda d: june.box(d, x="k", y="v"),
    "raincloud": lambda d: june.raincloud(d, x="k", y="v"),
    "dumbbell": lambda d: june.dumbbell(d, x="k", start="w", end="v"),
    "heatmap": lambda d: june.heatmap(d, x="k", y="w", value="v"),
}


@pytest.mark.parametrize("name", BY_CHART)
def test_data_with_nothing_to_draw_is_refused(name):
    with pytest.raises(june.JuneError, match="no rows"):
        BY_CHART[name](GAPPY.iloc[:0])
    with pytest.raises(june.JuneError, match="missing"):
        BY_CHART[name](GAPPY.assign(v=np.nan))
    assert not plt.get_fignums()


@pytest.mark.parametrize("name", [k for k in BY_CHART if k != "heatmap"])
def test_infinite_values_are_refused(name):
    with pytest.raises(june.JuneError, match="'v' holds infinite values"):
        BY_CHART[name](GAPPY.assign(v=[1.0, np.inf, 2.0]))


def test_columns_never_filled_in_together_are_refused():
    d = pd.DataFrame({"x": [1.0, np.nan], "y": [np.nan, 2.0]})
    with pytest.raises(june.JuneError, match="no row has"):
        june.scatter(d, x="x", y="y")


def test_a_missing_bar_keeps_its_place():
    for stat in ("mean", "sum"):
        f = june.bar(GAPPY, x="k", y="v", stat=stat, barlabels=True)
        assert [t.get_text() for t in f.ax.get_xticklabels()] == ["a", "b", "c"]
        assert sorted(t.get_text() for t in f.ax.texts) == ["3", "5"]


def test_direct_labels_sit_at_the_last_known_value():
    d = pd.DataFrame({"x": [1, 2, 3] * 2, "g": list("aaabbb"), "v": [1.0, 2, np.nan, 3, 4, 5]})
    f = june.line(d, x="x", y="v", colour="g", legend="direct")
    assert sorted(t.get_text() for t in f.ax.texts) == ["a", "b"]
    assert f.check() == []


@pytest.mark.parametrize("value", [0.0, 1.0, 37.2, 0.004, -12.0, 5e6])
@pytest.mark.parametrize("breaks", [None, "quantiles", "jenks"])
def test_one_value_everywhere_gets_round_classes(value, breaks):
    edges = charts._class_edges(np.full(9, value), breaks, 7)
    assert 3 <= len(edges) - 1 <= 9
    assert edges[0] <= value <= edges[-1]
    assert all(len(charts._edge_fmt(edges).format(e)) < 12 for e in edges)


@pytest.mark.parametrize("value", [0.0, 3.0, 4000.0])
def test_a_raincloud_of_one_value_shows_its_whole_shape(value):
    f = june.raincloud(DF.assign(val=value), x="cat", y="val")
    lo, hi = f.ax.get_ylim()
    cloud = max(f.ax.lines, key=lambda q: len(q.get_ydata()))
    assert lo <= min(cloud.get_ydata()) and max(cloud.get_ydata()) <= hi


@pytest.mark.parametrize("edges, want", [
    ([0, 0.25, 0.5, 0.75, 1], "0.00 0.25 0.50 0.75 1.00"), ([0.925, 0.95, 0.975], "0.925 0.950 0.975"), ([0, 0.5, 1], "0.0 0.5 1.0"),
    ([0, 0.1, 0.2], "0.0 0.1 0.2"), ([0, 0.01, 0.02], "0.00 0.01 0.02"), ([0, 2.5, 5], "0.0 2.5 5.0"), ([1 / 3, 2 / 3, 1], "0.3 0.7 1.0"),
])
def test_class_labels_are_not_rounded(edges, want):
    fmt = charts._edge_fmt(edges)
    assert " ".join(fmt.format(e) for e in edges) == want


MONTHS = ["Jan", "Mar", "May", "Jul", "Sep", "Nov"]
TEMPS = pd.DataFrame({"month": np.repeat(MONTHS, 150),
                      "temp": np.concatenate([np.random.default_rng(5).normal(m, 4.5, 150) for m in (-6, 2, 13, 22, 16, 5)])})


def _ridges(f):
    """Baseline and highest point of each ridge, in rows, from the top."""
    return [(p.get_datalim(f.ax.transData).y1, p.get_datalim(f.ax.transData).y0) for p in f.ax.collections]


@pytest.mark.parametrize("size", [9, 13])
@pytest.mark.parametrize("options", [{}, dict(width="half"), dict(overlap=0.8), dict(colour="month"), dict(bandwidth=1), dict(xlim=(-10, 30))])
def test_ridgelines_are_clean(size, options):
    june.use(size=size)
    f = june.ridgeline(TEMPS, x="temp", y="month", title="Temperature", unit="°C", **options)
    assert f.check() == []


def test_ridges_run_down_the_page_on_one_scale():
    f = june.ridgeline(TEMPS, x="temp", y="month", overlap=2)
    lo, hi = f.ax.get_ylim()
    assert lo > hi and [t.get_text() for t in f.ax.get_yticklabels()] == MONTHS
    ridges = _ridges(f)
    assert [round(b, 6) for b, _ in ridges] == list(range(6))
    assert max(b - top for b, top in ridges) == pytest.approx(2)
    order = [c.get_zorder() for c in f.ax.collections]
    assert order == sorted(order) and len(set(order)) == 6
    assert len({tuple(c.get_facecolor()[0]) for c in f.ax.collections}) == 1
    x0, x1 = f.ax.get_xlim()
    assert x0 < TEMPS.temp.min() and TEMPS.temp.max() < x1


def test_ridgeline_order_and_colours():
    f = june.ridgeline(TEMPS, x="temp", y="month", order=MONTHS[::-1], colour="month")
    assert [t.get_text() for t in f.ax.get_yticklabels()] == MONTHS[::-1]
    assert mpl.colors.to_hex(f.ax.collections[1].get_facecolor()[0]) == core.colors("convocation")[1]


def test_ridgeline_in_a_multipanel():
    a = june.ridgeline(TEMPS, x="temp", y="month")
    assert june.multipanel(a, june.box(TEMPS, x="month", y="temp")).check() == []


@pytest.mark.parametrize("options, words", [
    (dict(x="month", y="temp"), "x= takes the numbers"),
    (dict(x="temp", y="month", overlap=0), "overlap="),
    (dict(x="temp", y="month", overlap="high"), "overlap="),
    (dict(x="temp", y="month", bandwidth=-1), "bandwidth="),
    (dict(x="temp", y="month", ylim=(0, 1)), "xlim="),
    (dict(x="temp", y="month", colour="temp"), "colour='month'"),
])
def test_ridgeline_refusals(options, words):
    with pytest.raises(june.JuneError, match=words):
        june.ridgeline(TEMPS, **options)


def test_a_ridge_needs_values_that_differ():
    d = pd.concat([TEMPS, pd.DataFrame({"month": ["Dec"], "temp": [1.0]})])
    with pytest.raises(june.JuneError, match="'Dec'"):
        june.ridgeline(d, x="temp", y="month")
    assert june.ridgeline(d, x="temp", y="month", bandwidth=2).check() == []


# dates

def _days(n=40):
    d = pd.DataFrame({"date": pd.date_range("2023-01-05", periods=n, freq="11D")})
    return d.assign(y=np.arange(n) * 0.5 + 3 + np.sin(np.arange(n)), g=["a", "b"] * (n // 2))


@pytest.mark.parametrize("form", ["%Y-%m-%d", "%Y/%m/%d", "%d %b %Y", "%B %d, %Y", "%Y-%m-%dT%H:%M:%SZ"])
def test_dates_written_as_text_are_read(form):
    d = _days()
    d["when"] = d.date.dt.strftime(form)
    for draw in (june.line, june.scatter):
        f, plain = draw(d, "when", "y"), draw(d, "date", "y", xlabel="when")
        assert f.ax.get_xlim() == pytest.approx(plain.ax.get_xlim())
        assert f.check() == []


def test_a_fit_on_dates_counts_days():
    d = _days()
    f = june.scatter(d, "date", "y", fit="linear", corr="spearman")
    want = june.scatter(d.assign(day=(d.date - d.date.min()).dt.days), "day", "y", fit="linear", corr="spearman")
    for k in ("slope", "intercept", "r2", "p", "rho"):
        assert f.stats[0][k] == pytest.approx(want.stats[0][k], abs=1e-9)
    assert f.check() == []
    assert june.scatter(d, "date", "y", colour="g", fit="linear", fit_by_group=True).check() == []


def test_dates_that_cannot_be_read_one_way():
    d = _days()
    with pytest.raises(june.JuneError, match="day or the month"):
        june.line(d.assign(when=d.date.dt.strftime("%d/%m/%Y")), "when", "y")
    with pytest.raises(june.JuneError, match="x='date'"):
        june.scatter(d, "y", "date")
    seasons = pd.DataFrame({"s": ["2010-11", "2011-12"], "y": [1, 2]})
    assert [t.get_text() for t in june.line(seasons, "s", "y").ax.get_xticklabels()] == ["2010-11", "2011-12"]


@pytest.mark.parametrize("width", ["full", "half"])
def test_the_first_date_keeps_clear_of_the_y_labels(width):
    assert june.line(_days(), "date", "y", width=width).check() == []


def test_a_point_without_neighbours_is_drawn():
    d = pd.DataFrame({"x": range(5), "y": [1, 2, np.nan, 3, np.nan]})
    marks = [ln for ln in june.line(d, "x", "y").ax.lines if ln.get_marker() == "o"]
    assert [ln.get_xdata().tolist() for ln in marks] == [[3]]


def test_a_scatter_of_one_row_has_plain_ticks():
    f = june.scatter(pd.DataFrame({"x": [5.0], "y": [8.7]}), "x", "y")
    f.fig.canvas.draw()
    assert "5.0" in [t.get_text() for t in f.ax.get_xticklabels()] and f.check() == []
