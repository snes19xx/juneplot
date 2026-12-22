# juneplot

A wrapper for matplotlib for making publication-quality charts. It sets the fonts, colours, grid, legends and number
formats, and checks for overlapping text before saving a figure. The same charts are available for d3 on
[npm](https://www.npmjs.com/package/juneplot).

```python
import juneplot as june

june.use()
june.bar(df, x="colony", y="mass",
         error="sd",
         title="Chick mass by colony",
         unit="kg")
june.save("chicks.png")
```

The charts are `bar`, `dot`, `line`, `scatter`, `histogram`, `box`, `raincloud`, `dumbbell` and `heatmap`, and `multipanel`
combines them in one figure. The package also has colour palettes, and legends, scale bars and north arrows for maps made
with geopandas.

The fonts are not included. `juneplot fonts` prints the commands that install them. See the
[repository](https://github.com/snes19xx/juneplot) for the documentation.
