# Notice

The Python and d3 packages do not bundle fonts or third-party data. The built style guide (`docs/style.html`)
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

- North Carolina counties: the `sf` package's example data. TODO: confirm terms.
- Toronto Major Transit Station Areas and neighbourhood boundaries: City of Toronto Open Data, under the
  Open Government Licence – Toronto (https://open.toronto.ca/open-data-licence/). Required statement:
  "Contains information licensed under the Open Government Licence – Toronto."
- Toronto transit lines: the City of Toronto's GTFS data. Major streets: the City of Toronto Centreline data.
  Both are City of Toronto Open Data, so the same Open Government Licence – Toronto statement applies.
- Documentation maps (`docs/source/maps/`): neighbourhood boundaries and cycling routes from City of Toronto Open Data
  (licence and statement above), simplified; province boundaries from Natural Earth (public domain), simplified. The values
  are made up.
