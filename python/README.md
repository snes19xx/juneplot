# juneplot

A wrapper for matplotlib for making publication-quality charts and maps. It sets the fonts, colours, grid, legends and number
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

The charts are `bar`, `dot`, `line`, `scatter`, `histogram`, `box`, `raincloud`, `ridgeline`, `dumbbell` and `heatmap`, and `multipanel`
combines them in one figure. Maps are drawn with `map` and `overlay`, and need `pip install "juneplot[maps]"`.

The fonts are not included. `juneplot fonts` prints the commands that install them. See the
[documentation](https://snes19xx.github.io/juneplot/) for all charts, maps and options.
