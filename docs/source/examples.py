"""Made-up data and example snippets for the reference page; build.py runs each snippet as shown and
saves it with june.save, so every figure on the page passed the layout check."""

from pathlib import Path

import numpy as np
import pandas as pd


def make_data(seed=2026):
    """Every dataset the snippets use, by variable name. Seeded, so the page is the same on every build."""
    rng = np.random.default_rng(seed)
    d = {}

    colonies = {"Atka Bay": 12.8, "Halley Bay": 6.4, "Coulman": 10.1, "Snow Hill": 4.2, "Amanda Bay": 8.3}
    d["chicks"] = pd.DataFrame([(c, rng.normal(m, 0.14 * m)) for c, m in colonies.items() for _ in range(60)],
                               columns=["colony", "mass"]).round(2)

    species = {"Gecko": 34.0, "Skink": 36.2, "Iguana": 36.7}
    d["lizards"] = pd.DataFrame([(s, m + rng.gamma(2.0, 0.9) - 1.8) for s, m in species.items() for _ in range(90)],
                                columns=["species", "temp"]).round(1)

    base = {"Morning": [14, 22, 11], "Afternoon": [9, 15, 7], "Evening": [17, 26, 13]}
    d["feeders"] = pd.DataFrame([(season, time, v[i] + rng.normal(0, 0.8), v[i] * rng.uniform(0.15, 0.3))
                                 for time, v in base.items() for i, season in enumerate(["Spring", "Summer", "Fall"])],
                                columns=["season", "time", "visits", "sd"]).round(1)

    diet = {"Aleutians": (62, 25), "Kodiak": (38, 41), "Monterey": (21, 30), "Big Sur": (12, 47)}
    d["otters"] = pd.DataFrame([(r, prey, share) for r, (urchin, crab) in diet.items()
                                for prey, share in (("Urchin", urchin), ("Crab", crab), ("Clam", 100 - urchin - crab))],
                               columns=["region", "prey", "share"])

    years = np.arange(1976, 2025)
    pods = {"J pod": (19, 25), "K pod": (16, 18), "L pod": (35, 34)}
    d["orcas"] = pd.DataFrame([(y, pod, round(start + (end - start) * (y - 1976) / 48 + 3 * np.sin(y / 5 + k)
                                              + rng.normal(0, 0.8)))
                               for k, (pod, (start, end)) in enumerate(pods.items()) for y in years],
                              columns=["year", "pod", "whales"])

    d["monarchs"] = pd.DataFrame([(y, max(0.3, 6.5 - 0.22 * (y - 2004) + 0.012 * (y - 2004) ** 2 + rng.normal(0, 1.1)))
                                  for y in range(2004, 2025) for _ in range(8)], columns=["year", "area"]).round(2)

    n = 140
    groups = rng.choice(["Herding", "Hound", "Toy", "Terrier", "Working", "Sporting"], n)
    weight = rng.lognormal(np.log(16), 0.6, n).clip(1.5, None)
    weight = np.where(weight > 85, rng.uniform(55, 85, n), weight)  # no giant outliers
    d["dogs"] = pd.DataFrame({"group": groups, "weight": weight.round(1),
                              "lifespan": (14.8 - 0.065 * weight + rng.normal(0, 1.0, n)).round(1),
                              "height": (14 + 9.5 * np.sqrt(weight) + rng.normal(0, 3, n)).round(0)})

    days = rng.uniform(10, 90, 120)
    d["sunflowers"] = pd.DataFrame({"day": days.round(0),
                                    "residual": (0.012 * (days - 50) + rng.normal(0, 1, 120)).round(2)})

    birds = ["Swallow", "Cuckoo", "Swift", "Nightingale", "Willow warbler", "Wheatear", "House martin",
             "Redstart", "Chiffchaff", "Sand martin"]
    early = rng.uniform(75, 130, len(birds))
    d["arrivals"] = pd.DataFrame({"species": birds, "day_1980": early.round(0),
                                  "day_2020": (early - rng.normal(9, 4, len(birds))).round(0)})

    rows = []
    for k, day in enumerate(["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]):
        weekend = k >= 5
        for hour in range(6, 21):
            rush = 0 if weekend else 55 * np.exp(-((hour - 8) ** 2) / 2)
            lunch = 30 * np.exp(-((hour - (11 if weekend else 13)) ** 2) / 3)
            rows.append((day, hour, rng.poisson(6 + rush + lunch + (12 if weekend else 0))))
    d["coffee"] = pd.DataFrame(rows, columns=["day", "hour", "orders"])

    ranges = ["Alps", "Andes", "Caucasus", "Himalaya", "Pyrenees", "Rockies"]
    lean = rng.normal(0, 8, len(ranges))
    d["snowpack"] = pd.DataFrame([(r, y, lean[i] + rng.normal(0, 14)) for i, r in enumerate(ranges)
                                  for y in range(2019, 2025)], columns=["range", "year", "change"]).round(0)

    d["pastimes"] = pd.DataFrame({
        "pastime": ["Reading a novel by the window", "Baking bread from scratch", "Watching an old film series",
                    "Doing a large jigsaw puzzle", "Calling a friend for a long chat"],
        "share": [64, 18, 41, 77, 29]})

    seabirds = ["Puffin", "Gannet", "Tern", "Kittiwake", "Razorbill"]
    d["hatching"] = pd.DataFrame([(b, site, v) for site, vals in (("Island", [100, 29, 77, 73, 94]),
                                                                  ("Mainland", [43, 51, 100, 74, 92]))
                                  for b, v in zip(seabirds, vals)], columns=["species", "site", "hatched"])

    rows = []
    for plant, mid, slope in (("Basil", 18, 0.45), ("Thyme", 13, 0.35)):
        temp = rng.uniform(4, 30, 200)
        rows += [(plant, t, int(rng.uniform() < 1 / (1 + np.exp(-slope * (t - mid))))) for t in temp]
    d["seeds"] = pd.DataFrame(rows, columns=["plant", "soil_temp", "germinated"]).round(1)
    nights = {"Jan": -7, "Mar": 0, "May": 9, "Jul": 15, "Sep": 11, "Nov": 1}
    d["nights"] = pd.DataFrame([(m, rng.normal(t, 3.6) + rng.choice([0, 4], p=[0.7, 0.3])) for m, t in nights.items() for _ in range(120)],
                               columns=["month", "temp"]).round(1)
    return d


# name -> code; each name is an image in img/
CHARTS = {
    "quickstart": '''
import juneplot as june
june.use()
june.bar(chicks, x="colony", y="mass",
         error="sd",
         title="Emperor penguin chick mass by colony",
         ylabel="Chick mass",
         unit="kg",
         xlabel=None)
june.save("chicks.png")
''',
    "bar_per": '''
june.bar(chicks, x="colony", y="mass",
         colour="colony",
         error="ci",
         title="Emperor penguin chick mass by colony",
         ylabel="Chick mass",
         unit="kg",
         xlabel=None)
''',
    "bar_h": '''
june.bar(pastimes, x="pastime", y="share",
         orient="h",
         title="Favourite ways to spend a rainy afternoon",
         xlabel="Chose it",
         unit="per cent",
         ylabel=None)
''',
    "bar_grouped": '''
june.bar(feeders, x="season", y="visits",
         colour="time",
         title="Hummingbird visits to feeders by season and time of day",
         ylabel="Visits",
         unit="per hour",
         xlabel=None)
''',
    "bar_stacked": '''
june.bar(otters, x="region", y="share",
         colour="prey",
         stack=True,
         title="Sea otter diet by region",
         ylabel="Share of prey",
         unit="per cent",
         xlabel=None)
''',
    "bar_labels": '''
june.bar(feeders, x="season", y="visits",
         colour="time",
         barlabels=True,
         title="Hummingbird visits to feeders by season and time of day",
         ylabel="Visits",
         unit="per hour",
         xlabel=None)
''',
    "bar_labels_center": '''
june.bar(otters, x="region", y="share",
         colour="prey",
         stack=True,
         barlabels=(True, "center"),
         label_format="{:.0f}%",
         title="Sea otter diet by region",
         ylabel="Share of prey",
         unit="per cent",
         xlabel=None)
''',
    "bar_labels_outside": '''
june.bar(hatching, x="species", y="hatched",
         colour="site",
         barlabels="outside",
         title="Seabird eggs hatched by nest site",
         ylabel="Hatched",
         unit="per cent",
         xlabel=None)
''',
    "bar_labels_h": '''
june.bar(pastimes, x="pastime", y="share",
         orient="h",
         barlabels="right",
         label_format="{:.0f}%",
         title="Favourite ways to spend a rainy afternoon",
         xlabel="Chose it",
         unit="per cent",
         ylabel=None)
''',
    "dot": '''
june.dot(lizards, x="species", y="temp",
         error="ci",
         orient="v",
         title="Body temperature of three lizards",
         ylabel="Mean body temperature",
         unit="°C",
         xlabel=None)
''',
    "line": '''
june.line(orcas, x="year", y="whales",
          colour="pod",
          title="Southern Resident orcas by pod",
          xlabel="Year",
          ylabel="Whales")
''',
    "line_band": '''
june.line(monarchs, x="year", y="area",
          band="ci",
          points=True,
          title="Monarch butterfly overwintering area",
          xlabel="Year",
          ylabel="Forest occupied",
          unit="hectares, mean of sites")
''',
    "scatter_fit": '''
june.scatter(dogs, x="weight", y="lifespan",
             fit="linear",
             title="Lifespan and weight of dog breeds",
             xlabel="Weight",
             xunit="kg",
             ylabel="Lifespan",
             yunit="years")
''',
    "scatter_logistic": '''
june.scatter(seeds, x="soil_temp", y="germinated",
             colour="plant",
             fit="logistic",
             fit_by_group=True,
             show_n=True,
             show_p=True,
             title="Seed germination by soil temperature",
             xlabel="Soil temperature",
             xunit="°C",
             ylabel="Germinated")
''',
    "scatter_spearman": '''
june.scatter(dogs, x="weight", y="lifespan",
             corr="spearman",
             show_p=True,
             title="Lifespan and weight of dog breeds",
             xlabel="Weight",
             xunit="kg",
             ylabel="Lifespan",
             yunit="years")
''',
    "scatter_groups": '''
june.scatter(dogs, x="weight", y="lifespan",
             colour="group",
             title="Lifespan and weight of dog breeds",
             xlabel="Weight",
             xunit="kg",
             ylabel="Lifespan",
             yunit="years")
''',
    "scatter_zero": '''
june.scatter(sunflowers, x="day", y="residual",
             zero=True,
             title="Residuals of a sunflower growth model",
             xlabel="Days after sowing",
             ylabel="Residual",
             yunit="z score")
''',
    "scatter_numeric": '''
june.scatter(dogs, x="weight", y="lifespan",
             colour="height",
             legend_title="Height at shoulder, cm",
             title="Lifespan, weight and height of dog breeds",
             xlabel="Weight",
             xunit="kg",
             ylabel="Lifespan",
             yunit="years")
''',
    "histogram": '''
june.histogram(chicks, x="mass",
               title="Emperor penguin chick mass",
               xlabel="Chick mass",
               xunit="kg",
               ylabel="Chicks")
''',
    "histogram_kde": '''
june.histogram(chicks, x="mass",
               gaps=False,
               kde=True,
               mean=True,
               median=True,
               title="Emperor penguin chick mass",
               xlabel="Chick mass",
               xunit="kg",
               ylabel="Chicks")
''',
    "histogram_groups": '''
june.histogram(lizards, x="temp",
               colour="species",
               bins=18,
               kde=True,
               mean=True,
               title="Body temperature of three lizards",
               xlabel="Body temperature",
               xunit="°C",
               ylabel="Lizards")
''',
    "box": '''
june.box(chicks, x="colony", y="mass",
         colour="colony",
         title="Emperor penguin chick mass by colony",
         ylabel="Chick mass",
         unit="kg",
         xlabel=None)
''',
    "raincloud": '''
june.raincloud(lizards, x="species", y="temp",
               title="Body temperature of three lizards",
               ylabel="Body temperature",
               unit="°C",
               xlabel=None)
''',
    "raincloud_h": '''
june.raincloud(chicks, x="colony", y="mass",
               orient="h",
               title="Emperor penguin chick mass by colony",
               xlabel="Chick mass",
               unit="kg",
               ylabel=None)
''',
    "ridgeline": '''
june.ridgeline(nights, x="temp", y="month",
               title="Night temperature at a mountain lake",
               xlabel="Temperature",
               unit="°C",
               ylabel=None)
''',
    "dumbbell": '''
june.dumbbell(arrivals, x="species",
              start="day_1980",
              end="day_2020",
              labels=("1980", "2020"),
              title="Spring arrival of migratory birds, 1980 and 2020",
              xlabel="Arrival",
              unit="day of year",
              ylabel=None)
''',
    "heatmap": '''
june.heatmap(coffee, x="hour", y="day",
             value="orders",
             order=list(range(6, 21)),
             title="Coffee orders by weekday and hour",
             xlabel="Hour of day",
             ylabel=None)
''',
    "heatmap_div": '''
june.heatmap(snowpack, x="year", y="range",
             value="change",
             center=0,
             labels=True,
             title="Snowpack against the long-run average",
             unit="per cent",
             xlabel=None,
             ylabel=None)
''',
}

LEGENDS = {
    "legend_inline": '''
june.bar(feeders, x="season", y="visits",
         colour="time",
         title="Hummingbird visits to feeders by season and time of day",
         ylabel="Visits",
         unit="per hour",
         xlabel=None)
''',
    "legend_direct": '''
june.line(orcas, x="year", y="whales",
          colour="pod",
          legend="direct",
          title="Southern Resident orcas by pod",
          xlabel="Year",
          ylabel="Whales")
''',
    "legend_keybox": '''
june.bar(hatching, x="species", y="hatched",
         colour="site",
         orient="h",
         legend="keybox",
         legend_title="Nest site",
         title="Seabird eggs hatched by nest site",
         xlabel="Hatched",
         unit="per cent",
         ylabel=None)
''',
    "legend_plate": '''
june.histogram(lizards, x="temp",
               colour="species",
               bins=18,
               legend="plate",
               legend_title="Species",
               title="Body temperature of three lizards",
               xlabel="Body temperature",
               xunit="°C",
               ylabel="Lizards")
''',
    "legend_ladder": '''
june.heatmap(coffee, x="hour", y="day",
             value="orders",
             order=list(range(6, 21)),
             legend="ladder",
             title="Coffee orders by weekday and hour",
             xlabel="Hour of day",
             ylabel=None)
''',
    "legend_colourbar": '''
june.heatmap(coffee, x="hour", y="day",
             value="orders",
             order=list(range(6, 21)),
             legend="colourbar",
             title="Coffee orders by weekday and hour",
             xlabel="Hour of day",
             ylabel=None)
''',
    "legend_ruler": '''
june.heatmap(coffee, x="hour", y="day",
             value="orders",
             order=list(range(6, 21)),
             legend="ruler",
             title="Coffee orders by weekday and hour",
             xlabel="Hour of day",
             ylabel=None)
''',
    "legend_histogram": '''
june.heatmap(coffee, x="hour", y="day",
             value="orders",
             order=list(range(6, 21)),
             legend="histogram",
             title="Coffee orders by weekday and hour",
             xlabel="Hour of day",
             ylabel=None)
''',
    "legend_dotstrip": '''
june.heatmap(coffee, x="hour", y="day",
             value="orders",
             order=list(range(6, 21)),
             legend="dotstrip",
             title="Coffee orders by weekday and hour",
             xlabel="Hour of day",
             ylabel=None)
''',
    "legend_wedge": '''
june.heatmap(coffee, x="hour", y="day",
             value="orders",
             order=list(range(6, 21)),
             legend="wedge",
             title="Coffee orders by weekday and hour",
             xlabel="Hour of day",
             ylabel=None)
''',
    "legend_ledger": '''
june.heatmap(coffee, x="hour", y="day",
             value="orders",
             order=list(range(6, 21)),
             legend="ledger",
             title="Coffee orders by weekday and hour",
             xlabel="Hour of day",
             ylabel=None)
''',
    "legend_polarity": '''
june.heatmap(snowpack, x="year", y="range",
             value="change",
             center=0,
             legend="polarity",
             title="Snowpack against the long-run average",
             unit="per cent",
             xlabel=None,
             ylabel=None)
''',
    "legend_sigma": '''
june.heatmap(snowpack, x="year", y="range",
             value="change",
             center=0,
             legend="sigma",
             title="Snowpack against the long-run average",
             unit="per cent",
             xlabel=None,
             ylabel=None)
''',
    "legend_circles": '''
june.scatter(dogs, x="weight", y="lifespan",
             size="height",
             legend_title="Height, cm",
             title="Lifespan and weight of dog breeds",
             xlabel="Weight",
             xunit="kg",
             ylabel="Lifespan",
             yunit="years")
''',
}

MULTI = {
    "multi_row": '''
a = june.bar(chicks, x="colony", y="mass",
             error="sd",
             title="By colony",
             ylabel="Chick mass",
             unit="kg",
             xlabel=None)
b = june.histogram(chicks, x="mass",
                   title="All chicks",
                   xlabel="Chick mass",
                   xunit="kg",
                   ylabel="Chicks")
c = june.line(orcas, x="year", y="whales",
              colour="pod",
              title="Orca pods",
              ylabel="Whales",
              xlabel=None)

june.multipanel(a, b, c,
                width=11)
''',
    "multi_rows": '''
june.multipanel([a, b], [c],
                title="Penguins and orcas",
                letters=True)
''',
    "multi_legend": '''
early = june.line(orcas[orcas["year"] < 2000], x="year", y="whales",
                  colour="pod",
                  title="Before 2000",
                  ylabel="Whales",
                  xlabel=None,
                  ylim=(10, 40))
late = june.line(orcas[orcas["year"] >= 2000], x="year", y="whales",
                 colour="pod",
                 title="Since 2000",
                 ylabel="Whales",
                 xlabel=None,
                 ylim=(10, 40))

june.multipanel(early, late,
                legend="inline",
                title="Southern Resident orcas")
''',
    "multi_stacked": '''
june.multipanel([early], [late],
                legend="keybox",
                ylabel="Whales in the pod",
                height=7)
''',
    "multi_scale": '''
morning = june.heatmap(coffee[coffee["hour"] < 13], x="hour", y="day",
                       value="orders",
                       title="Morning",
                       xlabel="Hour of day",
                       ylabel=None)
afternoon = june.heatmap(coffee[coffee["hour"] >= 13], x="hour", y="day",
                         value="orders",
                         title="Afternoon",
                         xlabel="Hour of day",
                         ylabel=None)

june.multipanel(morning, afternoon,
                legend="ruler",
                title="Coffee orders")
''',
}

MAPS = {
    "map_polygons": '''
june.map(countries, colour="life",
         palette="convocation_seq",
         breaks=[50, 60, 65, 70, 74, 78, 82, 87],
         title="Life expectancy, 2023",
         legend_title="Life expectancy (years)")
''',
    "map_rotated": '''
june.map(italy, colour="elevation",
         rotate=38,
         outline=italy,
         scalebar="hairline",
         title="Mean elevation of Italian provinces",
         legend_title="Elevation (m)")
''',
    "map_categories": '''
june.map(africa, colour="region",
         title="Regions of Africa",
         legend_title="Region")
''',
    "map_center": '''
june.map(europe, colour="change",
         center=0,
         breaks=[-30, -20, -10, 0, 10, 20, 30],
         extent=[-22, 35, 34, 66],
         scalebar="double",
         title="Population change, 2000 to 2023",
         legend_title="Change (%)")
''',
    "map_two": '''
june.map(turkey, colour=["elevation", "density"],
         scalebar="plain",
         title="Elevation and population density in Turkey",
         legend_title=["Elevation", "Density"])
''',
    "map_points": '''
june.map(cities, colour="kind",
         size="population",
         base=[south_america],
         order=["National capital", "Regional capital", "Other city"],
         title="Largest cities of South America",
         legend_title="City")
''',
    "map_depth": '''
june.map(quakes, colour="depth",
         base=[coast],
         extent=[126, 25, 152, 48],
         breaks=[0, 35, 70, 150, 300, 700],
         title="Earthquakes of magnitude 6 or more, 2000 to 2025",
         legend_title="Depth (km)")
''',
    "map_circles": '''
june.map(mexico, size="population",
         scalebar="hairline",
         title="Population of Mexican states",
         legend_title="Millions")
''',
    "map_lines": '''
june.map(hurricanes, colour="storm",
         size="wind",
         base=[atlantic],
         extent=[-98, 8, -30, 48],
         scalebar="double",
         title="Three hurricanes of 2017",
         legend_title="Hurricane")
''',
    "map_labels": '''
june.map(germany, colour="density",
         scalebar="plain",
         labels="name",
         breaks="quantiles",
         title="Population density of German states",
         legend_title="People per km²")
''',
    "map_extent": '''
june.map(toronto, colour="density",
         extent=[-79.48, 43.63, -79.32, 43.71],
         labels="name",
         inset=toronto,
         palette="lichen",
         breaks=[0, 3000, 5000, 7000, 9000, 12000, 16000, 45000],
         title="Population density in downtown Toronto",
         legend_title="People per km²")
''',
    "map_overlay": '''
a = june.map(africa, colour="urban",
             legend_title="Urban population (%)")
b = june.map(african_cities, size="population",
             legend_title="City (millions)")

june.overlay(a, b,
             title="Urban population and largest cities")
''',
    "map_panels": '''
before = june.map(africa, colour="life_1990",
                  title="1990")
after = june.map(africa, colour="life_2023",
                 title="2023")

june.multipanel(before, after,
                title="Life expectancy in Africa",
                legend="classbar",
                legend_title="Years")
''',
    "hexmap": '''
june.hexmap(africa, colour="life_2023",
            region="region",
            title="Life expectancy in Africa, 2023",
            legend_title="Years")
''',
    "hexmap_names": '''
june.hexmap(africa, colour="region",
            region="region",
            labels="region",
            title="Regions of Africa")
''',
    "hexmap_values": '''
june.hexmap(africa, colour="life_2023",
            region="region",
            borders="ink",
            labels="life_2023",
            label_format="{:.0f}",
            title="Life expectancy in Africa, 2023",
            legend_title="Years")
''',
    "hexmap_panels": '''
a = june.map(toronto, colour="density",
             rotate=-18,
             breaks="quantiles",
             title="Map")
b = june.hexmap(toronto, colour="density",
                rotate=-18,
                breaks="quantiles",
                title="Hex map")

june.multipanel(a, b,
                title="Population density in Toronto",
                legend="classbar",
                legend_title="People per km²")
''',
    "map_north": '''
a = june.map(italy, north="arrow", title="arrow")
b = june.map(mexico, north="half_dart", title="half_dart")
c = june.map(toronto, north="tilted_dart", title="tilted_dart", rotate=-18)
d = june.map(turkey, north="paper_plane", title="paper_plane")
e = june.map(south_america, north="star", title="star")
g = june.map(new_zealand, north="meridian", title="meridian")

june.multipanel([a, b, c], [d, e, g])
''',
    "map_scalebars": '''
a = june.map(turkey, scalebar="alternating",
             title="alternating")
b = june.map(turkey, scalebar="hairline",
             title="hairline")
c = june.map(turkey, scalebar="double",
             title="double")
d = june.map(turkey, scalebar="plain",
             title="plain")

june.multipanel([a, b], [c, d])
''',
}

# only in Python
RASTER = '''
june.map("elevation.tif",
         outline=new_zealand,
         legend="colourbar",
         title="Elevation of New Zealand",
         unit="m")
'''

FOLDER = Path(__file__).resolve().parent / "maps"


def make_maps():
    """The map layers in maps/, written by scripts/make_map_data.py."""
    import geopandas as gpd
    return {f.stem: gpd.read_file(f) for f in sorted(FOLDER.glob("*.geojson"))}


PAPER_LINE = '''
june.line(orcas, x="year", y="whales",
          colour="pod",
          width="half",
          title="Southern Resident orcas",
          ylabel="Whales",
          xlabel=None)
'''
PAPERS = {
    "paper_white": '\njune.use(paper="white")' + PAPER_LINE,
    "paper_cream": '\njune.use(paper="cream")' + PAPER_LINE,
    "paper_dark": '\njune.use(paper="dark",\n         colours={"categorical": "lamplight"})' + PAPER_LINE,
}

ERRORS = '''
for attempt in (
    lambda: june.bar(chicks, x="colony", y="Mass"),
    lambda: june.bar(chicks, x="colony", y=chicks["mass"]),
    lambda: june.bar(chicks, x="colony", y="mass", orient="sideways"),
    lambda: june.bar(chicks, x="colony", y="mass", orient="v", ylim=(8, 14)),
    lambda: june.bar(chicks, x="colony", y="mass", legend="keys"),
    lambda: june.use(colours={"categorical": "varsity"}),
):
    try:
        attempt()
    except june.JuneError as e:
        print("JuneError:", e)
'''
