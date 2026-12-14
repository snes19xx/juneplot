# juneplot

A custom style for maps and charts: colour palettes, typography, legends and chart helpers.

| Folder    | What                                                        |
| --------- | ----------------------------------------------------------- |
| `python/` | matplotlib and geopandas helpers (`pip install ./python`)   |
| `js/`     | d3 chart functions that return SVG                          |
| `data/`   | `palettes.json`, the palette definitions both packages read |
| `docs/`   | the guide (to be added)                                     |

## Cite

If you use this in your work, please cite it. GitHub's "Cite this repository" button reads `CITATION.cff`,
and each tagged release gets a Zenodo DOI.

## Licences

Code: MIT (`LICENSE`). Palettes and guide text: CC BY 4.0 (`LICENSE-CONTENT.md`).
Typefaces and example data have their own terms (`NOTICE.md`); none are bundled.

## Releasing

1. Run `python scripts/sync_data.py` after editing `data/palettes.json`.
2. Fill in the `TODO` fields in `CITATION.cff`, `.zenodo.json` and `NOTICE.md`.
3. Tag a release on GitHub. With the Zenodo GitHub integration switched on, Zenodo archives it and mints a DOI.
