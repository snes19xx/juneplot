# Notice

The Python and d3 packages do not bundle fonts or third-party data. The built design guide (`docs/guide.html`)
embeds the three typefaces below as web fonts and includes the example map data listed under Data, under
their own licences. Check each licence before redistributing them separately.

## Typefaces

| Face | Use | Licence | Get it |
| --- | --- | --- | --- |
| New Computer Modern Book | text | GUST Font License | https://download.gnu.org.ua/release/newcm/ |
| Lora (italic) | italics | SIL Open Font License 1.1, reserved font name "Lora" | https://github.com/google/fonts/tree/main/ofl/lora |
| CMU Typewriter Text | code and typed values | SIL Open Font License (CM Unicode 0.7.0 README; only its font-generation scripts are GPL) | https://sourceforge.net/projects/cm-unicode/ |

`juneplot fonts` prints the install commands.

## Data

The style guide's example maps use data with their own terms. Do not copy them out of the guide without checking:

- North Carolina counties: example data (`nc.shp`) from the R package `sf` by Edzer Pebesma, distributed
  under GPL-2 or MIT (https://github.com/r-spatial/sf).
- Toronto Major Transit Station Areas and neighbourhood boundaries: City of Toronto Open Data, under the
  Open Government Licence – Toronto (https://open.toronto.ca/open-data-licence/). Required statement:
  "Contains information licensed under the Open Government Licence – Toronto."
- Toronto transit lines: the City of Toronto's GTFS data. Major streets: the City of Toronto Centreline data.
  Both are City of Toronto Open Data, so the same Open Government Licence – Toronto statement applies.
- Documentation maps (`docs/source/maps/`, written by `scripts/make_map_data.py`), all simplified or summarized from:
  - Natural Earth: boundaries and cities. Public domain. Crimea, Somaliland and Northern Cyprus are drawn as the United Nations
    does.
  - World Bank, World Development Indicators: life expectancy, urban population, population. CC BY 4.0.
  - Wikidata: populations of states and provinces. CC0.
  - U.S. Geological Survey: earthquakes. Public domain.
  - NOAA: HURDAT2 hurricane tracks and ETOPO elevation. Public domain.
  - City of Toronto Open Data: neighbourhoods and their 2021 census populations. Licence and statement above.
- Design guide (`docs/source/guide/`, written by `scripts/make_guide_data.py`): the North Carolina counties above, simplified.
  The chart data are made up. The guide's other maps use the layers of the documentation.
