import matplotlib

matplotlib.use("Agg")

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pytest

import juneplot as june
from juneplot import charts, core, maps

gpd = pytest.importorskip("geopandas")
from shapely.geometry import LineString, Point, box  # noqa: E402

X, Y, CELL = 600_000, 4_800_000, 2_000


def _grid(nx=6, ny=4):
    cells = [box(X + i * CELL, Y + j * CELL, X + (i + 1) * CELL, Y + (j + 1) * CELL) for j in range(ny) for i in range(nx)]
    n = len(cells)
    return gpd.GeoDataFrame({"n": np.arange(n, dtype=float), "m": np.arange(n)[::-1] % 7 + 1.0, "kind": ["a", "b", "c"] * (n // 3),
                             "name": [f"P{i}" for i in range(n)]}, geometry=cells, crs=26917)


@pytest.fixture(autouse=True)
def fresh_style():
    june.use()
    yield
    plt.close("all")


@pytest.fixture
def cells():
    return _grid()


@pytest.fixture
def stops(cells):
    return gpd.GeoDataFrame({"riders": np.arange(1, 25) * 100, "line": ["x", "y"] * 12, "name": [f"S{i}" for i in range(24)]},
                            geometry=cells.geometry.centroid, crs=cells.crs)


@pytest.fixture
def roads():
    return gpd.GeoDataFrame({"cars": [10, 500, 900]}, crs=26917,
                            geometry=[LineString([(X, Y + k * CELL), (X + 6 * CELL, Y + (k + 1) * CELL)]) for k in range(3)])


def _true_shape(f):
    """Width over height of a map unit on the page; 1 when the map is not stretched."""
    b, (x0, x1), (y0, y1) = f.ax.bbox, f.ax.get_xlim(), f.ax.get_ylim()
    return (b.width / (x1 - x0)) / (b.height / (y1 - y0))


def _clean(f):
    assert f.check() == []
    if f.fig is not None:
        assert _true_shape(f) == pytest.approx(1, abs=0.002)


@pytest.mark.parametrize("size", [9, 13])
@pytest.mark.parametrize("options", [
    dict(colour="n"), dict(colour="kind"), dict(size="n"), dict(colour=["n", "m"]), dict(colour=["n", "m"], legend="diamond"),
    dict(colour="n", rotate=-18), dict(colour="n", height=5), dict(colour="n", legend="ledger"), dict(colour="kind", legend="inline"),
    dict(colour="n", labels="name", scalebar="double", north="meridian"), dict(colour="n", extent=(X, Y, X + 5000, Y + 5000)),
    dict(colour="n", center=10, legend="sigma"),
])
def test_maps_are_clean_and_not_stretched(cells, size, options):
    june.use(size=size)
    _clean(june.map(cells, title="Cells", **options))


def test_points_and_lines(stops, roads):
    _clean(june.map(stops, colour="line", size="riders", legend="circles", labels="name"))
    _clean(june.map(roads, size="cars", scalebar="hairline"))
    widths = june.map(roads, size="cars").ax.collections[0].get_linewidths()
    assert widths[0] < widths[1] < widths[2]


def test_longitude_and_latitude_are_projected(cells):
    f = june.map(cells.to_crs(4326), colour="n")
    (x0, x1), _ = f.ax.get_xlim(), f.ax.get_ylim()
    assert 12_000 < x1 - x0 < 13_000  # metres, for six cells of 2 km
    g = june.map(cells.to_crs(3857), colour="n")
    assert np.diff(g.ax.get_xlim()) == pytest.approx(x1 - x0, rel=0.01)


def test_scale_bar_length_is_true(cells):
    f = june.map(cells, colour="n")
    bar = next(a for a in f.fig.axes if a is not f.ax and any(t.get_text().endswith("km") for t in a.texts))
    label = next(t.get_text() for t in bar.texts if t.get_text().endswith("km"))
    pieces = [p for p in bar.patches]
    long = (pieces[-1].get_x() + pieces[-1].get_width() - pieces[0].get_x()) * f.fig.dpi / 72
    per_metre = f.ax.bbox.width / np.diff(f.ax.get_xlim())[0]
    assert long == pytest.approx(float(label.split()[0]) * 1000 * per_metre, rel=0.01)


def test_rotation_turns_the_map_and_adds_an_arrow(cells):
    texts = lambda f: [t.get_text() for a in f.fig.axes for t in a.texts]  # noqa: E731
    flat, turned = june.map(cells, colour="n"), june.map(cells, colour="n", rotate=90)
    assert "N" not in texts(flat) and "N" in texts(turned)
    w, h = np.diff(flat.ax.get_xlim())[0], np.diff(flat.ax.get_ylim())[0]
    assert w > h
    tall = june.map(cells, colour="n", rotate=90, scalebar=False, north=False, legend=None)
    assert np.diff(tall.ax.get_ylim())[0] > 11_000


def test_missing_values_are_grey_and_named(cells):
    cells.loc[3, "n"] = np.nan
    cells.loc[4, "kind"] = None
    for options in (dict(colour="n"), dict(colour="n", legend="ladder"), dict(colour="kind"), dict(colour=["n", "m"])):
        f = june.map(cells, **options)
        words = [t.get_text() for a in f.fig.axes for t in a.texts] + [t.get_text() for t in getattr(f.ax.get_legend(), "texts", [])]
        assert "No data" in words
        _clean(f)
    assert "No data" not in [t.get_text() for a in june.map(_grid(), colour="n").fig.axes for t in a.texts]


def test_class_methods(cells):
    v = np.array([1, 2, 2, 3, 30, 31, 32, 200, 210.0])
    assert charts._class_edges(v, "jenks", 3)[1:3] == [30, 200]
    quarters = charts._class_edges(np.arange(101.0), "quantiles", 4)
    assert quarters == [0, 25, 50, 75, 100]
    assert charts._class_edges(v, [0, 5, 300], 3) == [0, 5, 300]
    june.heatmap({"x": [1, 2, 3, 1, 2, 3], "y": list("aaabbb"), "v": [1, 2, 4, 8, 16, 32]}, "x", "y", "v", breaks="quantiles")


def test_jenks_finds_the_gaps():
    v = np.concatenate([np.linspace(0, 5, 20), np.linspace(50, 55, 20), np.linspace(100, 105, 20)])
    edges = charts._jenks(v, 3)
    assert [round(e) for e in edges] == [0, 50, 100, 105]


def test_base_does_not_count_as_data(cells):
    water = gpd.GeoSeries([box(X - 9000, Y - 9000, X + 21_000, Y + 17_000)], crs=26917)
    f = june.map(cells, colour="kind", base=[water], extent=water)
    core.data_mask(f.fig, f.ax)
    assert f.ax.get_legend() is not None
    assert np.diff(f.ax.get_ylim())[0] < 28_000  # the legend is on the water; no band was opened
    _clean(f)


def test_overlay_draws_both_with_both_legends(cells, stops):
    f = june.overlay(june.map(cells, colour="n"), june.map(stops, size="riders"), title="Both")
    assert len(f.ax.collections) == 2
    assert sum(a.get_label() == "juneplot-legend" for a in f.fig.axes) >= 3  # class bar, circles, scale bar
    _clean(f)


def test_maps_in_a_multipanel_share_a_scale(cells):
    low, high = cells[cells["n"] < 12], cells[cells["n"] >= 12]
    m = june.multipanel(june.map(low, colour="n", title="Low"), june.map(high, colour="n", title="High"), letters=True)
    assert m.check() == []
    fills = {tuple(c.round(3)) for f in m.panels for c in f.ax.collections[0].get_facecolors()}
    assert len(fills) >= 5  # the two halves use different classes of one scale
    assert all(_true_shape(f) == pytest.approx(1, abs=0.002) for f in m.panels)
    mixed = june.multipanel(june.map(cells, colour="n"), june.histogram(cells, "n"))
    assert mixed.check() == []


def test_inset(cells):
    country = gpd.GeoDataFrame(geometry=[box(-90, 40, -70, 55)], crs=4326)
    _clean(june.map(cells, colour="n", inset=country))


def test_raster(tmp_path):
    rasterio = pytest.importorskip("rasterio")
    path = tmp_path / "t.tif"
    z = np.add.outer(np.linspace(0, 10, 40), np.linspace(0, 20, 60)).astype("float32")
    z[:10, :10] = -1
    with rasterio.open(path, "w", driver="GTiff", height=40, width=60, count=1, dtype="float32", crs=26917, nodata=-1,
                       transform=rasterio.transform.from_origin(X, Y, 100, 100)) as out:
        out.write(z, 1)
    for options in (dict(), dict(legend="colourbar", rotate=-18)):
        f = june.map(path, unit="m", **options)
        _clean(f)
        assert (f.ax.images[0].get_array()[..., 3] == 0).sum() == 100  # cells with no data are left clear


@pytest.mark.parametrize("call, words", [
    (lambda g: june.map(g, colour="nn"), "Did you mean"),
    (lambda g: june.map(g.set_crs(None, allow_override=True)), "no projection"),
    (lambda g: june.map(g, size="kind"), "must hold numbers"),
    (lambda g: june.map(g, north="big"), "meridian"),
    (lambda g: june.map(g, crs=4326), "projected"),
    (lambda g: june.map(g, colour="n", breaks="equal"), "quantiles"),
    (lambda g: june.map(g, colour="n", legend="sigma"), "center="),
    (lambda g: june.map("nowhere.gpkg"), "no file"),
    (lambda g: june.map(g.assign(geometry=[Point(0, 0), *g.geometry[1:]])), "mix"),
    (lambda g: june.overlay(june.map(g)), "two or more"),
    (lambda g: june.overlay(june.map(g), june.histogram(g, "n")), "takes maps"),
])
def test_map_refusals_say_what_to_do(cells, call, words):
    with pytest.raises(june.JuneError, match=words):
        call(cells)


@pytest.mark.parametrize("style", maps.NORTH)
def test_every_north_arrow_draws(cells, style):
    _clean(june.map(cells, north=style, rotate=30))


def test_class_bar_labels_fit_a_narrow_figure():
    f = june.heatmap({"x": list(range(8)) * 2, "y": ["a"] * 8 + ["b"] * 8, "v": np.linspace(1000, 90000, 16)}, "x", "y", "v",
                     width="half", height=3)
    bar = next(a for a in f.fig.axes if a is not f.ax)
    f.fig.canvas.draw()
    boxes = [t.get_window_extent() for t in bar.get_xticklabels() if t.get_text()]
    assert all(a.x1 < b.x0 for a, b in zip(boxes, boxes[1:]))


def test_a_zoomed_map_stays_cut_when_a_legend_needs_room(cells):
    middle = (X + 2500, Y + 2500, X + 9500, Y + 5500)
    f = june.map(cells, colour="kind", extent=middle)
    _clean(f)
    f.fig.canvas.draw()
    shown = core.data_mask(f.fig, f.ax)
    b = f.ax.bbox
    top = shown[int(b.y1) - 12:int(b.y1) - 2, int(b.x0) + 5:int(b.x1) - 5]
    assert np.diff(f.ax.get_ylim())[0] > 3600 and not top.any()


def _drawn(f, what):
    """How many scale bars or north arrows each panel has."""
    gid = "juneplot-furniture:north arrow"
    if what == "north":
        return [sum(any((a.get_gid() or "").startswith(gid) for a in ax.get_children()) for ax in p.fig.axes) for p in f.panels]
    return [sum(any(t.get_text().endswith(" km") for t in ax.texts) for ax in p.fig.axes) for p in f.panels]


def test_panels_of_one_place_share_an_arrow_and_a_scale_bar(cells):
    make = lambda **kw: june.map(cells, colour="n", rotate=-18, **kw)  # noqa: E731
    f = june.multipanel(make(), make())
    assert (_drawn(f, "north"), _drawn(f, "bar"), f.check()) == ([0, 1], [1, 0], [])
    f = june.multipanel([make()], [make()])
    assert (_drawn(f, "north"), _drawn(f, "bar"), f.check()) == ([1, 0], [0, 1], [])
    f = june.multipanel(make(north="star"), make())
    assert _drawn(f, "north") == [1, 1]


def test_a_base_the_data_spread_across_is_shown_whole(stops, cells):
    land = gpd.GeoSeries([box(X - 1000, Y - 1000, X + 13_000, Y + 9000)], crs=26917)
    f = june.map(stops, base=[land])
    assert f.ax.get_xlim()[0] < X - 1000 and f.ax.get_ylim()[1] > Y + 9000
    f = june.map(stops, base=[land.buffer(60_000)])
    assert f.ax.get_xlim()[0] > X - 1000


def test_the_scale_bar_stays_under_a_map_in_a_taller_figure(cells):
    f = june.map(cells, colour="kind", height=7)
    bar = next(ax for ax in f.fig.axes if any(t.get_text().endswith(" km") for t in ax.texts))
    low = f.ax.transData.transform((X, Y))[1]
    assert 0 < (low - bar.bbox.y1) * 72 / f.fig.dpi < 12


def test_one_legend_title_joins_two_columns(cells):
    make = lambda: (june.map(cells, colour="n"), june.map(cells, colour="m"))  # noqa: E731
    with pytest.raises(june.JuneError, match="legend_title="):
        june.multipanel(*make(), legend="classbar")
    assert june.multipanel(*make(), legend="classbar", legend_title="Count").check() == []


def test_the_scale_bar_starts_at_the_map_and_tucks_under_it(cells):
    # without its lower left quarter, and narrower than the figure
    f = june.map(cells[~((cells.n % 6 < 3) & (cells.n < 12))], colour="kind", height=4)
    bar = next(ax for ax in f.fig.axes if any(t.get_text().endswith(" km") for t in ax.texts))
    f.fig.canvas.draw()
    start = min(p.get_window_extent().x0 for p in bar.patches)
    (left, low), (_, step) = f.ax.transData.transform([(X, Y), (X, Y + 2 * CELL)])
    assert abs(start - left) * 72 / f.fig.dpi < 2
    assert low < bar.bbox.y0 and bar.bbox.y1 < step
    assert f.check() == []


def test_a_small_map_gets_the_plain_scale_bar(cells):
    def numbers(f):
        return [t.get_text() for ax in f.fig.axes for t in ax.texts if t.get_text() == "0" or t.get_text().endswith(" km")]
    assert len(numbers(june.map(cells, colour="kind"))) == 2
    assert len(numbers(june.map(cells, colour="kind", width="half"))) == 1
    f = june.map(cells, colour="kind", width="half", scalebar="hairline")
    assert len(numbers(f)) == 2
    _clean(f)


@pytest.mark.parametrize("missing", [False, True])
def test_a_legend_in_its_own_row_is_centred_under_the_map(cells, missing):
    if missing:
        cells.loc[0, "n"] = np.nan
    f = june.map(cells, colour="n", scalebar=False)
    bar = maps._under_map(f)[0][0].get_position()
    p = f.ax.get_position()
    assert (bar.x0 + bar.x1) / 2 == pytest.approx((p.x0 + p.x1) / 2, abs=0.005)
    _clean(f)
    m = june.multipanel(june.map(cells, colour="n"), june.map(cells, colour="n"))
    strip, x, _ = next(q for q in m.parts if not hasattr(q[0], "ax"))
    assert x + strip.mid == pytest.approx(m.size[0] / 2, abs=0.02)
    assert m.check() == []


def _bar_is_true(f):
    """The drawn length of the scale bar against its label, on the map as it ended up."""
    f.fig.canvas.draw()
    bar = f.map["drawn"]["ax"]
    label = next(t.get_text() for t in bar.texts if t.get_text().endswith(" km"))
    metres = float(label[:-3].replace(",", "")) * 1000
    boxes = [p.get_window_extent() for p in bar.patches] or [bar.lines[0].get_window_extent()]
    long = max(b.x1 for b in boxes) - min(b.x0 for b in boxes)
    x0, x1 = f.ax.get_xlim()
    return long / f.ax.bbox.width * (x1 - x0) == pytest.approx(metres, rel=0.03)


def test_an_inset_goes_under_the_scale_bar_when_the_corners_are_full(cells):
    middle = (X + 2500, Y + 2500, X + 9500, Y + 5500)
    for more in ({}, {"height": 5}, {"width": "half"}):
        f = june.map(cells, colour="n", extent=middle, inset=cells, **more)
        _clean(f)
        f.fig.canvas.draw()
        small = f.fig.axes[-1].bbox
        bar = f.map["drawn"]["ax"].bbox
        assert small.y1 < bar.y0 and small.x0 < f.ax.bbox.x0 + 0.1 * f.ax.bbox.width
        assert _bar_is_true(f)


def test_the_scale_bar_stays_true_when_the_map_shrinks(cells):
    whole = gpd.GeoDataFrame({"n": [1.0]}, geometry=[cells.union_all()], crs=cells.crs)
    for kw in ({"height": 4}, {"height": 4, "north": "star"}, {"height": 3, "north": True, "inset": whole}):
        assert _bar_is_true(june.map(cells, colour="kind", title="A title", **kw))
    f = june.multipanel(june.map(cells, colour="n", north=True), june.map(cells, colour="m"), height=3)
    assert _bar_is_true(f.panels[0])


@pytest.mark.parametrize("crs, name", [(None, "natearth"), (8857, "eqearth"), ("+proj=robin +lon_0=10", "robin")])
def test_a_world_map_has_a_globe_and_no_scale_bar(crs, name):
    bands = gpd.GeoDataFrame({"v": [1.0, 2.0, 3.0]}, crs=4326,
                             geometry=[box(-170, 0, -60, 60), box(-50, -40, 50, 60), box(60, -40, 170, 50)])
    f = june.map(bands, colour="v", crs=crs)
    assert f.map["place"][0] and "drawn" not in f.map
    globe = next(c for c in f.ax.collections if c.get_gid() == "juneplot-base")
    (x0, y0), (x1, y1) = globe.get_paths()[0].get_extents().get_points()
    lim = f.ax.get_xlim()
    assert lim[0] < x0 < x1 < lim[1] and 1.7 < (x1 - x0) / (y1 - y0) < 2.2
    assert maps._Frame(bands, crs, 0).crs.to_dict()["proj"] == name
    _clean(f)


def test_part_of_the_world_has_no_globe(cells):
    assert not [c for c in june.map(cells, colour="n").ax.collections if c.get_gid() == "juneplot-base"]


def test_a_key_moves_into_the_corner_that_needs_least_room(cells):
    # a notch at the lower right, too small for the key
    notched = cells[~((cells.n % 6 > 3) & (cells.n < 6))]
    f = june.map(notched, colour=["n", "m"], scalebar=False)
    _clean(f)
    f.fig.canvas.draw()
    key = f.fig.axes[-1].bbox
    (x0, y0), (x1, y1) = f.ax.transData.transform([(X, Y), (X + 6 * CELL, Y + 4 * CELL)])
    assert (key.x0 + key.x1) / 2 > (x0 + x1) / 2 and key.y1 < y0 + (y1 - y0) / 4 + 1
    assert f.ax.bbox.y1 - y1 < 0.3 * key.height  # no strip above the map
    f = june.map(notched, colour=["n", "m"], size="n", title="Two keys and a bar")
    _clean(f)
    assert _bar_is_true(f)


def _legends(f):
    """The text of every key box, plate and inline row of the map."""
    return [[t.get_text() for t in (leg.get_title(), *leg.get_texts()) if t.get_text()] for leg in (*core._legends(f.ax), *f.fig.legends)]


def _fills(f, k):
    return {mpl.colors.to_hex(c) for c in f.ax.collections[k].get_facecolor()}


@pytest.mark.parametrize("a", ["keybox", "plate", "inline"])
@pytest.mark.parametrize("b", ["keybox", "plate", "inline"])
def test_overlay_keeps_the_keys_of_both_maps(cells, stops, a, b):
    f = june.overlay(june.map(cells, colour="kind", legend=a, legend_title="Land"), june.map(stops, colour="line", legend=b, legend_title="Stop"),
                     title="Both")
    assert sorted(_legends(f)) == [["Land", "a", "b", "c"], ["Stop", "x", "y"]]
    _clean(f)


def test_overlay_draws_three_keys(cells, stops, roads):
    f = june.overlay(june.map(cells, colour="kind"), june.map(roads.assign(road=["r", "s", "t"]), colour="road"), june.map(stops, colour="line"))
    assert len(_legends(f)) == 3
    _clean(f)


def test_overlay_colours_go_on_where_the_first_map_stopped(cells, stops):
    pal = core.colors("convocation")
    f = june.overlay(june.map(cells, colour="kind"), june.map(stops, colour="line"))
    assert _fills(f, 0) == set(pal[:3]) and _fills(f, 1) == set(pal[3:5])
    f = june.overlay(june.map(cells, colour="kind"), june.map(stops, size="riders"))
    assert _fills(f, 1) == {pal[3]}
    f = june.overlay(june.map(cells, colour="n"), june.map(stops, colour="line"))
    assert _fills(f, 1) == set(pal[1:3])
    f = june.overlay(june.map(cells, colour="kind"), june.map(stops, colour="line", palette=["#111111", "#eeeeee"]))
    assert _fills(f, 1) == {"#111111", "#eeeeee"}


def test_overlay_colours_start_again_when_the_palette_runs_out(cells, stops):
    many = stops.assign(line=[f"L{i % 6}" for i in range(len(stops))])
    f = june.overlay(june.map(cells, colour="kind"), june.map(many, colour="line"))
    assert len(_fills(f, 1)) == 6


def test_overlay_of_one_column_shares_its_colours_and_key(cells, stops):
    f = june.overlay(june.map(cells, colour="kind"), june.map(stops.assign(kind=["c", "d"] * 12), colour="kind"))
    pal = core.colors("convocation")
    assert _fills(f, 1) == {pal[2], pal[3]}
    assert _legends(f) == [["kind", "a", "b", "c", "d"]]


@pytest.mark.parametrize("a", ["classbar", "ladder", "histogram", "ledger"])
@pytest.mark.parametrize("b", ["classbar", "ruler", "ledger"])
def test_overlay_keeps_the_scales_of_both_maps(cells, stops, a, b):
    f = june.overlay(june.map(cells, colour="n", legend=a, legend_title="Cells"), june.map(stops, colour="riders", legend=b, legend_title="Riders"))
    said = {t.get_text() for ax in f.fig.axes for t in ax.findobj(mpl.text.Text)}
    assert {"Cells", "Riders"} <= said
    _clean(f)


def test_two_scales_with_missing_values(cells, stops):
    cells.loc[0, "n"] = stops.loc[3, "riders"] = np.nan
    f = june.overlay(june.map(cells, colour="n"), june.map(stops, colour="riders"))
    assert sum(t.get_text() == "No data" for ax in f.fig.axes for t in ax.texts) == 2
    _clean(f)


def test_an_overlay_goes_in_a_multipanel(cells, stops):
    both = june.overlay(june.map(cells, colour="kind"), june.map(stops, colour="line"))
    m = june.multipanel(both, june.map(cells, colour="kind"))
    assert m.check() == []
    assert _fills(m.panels[0], 0) == _fills(m.panels[1], 0)
    assert _legends(m.panels[0]) == [["line", "x", "y"]] and _legends(m.panels[1]) == []
    assert _legends(june.multipanel(both, legend=None).panels[0]) == []


@pytest.mark.parametrize("base", [False, True])
def test_a_map_of_one_point(cells, stops, base):
    f = june.map(stops.iloc[:1], base=cells if base else None)
    (x0, x1), (y0, y1) = f.ax.get_xlim(), f.ax.get_ylim()
    assert (x1 - x0 > 6 * CELL) if base else (900 < min(x1 - x0, y1 - y0) < 2000)
    _clean(f)


def test_points_in_a_straight_line_get_a_scale_bar(stops):
    _clean(june.map(stops[stops.geometry.x == stops.geometry.x.min()]))


def test_one_value_everywhere_on_a_map(cells):
    _clean(june.map(cells.assign(n=1.0), colour="n"))


def test_an_infinite_size_is_refused(stops):
    with pytest.raises(june.JuneError, match="infinite"):
        june.map(stops.assign(riders=np.inf), size="riders")


# hex maps

def _around(c):
    from juneplot.hexgrid import _around as beside
    return beside(c)


def test_every_area_gets_a_hexagon_beside_its_neighbours(cells):
    f = june.hexmap(cells, colour="n")
    at = f.layers[0]["cells"]
    assert len(set(at)) == len(cells) and min(at) >= (0, 0)
    assert f.map["bar"] is None and f.map["north"] is None
    side = [(i, j) for i in range(24) for j in (i + 1, i + 6) if j < 24 and (j != i + 1 or j % 6)]
    assert sum(at[j] in _around(at[i]) for i, j in side) > 0.7 * len(side)
    _clean(f)


def test_regions_hold_together_and_islands_stand_apart(cells):
    half = cells.assign(side=["west" if i % 6 < 3 else "east" for i in range(24)])
    at = june.hexmap(half, region="side").layers[0]["cells"]
    for name in ("west", "east"):
        left = {c for c, s in zip(at, half.side) if s == name}
        todo = [left.pop()]
        while todo:
            near = left.intersection(_around(todo.pop()))
            left -= near
            todo += near
        assert not left
    far = half.geometry.where(half.index != 23, half.geometry.translate(400 * CELL, 0))
    at = june.hexmap(half.set_geometry(far)).layers[0]["cells"]
    assert not set(_around(at[23])) & set(at[:23])
    assert max(q for q, _ in at) < 14  # brought closer, so the rest stays readable


@pytest.mark.parametrize("size", [9, 13])
@pytest.mark.parametrize("options", [
    dict(colour="n"), dict(colour="n", region="side"), dict(colour="n", region="side", borders="ink"), dict(colour="kind", gaps=True),
    dict(colour="n", labels="n"), dict(colour="side", region="side", labels="side"), dict(region="side", labels="side", gaps=True),
    dict(colour="n", legend="ledger"), dict(colour="n", rotate=-18, height=5), dict(colour="n", center=10),
])
def test_hexmaps_are_clean(cells, size, options):
    june.use(size=size)
    _clean(june.hexmap(cells.assign(side=["west" if i % 6 < 3 else "east" for i in range(24)]), title="Cells", **options))


def test_region_names_replace_the_legend(cells):
    named = cells.assign(side=["west" if i % 6 < 3 else "east" for i in range(24)])
    assert _legends(june.hexmap(named, colour="side", region="side", labels="side")) == []
    assert _legends(june.hexmap(named, colour="side", region="side")) == [["side", "west", "east"]]


def test_a_hexmap_takes_a_layout_without_shapes():
    import pandas as pd
    d = pd.DataFrame({"col": [0, 1, 0, 3], "row": [0, 0, 1, 2], "v": [1.0, 2, np.nan, 4], "code": list("ABCD")})
    f = june.hexmap(d, colour="v", labels="code", layout=("col", "row"))
    assert f.layers[0]["cells"] == [(0, 0), (1, 0), (0, 1), (3, 2)]
    _clean(f)


@pytest.mark.parametrize("make, says", [
    (lambda g, s: june.hexmap(s), "not polygons"),
    (lambda g, s: june.hexmap(g.drop(columns="geometry")), "layout="),
    (lambda g, s: june.hexmap(g, layout=("n", "m")), "one place|whole numbers"),
    (lambda g, s: june.hexmap(g, colour="n", region="kind", labels="kind"), "cover the 'n' colours"),
    (lambda g, s: june.hexmap(g, borders="red"), "'paper' or 'ink'"),
    (lambda g, s: june.hexmap(g, labels="name", label_format="a long name {}", width="half"), "don't fit"),
    (lambda g, s: june.hexmap(g, colour=["n", "m"]), "use june.map"),
    (lambda g, s: june.overlay(june.hexmap(g), june.map(s)), "beside a map"),
    (lambda g, s: june.map(s, region="line"), "are points"),
])
def test_hexmap_refusals(cells, stops, make, says):
    twin = cells.assign(m=0.0, n=[0.0, 0.0, *range(22)]) if "one place" in says else cells
    with pytest.raises(june.JuneError, match=says):
        make(twin, stops)


def test_a_map_and_a_hexmap_share_a_legend(cells):
    side = cells.assign(side=["west" if i % 6 < 3 else "east" for i in range(24)])
    a = june.map(side, colour="n", region="side", title="Map")
    lines = next(c for c in a.ax.collections if c.get_gid() == "juneplot-regions").get_segments()
    assert len(lines) == 1 and np.ptp(lines[0][:, 0]) == pytest.approx(0, abs=10)  # the one border, not the outer edge
    m = june.multipanel(a, june.hexmap(side, colour="n", region="side", title="Hex map"))
    assert m.check() == [] and all(len(f.fig.axes) == 1 or f.map["bar"] for f in m.panels)
