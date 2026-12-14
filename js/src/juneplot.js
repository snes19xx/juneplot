/**
 * juneplot.js — a D3 chart pipeline for the house academic style:
 *   white paper, serif (Lora/Times), stone gridlines, slate ticks,
 *   deep institutional colors, inline legend, figure caption.
 *
 * (The retired dual-theme build with the "fancy" style lives in FANCY/.)
 *
 * Usage (browser):  <script src="d3.v7.min.js"></script>
 *                   <script src="juneplot.js"></script>
 *                   document.body.append(junePlot.bar(data, { ... }))
 *
 * Usage (Observable): paste everything between the PASTE markers into a cell:
 *                   junePlot = {  <paste factory body>  }
 *
 * Every chart returns an SVG node and accepts the common options:
 *   width, height, title, caption, xLabel, yLabel,
 *   colors (palette override), plus per-chart options documented inline.
 */
(function (global, factory) {
  if (typeof exports === "object" && typeof module !== "undefined") {
    module.exports = factory;
  } else {
    global.makeJunePlot = factory;
    if (global.d3) global.junePlot = factory(global.d3);
  }
})(typeof self !== "undefined" ? self : this, function (d3) {
  // ---- OBSERVABLE PASTE START ----

  // ------------------------------------------------------------------
  // Theme tokens
  // ------------------------------------------------------------------
  const THEMES = {
    academic: {
      key: "academic",
      font: "Lora, 'DejaVu Serif', 'Times New Roman', serif",
      background: "#FFFFFF",
      card: null,
      ink: "#151516",
      muted: "#5A6477",
      axis: "#151516",
      grid: { stroke: "#DDD6CA", width: 0.6, opacity: 0.8 },
      errorBar: "#151516",
      markerStroke: "#FFFFFF",
      palette: ["#1e3765", "#990000", "#2d5b3f", "#8a6d1d", "#5A6477", "#6b3a5b"],
      title: { size: 20, weight: 400, spacing: "0", y: 45 },
      subtitle: { size: 17, weight: 400 },
      axisText: { size: 12, sizeY: 12, weight: 400 },
      label: { size: 14, weight: 400 },
      caption: { size: 13, color: "#151516" }
    }
  };

  const theme = (name) => THEMES[name] || THEMES.academic;
  const acc = (a) => (typeof a === "function" ? a : (d) => d[a]);

  // ------------------------------------------------------------------
  // Frame: background, card, title, caption + plot-area geometry
  // ------------------------------------------------------------------
  function frame(opts = {}) {
    const t = theme(opts.theme);
    const width = opts.width ?? 900;
    const height = opts.height ?? 520;
    const hasTitle = opts.title != null;
    const hasSubtitle = opts.subtitle != null;
    const legendRows = opts.legendRows ?? 0;
    const hasCaption = opts.caption != null || opts.footnote != null;
    const hasBoth = opts.caption != null && opts.footnote != null;
    const extraTop = opts.extraTop ?? 0;
    const subH = hasSubtitle ? 26 : 0; // subtitle pushes legend + plot down
    // caption / footnote sizes are overridable (some venues want the caption
    // at title size); the space reserved below the plot grows to match
    const capSize = opts.captionSize ?? t.caption.size;
    const noteSize = opts.footnoteSize ?? 10;
    const capH = capSize + 11;   // 24 at the default 13px
    const noteH = noteSize + 14; // 24 at the default 10px

    const m = {
      // legendRows = number of legend LINES (see legendLines); each extra
      // line pushes the plot down by 24px
      top: (hasTitle ? (legendRows ? 112 : 82) : 42) + subH +
        (legendRows > 1 ? (legendRows - 1) * 24 : 0) + extraTop,
      right: opts.marginRight ?? 45,
      bottom: (opts.marginBottom ?? 75) +
        (hasBoth ? capH + noteSize + 8 : opts.caption != null ? capH : hasCaption ? noteH : 0),
      left: opts.marginLeft ?? 70,
      cardTop: 0
    };

    const svg = d3
      .create("svg")
      .attr("viewBox", [0, 0, width, height])
      .attr("style", `max-width: 100%; height: auto; font-family: ${t.font};`);

    svg.append("rect")
      .attr("width", width).attr("height", height)
      .attr("fill", t.background);

    // border: thin ink rule around the whole figure (common option).
    // Inset a full unit — a stroke hugging the viewport edge disappears
    // when a tall figure is downscaled in the preview.
    if (opts.border) {
      svg.append("rect")
        .attr("x", 1).attr("y", 1)
        .attr("width", width - 2).attr("height", height - 2)
        .attr("fill", "none")
        .attr("stroke", t.ink)
        .attr("stroke-width", opts.borderWidth ?? 1.5);
    }

    if (hasTitle) {
      svg.append("text")
        .attr("x", width / 2).attr("y", t.title.y)
        .attr("text-anchor", "middle")
        .attr("font-weight", t.title.weight)
        .attr("font-size", `${t.title.size}px`)
        .attr("fill", t.ink)
        .attr("letter-spacing", t.title.spacing)
        .text(opts.title);
    }

    if (hasSubtitle) {
      svg.append("text")
        .attr("x", width / 2)
        .attr("y", (hasTitle ? t.title.y : 20) + 26)
        .attr("text-anchor", "middle")
        .attr("font-weight", t.subtitle.weight)
        .attr("font-size", `${t.subtitle.size}px`)
        .attr("fill", t.muted)
        .text(opts.subtitle);
    }

    if (opts.caption != null) {
      svg.append("text")
        .attr("x", width / 2)
        .attr("y", height - 16)
        .attr("text-anchor", "middle")
        .attr("font-size", `${capSize}px`)
        .attr("fill", t.caption.color)
        .text(opts.caption);
    }

    if (opts.footnote != null) {
      svg.append("text")
        .attr("x", m.left)
        .attr("y", height - (hasBoth ? 16 + capSize + 7 : 16))
        .attr("font-size", `${noteSize}px`)
        .attr("font-style", "italic")
        .attr("fill", t.muted)
        .text(opts.footnote);
    }

    m.extraTop = extraTop;

    const inner = {
      x0: m.left,
      x1: width - m.right,
      y0: m.top,
      y1: height - m.bottom,
      w: width - m.left - m.right,
      h: height - m.top - m.bottom
    };
    return { svg, t, width, height, m, inner };
  }

  // ------------------------------------------------------------------
  // Axis / grid / label helpers (replicating the reference styling)
  // ------------------------------------------------------------------
  function axisBottom(f, scale, opts = {}) {
    const { svg, t, inner } = f;
    const ax = d3.axisBottom(scale).tickSizeOuter(0);
    ax.tickSize(6).tickPadding(8);
    if (opts.ticks != null) ax.ticks(opts.ticks);
    if (opts.format != null) ax.tickFormat(opts.format);
    if (opts.values != null) ax.tickValues(opts.values);
    if (opts.format == null && opts.values == null && scale.ticks) {
      const tk = scale.ticks(opts.ticks ?? 10);
      const yf = yearTickFormat(tk) ?? bigTickFormat(tk);
      if (yf) ax.tickFormat(yf);
    }

    // band scales of real Dates would print locale dumps — give them a
    // readable calendar default
    const dateBand = scale.bandwidth && opts.format == null &&
      scale.domain().every((v) => v instanceof Date);
    const dateLabel = d3.timeFormat("%-d %b %Y");
    if (dateBand) ax.tickFormat(dateLabel);

    // dense band/point axes: labels that cannot sit side by side are
    // thinned (numeric categories, e.g. years) or angled (text ones)
    let rotate = false;
    if (scale.bandwidth && opts.values == null) {
      const domain = scale.domain();
      const label = (v) => (dateBand ? dateLabel(v) : String(v));
      const longest = d3.max(domain, (v) => label(v).length) ?? 0;
      const avail = scale.step ? scale.step() : 0;
      const est = longest * t.axisText.size * 0.62;
      if (domain.length > 2 && avail > 0 && est > avail * 0.95) {
        if (domain.every((v) => v !== "" && v != null && !isNaN(+v))) {
          const k = Math.ceil(est / avail);
          ax.tickValues(domain.filter((_, i) => i % k === 0));
        } else {
          rotate = true;
          if (opts.format == null && !dateBand)
            ax.tickFormat((v) => (String(v).length > 12 ? String(v).slice(0, 11) + "…" : v));
        }
      }
    }

    svg.append("g")
      .attr("transform", `translate(0,${inner.y1})`)
      .call(ax)
      .call((g) => {
        g.select(".domain")
          .attr("stroke", t.axis)
          .attr("stroke-width", 1);
        g.selectAll(".tick line").attr("stroke", t.axis);
        g.selectAll(".tick text")
          .attr("fill", t.muted)
          .attr("font-weight", t.axisText.weight)
          .attr("font-size", `${t.axisText.size}px`)
          .attr("dy", null);
        if (rotate)
          g.selectAll(".tick text")
            .attr("transform", "rotate(-35)")
            .attr("text-anchor", "end")
            .attr("dx", "-4")
            .attr("dy", "6");
      });
  }

  function axisLeft(f, scale, opts = {}) {
    const { svg, t, inner } = f;
    const ax = d3.axisLeft(scale).tickSizeOuter(0);
    ax.tickSize(6).tickPadding(8);
    if (opts.ticks != null) ax.ticks(opts.ticks);
    if (opts.format != null) ax.tickFormat(opts.format);
    if (opts.values != null) ax.tickValues(opts.values);
    if (opts.format == null && opts.values == null && scale.ticks) {
      const tk = scale.ticks(opts.ticks ?? 10);
      const yf = yearTickFormat(tk) ?? bigTickFormat(tk);
      if (yf) ax.tickFormat(yf);
    }
    // band scales of real Dates: readable calendar labels, not locale dumps
    if (scale.bandwidth && opts.format == null &&
        scale.domain().every((v) => v instanceof Date))
      ax.tickFormat(d3.timeFormat("%-d %b %Y"));

    svg.append("g")
      .attr("transform", `translate(${inner.x0},0)`)
      .call(ax)
      .call((g) => {
        g.select(".domain")
          .attr("stroke", t.axis)
          .attr("stroke-width", 1);
        g.selectAll(".tick line").attr("stroke", t.axis).attr("stroke-width", 1);
        g.selectAll(".tick text")
          .attr("fill", t.muted)
          .attr("font-weight", t.axisText.weight)
          .attr("font-size", `${t.axisText.sizeY}px`)
          .attr("dx", null);
      });
  }

  // Stone gridlines.
  function grid(f, x, y, { vertical = true, horizontal = true } = {}) {
    const { svg, t, inner } = f;
    if (!t.grid) return;
    if (horizontal && y) {
      svg.append("g")
        .attr("transform", `translate(${inner.x0},0)`)
        .call(d3.axisLeft(y).tickSize(-inner.w).tickFormat(""))
        .call((g) => g.select(".domain").remove())
        .call((g) =>
          g.selectAll(".tick line")
            .attr("stroke", t.grid.stroke)
            .attr("stroke-width", t.grid.width)
            .attr("stroke-opacity", t.grid.opacity));
    }
    if (vertical && x) {
      svg.append("g")
        .attr("transform", `translate(0,${inner.y1})`)
        .call(d3.axisBottom(x).tickSize(-inner.h).tickFormat(""))
        .call((g) => g.select(".domain").remove())
        .call((g) =>
          g.selectAll(".tick line")
            .attr("stroke", t.grid.stroke)
            .attr("stroke-width", t.grid.width)
            .attr("stroke-opacity", t.grid.opacity));
    }
  }

  function xAxisLabel(f, text) {
    if (!text) return;
    const { svg, t, inner, width } = f;
    svg.append("text")
      .attr("x", (inner.x0 + inner.x1) / 2)
      .attr("y", inner.y1 + 44)
      .attr("text-anchor", "middle")
      .attr("font-weight", t.label.weight)
      .attr("font-size", `${t.label.size}px`)
      .attr("fill", t.ink)
      .text(text);
  }

  function yAxisLabel(f, text) {
    if (!text) return;
    const { svg, t, inner } = f;
    svg.append("text")
      .attr("transform", "rotate(-90)")
      .attr("x", -((inner.y0 + inner.y1) / 2))
      .attr("y", Math.max(20, f.m.left - 60))
      .attr("text-anchor", "middle")
      .attr("font-weight", t.label.weight)
      .attr("font-size", `${t.label.size}px`)
      .attr("fill", t.ink)
      .text(text);
  }

  // ------------------------------------------------------------------
  // Legend — inline, centered under the title.
  // shape: "square" | "line" | "dot".
  // ------------------------------------------------------------------
  function legend(f, items, colorOf, shape = "square") {
    if (!items || !items.length) return;
    legendInline(f, items, colorOf, shape);
  }

  // Legend wrapping: items flow into as many centered lines as needed
  // (24px apart). frame() must be told the line count via legendRows —
  // compute it with legendLines(items, shape, width) so the top margin
  // grows to match.
  const LEGEND_LINE_H = 24;

  // crowded legends (many stacked columns / series) step the text down so the
  // header doesn't swallow the plot — 13px up to 6 items, 10px floor at 15+
  function legendFontSize(items) {
    const n = items ? items.length : 0;
    return n <= 6 ? 13 : n <= 9 ? 12 : n <= 14 ? 11 : 10;
  }

  function legendItemWidths(items, shape) {
    const swatchW = shape === "line" ? 30 : shape === "dot" ? 9 : 13;
    const fs = legendFontSize(items); // ≈ 6.6 px/char at 13px, scaled down with the font
    return items.map((d) => swatchW + 10 + String(d).length * fs * 0.51 + 12 + fs);
  }

  function legendWrap(items, shape, width) {
    const maxW = (width ?? 900) - 60;
    const widths = legendItemWidths(items, shape);
    const lines = [];
    let line = [], lineW = 0;
    items.forEach((d, i) => {
      if (line.length && lineW + widths[i] > maxW) {
        lines.push({ items: line, w: lineW });
        line = []; lineW = 0;
      }
      line.push({ d, w: widths[i] });
      lineW += widths[i];
    });
    if (line.length) lines.push({ items: line, w: lineW });
    return lines;
  }

  function legendLines(items, shape, width) {
    return items && items.length ? legendWrap(items, shape, width).length : 0;
  }

  function legendInline(f, items, colorOf, shape) {
    const { svg, t, width, m } = f;
    const swatchW = shape === "line" ? 30 : shape === "dot" ? 9 : 13;
    const fs = legendFontSize(items);
    const lines = legendWrap(items, shape, width);
    const y0 = Math.max(24, m.top - (m.extraTop || 0) - 34 - (lines.length - 1) * LEGEND_LINE_H);

    lines.forEach((ln, li) => {
      const g = svg.append("g")
        .attr("transform", `translate(${(width - ln.w) / 2}, ${y0 + li * LEGEND_LINE_H})`);
      let cx = 0;
      g.selectAll("g")
        .data(ln.items)
        .join("g")
        .attr("transform", (it) => {
          const x = cx;
          cx += it.w;
          return `translate(${x},0)`;
        })
        .call((item) => {
          if (shape === "line") {
            item.append("line")
              .attr("x1", 0).attr("x2", 30)
              .attr("stroke", (it) => colorOf(it.d)).attr("stroke-width", 2.2);
            item.append("circle")
              .attr("cx", 15).attr("r", 3.5)
              .attr("fill", (it) => colorOf(it.d))
              .attr("stroke", t.background).attr("stroke-width", 1);
          } else if (shape === "dot") {
            item.append("circle")
              .attr("cx", 4.5).attr("r", 4.5)
              .attr("fill", (it) => colorOf(it.d));
          } else {
            item.append("rect")
              .attr("y", -6.5).attr("width", 13).attr("height", 13)
              .attr("fill", (it) => colorOf(it.d));
          }
          item.append("text")
            .attr("x", swatchW + 10).attr("dy", "0.35em")
            .attr("fill", t.ink)
            .attr("font-size", `${fs}px`)
            .text((it) => it.d);
        });
    });
  }

  // Bar path with a rounded top (r = 0 → plain rectangle).
  function roundedTopBar(x, y, w, h, r) {
    const cr = Math.max(0, Math.min(r, h, w / 2));
    return `M${x},${y + h} V${y + cr}
            a${cr},${cr} 0 0 1 ${cr},-${cr}
            h${w - 2 * cr}
            a${cr},${cr} 0 0 1 ${cr},${cr}
            V${y + h} z`;
  }

  // Vertical bar from baseline pixel yBase to value pixel yEnd, rounded
  // at the value end only — works for bars growing up or down (diverging).
  function roundedBarV(x, yBase, yEnd, w, r) {
    const h = Math.abs(yEnd - yBase);
    const cr = Math.max(0, Math.min(r, h, w / 2));
    if (yEnd <= yBase) {
      return `M${x},${yBase} V${yEnd + cr}
              a${cr},${cr} 0 0 1 ${cr},-${cr} h${w - 2 * cr}
              a${cr},${cr} 0 0 1 ${cr},${cr} V${yBase} z`;
    }
    return `M${x},${yBase} V${yEnd - cr}
            a${cr},${cr} 0 0 0 ${cr},${cr} h${w - 2 * cr}
            a${cr},${cr} 0 0 0 ${cr},-${cr} V${yBase} z`;
  }

  // Horizontal bar from baseline pixel xBase to value pixel xEnd, rounded
  // at the value end only — bars may grow right or left.
  function roundedBarH(xBase, xEnd, y, h, r) {
    const w = Math.abs(xEnd - xBase);
    const cr = Math.max(0, Math.min(r, w, h / 2));
    if (xEnd >= xBase) {
      return `M${xBase},${y} H${xEnd - cr}
              a${cr},${cr} 0 0 1 ${cr},${cr} v${h - 2 * cr}
              a${cr},${cr} 0 0 1 -${cr},${cr} H${xBase} z`;
    }
    return `M${xBase},${y} H${xEnd + cr}
            a${cr},${cr} 0 0 0 -${cr},${cr} v${h - 2 * cr}
            a${cr},${cr} 0 0 0 ${cr},-${cr} H${xBase} z`;
  }

  // Ink color that stays readable on a given fill.
  function inkOn(fill, t) {
    return d3.lab(fill).l > 62 ? t.ink : "#ffffff";
  }

  // pass n (series count) to guard against color recycling: when a chart needs
  // more colors than the palette holds, extra ones are lightened variants of
  // the base colors instead of exact repeats
  function paletteOf(f, opts, n = 0) {
    const base = opts.colors ?? f.t.palette;
    if (!n || n <= base.length) return base;
    const out = base.slice();
    for (let i = base.length; i < n; i++) {
      const c = d3.lab(base[i % base.length]);
      c.l = Math.min(90, c.l + 24 * Math.floor(i / base.length));
      out.push(c.formatHex());
    }
    return out;
  }

  function looksLikeIntegers(values) {
    return values.every((v) => Number.isInteger(+v));
  }

  // integer-valued axes: d3 may still emit fractional ticks (e.g. half-years);
  // plain d3.format("d") would ROUND them into duplicate labels — blank them instead
  const intTickFormat = (v) => (Number.isInteger(+v) ? d3.format("d")(+v) : "");

  // years rendered with d3's default grouped format read as "2,024" —
  // when every tick is an integer in [1000, 3000], format plain instead
  function yearTickFormat(ticks) {
    return ticks.length && ticks.every((v) => Number.isInteger(v) && v >= 1000 && v <= 3000)
      ? d3.format("d")
      : null;
  }

  // raw aggregated floats must never label a chart as "9.21333333333" —
  // integers keep digit grouping, everything else trims to 3 decimals
  const smartValueFormat = (v) =>
    Number.isInteger(v) ? d3.format(",")(v) : d3.format(",.3~f")(v);

  // grouped labels for big values ("15,000,000") overflow the margins —
  // compact to SI notation (15M) once ticks reach six figures
  function bigTickFormat(ticks) {
    return ticks.length && ticks.every((v) => typeof v === "number" && isFinite(v)) &&
      Math.max(...ticks.map((v) => Math.abs(v))) >= 1e5
      ? (v) => d3.format("~s")(v).replace("G", "B")
      : null;
  }

  // ==================================================================
  // 1. BAR — grouped / stacked / diverging bars with optional error bars
  //    opts: x, y, group?, error?, yDomain?, yTicks?, yFormat?,
  //          stack? (with group: stacked instead of dodged),
  //          normalize? (stacked as share of category total),
  //          valueLabels? (not in stacked mode)
  //    Negative values work automatically: bars grow down from a drawn
  //    zero line and value labels flip below the bar.
  // ==================================================================
  function bar(data, opts = {}) {
    // wide data: y may be an ARRAY of value columns — each column becomes one
    // stacked segment (legend = the column names), no reshaping needed upstream
    if (Array.isArray(opts.y)) {
      const xa = acc(opts.x ?? "category");
      data = data.flatMap((d) => opts.y.map((c, i) => ({
        __cat: xa(d),
        __val: +acc(c)(d),
        __col: typeof c === "function" ? `series ${i + 1}` : String(c)
      })));
      opts = { ...opts, x: "__cat", y: "__val", group: "__col", stack: true, error: null };
    }
    const xv = acc(opts.x ?? "category");
    const yv = acc(opts.y ?? "value");
    const gv = opts.group != null ? acc(opts.group) : null;
    const ev = opts.error != null ? acc(opts.error) : null;
    const stacked = !!opts.stack && gv != null;

    const categories = [...new Set(data.map(xv))];
    const groups = gv ? [...new Set(data.map(gv))] : null;

    const f = frame({ ...opts, legendRows: groups ? legendLines(groups, "square", opts.width) : 0 });
    const { svg, t, inner } = f;
    const palette = paletteOf(f, opts, (groups ?? categories).length);
    const r = 0;

    const x0 = d3.scaleBand()
      .domain(categories)
      .rangeRound([inner.x0, inner.x1])
      .paddingInner(0.4)
      .paddingOuter(0.2);

    const x1 = groups && !stacked
      ? d3.scaleBand().domain(groups).rangeRound([0, x0.bandwidth()]).padding(0.02)
      : null;

    let layers = null;
    let yDomain = opts.yDomain;
    if (stacked) {
      const byCat = d3.rollup(data, (v) => d3.sum(v, yv), xv, gv);
      const totals = new Map(categories.map((c) => {
        const m = byCat.get(c);
        return [c, d3.sum(groups, (g) => Math.abs(m?.get(g) ?? 0)) || 1];
      }));
      const wide = categories.map((c) => {
        const row = { ___cat: c };
        for (const g of groups) {
          const v = byCat.get(c)?.get(g) ?? 0;
          row[g] = opts.normalize ? v / totals.get(c) : v;
        }
        return row;
      });
      layers = d3.stack().keys(groups).offset(d3.stackOffsetDiverging)(wide);
      if (!yDomain) {
        const lo = Math.min(0, d3.min(layers, (l) => d3.min(l, (p) => p[0])));
        const hi = Math.max(0, d3.max(layers, (l) => d3.max(l, (p) => p[1])));
        yDomain = [lo < 0 ? lo * 1.05 : 0, hi > 0 ? hi * 1.05 : 0];
      }
    } else if (!yDomain) {
      const lo = Math.min(0, d3.min(data, (d) => yv(d) - (ev ? ev(d) : 0)));
      const hi = Math.max(0, d3.max(data, (d) => yv(d) + (ev ? ev(d) : 0)));
      const pad = (hi - lo) * 0.05;
      yDomain = [lo < 0 ? lo - pad : 0, hi > 0 ? hi + pad : 0];
    }

    const y = d3.scaleLinear()
      .domain(yDomain).nice()
      .rangeRound([inner.y1, inner.y0]);
    const yFmt = opts.yFormat ??
      (stacked && opts.normalize ? d3.format(".0%")
        : bigTickFormat(y.ticks(opts.yTicks ?? 7)) ??
          (y.ticks(opts.yTicks ?? 7).every((v) => Number.isInteger(v)) ? d3.format(",d") : d3.format(".1f")));

    const color = d3.scaleOrdinal().domain(groups ?? categories).range(palette);

    grid(f, null, y, { vertical: false });
    axisBottom(f, x0);
    axisLeft(f, y, { ticks: opts.yTicks ?? 7, format: yFmt });
    xAxisLabel(f, opts.xLabel);
    yAxisLabel(f, opts.yLabel);

    const yZero = y(Math.max(y.domain()[0], Math.min(y.domain()[1], 0)));

    if (stacked) {
      svg.append("g")
        .selectAll("g")
        .data(layers)
        .join("g")
        .attr("fill", (l) => color(l.key))
        .selectAll("rect")
        .data((l) => l)
        .join("rect")
        .attr("x", (p) => x0(p.data.___cat))
        .attr("y", (p) => Math.min(y(p[0]), y(p[1])))
        .attr("width", x0.bandwidth())
        .attr("height", (p) => Math.abs(y(p[0]) - y(p[1])))
        .attr("stroke", t.background)
        .attr("stroke-width", 1);
    } else {
      const cats = svg.append("g")
        .selectAll("g")
        .data(categories)
        .join("g")
        .attr("transform", (d) => `translate(${x0(d)},0)`);

      cats.selectAll("path.bar")
        .data((cat) => data.filter((d) => xv(d) === cat))
        .join("path")
        .attr("class", "bar")
        .attr("fill", (d) => color(gv ? gv(d) : xv(d)))
        .attr("d", (d) => {
          const bx = gv ? x1(gv(d)) : 0;
          const bw = gv ? x1.bandwidth() : x0.bandwidth();
          return roundedBarV(bx, yZero, y(yv(d)), bw, r);
        });

      if (ev) {
        const cap = 5;
        const cx = (d) => (gv ? x1(gv(d)) + x1.bandwidth() / 2 : x0.bandwidth() / 2);
        const eData = (cat) => data.filter((d) => xv(d) === cat);
        cats.selectAll("line.eb-vert").data(eData).join("line")
          .attr("x1", cx).attr("x2", cx)
          .attr("y1", (d) => y(yv(d) + ev(d)))
          .attr("y2", (d) => y(yv(d) - ev(d)))
          .attr("stroke", t.errorBar).attr("stroke-width", 1.2);
        for (const end of [+1, -1]) {
          cats.selectAll(`line.eb-${end > 0 ? "top" : "bot"}`).data(eData).join("line")
            .attr("x1", (d) => cx(d) - cap).attr("x2", (d) => cx(d) + cap)
            .attr("y1", (d) => y(yv(d) + end * ev(d)))
            .attr("y2", (d) => y(yv(d) + end * ev(d)))
            .attr("stroke", t.errorBar).attr("stroke-width", 1.2);
        }
      }

      // value labels beyond the bar end: true → formatted value,
      // or a function d => string ("\n" splits into stacked lines);
      // negative bars get their label below.
      if (opts.valueLabels) {
        const labelOf = typeof opts.valueLabels === "function"
          ? opts.valueLabels
          : (d) => yFmt(yv(d));
        const cx = (d) => (gv ? x1(gv(d)) + x1.bandwidth() / 2 : x0.bandwidth() / 2);
        cats.selectAll("text.val")
          .data((cat) => data.filter((d) => xv(d) === cat))
          .join("text")
          .attr("class", "val")
          .attr("text-anchor", "middle")
          .attr("font-size", "10px")
          .attr("font-weight", 400)
          .attr("fill", t.ink)
          .each(function (d) {
            const lines = String(labelOf(d)).split("\n");
            const neg = yv(d) < 0;
            const edge = y(yv(d) + (neg ? -1 : 1) * (ev ? ev(d) : 0));
            const yTop = neg
              ? edge + 15
              : edge - 7 - (lines.length - 1) * 12;
            const node = d3.select(this).attr("y", yTop);
            lines.forEach((ln, i) => {
              node.append("tspan")
                .attr("x", cx(d))
                .attr("dy", i === 0 ? 0 : 12)
                .text(ln);
            });
          });
      }
    }

    if (y.domain()[0] < 0 && y.domain()[1] > 0) {
      svg.append("line")
        .attr("x1", inner.x0).attr("x2", inner.x1)
        .attr("y1", yZero).attr("y2", yZero)
        .attr("stroke", t.ink)
        .attr("stroke-width", 1);
    }

    if (groups) legend(f, groups, color, "square");
    return svg.node();
  }

  // ==================================================================
  // 2. LINE — multi-series line with markers
  //    opts: x, y, series?, yDomain?, xTicks?, yTicks?, markers?,
  //          lo? + hi? (both → shaded confidence band per series)
  // ==================================================================
  function line(data, opts = {}) {
    const xv = acc(opts.x ?? "x");
    const yv = acc(opts.y ?? "y");
    const sv = opts.series != null ? acc(opts.series) : null;
    // lo + hi (both) draw a shaded confidence band under each line
    const lov = opts.lo != null && opts.hi != null ? acc(opts.lo) : null;
    const hiv = lov ? acc(opts.hi) : null;
    const seriesNames = sv ? [...new Set(data.map(sv))] : ["value"];

    const f = frame({ ...opts, legendRows: sv ? legendLines(seriesNames, "line", opts.width) : 0 });
    const { svg, t, inner } = f;
    const palette = paletteOf(f, opts);

    const isTime = data.some((d) => xv(d) instanceof Date);
    const [xMin, xMax] = d3.extent(data, xv);
    const padX = isTime ? 0 : (xMax - xMin) * 0.03;
    const x = (isTime ? d3.scaleTime() : d3.scaleLinear())
      .domain([isTime ? xMin : xMin - padX, isTime ? xMax : xMax + padX])
      .range([inner.x0, inner.x1]);

    const y = d3.scaleLinear()
      .domain(opts.yDomain ??
        d3.extent(data.flatMap((d) => (lov ? [yv(d), lov(d), hiv(d)] : [yv(d)])))).nice()
      .range([inner.y1, inner.y0]);

    const color = d3.scaleOrdinal().domain(seriesNames).range(palette);
    const xFormat = opts.xFormat ??
      (!isTime && looksLikeIntegers(data.map(xv)) ? intTickFormat : null);

    grid(f, x, y);
    axisBottom(f, x, { ticks: opts.xTicks, format: xFormat });
    axisLeft(f, y, { ticks: opts.yTicks ?? 5, format: opts.yFormat });
    xAxisLabel(f, opts.xLabel);
    yAxisLabel(f, opts.yLabel);

    const grouped = sv ? d3.group(data, sv) : new Map([["value", data]]);
    const path = d3.line().x((d) => x(xv(d))).y((d) => y(yv(d)));

    if (lov) {
      const band = d3.area()
        .x((d) => x(xv(d)))
        .y0((d) => y(lov(d)))
        .y1((d) => y(hiv(d)));
      svg.append("g")
        .selectAll("path")
        .data(grouped)
        .join("path")
        .attr("fill", (d) => color(d[0]))
        .attr("fill-opacity", 0.14)
        .attr("stroke", "none")
        .attr("d", (d) => band(d[1].slice().sort((a, b) => xv(a) - xv(b))));
    }

    svg.append("g")
      .selectAll("path")
      .data(grouped)
      .join("path")
      .attr("fill", "none")
      .attr("stroke", (d) => color(d[0]))
      .attr("stroke-width", 2.2)
      .attr("d", (d) => path(d[1].slice().sort((a, b) => xv(a) - xv(b))));

    if (opts.markers !== false) {
      svg.append("g")
        .selectAll("g")
        .data(grouped)
        .join("g")
        .attr("fill", (d) => color(d[0]))
        .selectAll("circle")
        .data((d) => d[1])
        .join("circle")
        .attr("cx", (d) => x(xv(d)))
        .attr("cy", (d) => y(yv(d)))
        .attr("r", 3.5)
        .attr("stroke", t.markerStroke)
        .attr("stroke-width", 1);
    }

    if (sv) legend(f, seriesNames, color, "line");
    return svg.node();
  }

  // ==================================================================
  // 3. AREA — filled area(s) under line(s)
  //    opts: x, y, series?, yDomain?, baseline?
  // ==================================================================
  function area(data, opts = {}) {
    const xv = acc(opts.x ?? "x");
    const yv = acc(opts.y ?? "y");
    const sv = opts.series != null ? acc(opts.series) : null;
    const seriesNames = sv ? [...new Set(data.map(sv))] : ["value"];

    const f = frame({ ...opts, legendRows: sv ? legendLines(seriesNames, "line", opts.width) : 0 });
    const { svg, inner } = f;
    const palette = paletteOf(f, opts);

    const isTime = data.some((d) => xv(d) instanceof Date);
    const x = (isTime ? d3.scaleTime() : d3.scaleLinear())
      .domain(d3.extent(data, xv))
      .range([inner.x0, inner.x1]);

    const y = d3.scaleLinear()
      .domain(opts.yDomain ?? [opts.baseline ?? 0, d3.max(data, yv) * 1.05]).nice()
      .range([inner.y1, inner.y0]);

    const color = d3.scaleOrdinal().domain(seriesNames).range(palette);
    const xFormat = opts.xFormat ??
      (!isTime && looksLikeIntegers(data.map(xv)) ? intTickFormat : null);

    grid(f, x, y);
    axisBottom(f, x, { ticks: opts.xTicks, format: xFormat });
    axisLeft(f, y, { ticks: opts.yTicks ?? 5, format: opts.yFormat });
    xAxisLabel(f, opts.xLabel);
    yAxisLabel(f, opts.yLabel);

    const grouped = sv ? d3.group(data, sv) : new Map([["value", data]]);
    const sorted = (vals) => vals.slice().sort((a, b) => xv(a) - xv(b));
    const areaPath = d3.area()
      .x((d) => x(xv(d)))
      .y0(y(y.domain()[0]))
      .y1((d) => y(yv(d)));
    const linePath = d3.line().x((d) => x(xv(d))).y((d) => y(yv(d)));

    for (const [name, vals] of grouped) {
      svg.append("path")
        .attr("fill", color(name))
        .attr("fill-opacity", 0.22)
        .attr("d", areaPath(sorted(vals)));
      svg.append("path")
        .attr("fill", "none")
        .attr("stroke", color(name))
        .attr("stroke-width", 2.2)
        .attr("d", linePath(sorted(vals)));
    }

    if (sv) legend(f, seriesNames, color, "line");
    return svg.node();
  }

  // ==================================================================
  // 4. SCATTER — points; optional series colors, side-by-side facet
  //    panels, log scales, bubble sizing, trend lines, labeled points,
  //    and reference guides.
  //    opts: x, y, series?, facet?, size? (+ sizeRange), r?, opacity?,
  //          xScale/yScale: "log"?, trend? (OLS fit — per series when
  //          series is set, dashed; otherwise one solid line),
  //          diagonal? (dotted y=x guide), refX?/refY? (dashed guides),
  //          pointLabels? (d => string|null: labeled dark markers,
  //          "\n" wraps), xDomain?, yDomain?, xTicks?/yTicks?,
  //          xTickValues?/yTickValues?, xFormat?/yFormat?,
  //          xLabel (string, or array = one label per facet), yLabel
  // ==================================================================
  function scatter(data, opts = {}) {
    const xv = acc(opts.x ?? "x");
    const yv = acc(opts.y ?? "y");
    const sv = opts.series != null ? acc(opts.series) : null;
    const fv = opts.facet != null ? acc(opts.facet) : null;
    const zv = opts.size != null ? acc(opts.size) : null;
    const lv = opts.pointLabels != null ? acc(opts.pointLabels) : null;
    const seriesNames = sv ? [...new Set(data.map(sv))] : null;
    const facets = fv ? [...new Set(data.map(fv))] : [null];

    const f = frame({
      ...opts,
      legendRows: sv ? legendLines(seriesNames, "dot", opts.width) : 0,
      extraTop: fv ? 44 : 0
    });
    const { svg, t, inner } = f;
    const palette = paletteOf(f, opts);

    const logX = opts.xScale === "log";
    const logY = opts.yScale === "log";
    const padded = (ext, log) => log
      ? [ext[0] / 1.35, ext[1] * 1.35]
      : [ext[0] - (ext[1] - ext[0]) * 0.05, ext[1] + (ext[1] - ext[0]) * 0.05];

    const facetGap = 55;
    const nF = facets.length;
    const facetW = (inner.w - facetGap * (nF - 1)) / nF;

    const x = (logX ? d3.scaleLog() : d3.scaleLinear())
      .domain(opts.xDomain ?? padded(d3.extent(data, xv), logX))
      .range([0, facetW]);
    const y = (logY ? d3.scaleLog() : d3.scaleLinear())
      .domain(opts.yDomain ?? padded(d3.extent(data, yv), logY))
      .range([inner.h, 0]);

    const color = sv
      ? d3.scaleOrdinal().domain(seriesNames).range(palette)
      : () => palette[0];
    const rz = zv
      ? d3.scaleSqrt().domain(d3.extent(data, zv)).range(opts.sizeRange ?? [2.5, 11])
      : null;
    const rOf = (d) => (rz ? rz(zv(d)) : opts.r ?? 3.5);

    // OLS fit in the screen space of the chosen scales
    // (log axis → fit on log values), drawn as a straight line.
    const tX = (v) => (logX ? Math.log(v) : v);
    const tY = (v) => (logY ? Math.log(v) : v);
    const fit = (rows) => {
      const px = rows.map((d) => tX(xv(d)));
      const py = rows.map((d) => tY(yv(d)));
      const mx = d3.mean(px), my = d3.mean(py);
      const b = d3.sum(px.map((v, i) => (v - mx) * (py[i] - my))) /
        (d3.sum(px.map((v) => (v - mx) ** 2)) || 1);
      return { a: my - b * mx, b };
    };

    const clipId = "snes-clip-" + Math.random().toString(36).slice(2, 8);
    svg.append("defs").append("clipPath").attr("id", clipId)
      .append("rect").attr("width", facetW).attr("height", inner.h);

    const styleAxis = (gg, isX) => {
      gg.select(".domain")
        .attr("stroke", t.muted)
        .attr("stroke-width", 1.2);
      gg.selectAll(".tick line").attr("stroke", t.muted);
      gg.selectAll(".tick text")
        .attr("fill", t.muted)
        .attr("font-weight", t.axisText.weight)
        .attr("font-size", `${isX ? t.axisText.size : t.axisText.sizeY}px`)
        .attr("dy", null);
    };
    const configTicks = (ax, scale, log, count, values, format) => {
      if (values != null) {
        ax.tickValues(values);
        if (format != null) ax.tickFormat(format);
      } else if (log) {
        ax.ticks(count ?? 6, format ?? "~g");
      } else {
        ax.ticks(count ?? 6);
        const f = format ?? yearTickFormat(scale.ticks(count ?? 6));
        if (f != null) ax.tickFormat(f);
      }
      return ax;
    };

    facets.forEach((facetName, i) => {
      const rows = fv ? data.filter((d) => fv(d) === facetName) : data;
      const xOff = inner.x0 + i * (facetW + facetGap);
      const g = svg.append("g").attr("transform", `translate(${xOff},${inner.y0})`);

      // per-facet stone grid (academic only)
      if (t.grid) {
        for (const [axisFn, transform] of [
          [configTicks(d3.axisLeft(y).tickSize(-facetW), y, logY,
            opts.yTicks, opts.yTickValues, null), null],
          [configTicks(d3.axisBottom(x).tickSize(-inner.h), x, logX,
            opts.xTicks, opts.xTickValues, null), `translate(0,${inner.h})`]
        ]) {
          g.append("g")
            .attr("transform", transform)
            .call(axisFn.tickFormat(""))
            .call((gg) => gg.select(".domain").remove())
            .call((gg) => gg.selectAll(".tick line")
              .attr("stroke", t.grid.stroke)
              .attr("stroke-width", t.grid.width)
              .attr("stroke-opacity", t.grid.opacity));
        }
      }

      const guides = g.append("g").attr("clip-path", `url(#${clipId})`);

      if (opts.diagonal) {
        const lo = Math.max(x.domain()[0], y.domain()[0]);
        const hi = Math.min(x.domain()[1], y.domain()[1]);
        guides.append("line")
          .attr("x1", x(lo)).attr("y1", y(lo))
          .attr("x2", x(hi)).attr("y2", y(hi))
          .attr("stroke", t.muted).attr("stroke-width", 1)
          .attr("stroke-dasharray", "2,3");
      }
      if (opts.refX != null) {
        guides.append("line")
          .attr("x1", x(opts.refX)).attr("x2", x(opts.refX))
          .attr("y1", 0).attr("y2", inner.h)
          .attr("stroke", t.muted).attr("stroke-width", 1)
          .attr("stroke-dasharray", "4,3");
      }
      if (opts.refY != null) {
        guides.append("line")
          .attr("x1", 0).attr("x2", facetW)
          .attr("y1", y(opts.refY)).attr("y2", y(opts.refY))
          .attr("stroke", t.muted).attr("stroke-width", 1)
          .attr("stroke-dasharray", "4,3");
      }

      g.append("g")
        .selectAll("circle")
        .data(rows)
        .join("circle")
        .attr("cx", (d) => x(xv(d)))
        .attr("cy", (d) => y(yv(d)))
        .attr("r", rOf)
        .attr("fill", (d) => color(sv ? sv(d) : null))
        .attr("fill-opacity", opts.opacity ?? 0.75)
        .attr("stroke", t.markerStroke)
        .attr("stroke-width", 0.6);

      if (opts.trend) {
        const sets = sv ? [...d3.group(rows, sv)] : [[null, rows]];
        for (const [name, set] of sets) {
          if (set.length < 2) continue;
          const { a, b } = fit(set);
          const [d0, d1] = x.domain().map(tX);
          const px = (tv) => x(logX ? Math.exp(tv) : tv);
          const py = (tv) => y(logY ? Math.exp(a + b * tv) : a + b * tv);
          guides.append("line")
            .attr("x1", px(d0)).attr("y1", py(d0))
            .attr("x2", px(d1)).attr("y2", py(d1))
            .attr("stroke", sv ? color(name) : t.ink)
            .attr("stroke-width", sv ? 1.8 : 1.3)
            .attr("stroke-dasharray", sv ? "6,4" : null)
            .attr("stroke-opacity", 0.9);
        }
      }

      if (lv) {
        const lab = rows.filter((d) => lv(d) != null && lv(d) !== "");
        const gl = g.append("g");
        gl.selectAll("circle").data(lab).join("circle")
          .attr("cx", (d) => x(xv(d))).attr("cy", (d) => y(yv(d)))
          .attr("r", 3.8)
          .attr("fill", t.muted);
        gl.selectAll("text").data(lab).join("text")
          .attr("font-size", "11px")
          .attr("font-weight", 400)
          .attr("fill", t.ink)
          .each(function (d) {
            const pxl = x(xv(d));
            const flip = pxl > facetW * 0.82;
            const lines = String(lv(d)).split("\n");
            const node = d3.select(this)
              .attr("y", y(yv(d)) - (lines.length - 1) * 6)
              .attr("text-anchor", flip ? "end" : "start");
            lines.forEach((ln, k) => {
              node.append("tspan")
                .attr("x", pxl + (flip ? -7 : 7))
                .attr("dy", k === 0 ? "0.32em" : 12)
                .text(ln);
            });
          });
      }

      // facet axes
      g.append("g")
        .attr("transform", `translate(0,${inner.h})`)
        .call(configTicks(
          d3.axisBottom(x).tickSize(6).tickPadding(8),
          x, logX, opts.xTicks, opts.xTickValues, opts.xFormat))
        .call((gg) => styleAxis(gg, true));

      if (i === 0) {
        g.append("g")
          .call(configTicks(
            d3.axisLeft(y).tickSize(6).tickPadding(8),
            y, logY, opts.yTicks, opts.yTickValues, opts.yFormat))
          .call((gg) => styleAxis(gg, false));
      }

      if (facetName != null) {
        svg.append("text")
          .attr("x", xOff + facetW / 2)
          .attr("y", inner.y0 - 28)
          .attr("text-anchor", "middle")
          .attr("font-weight", t.subtitle.weight)
          .attr("font-size", `${t.subtitle.size}px`)
          .attr("fill", t.ink)
          .text(facetName);
      }

      // per-facet x label when xLabel is an array
      if (Array.isArray(opts.xLabel) && opts.xLabel[i] != null) {
        svg.append("text")
          .attr("x", xOff + facetW / 2)
          .attr("y", inner.y1 + 44)
          .attr("text-anchor", "middle")
          .attr("font-weight", t.label.weight)
          .attr("font-size", `${t.label.size}px`)
          .attr("fill", t.ink)
          .text(opts.xLabel[i]);
      }
    });

    if (!Array.isArray(opts.xLabel)) xAxisLabel(f, opts.xLabel);
    yAxisLabel(f, opts.yLabel);

    if (sv) legend(f, seriesNames, color, "dot");
    return svg.node();
  }

  // ==================================================================
  // 5. DENSITY — 2D contour density, optionally faceted
  //    opts: x, y, facet?, bandwidth?, thresholds?, points?,
  //          xDomain?, yDomain?
  // ==================================================================
  function density(data, opts = {}) {
    const xv = acc(opts.x ?? "x");
    const yv = acc(opts.y ?? "y");
    const fv = opts.facet != null ? acc(opts.facet) : null;
    const facets = fv ? [...new Set(data.map(fv))] : [null];

    const f = frame({ ...opts, extraTop: fv ? 44 : 0 });
    const { svg, t, inner } = f;
    const palette = paletteOf(f, opts);
    const showPoints = opts.points ?? true;

    const facetGap = 50;
    const n = facets.length;
    const facetW = (inner.w - facetGap * (n - 1)) / n;

    const padded = (ext) => {
      const p = (ext[1] - ext[0]) * 0.06;
      return [ext[0] - p, ext[1] + p];
    };
    const x = d3.scaleLinear()
      .domain(opts.xDomain ?? padded(d3.extent(data, xv)))
      .range([0, facetW]);
    const y = d3.scaleLinear()
      .domain(opts.yDomain ?? padded(d3.extent(data, yv)))
      .range([inner.h, 0]);

    facets.forEach((facetName, i) => {
      const vals = fv ? data.filter((d) => fv(d) === facetName) : data;
      const xOffset = inner.x0 + i * (facetW + facetGap);
      const fColor = opts.color ?? palette[i % palette.length];
      const g = svg.append("g")
        .attr("transform", `translate(${xOffset}, ${inner.y0})`);

      // per-facet stone grid (academic only)
      if (t.grid) {
        for (const [axisFn, size, transform] of [
          [d3.axisLeft(y).ticks(6).tickSize(-facetW), facetW, null],
          [d3.axisBottom(x).ticks(6).tickSize(-inner.h), inner.h, `translate(0,${inner.h})`]
        ]) {
          g.append("g")
            .attr("transform", transform)
            .call(axisFn.tickFormat(""))
            .call((gg) => gg.select(".domain").remove())
            .call((gg) => gg.selectAll(".tick line")
              .attr("stroke", t.grid.stroke)
              .attr("stroke-opacity", 0.5));
        }
      }

      const contours = d3.contourDensity()
        .x((d) => x(xv(d)))
        .y((d) => y(yv(d)))
        .size([facetW, inner.h])
        .bandwidth(opts.bandwidth ?? 20)
        .thresholds(opts.thresholds ?? 30)(vals);

      const colorScale = d3.scaleLinear()
        .domain([0, d3.max(contours, (d) => d.value)])
        .range([t.background, fColor]);

      g.append("g")
        .selectAll("path")
        .data(contours)
        .join("path")
        .attr("d", d3.geoPath())
        .attr("fill", (d) => colorScale(d.value))
        .attr("fill-opacity", 0.2)
        .attr("stroke", fColor)
        .attr("stroke-opacity", 0.1)
        .attr("stroke-width", 0.5);

      if (showPoints) {
        g.selectAll("circle")
          .data(vals)
          .join("circle")
          .attr("cx", (d) => x(xv(d)))
          .attr("cy", (d) => y(yv(d)))
          .attr("r", 1.2)
          .attr("fill", fColor)
          .attr("fill-opacity", 0.1);
      }

      // facet x axis
      g.append("g")
        .attr("transform", `translate(0,${inner.h})`)
        .call(d3.axisBottom(x).ticks(6).tickSize(6).tickPadding(8))
        .call((gg) => {
          gg.select(".domain").attr("stroke", t.muted)
            .attr("stroke-width", 1.2);
          gg.selectAll(".tick text")
            .attr("fill", t.muted)
            .attr("font-weight", t.axisText.weight)
            .attr("font-size", `${t.axisText.size}px`)
            .attr("dy", null);
        });

      // facet y axis — first facet only (shared scale)
      if (i === 0) {
        g.append("g")
          .call(d3.axisLeft(y).ticks(6).tickSize(6).tickPadding(8))
          .call((gg) => {
            gg.select(".domain").attr("stroke", t.muted)
              .attr("stroke-width", 1.2);
            gg.selectAll(".tick line").attr("stroke", t.muted);
            gg.selectAll(".tick text")
              .attr("fill", t.muted)
              .attr("font-weight", t.axisText.weight)
              .attr("font-size", `${t.axisText.sizeY}px`);
          });
      }

      if (facetName != null) {
        svg.append("text")
          .attr("x", xOffset + facetW / 2)
          .attr("y", inner.y0 - 28)
          .attr("text-anchor", "middle")
          .attr("font-weight", t.subtitle.weight)
          .attr("font-size", `${t.subtitle.size}px`)
          .attr("fill", t.ink)
          .text(facetName);
      }
    });

    yAxisLabel(f, opts.yLabel);
    xAxisLabel(f, opts.xLabel);
    return svg.node();
  }

  // ==================================================================
  // 6. HISTOGRAM — binned distribution, optional overlaid series
  //    opts: value, series?, bins?, xDomain?
  // ==================================================================
  function histogram(data, opts = {}) {
    const vv = acc(opts.value ?? "value");
    const sv = opts.series != null ? acc(opts.series) : null;
    const seriesNames = sv ? [...new Set(data.map(sv))] : ["value"];

    const f = frame({ ...opts, legendRows: sv ? legendLines(seriesNames, "square", opts.width) : 0 });
    const { svg, t, inner } = f;
    const palette = paletteOf(f, opts);

    const x = d3.scaleLinear()
      .domain(opts.xDomain ?? d3.extent(data, vv)).nice()
      .range([inner.x0, inner.x1]);

    const binner = d3.bin()
      .domain(x.domain())
      .thresholds(opts.bins ?? 30)
      .value(vv);

    const grouped = sv ? d3.group(data, sv) : new Map([["value", data]]);
    const allBins = [...grouped].map(([name, vals]) => [name, binner(vals)]);

    const y = d3.scaleLinear()
      .domain([0, d3.max(allBins, ([, bins]) => d3.max(bins, (b) => b.length)) * 1.05]).nice()
      .range([inner.y1, inner.y0]);

    const color = d3.scaleOrdinal().domain(seriesNames).range(palette);

    grid(f, null, y, { vertical: false });
    axisBottom(f, x, { ticks: opts.xTicks ?? 8, format: opts.xFormat });
    axisLeft(f, y, { ticks: opts.yTicks ?? 6, format: opts.yFormat ?? d3.format("d") });
    xAxisLabel(f, opts.xLabel);
    yAxisLabel(f, opts.yLabel ?? "Count");

    const opacity = sv ? 0.5 : 0.92;
    for (const [name, bins] of allBins) {
      svg.append("g")
        .selectAll("path")
        .data(bins.filter((b) => b.length > 0))
        .join("path")
        .attr("fill", color(name))
        .attr("fill-opacity", opacity)
        .attr("d", (b) => roundedTopBar(
          x(b.x0) + 0.5, y(b.length),
          Math.max(0.5, x(b.x1) - x(b.x0) - 1),
          y(y.domain()[0]) - y(b.length),
          0));
    }

    // KDE overlay (seaborn-style), scaled from density to counts
    if (opts.kde) {
      const binW = d3.mean(allBins[0][1], (b) => b.x1 - b.x0);
      for (const [name, vals] of grouped) {
        const v = vals.map(vv);
        const sd = d3.deviation(v) || 1;
        const bwK = opts.kdeBandwidth ?? 1.06 * sd * Math.pow(v.length, -0.2);
        const pts = kde(epanechnikov(bwK), x.ticks(90), v)
          .map(([tx, den]) => [tx, Math.min(den * v.length * binW, y.domain()[1])]);
        svg.append("path")
          .attr("fill", "none")
          .attr("stroke", color(name))
          .attr("stroke-width", 2)
          .attr("d", d3.line()
            .curve(d3.curveBasis)
            .x((p) => x(p[0]))
            .y((p) => y(p[1]))(pts));
      }
    }

    if (sv) legend(f, seriesNames, color, "square");
    return svg.node();
  }

  // ==================================================================
  // 7. BOXH — horizontal box plot per category
  //    opts: y (category), x (value), whiskers: [lo, hi] percentiles
  //          (default [0.1, 0.9]) or "iqr" (1.5×IQR + outlier dots),
  //          sort? (by median, descending), ref? (dashed guide line),
  //          xScale: "log"?, xDomain?, xTicks?, xTickValues?, xFormat?,
  //          color? (single color) or colorBy: "y" (per category)
  // ==================================================================
  function boxh(data, opts = {}) {
    const yv = acc(opts.y ?? "category");
    const xvv = acc(opts.x ?? "value");
    const mode = opts.whiskers ?? [0.1, 0.9];

    const stats = d3.groups(data, yv).map(([key, rows]) => {
      const v = rows.map(xvv).sort(d3.ascending);
      const q1 = d3.quantileSorted(v, 0.25);
      const med = d3.quantileSorted(v, 0.5);
      const q3 = d3.quantileSorted(v, 0.75);
      let lo, hi, outliers = [];
      if (mode === "iqr") {
        const iqr = q3 - q1;
        lo = d3.min(v.filter((d) => d >= q1 - 1.5 * iqr));
        hi = d3.max(v.filter((d) => d <= q3 + 1.5 * iqr));
        outliers = v.filter((d) => d < lo || d > hi);
      } else {
        lo = d3.quantileSorted(v, mode[0]);
        hi = d3.quantileSorted(v, mode[1]);
      }
      return { key, q1, med, q3, lo, hi, outliers };
    });
    if (opts.sort) stats.sort((a, b) => d3.descending(a.med, b.med));

    const f = frame({ ...opts, marginLeft: opts.marginLeft ?? 160 });
    const { svg, t, inner } = f;
    const palette = paletteOf(f, opts);

    const y = d3.scaleBand()
      .domain(stats.map((d) => d.key))
      .range([inner.y0, inner.y1])
      .padding(0.45);

    const logX = opts.xScale === "log";
    const ext = [
      d3.min(stats, (s) => Math.min(s.lo, d3.min(s.outliers) ?? s.lo)),
      d3.max(stats, (s) => Math.max(s.hi, d3.max(s.outliers) ?? s.hi))
    ];
    if (opts.ref != null) {
      ext[0] = Math.min(ext[0], opts.ref);
      ext[1] = Math.max(ext[1], opts.ref);
    }
    const dom = opts.xDomain ?? (logX
      ? [ext[0] / 1.3, ext[1] * 1.3]
      : [ext[0] - (ext[1] - ext[0]) * 0.06, ext[1] + (ext[1] - ext[0]) * 0.06]);
    const x = (logX ? d3.scaleLog() : d3.scaleLinear())
      .domain(dom)
      .range([inner.x0, inner.x1]);

    const colorOf = opts.colorBy === "y"
      ? d3.scaleOrdinal().domain(stats.map((d) => d.key)).range(palette)
      : () => opts.color ?? palette[0];

    // vertical gridlines (academic only) at the same ticks as the axis
    if (t.grid) {
      const ticks = opts.xTickValues ?? x.ticks(opts.xTicks ?? 6);
      svg.append("g")
        .selectAll("line")
        .data(ticks)
        .join("line")
        .attr("x1", (v) => x(v)).attr("x2", (v) => x(v))
        .attr("y1", inner.y0).attr("y2", inner.y1)
        .attr("stroke", t.grid.stroke)
        .attr("stroke-width", t.grid.width)
        .attr("stroke-opacity", t.grid.opacity);
    }

    axisBottom(f, x, {
      ticks: opts.xTicks ?? 6,
      values: opts.xTickValues,
      format: opts.xFormat
    });
    axisLeft(f, y);
    xAxisLabel(f, opts.xLabel);
    yAxisLabel(f, opts.yLabel);

    if (opts.ref != null) {
      svg.append("line")
        .attr("x1", x(opts.ref)).attr("x2", x(opts.ref))
        .attr("y1", inner.y0).attr("y2", inner.y1)
        .attr("stroke", t.muted).attr("stroke-width", 1)
        .attr("stroke-dasharray", "4,3");
    }

    const bh = y.bandwidth();
    const g = svg.append("g");
    for (const s of stats) {
      const cy = y(s.key) + bh / 2;
      const c = colorOf(s.key);
      // whisker stem + caps
      g.append("line")
        .attr("x1", x(s.lo)).attr("x2", x(s.hi))
        .attr("y1", cy).attr("y2", cy)
        .attr("stroke", c).attr("stroke-width", 1.4);
      for (const v of [s.lo, s.hi]) {
        g.append("line")
          .attr("x1", x(v)).attr("x2", x(v))
          .attr("y1", cy - bh * 0.28).attr("y2", cy + bh * 0.28)
          .attr("stroke", c).attr("stroke-width", 1.4);
      }
      // box
      g.append("rect")
        .attr("x", x(s.q1)).attr("y", y(s.key))
        .attr("width", x(s.q3) - x(s.q1)).attr("height", bh)
        .attr("rx", 0)
        .attr("fill", c).attr("fill-opacity", 0.5)
        .attr("stroke", c).attr("stroke-width", 1.4);
      // median
      g.append("line")
        .attr("x1", x(s.med)).attr("x2", x(s.med))
        .attr("y1", y(s.key)).attr("y2", y(s.key) + bh)
        .attr("stroke", t.ink).attr("stroke-width", 1.8);
      // outliers (iqr mode)
      g.selectAll(null)
        .data(s.outliers)
        .join("circle")
        .attr("cx", (d) => x(d)).attr("cy", cy)
        .attr("r", 2.5)
        .attr("fill", "none")
        .attr("stroke", c).attr("stroke-width", 1.1);
    }
    return svg.node();
  }

  // ==================================================================
  // 8. BARH — horizontal bars with value labels at the bar end
  //    opts: y (category), x (value), sort? (descending by value),
  //          valueLabels? (true or d => string),
  //          color? (string or d => color), colorBy: "y"?,
  //          xDomain?, xTicks?, xFormat?
  //    Negative values supported: bars grow left, labels flip.
  // ==================================================================
  function barh(data, opts = {}) {
    const yv = acc(opts.y ?? "category");
    const xvv = acc(opts.x ?? "value");
    const rows = opts.sort
      ? data.slice().sort((a, b) => d3.descending(xvv(a), xvv(b)))
      : data;

    const f = frame({ ...opts, marginLeft: opts.marginLeft ?? 160 });
    const { svg, t, inner } = f;
    const palette = paletteOf(f, opts);

    const y = d3.scaleBand()
      .domain(rows.map(yv))
      .range([inner.y0, inner.y1])
      .padding(0.38);

    let dom = opts.xDomain;
    if (!dom) {
      const lo = Math.min(0, d3.min(rows, xvv));
      const hi = Math.max(0, d3.max(rows, xvv));
      const pad = (hi - lo) * (opts.valueLabels ? 0.14 : 0.05);
      dom = [lo < 0 ? lo - pad : 0, hi > 0 ? hi + pad : 0];
    }
    const x = d3.scaleLinear().domain(dom).rangeRound([inner.x0, inner.x1]);

    const cScale = d3.scaleOrdinal().domain(rows.map(yv)).range(palette);
    const colorOf =
      typeof opts.color === "function" ? opts.color
        : opts.colorBy === "y" ? (d) => cScale(yv(d))
        : () => opts.color ?? palette[0];

    grid(f, x, null, { horizontal: false });
    axisBottom(f, x, { ticks: opts.xTicks ?? 6, format: opts.xFormat });
    axisLeft(f, y);
    xAxisLabel(f, opts.xLabel);
    yAxisLabel(f, opts.yLabel);

    const xZero = x(Math.max(dom[0], Math.min(dom[1], 0)));
    const r = 0;

    svg.append("g")
      .selectAll("path")
      .data(rows)
      .join("path")
      .attr("fill", (d) => colorOf(d))
      .attr("d", (d) => roundedBarH(xZero, x(xvv(d)), y(yv(d)), y.bandwidth(), r));

    if (opts.valueLabels) {
      const fmt = opts.xFormat ?? smartValueFormat;
      const labelOf = typeof opts.valueLabels === "function"
        ? opts.valueLabels
        : (d) => fmt(xvv(d));
      svg.append("g")
        .selectAll("text")
        .data(rows)
        .join("text")
        .attr("x", (d) => x(xvv(d)) + (xvv(d) < 0 ? -6 : 6))
        .attr("y", (d) => y(yv(d)) + y.bandwidth() / 2)
        .attr("dy", "0.32em")
        .attr("text-anchor", (d) => (xvv(d) < 0 ? "end" : "start"))
        .attr("font-size", "10.5px")
        .attr("font-weight", 400)
        .attr("fill", t.ink)
        .text(labelOf);
    }

    if (dom[0] < 0 && dom[1] > 0) {
      svg.append("line")
        .attr("x1", xZero).attr("x2", xZero)
        .attr("y1", inner.y0).attr("y2", inner.y1)
        .attr("stroke", t.ink)
        .attr("stroke-width", 1);
    }

    return svg.node();
  }

  // ==================================================================
  // 9. DONUT — part-to-whole ring (innerRatio: 0 → pie)
  //    opts: label, value, innerRatio? (default 0.62),
  //          sort? (default true: slices descending),
  //          pctLabels? (default true: % printed on slices ≥ ~5%),
  //          centerLabel?, centerValue? (text in the hole)
  // ==================================================================
  function donut(data, opts = {}) {
    const lv = acc(opts.label ?? "label");
    const vv = acc(opts.value ?? "value");
    const rows = opts.sort === false
      ? data.slice()
      : data.slice().sort((a, b) => d3.descending(vv(a), vv(b)));
    const names = rows.map(lv);

    const f = frame({ ...opts, legendRows: legendLines(names, "square", opts.width) });
    const { svg, t, inner } = f;
    const palette = paletteOf(f, opts);
    const color = d3.scaleOrdinal().domain(names).range(palette);

    const cx = (inner.x0 + inner.x1) / 2;
    const cy = (inner.y0 + inner.y1) / 2;
    const R = Math.min(inner.w, inner.h) / 2;
    const ir = R * (opts.innerRatio ?? 0.62);

    const arcs = d3.pie().value(vv).sort(null)
      .padAngle(ir > 0 ? 0.015 : 0.008)(rows);
    const arc = d3.arc()
      .innerRadius(ir).outerRadius(R)
      .cornerRadius(0);
    const total = d3.sum(rows, vv);

    const g = svg.append("g").attr("transform", `translate(${cx},${cy})`);
    g.selectAll("path")
      .data(arcs)
      .join("path")
      .attr("fill", (a) => color(lv(a.data)))
      .attr("stroke", t.background)
      .attr("stroke-width", 1.5)
      .attr("d", arc);

    if (opts.pctLabels !== false) {
      const fmtPct = d3.format(".0%");
      g.selectAll("text.pct")
        .data(arcs.filter((a) => a.endAngle - a.startAngle > 0.3))
        .join("text")
        .attr("class", "pct")
        .attr("transform", (a) => `translate(${arc.centroid(a)})`)
        .attr("text-anchor", "middle")
        .attr("dy", "0.35em")
        .attr("font-size", "12px")
        .attr("font-weight", 400)
        .attr("fill", (a) => inkOn(color(lv(a.data)), t))
        .text((a) => fmtPct(vv(a.data) / total));
    }

    if (ir > 0 && (opts.centerLabel != null || opts.centerValue != null)) {
      if (opts.centerValue != null) {
        g.append("text")
          .attr("text-anchor", "middle")
          .attr("dy", opts.centerLabel != null ? "-0.05em" : "0.35em")
          .attr("font-size", "26px")
          .attr("font-weight", 500)
          .attr("fill", t.ink)
          .text(opts.centerValue);
      }
      if (opts.centerLabel != null) {
        g.append("text")
          .attr("text-anchor", "middle")
          .attr("dy", opts.centerValue != null ? "1.6em" : "0.35em")
          .attr("font-size", "12.5px")
          .attr("fill", t.muted)
          .text(opts.centerLabel);
      }
    }

    legend(f, names, color, "square");
    return svg.node();
  }

  // ------------------------------------------------------------------
  // Distribution helpers (ridgeline / raincloud / beeswarm)
  // ------------------------------------------------------------------
  function epanechnikov(bw) {
    return (x) => (Math.abs((x /= bw)) <= 1 ? (0.75 * (1 - x * x)) / bw : 0);
  }
  function kde(kernel, thresholds, values) {
    return thresholds.map((t) => [t, d3.mean(values, (v) => kernel(t - v)) || 0]);
  }
  // 1D collision-avoiding offsets for a swarm laid out along `positions`.
  function dodge(positions, radius) {
    const r2 = (2 * radius) ** 2;
    const sorted = positions.map((y, i) => ({ y, i })).sort((a, b) => a.y - b.y);
    const placed = [];
    const offsets = new Array(positions.length).fill(0);
    for (const { y, i } of sorted) {
      const cands = [0];
      for (const p of placed) {
        const dy = y - p.y;
        if (dy * dy < r2) {
          const dx = Math.sqrt(r2 - dy * dy);
          cands.push(p.x + dx, p.x - dx);
        }
      }
      cands.sort((a, b) => Math.abs(a) - Math.abs(b));
      let best = 0;
      outer: for (const cx of cands) {
        for (const p of placed) {
          const dy = y - p.y, dx = cx - p.x;
          if (dx * dx + dy * dy < r2 - 1e-3) continue outer;
        }
        best = cx;
        break;
      }
      placed.push({ y, x: best });
      offsets[i] = best;
    }
    return offsets;
  }

  // ==================================================================
  // 10. RIDGELINE — overlapping KDE ridges per category (joyplot)
  //     opts: x (value), y (category), overlap?, bandwidth?,
  //           colorBy: "y" for per-row colors
  // ==================================================================
  function ridgeline(data, opts = {}) {
    const xv = acc(opts.x ?? "value");
    const yv = acc(opts.y ?? "category");
    const cats = opts.categories ?? [...new Set(data.map(yv))];

    const f = frame(opts);
    const { svg, t, inner } = f;
    const palette = paletteOf(f, opts);

    const ext = d3.extent(data, xv);
    const padX = (ext[1] - ext[0]) * 0.08;
    const x = d3.scaleLinear()
      .domain(opts.xDomain ?? [ext[0] - padX, ext[1] + padX])
      .range([inner.x0, inner.x1]);

    const step = inner.h / cats.length;
    const overlap = opts.overlap ?? 1.8;
    const baseY = (i) => inner.y0 + step * (i + 1);

    const bw = opts.bandwidth ?? (ext[1] - ext[0]) / 25;
    const thresholds = x.ticks(90);
    const ridges = cats.map((c) =>
      kde(epanechnikov(bw), thresholds, data.filter((d) => yv(d) === c).map(xv)));
    const maxD = d3.max(ridges, (s) => d3.max(s, (p) => p[1]));
    const h = d3.scaleLinear().domain([0, maxD]).range([0, step * overlap]);

    axisBottom(f, x, { ticks: opts.xTicks ?? 6, format: opts.xFormat });
    xAxisLabel(f, opts.xLabel);

    cats.forEach((c, i) => {
      const color = opts.colorBy === "y"
        ? palette[i % palette.length]
        : (opts.color ?? palette[0]);
      const areaGen = d3.area()
        .curve(d3.curveBasis)
        .x((p) => x(p[0]))
        .y0(baseY(i))
        .y1((p) => baseY(i) - h(p[1]));
      svg.append("line")
        .attr("x1", inner.x0).attr("x2", inner.x1)
        .attr("y1", baseY(i)).attr("y2", baseY(i))
        .attr("stroke", t.axis).attr("stroke-width", 0.6)
        .attr("stroke-opacity", 0.6);
      svg.append("path")
        .attr("d", areaGen(ridges[i]))
        .attr("fill", color).attr("fill-opacity", 0.55)
        .attr("stroke", color).attr("stroke-width", 1.2);
      svg.append("text")
        .attr("x", inner.x0 - 10).attr("y", baseY(i) - 4)
        .attr("text-anchor", "end")
        .attr("font-size", `${t.axisText.sizeY}px`)
        .attr("font-weight", t.axisText.weight)
        .attr("fill", t.muted)
        .text(c);
    });
    return svg.node();
  }

  // ==================================================================
  // 11. RAINCLOUD — half-violin + box + jittered points per category
  //     opts: x (category), y (value), bandwidth?
  // ==================================================================
  function raincloud(data, opts = {}) {
    const cv = acc(opts.x ?? "category");
    const yv = acc(opts.y ?? "value");
    const cats = [...new Set(data.map(cv))];

    const f = frame(opts);
    const { svg, t, inner } = f;
    const palette = paletteOf(f, opts);

    const x = d3.scaleBand().domain(cats).range([inner.x0, inner.x1]).padding(0.3);
    const ext = d3.extent(data, yv);
    const padY = (ext[1] - ext[0]) * 0.08;
    const y = d3.scaleLinear()
      .domain(opts.yDomain ?? [ext[0] - padY, ext[1] + padY])
      .range([inner.y1, inner.y0]);
    if (!opts.yDomain) y.nice();  // honor an explicit domain exactly; only auto-range is nice()d

    const color = d3.scaleOrdinal().domain(cats).range(palette);

    // clip marks to the plot area so a compressed yDomain (e.g. 25-50 on
    // wider-ranging data) cuts the tails cleanly instead of spilling past the axes
    const clipId = "snes-rc-" + Math.random().toString(36).slice(2, 8);
    svg.append("defs").append("clipPath").attr("id", clipId)
      .append("rect").attr("x", inner.x0).attr("y", inner.y0)
      .attr("width", inner.w).attr("height", inner.h);

    grid(f, null, y, { vertical: false });
    axisBottom(f, x);
    axisLeft(f, y, { ticks: opts.yTicks ?? 6, format: opts.yFormat });
    xAxisLabel(f, opts.xLabel);
    yAxisLabel(f, opts.yLabel);

    const bwKde = opts.bandwidth ?? (ext[1] - ext[0]) / 22;
    const groups = cats.map((c) => {
      const vals = data.filter((d) => cv(d) === c).map(yv).sort(d3.ascending);
      // evaluate KDE only near this group's data so the violin outline
      // doesn't trace a zero-density line across the whole axis
      const thresholds = y.ticks(70).filter(
        (v) => v >= vals[0] - 2 * bwKde && v <= vals[vals.length - 1] + 2 * bwKde);
      return { c, vals, kde: kde(epanechnikov(bwKde), thresholds, vals) };
    });
    const maxD = d3.max(groups, (g) => d3.max(g.kde, (p) => p[1]));
    const jitter = d3.randomUniform.source(d3.randomLcg(11))(0, 1);

    const rPt = opts.r ?? 2;                    // point radius
    const pOpac = opts.pointOpacity ?? 0.45;    // point fill-opacity
    const jw = opts.jitterWidth ?? 0.34;        // rain spread as a fraction of the band
    const boxHalf = 5.5;                         // half-width of the centre box
    const gap = 2;                               // clear space between the box and violin/rain

    for (const g of groups) {
      const c = color(g.c);
      const cx = x(g.c) + x.bandwidth() / 2;
      const vw = d3.scaleLinear().domain([0, maxD]).range([0, x.bandwidth() * 0.46]);

      // half violin (left of center), kept clear of the centre box
      svg.append("path")
        .attr("clip-path", `url(#${clipId})`)
        .attr("d", d3.area()
          .curve(d3.curveBasis)
          .y((p) => y(p[0]))
          .x0(cx - boxHalf - gap)
          .x1((p) => cx - boxHalf - gap - vw(p[1]))(g.kde))
        .attr("fill", c).attr("fill-opacity", 0.5)
        .attr("stroke", c).attr("stroke-width", 1);

      // rain (jittered points, right of center), started clear of the centre box
      svg.append("g")
        .attr("clip-path", `url(#${clipId})`)
        .selectAll("circle")
        .data(g.vals)
        .join("circle")
        .attr("cx", () => cx + boxHalf + gap + 2 + jitter() * x.bandwidth() * jw)
        .attr("cy", (v) => y(v))
        .attr("r", rPt)
        .attr("fill", c).attr("fill-opacity", pOpac);

      // skinny box on the centerline
      const q1 = d3.quantileSorted(g.vals, 0.25);
      const med = d3.quantileSorted(g.vals, 0.5);
      const q3 = d3.quantileSorted(g.vals, 0.75);
      const iqr = q3 - q1;
      const lo = d3.min(g.vals.filter((v) => v >= q1 - 1.5 * iqr));
      const hi = d3.max(g.vals.filter((v) => v <= q3 + 1.5 * iqr));
      const boxG = svg.append("g").attr("clip-path", `url(#${clipId})`);
      boxG.append("line")
        .attr("x1", cx).attr("x2", cx)
        .attr("y1", y(lo)).attr("y2", y(hi))
        .attr("stroke", t.errorBar).attr("stroke-width", 1.1);
      boxG.append("rect")
        .attr("x", cx - boxHalf).attr("y", y(q3))
        .attr("width", boxHalf * 2).attr("height", y(q1) - y(q3))
        .attr("rx", 0)
        .attr("fill", t.background)
        .attr("stroke", t.errorBar).attr("stroke-width", 1.2);
      boxG.append("line")
        .attr("x1", cx - boxHalf).attr("x2", cx + boxHalf)
        .attr("y1", y(med)).attr("y2", y(med))
        .attr("stroke", t.ink).attr("stroke-width", 1.8);
    }
    return svg.node();
  }

  // ==================================================================
  // 12. BEESWARM — collision-dodged dots per category
  //     opts: x (category), y (value), r?
  // ==================================================================
  function beeswarm(data, opts = {}) {
    const cv = opts.x != null ? acc(opts.x) : null;
    const yv = acc(opts.y ?? "value");
    const cats = cv ? [...new Set(data.map(cv))] : ["all"];

    const f = frame(opts);
    const { svg, t, inner } = f;
    const palette = paletteOf(f, opts);

    const x = d3.scaleBand().domain(cats).range([inner.x0, inner.x1]).padding(0.25);
    const ext = d3.extent(data, yv);
    const padY = (ext[1] - ext[0]) * 0.07;
    const y = d3.scaleLinear()
      .domain(opts.yDomain ?? [ext[0] - padY, ext[1] + padY]).nice()
      .range([inner.y1, inner.y0]);

    const color = d3.scaleOrdinal().domain(cats).range(palette);
    const r = opts.r ?? 2.6;

    grid(f, null, y, { vertical: false });
    if (cv) axisBottom(f, x);
    axisLeft(f, y, { ticks: opts.yTicks ?? 6, format: opts.yFormat });
    xAxisLabel(f, opts.xLabel);
    yAxisLabel(f, opts.yLabel);

    for (const c of cats) {
      const vals = cv ? data.filter((d) => cv(d) === c) : data;
      const offsets = dodge(vals.map((d) => y(yv(d))), r + 0.5);
      const cx = x(c) + x.bandwidth() / 2;
      svg.append("g")
        .selectAll("circle")
        .data(vals)
        .join("circle")
        .attr("cx", (d, i) => cx + offsets[i])
        .attr("cy", (d) => y(yv(d)))
        .attr("r", r)
        .attr("fill", color(c))
        .attr("fill-opacity", 0.85)
        .attr("stroke", t.markerStroke)
        .attr("stroke-width", 0.5);
    }
    return svg.node();
  }

  // ==================================================================
  // 13. SLOPE — editorial two-period (or more) comparison
  //     opts: x (period), y (value), series, valueFormat?
  // ==================================================================
  function slope(data, opts = {}) {
    const xv = acc(opts.x ?? "period");
    const yv = acc(opts.y ?? "value");
    const sv = acc(opts.series ?? "series");
    let periods = [...new Set(data.map(xv))];
    if (periods.every((p) => typeof p === "number")) periods.sort(d3.ascending);
    const names = [...new Set(data.map(sv))];
    const fmt = opts.valueFormat ?? smartValueFormat;

    const f = frame({
      ...opts,
      marginLeft: opts.marginLeft ?? 230,
      marginRight: opts.marginRight ?? 230
    });
    const { svg, t, inner } = f;
    const palette = paletteOf(f, opts);

    const x = d3.scalePoint().domain(periods).range([inner.x0, inner.x1]);
    const ext = d3.extent(data, yv);
    const padY = (ext[1] - ext[0]) * 0.1;
    const y = d3.scaleLinear()
      .domain(opts.yDomain ?? [ext[0] - padY, ext[1] + padY])
      .range([inner.y1, inner.y0]);
    const color = d3.scaleOrdinal().domain(names).range(palette);

    // period guides + headers
    for (const p of periods) {
      svg.append("line")
        .attr("x1", x(p)).attr("x2", x(p))
        .attr("y1", inner.y0 - 6).attr("y2", inner.y1)
        .attr("stroke", t.grid?.stroke ?? t.axis)
        .attr("stroke-width", 1);
      svg.append("text")
        .attr("x", x(p)).attr("y", inner.y0 - 18)
        .attr("text-anchor", "middle")
        .attr("font-size", "14px")
        .attr("font-weight", 400)
        .attr("fill", t.ink)
        .text(p);
    }

    const path = d3.line().x((d) => x(xv(d))).y((d) => y(yv(d)));
    for (const name of names) {
      const rows = data.filter((d) => sv(d) === name)
        .sort((a, b) => periods.indexOf(xv(a)) - periods.indexOf(xv(b)));
      const c = color(name);
      svg.append("path")
        .attr("fill", "none").attr("stroke", c).attr("stroke-width", 2.2)
        .attr("d", path(rows));
      svg.append("g").attr("fill", c)
        .selectAll("circle").data(rows).join("circle")
        .attr("cx", (d) => x(xv(d))).attr("cy", (d) => y(yv(d)))
        .attr("r", 4)
        .attr("stroke", t.background).attr("stroke-width", 1.2);

      const first = rows[0], last = rows[rows.length - 1];
      svg.append("text")
        .attr("x", x(xv(first)) - 12).attr("y", y(yv(first)))
        .attr("dy", "0.32em").attr("text-anchor", "end")
        .attr("font-size", "13px")
        .attr("font-weight", 400)
        .attr("fill", c)
        .text(`${name}  ${fmt(yv(first))}`);
      svg.append("text")
        .attr("x", x(xv(last)) + 12).attr("y", y(yv(last)))
        .attr("dy", "0.32em")
        .attr("font-size", "13px")
        .attr("font-weight", 400)
        .attr("fill", c)
        .text(`${fmt(yv(last))}  ${name}`);
    }
    return svg.node();
  }

  // ==================================================================
  // 14. DUMBBELL — two connected dots per category (gap / change)
  //     opts: y (category), x1, x2, labels: [name1, name2], sort?
  // ==================================================================
  function dumbbell(data, opts = {}) {
    const yv = acc(opts.y ?? "category");
    const v1 = acc(opts.x1 ?? "x1");
    const v2 = acc(opts.x2 ?? "x2");
    const labels = opts.labels ?? ["Before", "After"];
    const rows = opts.sort
      ? data.slice().sort((a, b) => d3.descending(v2(a), v2(b)))
      : data;

    const f = frame({ ...opts, legendRows: legendLines(labels, "dot", opts.width), marginLeft: opts.marginLeft ?? 150 });
    const { svg, t, inner } = f;
    const palette = paletteOf(f, opts);
    const cols = opts.colors ?? [palette[2], palette[0]];

    const y = d3.scaleBand()
      .domain(rows.map(yv)).range([inner.y0, inner.y1]).padding(0.5);
    const allV = rows.flatMap((d) => [v1(d), v2(d)]);
    const ext = d3.extent(allV);
    const padX = (ext[1] - ext[0]) * 0.08;
    const x = d3.scaleLinear()
      .domain(opts.xDomain ?? [ext[0] - padX, ext[1] + padX]).nice()
      .range([inner.x0, inner.x1]);

    grid(f, x, null, { horizontal: false });
    axisBottom(f, x, { ticks: opts.xTicks ?? 6, format: opts.xFormat });
    axisLeft(f, y);
    xAxisLabel(f, opts.xLabel);

    const g = svg.append("g");
    for (const d of rows) {
      const cy = y(yv(d)) + y.bandwidth() / 2;
      g.append("line")
        .attr("x1", x(v1(d))).attr("x2", x(v2(d)))
        .attr("y1", cy).attr("y2", cy)
        .attr("stroke", "#b9b0a0")
        .attr("stroke-width", 2);
      g.append("circle")
        .attr("cx", x(v1(d))).attr("cy", cy).attr("r", 5.5)
        .attr("fill", cols[0])
        .attr("stroke", t.markerStroke).attr("stroke-width", 1.2);
      g.append("circle")
        .attr("cx", x(v2(d))).attr("cy", cy).attr("r", 5.5)
        .attr("fill", cols[1])
        .attr("stroke", t.markerStroke).attr("stroke-width", 1.2);
    }

    const lcolor = d3.scaleOrdinal().domain(labels).range(cols);
    legend(f, labels, lcolor, "dot");
    return svg.node();
  }

  // ==================================================================
  // 15. BUMP — ranks over time, labeled at the right edge
  //     opts: x (period), y (value, ranked descending) OR rank (field),
  //           series
  // ==================================================================
  function bump(data, opts = {}) {
    const xv = acc(opts.x ?? "period");
    const sv = acc(opts.series ?? "series");
    let periods = [...new Set(data.map(xv))];
    if (periods.every((p) => typeof p === "number")) periods.sort(d3.ascending);
    const names = [...new Set(data.map(sv))];

    // resolve rank: explicit field, or rank of y (descending) within period
    let rankOf;
    if (opts.rank != null) {
      const rv = acc(opts.rank);
      rankOf = (d) => rv(d);
    } else {
      const yv = acc(opts.y ?? "value");
      const byPeriod = d3.group(data, xv);
      const rankMap = new Map();
      for (const [p, rows] of byPeriod) {
        rows.slice().sort((a, b) => d3.descending(yv(a), yv(b)))
          .forEach((d, i) => rankMap.set(d, i + 1));
      }
      rankOf = (d) => rankMap.get(d);
    }

    const f = frame({ ...opts, marginRight: opts.marginRight ?? 180 });
    const { svg, t, inner } = f;
    const palette = paletteOf(f, opts);

    const x = d3.scalePoint().domain(periods).range([inner.x0, inner.x1]);
    const maxRank = d3.max(data, rankOf);
    const y = d3.scaleLinear()
      .domain([1, maxRank])
      .range([inner.y0 + 14, inner.y1 - 14]);
    const color = d3.scaleOrdinal().domain(names).range(palette);

    axisBottom(f, x);
    axisLeft(f, y, { values: d3.range(1, maxRank + 1), format: d3.format("d") });
    yAxisLabel(f, opts.yLabel ?? "Rank");
    xAxisLabel(f, opts.xLabel);

    const path = d3.line()
      .x((d) => x(xv(d))).y((d) => y(rankOf(d)))
      .curve(d3.curveBumpX);

    for (const name of names) {
      const rows = data.filter((d) => sv(d) === name)
        .sort((a, b) => periods.indexOf(xv(a)) - periods.indexOf(xv(b)));
      const c = color(name);
      svg.append("path")
        .attr("fill", "none").attr("stroke", c)
        .attr("stroke-width", 3).attr("stroke-opacity", 0.85)
        .attr("d", path(rows));
      svg.append("g").attr("fill", c)
        .selectAll("circle").data(rows).join("circle")
        .attr("cx", (d) => x(xv(d))).attr("cy", (d) => y(rankOf(d)))
        .attr("r", 4.5)
        .attr("stroke", t.markerStroke).attr("stroke-width", 1.2);
      const last = rows[rows.length - 1];
      svg.append("text")
        .attr("x", x(xv(last)) + 12).attr("y", y(rankOf(last)))
        .attr("dy", "0.32em")
        .attr("font-size", "13px")
        .attr("font-weight", 400)
        .attr("fill", c)
        .text(name);
    }
    return svg.node();
  }

  // ==================================================================
  // 16. STREAM — streamgraph (wiggle-offset stacked area)
  //     opts: x (numeric/Date), y (value), series
  // ==================================================================
  function stream(data, opts = {}) {
    const xv = acc(opts.x ?? "x");
    const yv = acc(opts.y ?? "y");
    const sv = acc(opts.series ?? "series");
    const names = [...new Set(data.map(sv))];
    const isTime = data.some((d) => xv(d) instanceof Date);
    const periods = [...new Set(data.map((d) => +xv(d)))].sort(d3.ascending);

    const f = frame({ ...opts, legendRows: legendLines(names, "square", opts.width) });
    const { svg, t, inner } = f;
    const palette = paletteOf(f, opts);

    const byKey = d3.rollup(data, (v) => d3.sum(v, yv), (d) => +xv(d), sv);
    const wide = periods.map((p) => {
      const row = { ___x: p };
      for (const n of names) row[n] = byKey.get(p)?.get(n) ?? 0;
      return row;
    });

    const layers = d3.stack()
      .keys(names)
      .offset(d3.stackOffsetWiggle)
      .order(d3.stackOrderInsideOut)(wide);

    const x = (isTime ? d3.scaleTime() : d3.scaleLinear())
      .domain(d3.extent(periods, (p) => (isTime ? new Date(p) : p)))
      .range([inner.x0, inner.x1]);
    const y = d3.scaleLinear()
      .domain([
        d3.min(layers, (l) => d3.min(l, (p) => p[0])),
        d3.max(layers, (l) => d3.max(l, (p) => p[1]))
      ])
      .range([inner.y1, inner.y0]);

    const color = d3.scaleOrdinal().domain(names).range(palette);
    const xFormat = opts.xFormat ??
      (!isTime && looksLikeIntegers(periods) ? intTickFormat : null);

    axisBottom(f, x, { ticks: opts.xTicks, format: xFormat });
    xAxisLabel(f, opts.xLabel);

    const areaGen = d3.area()
      .curve(d3.curveBasis)
      .x((p) => x(isTime ? new Date(p.data.___x) : p.data.___x))
      .y0((p) => y(p[0]))
      .y1((p) => y(p[1]));

    svg.append("g")
      .selectAll("path")
      .data(layers)
      .join("path")
      .attr("fill", (l) => color(l.key))
      .attr("fill-opacity", 0.8)
      .attr("stroke", t.background)
      .attr("stroke-width", 1)
      .attr("d", areaGen);

    legend(f, names, color, "square");
    return svg.node();
  }

  // ==================================================================
  // 17. FOREST — effect sizes with confidence intervals
  //     opts: label, estimate, lo, hi, ref? (reference line, default 0),
  //           group? (colors + legend), valueFormat?
  // ==================================================================
  function forest(data, opts = {}) {
    const lv = acc(opts.label ?? "label");
    const ev = acc(opts.estimate ?? "estimate");
    const lov = acc(opts.lo ?? "lo");
    const hiv = acc(opts.hi ?? "hi");
    const gv = opts.group != null ? acc(opts.group) : null;
    const groups = gv ? [...new Set(data.map(gv))] : null;
    const ref = opts.ref ?? 0;
    const fmt = opts.valueFormat ?? d3.format(".2f");

    const f = frame({
      ...opts,
      legendRows: groups ? legendLines(groups, "dot", opts.width) : 0,
      marginLeft: opts.marginLeft ?? 180,
      marginRight: opts.marginRight ?? 170
    });
    const { svg, t, inner } = f;
    const palette = paletteOf(f, opts);

    const y = d3.scalePoint()
      .domain(data.map(lv)).range([inner.y0 + 10, inner.y1 - 16]).padding(0.4);
    const ext = [
      Math.min(d3.min(data, lov), ref),
      Math.max(d3.max(data, hiv), ref)
    ];
    const padX = (ext[1] - ext[0]) * 0.08;
    const x = d3.scaleLinear()
      .domain(opts.xDomain ?? [ext[0] - padX, ext[1] + padX]).nice()
      .range([inner.x0, inner.x1]);

    const color = gv
      ? d3.scaleOrdinal().domain(groups).range(palette)
      : () => palette[0];

    grid(f, x, null, { horizontal: false });
    axisBottom(f, x, { ticks: opts.xTicks ?? 6, format: opts.xFormat });
    xAxisLabel(f, opts.xLabel);

    svg.append("line")
      .attr("x1", x(ref)).attr("x2", x(ref))
      .attr("y1", inner.y0).attr("y2", inner.y1)
      .attr("stroke", t.muted).attr("stroke-width", 1)
      .attr("stroke-dasharray", "4,3");

    for (const d of data) {
      const cy = y(lv(d));
      const c = color(gv ? gv(d) : null);
      svg.append("line")
        .attr("x1", x(lov(d))).attr("x2", x(hiv(d)))
        .attr("y1", cy).attr("y2", cy)
        .attr("stroke", c).attr("stroke-width", 1.6);
      for (const v of [lov(d), hiv(d)]) {
        svg.append("line")
          .attr("x1", x(v)).attr("x2", x(v))
          .attr("y1", cy - 3.5).attr("y2", cy + 3.5)
          .attr("stroke", c).attr("stroke-width", 1.6);
      }
      svg.append("rect")
        .attr("x", x(ev(d)) - 4).attr("y", cy - 4)
        .attr("width", 8).attr("height", 8)
        .attr("fill", c);
      svg.append("text")
        .attr("x", inner.x0 - 12).attr("y", cy)
        .attr("dy", "0.32em").attr("text-anchor", "end")
        .attr("font-size", "12px")
        .attr("font-weight", 400)
        .attr("fill", t.ink)
        .text(lv(d));
      svg.append("text")
        .attr("x", inner.x1 + 14).attr("y", cy)
        .attr("dy", "0.32em")
        .attr("font-size", "11px")
        .attr("fill", t.muted)
        .text(`${fmt(ev(d))} [${fmt(lov(d))}, ${fmt(hiv(d))}]`);
    }

    if (groups) legend(f, groups, color, "dot");
    return svg.node();
  }

  // ==================================================================
  // 18. CALENDAR — GitHub-style daily heatmap, one row block per year
  //     opts: date (Date or ISO string; treated as UTC), value,
  //           color?, valueFormat?
  // ==================================================================
  function calendar(data, opts = {}) {
    const dvRaw = acc(opts.date ?? "date");
    const vv = acc(opts.value ?? "value");
    const dv = (d) => {
      const v = dvRaw(d);
      return v instanceof Date ? v : d3.isoParse(String(v));
    };
    const rows = data.map((d) => ({ date: dv(d), value: vv(d) }));
    const years = [...new Set(rows.map((d) => d.date.getUTCFullYear()))].sort();

    // pre-compute height: margins must be known before frame()
    const width = opts.width ?? 900;
    const mL = opts.marginLeft ?? 55;
    const mR = opts.marginRight ?? 40;
    const cell = (width - mL - mR) / 53;
    const blockH = 7 * cell;
    const blockGap = 46;
    const topEst = (opts.title != null ? 82 : 42) + 14;
    const height = opts.height ??
      topEst + years.length * (blockH + blockGap) +
      30 + (opts.caption != null ? 26 : 0);

    const f = frame({
      ...opts, width, height,
      marginLeft: mL, marginRight: mR,
      marginBottom: 26,
      extraTop: 14
    });
    const { svg, t, inner } = f;
    const palette = paletteOf(f, opts);

    const vExt = [0, d3.max(rows, (d) => d.value)];
    const base = "#f1eee8";
    const colorScale = d3.scaleLinear()
      .domain(vExt)
      .range([t.background, opts.color ?? palette[0]]);
    const fmtMonth = d3.utcFormat("%b");

    years.forEach((yr, yi) => {
      const yTop = inner.y0 + yi * (blockH + blockGap);
      const yearStart = new Date(Date.UTC(yr, 0, 1));
      const col = (date) => d3.utcSunday.count(d3.utcYear(date), date);

      svg.append("text")
        .attr("x", inner.x0 - 36).attr("y", yTop - 10)
        .attr("font-size", "13px")
        .attr("font-weight", 700)
        .attr("fill", t.ink)
        .text(yr);

      for (let mo = 0; mo < 12; mo++) {
        const mStart = new Date(Date.UTC(yr, mo, 1));
        svg.append("text")
          .attr("x", inner.x0 + col(mStart) * cell + 2).attr("y", yTop - 10)
          .attr("font-size", "10px")
          .attr("fill", t.muted)
          .text(fmtMonth(mStart));
      }
      for (const [row, lbl] of [[1, "Mon"], [3, "Wed"], [5, "Fri"]]) {
        svg.append("text")
          .attr("x", inner.x0 - 6).attr("y", yTop + row * cell + cell / 2)
          .attr("dy", "0.32em").attr("text-anchor", "end")
          .attr("font-size", "9px")
          .attr("fill", t.muted)
          .text(lbl);
      }

      // base cells for every day of the year
      const allDays = d3.utcDays(yearStart, new Date(Date.UTC(yr + 1, 0, 1)));
      svg.append("g")
        .selectAll("rect")
        .data(allDays)
        .join("rect")
        .attr("x", (d) => inner.x0 + col(d) * cell + 0.5)
        .attr("y", (d) => yTop + d.getUTCDay() * cell + 0.5)
        .attr("width", cell - 2).attr("height", cell - 2)
        .attr("rx", 0)
        .attr("fill", base);

      svg.append("g")
        .selectAll("rect")
        .data(rows.filter((d) => d.date.getUTCFullYear() === yr))
        .join("rect")
        .attr("x", (d) => inner.x0 + col(d.date) * cell + 0.5)
        .attr("y", (d) => yTop + d.date.getUTCDay() * cell + 0.5)
        .attr("width", cell - 2).attr("height", cell - 2)
        .attr("rx", 0)
        .attr("fill", (d) => colorScale(d.value));
    });

    // gradient key, top-right
    const gradId = "snes-cal-" + Math.random().toString(36).slice(2, 8);
    const grad = svg.append("defs").append("linearGradient").attr("id", gradId);
    grad.append("stop").attr("offset", "0%").attr("stop-color", colorScale(vExt[0]));
    grad.append("stop").attr("offset", "100%").attr("stop-color", colorScale(vExt[1]));
    const fmtV = opts.valueFormat ?? d3.format("~s");
    const keyW = 90;
    const key = svg.append("g")
      .attr("transform",
        `translate(${inner.x1 - keyW}, 56)`);
    key.append("rect")
      .attr("width", keyW).attr("height", 9).attr("rx", 0)
      .attr("fill", `url(#${gradId})`)
      .attr("stroke", t.grid?.stroke ?? t.axis)
      .attr("stroke-width", 0.8);
    key.append("text")
      .attr("x", -6).attr("y", 8).attr("text-anchor", "end")
      .attr("font-size", "10px").attr("fill", t.muted).text(fmtV(vExt[0]));
    key.append("text")
      .attr("x", keyW + 6).attr("y", 8)
      .attr("font-size", "10px").attr("fill", t.muted).text(fmtV(vExt[1]));

    return svg.node();
  }

  // ==================================================================
  // 19. STRIP — jittered 1-D scatter (seaborn stripplot style)
  //     opts: x (value), hue?, facet?, r?, opacity?, stats? (annotate
  //           each facet with per-hue n and mean), xDomain?
  // ==================================================================
  function strip(data, opts = {}) {
    const xv = acc(opts.x ?? "value");
    const hv = opts.hue != null ? acc(opts.hue) : null;
    const fv = opts.facet != null ? acc(opts.facet) : null;
    const facets = fv ? [...new Set(data.map(fv))] : [null];
    const hues = hv ? [...new Set(data.map(hv))] : null;

    const f = frame({
      ...opts,
      extraTop: fv ? 44 : 0,
      legendRows: hues ? legendLines(hues, "dot", opts.width) : 0
    });
    const { svg, t, inner } = f;
    const palette = paletteOf(f, opts);

    const ext = d3.extent(data, xv);
    const padX = (ext[1] - ext[0]) * 0.06;
    const facetGap = 40;
    const n = facets.length;
    const facetW = (inner.w - facetGap * (n - 1)) / n;
    const x = d3.scaleLinear()
      .domain(opts.xDomain ?? [ext[0] - padX, ext[1] + padX])
      .range([0, facetW]);

    const color = hues
      ? d3.scaleOrdinal().domain(hues).range(palette)
      : () => palette[0];
    const jit = d3.randomUniform.source(d3.randomLcg(23))(-1, 1);

    facets.forEach((facetName, i) => {
      const vals = fv ? data.filter((d) => fv(d) === facetName) : data;
      const xOff = inner.x0 + i * (facetW + facetGap);
      const g = svg.append("g")
        .attr("transform", `translate(${xOff},${inner.y0})`);

      if (t.grid) {
        g.append("g")
          .attr("transform", `translate(0,${inner.h})`)
          .call(d3.axisBottom(x).ticks(6).tickSize(-inner.h).tickFormat(""))
          .call((gg) => gg.select(".domain").remove())
          .call((gg) => gg.selectAll(".tick line")
            .attr("stroke", t.grid.stroke)
            .attr("stroke-width", t.grid.width)
            .attr("stroke-opacity", t.grid.opacity));
      }

      // boxed facet frame, like the reference stripplot
      g.append("rect")
        .attr("width", facetW).attr("height", inner.h)
        .attr("fill", "none")
        .attr("stroke", t.grid.stroke)
        .attr("stroke-width", 1.2);

      const cy = inner.h / 2;
      g.append("g")
        .selectAll("circle")
        .data(vals)
        .join("circle")
        .attr("cx", (d) => x(xv(d)))
        .attr("cy", () => cy + jit() * inner.h * 0.4)
        .attr("r", opts.r ?? 3.2)
        .attr("fill", (d) => color(hv ? hv(d) : null))
        .attr("fill-opacity", opts.opacity ?? 0.6);

      g.append("g")
        .attr("transform", `translate(0,${inner.h})`)
        .call(d3.axisBottom(x).ticks(6).tickSize(6).tickPadding(8))
        .call((gg) => {
          gg.select(".domain")
            .attr("stroke", t.muted)
            .attr("stroke-width", 1.2);
          gg.selectAll(".tick text")
            .attr("fill", t.muted)
            .attr("font-weight", t.axisText.weight)
            .attr("font-size", `${t.axisText.size}px`)
            .attr("dy", null);
        });

      if (facetName != null) {
        svg.append("text")
          .attr("x", xOff + facetW / 2)
          .attr("y", inner.y0 - 28)
          .attr("text-anchor", "middle")
          .attr("font-weight", t.subtitle.weight)
          .attr("font-size", `${t.subtitle.size}px`)
          .attr("fill", t.ink)
          .text(facetName);
      }

      // per-facet stats, like "Accepted (n=230, μ=3.71)"
      if (opts.stats && hv) {
        hues.forEach((h, k) => {
          const hVals = vals.filter((d) => hv(d) === h).map(xv);
          g.append("text")
            .attr("x", 10).attr("y", 18 + k * 15)
            .attr("font-size", "10.5px")
            .attr("font-weight", 400)
            .attr("fill", color(h))
            .text(`${h} (n=${hVals.length}, μ=${d3.format(".2f")(d3.mean(hVals))})`);
        });
      }
    });

    xAxisLabel(f, opts.xLabel);
    if (hues) legend(f, hues, color, "dot");
    return svg.node();
  }

  // ==================================================================
  // 20. WATERFALL — running-total bridge (increase / decrease / total)
  //     opts: x (step label), y (delta; ignored on total rows),
  //           total? (field or accessor marking total rows; default
  //           the row's `total` property), colors: [up, down, total]?,
  //           valueLabels? (default true), yFormat?, legendLabels?
  // ==================================================================
  function waterfall(data, opts = {}) {
    const xvv = acc(opts.x ?? "label");
    const yvv = acc(opts.y ?? "value");
    const tv = opts.total != null ? acc(opts.total) : (d) => d.total === true;

    // Total rows: a nonzero value sets the level explicitly (opening /
    // stated balance); value 0 (or missing) shows the running subtotal.
    let cum = 0;
    const steps = data.map((d) => {
      const isTotal = !!tv(d);
      const v = yvv(d) ?? 0;
      const level = isTotal ? (v || cum) : cum + v;
      const y0 = isTotal ? 0 : cum;
      cum = level;
      return { key: xvv(d), y0, y1: level, delta: isTotal ? level : v, isTotal };
    });

    const labels = opts.legendLabels ?? ["Increase", "Decrease", "Total"];
    const f = frame({ ...opts, legendRows: legendLines(labels, "square", opts.width) });
    const { svg, t, inner } = f;
    const palette = paletteOf(f, opts);
    const [cUp, cDown, cTotal] = opts.colors ??
      [palette[2], palette[1], palette[0]];

    const x = d3.scaleBand()
      .domain(steps.map((s) => s.key))
      .range([inner.x0, inner.x1])
      .paddingInner(0.35)
      .paddingOuter(0.15);

    const lo = Math.min(0, d3.min(steps, (s) => Math.min(s.y0, s.y1)));
    const hi = Math.max(0, d3.max(steps, (s) => Math.max(s.y0, s.y1)));
    const pad = (hi - lo) * 0.08;
    const y = d3.scaleLinear()
      .domain(opts.yDomain ?? [lo < 0 ? lo - pad : 0, hi + pad]).nice()
      .range([inner.y1, inner.y0]);
    const fmt = opts.yFormat ?? smartValueFormat;

    grid(f, null, y, { vertical: false });
    axisBottom(f, x);
    axisLeft(f, y, { ticks: opts.yTicks ?? 6, format: fmt });
    xAxisLabel(f, opts.xLabel);
    yAxisLabel(f, opts.yLabel);

    const bw = x.bandwidth();
    const colorOfS = (s) => (s.isTotal ? cTotal : s.delta >= 0 ? cUp : cDown);
    const g = svg.append("g");

    // connectors between consecutive running levels
    for (let i = 0; i < steps.length - 1; i++) {
      const yc = y(steps[i].y1);
      g.append("line")
        .attr("x1", x(steps[i].key) + bw).attr("x2", x(steps[i + 1].key))
        .attr("y1", yc).attr("y2", yc)
        .attr("stroke", t.muted)
        .attr("stroke-width", 1)
        .attr("stroke-dasharray", "3,3");
    }

    g.selectAll("path.wf")
      .data(steps)
      .join("path")
      .attr("class", "wf")
      .attr("fill", colorOfS)
      .attr("d", (s) => roundedBarV(x(s.key), y(s.y0), y(s.y1), bw, 0));

    if (opts.valueLabels !== false) {
      g.selectAll("text.val")
        .data(steps)
        .join("text")
        .attr("class", "val")
        .attr("x", (s) => x(s.key) + bw / 2)
        .attr("y", (s) => {
          const down = !s.isTotal && s.delta < 0;
          return y(down ? Math.min(s.y0, s.y1) : Math.max(s.y0, s.y1)) +
            (down ? 15 : -7);
        })
        .attr("text-anchor", "middle")
        .attr("font-size", "10.5px")
        .attr("font-weight", 400)
        .attr("fill", t.ink)
        .text((s) => (s.isTotal ? fmt(s.delta)
          : s.delta >= 0 ? `+${fmt(s.delta)}` : fmt(s.delta)));
    }

    if (y.domain()[0] < 0 && y.domain()[1] > 0) {
      svg.append("line")
        .attr("x1", inner.x0).attr("x2", inner.x1)
        .attr("y1", y(0)).attr("y2", y(0))
        .attr("stroke", t.ink)
        .attr("stroke-width", 1);
    }

    const lcolor = d3.scaleOrdinal().domain(labels).range([cUp, cDown, cTotal]);
    legend(f, labels, lcolor, "square");
    return svg.node();
  }

  // ==================================================================
  // 21. TREEMAP — nested rectangles sized by value
  //     opts: label, value, group? (color + legend by parent group),
  //           valueFormat? (adds a value line under each cell label)
  // ==================================================================
  function treemap(data, opts = {}) {
    const lv = acc(opts.label ?? "label");
    const vv = acc(opts.value ?? "value");
    const gv = opts.group != null ? acc(opts.group) : null;
    const groups = gv ? [...new Set(data.map(gv))] : null;

    const f = frame({ ...opts, legendRows: groups ? legendLines(groups, "square", opts.width) : 0 });
    const { svg, t, inner } = f;
    const palette = paletteOf(f, opts);
    const color = d3.scaleOrdinal()
      .domain(groups ?? data.map(lv))
      .range(palette);
    const fmt = opts.valueFormat ?? smartValueFormat;

    const rootData = gv
      ? { children: [...d3.group(data, gv)].map(([g, rows]) => ({ ___g: g, children: rows })) }
      : { children: data };
    const root = d3.hierarchy(rootData)
      .sum((d) => (d.children ? 0 : Math.max(0, vv(d))))
      .sort((a, b) => b.value - a.value);
    d3.treemap()
      .size([inner.w, inner.h])
      .paddingInner(2)(root);

    const g = svg.append("g").attr("transform", `translate(${inner.x0},${inner.y0})`);
    const leaves = root.leaves();
    const fillOf = (leaf) => color(gv ? gv(leaf.data) : lv(leaf.data));

    g.selectAll("rect")
      .data(leaves)
      .join("rect")
      .attr("x", (d) => d.x0).attr("y", (d) => d.y0)
      .attr("width", (d) => d.x1 - d.x0)
      .attr("height", (d) => d.y1 - d.y0)
      .attr("rx", 0)
      .attr("fill", fillOf);

    for (const leaf of leaves) {
      const w = leaf.x1 - leaf.x0, h = leaf.y1 - leaf.y0;
      if (w < 46 || h < 22) continue;
      const ink = inkOn(fillOf(leaf), t);
      let name = String(lv(leaf.data));
      const maxChars = Math.floor((w - 12) / 6.4);
      if (name.length > maxChars) name = name.slice(0, Math.max(1, maxChars - 1)) + "…";
      g.append("text")
        .attr("x", leaf.x0 + 7).attr("y", leaf.y0 + 16)
        .attr("font-size", "11.5px")
        .attr("font-weight", 400)
        .attr("fill", ink)
        .text(name);
      if (h > 40) {
        g.append("text")
          .attr("x", leaf.x0 + 7).attr("y", leaf.y0 + 31)
          .attr("font-size", "10px")
          .attr("fill", ink)
          .attr("fill-opacity", 0.8)
          .text(fmt(vv(leaf.data)));
      }
    }

    if (groups) legend(f, groups, color, "square");
    return svg.node();
  }

  // ==================================================================
  // 22. RADAR — multi-axis profile polygon(s)
  //     opts: axis (dimension), value, series?, max? (axis maximum),
  //           levels? (grid rings, default 4), valueFormat?
  // ==================================================================
  function radar(data, opts = {}) {
    const av = acc(opts.axis ?? "axis");
    const vv = acc(opts.value ?? "value");
    const sv = opts.series != null ? acc(opts.series) : null;
    const axes = [...new Set(data.map(av))];
    const names = sv ? [...new Set(data.map(sv))] : ["value"];

    const f = frame({ ...opts, legendRows: sv ? legendLines(names, "line", opts.width) : 0 });
    const { svg, t, inner } = f;
    const palette = paletteOf(f, opts);
    const color = d3.scaleOrdinal().domain(names).range(palette);

    const cx = (inner.x0 + inner.x1) / 2;
    const cy = (inner.y0 + inner.y1) / 2 + 6;
    const R = (Math.min(inner.w, inner.h) / 2) * 0.84;
    const rr = d3.scaleLinear()
      .domain([0, opts.max ?? d3.max(data, vv)]).nice()
      .range([0, R]);
    const rMax = rr.domain()[1];
    const angle = (i) => -Math.PI / 2 + (i * 2 * Math.PI) / axes.length;
    const pt = (i, v) => [
      cx + Math.cos(angle(i)) * rr(v),
      cy + Math.sin(angle(i)) * rr(v)
    ];
    const poly = (vals) =>
      "M" + vals.map((v, i) => pt(i, v).join(",")).join("L") + "Z";

    const gridStroke = t.grid?.stroke ?? "#d5d5cd";
    const levels = opts.levels ?? 4;
    const fmt = opts.valueFormat ?? d3.format("~g");

    // rings + spokes
    for (let k = 1; k <= levels; k++) {
      svg.append("path")
        .attr("d", poly(axes.map(() => (rMax * k) / levels)))
        .attr("fill", "none")
        .attr("stroke", gridStroke)
        .attr("stroke-width", t.grid?.width ?? 0.8)
        .attr("stroke-opacity", t.grid?.opacity ?? 0.9);
    }
    axes.forEach((_, i) => {
      const [px, py] = pt(i, rMax);
      svg.append("line")
        .attr("x1", cx).attr("y1", cy).attr("x2", px).attr("y2", py)
        .attr("stroke", gridStroke)
        .attr("stroke-width", t.grid?.width ?? 0.8)
        .attr("stroke-opacity", t.grid?.opacity ?? 0.9);
    });

    // ring value labels along the top spoke
    for (let k = 1; k <= levels; k++) {
      svg.append("text")
        .attr("x", cx + 5).attr("y", cy - rr((rMax * k) / levels) - 3)
        .attr("font-size", "9.5px")
        .attr("fill", t.muted)
        .text(fmt((rMax * k) / levels));
    }

    // axis labels
    axes.forEach((a, i) => {
      const c = Math.cos(angle(i)), s = Math.sin(angle(i));
      svg.append("text")
        .attr("x", cx + c * R * 1.12)
        .attr("y", cy + s * R * 1.12 + (s > 0.7 ? 10 : s < -0.7 ? -4 : 4))
        .attr("text-anchor", c > 0.25 ? "start" : c < -0.25 ? "end" : "middle")
        .attr("font-size", "12.5px")
        .attr("font-weight", 400)
        .attr("fill", t.ink)
        .text(a);
    });

    // series polygons
    for (const name of names) {
      const rows = sv ? data.filter((d) => sv(d) === name) : data;
      const byAxis = new Map(rows.map((d) => [av(d), vv(d)]));
      const vals = axes.map((a) => byAxis.get(a) ?? 0);
      const c = color(name);
      svg.append("path")
        .attr("d", poly(vals))
        .attr("fill", c).attr("fill-opacity", 0.12)
        .attr("stroke", c).attr("stroke-width", 2.2);
      vals.forEach((v, i) => {
        const [px, py] = pt(i, v);
        svg.append("circle")
          .attr("cx", px).attr("cy", py).attr("r", 3)
          .attr("fill", c)
          .attr("stroke", t.markerStroke).attr("stroke-width", 1);
      });
    }

    if (sv) legend(f, names, color, "line");
    return svg.node();
  }

  // ==================================================================
  // 23. SANKEY — flow diagram between category stages
  //    opts: source, target, value, nodeWidth?, nodePad?,
  //          valueLabels? (append flow totals to node names), valueFormat?
  //    Self-contained layout (no d3-sankey): longest-path columns with
  //    sinks justified right, value-proportional node heights, and a few
  //    barycenter relaxation passes for the vertical order.
  // ==================================================================
  function sankey(data, opts = {}) {
    const src = acc(opts.source ?? "source");
    const tgt = acc(opts.target ?? "target");
    const val = acc(opts.value ?? "value");

    // fold duplicate links; a flow must be positive and join two nodes
    const folded = new Map();
    for (const d of data) {
      const s = String(src(d)), e = String(tgt(d)), v = +val(d);
      if (!s || !e || s === e || !isFinite(v) || v <= 0) continue;
      const k = s + "\u0000" + e;
      folded.set(k, (folded.get(k) ?? 0) + v);
    }
    let links = [...folded].map(([k, value]) => {
      const [s, e] = k.split("\u0000");
      return { s, e, value };
    });
    if (!links.length) throw new Error("sankey needs positive source → target flows");

    const nodes = new Map();
    const nodeOf = (name) => {
      if (!nodes.has(name)) nodes.set(name, { name, in: [], out: [] });
      return nodes.get(name);
    };
    for (const l of links) {
      l.sn = nodeOf(l.s);
      l.tn = nodeOf(l.e);
      l.sn.out.push(l);
      l.tn.in.push(l);
    }

    // sankeys are acyclic — any link that would close a walk cycle is dropped
    const dropped = new Set();
    {
      const inPath = new Set(), done = new Set();
      const walk = (n) => {
        inPath.add(n);
        for (const l of n.out) {
          if (inPath.has(l.tn)) dropped.add(l);
          else if (!done.has(l.tn)) walk(l.tn);
        }
        inPath.delete(n);
        done.add(n);
      };
      for (const n of nodes.values()) if (!done.has(n)) walk(n);
    }
    if (dropped.size) {
      links = links.filter((l) => !dropped.has(l));
      for (const n of nodes.values()) {
        n.in = n.in.filter((l) => !dropped.has(l));
        n.out = n.out.filter((l) => !dropped.has(l));
      }
      if (!links.length) throw new Error("all flows are circular — a sankey needs an acyclic path");
    }

    for (const n of nodes.values())
      n.value = Math.max(d3.sum(n.in, (l) => l.value), d3.sum(n.out, (l) => l.value));

    // columns: longest path from the sources; sinks join the last column
    for (const n of nodes.values()) n.depth = 0;
    for (let changed = true; changed; ) {
      changed = false;
      for (const l of links)
        if (l.sn.depth + 1 > l.tn.depth) { l.tn.depth = l.sn.depth + 1; changed = true; }
    }
    const maxDepth = d3.max([...nodes.values()], (n) => n.depth);
    for (const n of nodes.values()) if (!n.out.length) n.depth = maxDepth;

    const f = frame({
      ...opts,
      marginLeft: opts.marginLeft ?? 30,
      marginRight: opts.marginRight ?? 30,
      marginBottom: opts.marginBottom ?? 30
    });
    const { svg, t, inner } = f;
    const color = d3.scaleOrdinal([...nodes.keys()], paletteOf(f, opts));

    const nodeWidth = opts.nodeWidth ?? 14;
    const cols = d3.groups(nodes.values(), (n) => n.depth)
      .sort((a, b) => a[0] - b[0])
      .map((g) => g[1]);
    // padding shrinks if the tallest column wouldn't fit otherwise
    const maxCount = d3.max(cols, (c) => c.length);
    const pad = Math.min(opts.nodePad ?? 12, inner.h / (2 * maxCount));
    // the tightest column decides the px-per-flow-unit scale
    const ky = d3.min(cols, (col) =>
      (inner.h - (col.length - 1) * pad) / d3.sum(col, (n) => n.value));

    for (const col of cols) {
      const total = d3.sum(col, (n) => n.value) * ky + (col.length - 1) * pad;
      let y = inner.y0 + (inner.h - total) / 2;
      for (const n of col) {
        n.x = inner.x0 + (n.depth / maxDepth) * (inner.w - nodeWidth);
        n.h = n.value * ky;
        n.y = y;
        y += n.h + pad;
      }
    }

    // vertical order: pull each node toward the flow-weighted center of its
    // neighbours, then push overlaps apart (both kept inside the plot area)
    const center = (n) => n.y + n.h / 2;
    const resolve = (col) => {
      col.sort((a, b) => a.y - b.y);
      let y = inner.y0;
      for (const n of col) { if (n.y < y) n.y = y; y = n.y + n.h + pad; }
      if (y - pad > inner.y1) {
        y = inner.y1;
        for (let i = col.length - 1; i >= 0; i--) {
          col[i].y = Math.min(col[i].y, y - col[i].h);
          y = col[i].y - pad;
        }
      }
    };
    for (let iter = 0; iter < 8; iter++) {
      for (const col of cols) {
        for (const n of col) {
          const ls = [...n.in, ...n.out];
          if (!ls.length) continue;
          const want = d3.sum(ls, (l) => center(l.sn === n ? l.tn : l.sn) * l.value) /
            d3.sum(ls, (l) => l.value);
          n.y += (want - center(n)) * 0.6;
        }
        resolve(col);
      }
    }

    // stack each node's links by where the far end sits, so bands don't cross
    for (const n of nodes.values()) {
      n.out.sort((a, b) => center(a.tn) - center(b.tn));
      n.in.sort((a, b) => center(a.sn) - center(b.sn));
      let y = n.y;
      for (const l of n.out) { l.sy = y + (l.value * ky) / 2; y += l.value * ky; }
      y = n.y;
      for (const l of n.in) { l.ty = y + (l.value * ky) / 2; y += l.value * ky; }
    }

    svg.append("g")
      .attr("fill", "none")
      .selectAll("path")
      .data(links)
      .join("path")
      .attr("d", (l) => {
        const x0 = l.sn.x + nodeWidth, x1 = l.tn.x, xm = (x0 + x1) / 2;
        return `M${x0},${l.sy}C${xm},${l.sy} ${xm},${l.ty} ${x1},${l.ty}`;
      })
      .attr("stroke", (l) => color(l.sn.name))
      .attr("stroke-opacity", 0.3)
      .attr("stroke-width", (l) => Math.max(1, l.value * ky));

    svg.append("g")
      .selectAll("rect")
      .data(nodes.values())
      .join("rect")
      .attr("x", (n) => n.x)
      .attr("y", (n) => n.y)
      .attr("width", nodeWidth)
      .attr("height", (n) => Math.max(1, n.h))
      .attr("fill", (n) => color(n.name));

    const fmt = opts.valueFormat
      ? (typeof opts.valueFormat === "function" ? opts.valueFormat : d3.format(opts.valueFormat))
      : smartValueFormat;
    svg.append("g")
      .attr("font-size", `${t.axisText.size}px`)
      .attr("fill", t.ink)
      .selectAll("text")
      .data(nodes.values())
      .join("text")
      .attr("x", (n) => (n.depth < maxDepth ? n.x + nodeWidth + 6 : n.x - 6))
      .attr("y", (n) => n.y + n.h / 2)
      .attr("dy", "0.35em")
      .attr("text-anchor", (n) => (n.depth < maxDepth ? "start" : "end"))
      .text((n) => (opts.valueLabels ? `${n.name} (${fmt(n.value)})` : n.name));

    return svg.node();
  }

  // ==================================================================
  // 24. HEATMAP — annotated matrix (correlations, confusion matrices)
  //    opts: x, y, value, valueLabels? (default true), valueFormat?,
  //          domain? ([lo, hi] override)
  //    Color ramp builds from the palette: diverging (colors[1] → white →
  //    colors[0]) when values straddle 0, sequential (white → colors[0])
  //    otherwise.
  // ==================================================================
  function heatmap(data, opts = {}) {
    const xv = acc(opts.x ?? "x");
    const yv = acc(opts.y ?? "y");
    const vv = acc(opts.value ?? "value");
    const xs = [...new Set(data.map((d) => String(xv(d))))];
    const ys = [...new Set(data.map((d) => String(yv(d))))];

    const f = frame({
      ...opts,
      marginLeft: opts.marginLeft ?? 120,
      marginBottom: opts.marginBottom ?? 70
    });
    const { svg, t, inner } = f;
    const palette = paletteOf(f, opts);

    const x = d3.scaleBand(xs, [inner.x0, inner.x1]).padding(0.04);
    const y = d3.scaleBand(ys, [inner.y0, inner.y1]).padding(0.04);

    const nums = data.map((d) => +vv(d)).filter(Number.isFinite);
    let [lo, hi] = opts.domain ?? d3.extent(nums);
    if (lo === hi) { lo -= 1; hi += 1; }
    const pos = palette[0] ?? "#1e3765";
    const neg = palette[1] ?? "#990000";
    const mAbs = Math.max(Math.abs(lo), Math.abs(hi));
    const color = (lo < 0 && hi > 0
      ? d3.scaleLinear().domain([-mAbs, 0, mAbs]).range([neg, "#FFFFFF", pos])
      : d3.scaleLinear().domain([lo, hi]).range(["#FFFFFF", pos])
    ).interpolate(d3.interpolateLab).clamp(true);

    axisBottom(f, x);
    axisLeft(f, y);
    xAxisLabel(f, opts.xLabel);
    yAxisLabel(f, opts.yLabel);

    const cell = svg.append("g").selectAll("g").data(data).join("g");
    cell.append("rect")
      .attr("x", (d) => x(String(xv(d))))
      .attr("y", (d) => y(String(yv(d))))
      .attr("width", x.bandwidth())
      .attr("height", y.bandwidth())
      .attr("fill", (d) => (Number.isFinite(+vv(d)) ? color(+vv(d)) : t.background))
      .attr("stroke", t.grid.stroke)
      .attr("stroke-width", 0.6);

    if (opts.valueLabels !== false) {
      const fmt = typeof opts.valueFormat === "function"
        ? opts.valueFormat
        : (opts.valueFormat != null ? d3.format(opts.valueFormat) : mAbs <= 1 ? d3.format(".2f") : smartValueFormat);
      const fs = Math.min(13, x.bandwidth() * 0.34, y.bandwidth() * 0.6);
      if (fs >= 7) {
        cell.append("text")
          .attr("x", (d) => x(String(xv(d))) + x.bandwidth() / 2)
          .attr("y", (d) => y(String(yv(d))) + y.bandwidth() / 2)
          .attr("dy", "0.35em")
          .attr("text-anchor", "middle")
          .attr("font-size", `${fs}px`)
          .attr("fill", (d) => (Number.isFinite(+vv(d)) ? inkOn(color(+vv(d)), t) : t.muted))
          .text((d) => (Number.isFinite(+vv(d)) ? fmt(+vv(d)) : ""));
      }
    }
    return svg.node();
  }

  // ==================================================================
  // 25. DOTPLOT — Cleveland dot plot: dots on light guide lines
  //    opts: y (category), x (value), series?, sort? (by mean value),
  //          r?, xDomain?
  //    The categorical axis needs no zero baseline — that's the point.
  // ==================================================================
  function dotplot(data, opts = {}) {
    const yv = acc(opts.y ?? "y");
    const xvv = acc(opts.x ?? "x");
    const sv = opts.series != null ? acc(opts.series) : null;
    const seriesNames = sv ? [...new Set(data.map(sv))] : ["value"];

    const stat = d3.rollup(data, (v) => d3.mean(v, xvv), (d) => String(yv(d)));
    let cats = [...stat.keys()];
    if (opts.sort) cats = cats.sort((a, b) => d3.descending(stat.get(a), stat.get(b)));

    // long category names get the margin they need instead of clipping
    const longest = d3.max(cats, (c) => c.length) ?? 0;
    const f = frame({
      ...opts,
      legendRows: sv ? legendLines(seriesNames, "dot", opts.width) : 0,
      marginLeft: opts.marginLeft ?? Math.max(160, Math.min(300, longest * 7.2 + 28))
    });
    const { svg, t, inner } = f;
    const palette = paletteOf(f, opts);

    const [mn, mx] = d3.extent(data, xvv);
    const pad = (mx - mn || Math.abs(mx) || 1) * 0.06;
    const x = d3.scaleLinear()
      .domain(opts.xDomain ?? [mn - pad, mx + pad]).nice()
      .range([inner.x0, inner.x1]);
    const y = d3.scalePoint(cats, [inner.y0, inner.y1]).padding(0.6);
    const color = d3.scaleOrdinal().domain(seriesNames).range(palette);

    grid(f, x, null, { horizontal: false });
    axisBottom(f, x, { ticks: opts.xTicks, format: opts.xFormat });
    axisLeft(f, y);
    xAxisLabel(f, opts.xLabel);

    svg.append("g")
      .selectAll("line")
      .data(cats)
      .join("line")
      .attr("x1", inner.x0).attr("x2", inner.x1)
      .attr("y1", (c) => y(c)).attr("y2", (c) => y(c))
      .attr("stroke", t.grid.stroke)
      .attr("stroke-width", t.grid.width)
      .attr("stroke-opacity", t.grid.opacity);

    svg.append("g")
      .selectAll("circle")
      .data(data)
      .join("circle")
      .attr("cx", (d) => x(xvv(d)))
      .attr("cy", (d) => y(String(yv(d))))
      .attr("r", opts.r ?? 5)
      .attr("fill", (d) => color(sv ? sv(d) : "value"))
      .attr("stroke", t.markerStroke)
      .attr("stroke-width", 1);

    if (sv) legend(f, seriesNames, color, "dot");
    return svg.node();
  }

  // ==================================================================
  // 26. ECDF — empirical cumulative distribution step curves
  //    opts: value, series?, xDomain?, xTicks?, xFormat?, yFormat?
  // ==================================================================
  function ecdf(data, opts = {}) {
    const vv = acc(opts.value ?? "value");
    const sv = opts.series != null ? acc(opts.series) : null;
    const seriesNames = sv ? [...new Set(data.map(sv))] : ["value"];

    const f = frame({ ...opts, legendRows: sv ? legendLines(seriesNames, "line", opts.width) : 0 });
    const { svg, inner } = f;
    const palette = paletteOf(f, opts);

    const x = d3.scaleLinear()
      .domain(opts.xDomain ?? d3.extent(data, vv)).nice()
      .range([inner.x0, inner.x1]);
    const y = d3.scaleLinear().domain([0, 1]).range([inner.y1, inner.y0]);
    const color = d3.scaleOrdinal().domain(seriesNames).range(palette);

    grid(f, x, y);
    axisBottom(f, x, { ticks: opts.xTicks, format: opts.xFormat });
    axisLeft(f, y, { ticks: opts.yTicks ?? 5, format: opts.yFormat ?? d3.format(".0%") });
    xAxisLabel(f, opts.xLabel);
    yAxisLabel(f, opts.yLabel ?? "Cumulative share");

    const grouped = sv ? d3.group(data, sv) : new Map([["value", data]]);
    const mk = d3.line().x((d) => x(d[0])).y((d) => y(d[1])).curve(d3.curveStepAfter);

    svg.append("g")
      .selectAll("path")
      .data(grouped)
      .join("path")
      .attr("fill", "none")
      .attr("stroke", (d) => color(d[0]))
      .attr("stroke-width", 2.2)
      .attr("d", (g) => {
        const vs = g[1].map(vv).filter(Number.isFinite).sort(d3.ascending);
        if (!vs.length) return null;
        return mk([[vs[0], 0], ...vs.map((v, i) => [v, (i + 1) / vs.length])]);
      });

    if (sv) legend(f, seriesNames, color, "line");
    return svg.node();
  }

  // ==================================================================
  // 27. LIKERT — diverging stacked horizontal bars (survey responses)
  //    opts: y (statement), x (count), group (response level),
  //          levels? (explicit order; defaults to first-appearance order),
  //          normalize? (row shares — default true), valueFormat?
  //    Disagree-side levels grow left of zero; an odd middle level
  //    straddles it. Colors ramp colors[1] → stone → colors[0].
  // ==================================================================
  function likert(data, opts = {}) {
    const yv = acc(opts.y ?? "y");
    const xvv = acc(opts.x ?? "x");
    const gv = acc(opts.group ?? "group");
    const levels = (opts.levels ?? [...new Set(data.map(gv))]).map(String);
    const cats = [...new Set(data.map((d) => String(yv(d))))];
    const normalize = opts.normalize !== false;

    const f = frame({
      ...opts,
      legendRows: legendLines(levels, "square", opts.width),
      marginLeft: opts.marginLeft ?? 190
    });
    const { svg, t, inner } = f;
    const palette = paletteOf(f, opts);

    const ramp = levels.length > 1
      ? d3.scaleLinear()
          .domain([0, (levels.length - 1) / 2, levels.length - 1])
          .range([palette[1] ?? "#990000", "#DDD6CA", palette[0] ?? "#1e3765"])
          .interpolate(d3.interpolateLab)
      : () => palette[0];
    const color = (lv) => ramp(levels.indexOf(lv));

    const sums = d3.rollup(data, (v) => d3.sum(v, xvv), (d) => String(yv(d)), (d) => String(gv(d)));
    const negN = Math.floor(levels.length / 2);
    const odd = levels.length % 2 === 1;
    const segs = [];
    for (const c of cats) {
      const row = sums.get(c) ?? new Map();
      const val = (lv) => row.get(lv) ?? 0;
      const scaleV = normalize ? 1 / (d3.sum(levels, val) || 1) : 1;
      let at = -(d3.sum(levels.slice(0, negN), val) + (odd ? val(levels[negN]) / 2 : 0)) * scaleV;
      for (const lv of levels) {
        const w = val(lv) * scaleV;
        segs.push({ c, lv, x0: at, x1: at + w });
        at += w;
      }
    }

    const x = d3.scaleLinear()
      .domain([d3.min(segs, (s) => s.x0), d3.max(segs, (s) => s.x1)]).nice()
      .range([inner.x0, inner.x1]);
    const y = d3.scaleBand(cats, [inner.y0, inner.y1]).padding(0.38);

    const fmt = typeof opts.valueFormat === "function"
      ? opts.valueFormat
      : d3.format(opts.valueFormat ?? (normalize ? ".0%" : ","));
    axisBottom(f, x, { ticks: opts.xTicks ?? 7, format: (v) => fmt(Math.abs(v)) });
    axisLeft(f, y);
    xAxisLabel(f, opts.xLabel);

    svg.append("g")
      .selectAll("rect")
      .data(segs)
      .join("rect")
      .attr("x", (s) => x(s.x0))
      .attr("width", (s) => Math.max(0, x(s.x1) - x(s.x0)))
      .attr("y", (s) => y(s.c))
      .attr("height", y.bandwidth())
      .attr("fill", (s) => color(s.lv));

    svg.append("line")
      .attr("x1", x(0)).attr("x2", x(0))
      .attr("y1", inner.y0).attr("y2", inner.y1)
      .attr("stroke", t.ink)
      .attr("stroke-width", 1);

    legend(f, levels, color, "square");
    return svg.node();
  }

  // ==================================================================
  // 28. FUNNEL — meta-analysis funnel plot: effect estimate vs standard
  //     error (precision at the top), with a pseudo-95% CI cone
  //    opts: estimate, se, center? (reference effect — default the
  //          inverse-variance weighted mean), z? (default 1.96)
  // ==================================================================
  function funnel(data, opts = {}) {
    const ev = acc(opts.estimate ?? "estimate");
    const sev = acc(opts.se ?? "se");
    const pts = data
      .map((d) => ({ e: +ev(d), se: +sev(d) }))
      .filter((p) => Number.isFinite(p.e) && Number.isFinite(p.se) && p.se >= 0);
    if (!pts.length) throw new Error("funnel needs estimate and standard-error values");

    const z = opts.z ?? 1.96;
    const wsum = d3.sum(pts, (p) => (p.se ? 1 / (p.se * p.se) : 0));
    const center = opts.center ??
      (wsum ? d3.sum(pts, (p) => (p.se ? p.e / (p.se * p.se) : 0)) / wsum : d3.mean(pts, (p) => p.e));
    const maxSE = (d3.max(pts, (p) => p.se) || 1) * 1.06;

    const f = frame(opts);
    const { svg, t, inner } = f;
    const palette = paletteOf(f, opts);

    const xLo = Math.min(d3.min(pts, (p) => p.e), center - z * maxSE);
    const xHi = Math.max(d3.max(pts, (p) => p.e), center + z * maxSE);
    const padX = (xHi - xLo) * 0.05 || 1;
    const x = d3.scaleLinear()
      .domain(opts.xDomain ?? [xLo - padX, xHi + padX]).nice()
      .range([inner.x0, inner.x1]);
    // se 0 (most precise) sits at the TOP — the classic inverted axis
    const y = d3.scaleLinear().domain([0, maxSE]).range([inner.y0, inner.y1]);

    grid(f, x, y);
    axisBottom(f, x, { ticks: opts.xTicks, format: opts.xFormat });
    axisLeft(f, y, { ticks: opts.yTicks ?? 5, format: opts.yFormat });
    xAxisLabel(f, opts.xLabel ?? "Effect estimate");
    yAxisLabel(f, opts.yLabel ?? "Standard error");

    svg.append("path")
      .attr("d", `M${x(center)},${y(0)} L${x(center - z * maxSE)},${y(maxSE)} ` +
        `L${x(center + z * maxSE)},${y(maxSE)} Z`)
      .attr("fill", t.grid.stroke)
      .attr("fill-opacity", 0.28);
    for (const s of [-1, 1]) {
      svg.append("line")
        .attr("x1", x(center)).attr("y1", y(0))
        .attr("x2", x(center + s * z * maxSE)).attr("y2", y(maxSE))
        .attr("stroke", t.muted)
        .attr("stroke-width", 1)
        .attr("stroke-dasharray", "5 4");
    }
    svg.append("line")
      .attr("x1", x(center)).attr("x2", x(center))
      .attr("y1", y(0)).attr("y2", y(maxSE))
      .attr("stroke", t.ink)
      .attr("stroke-width", 1)
      .attr("stroke-dasharray", "2 3");

    svg.append("g")
      .selectAll("circle")
      .data(pts)
      .join("circle")
      .attr("cx", (p) => x(p.e))
      .attr("cy", (p) => y(p.se))
      .attr("r", 4)
      .attr("fill", palette[0])
      .attr("fill-opacity", 0.85)
      .attr("stroke", t.markerStroke)
      .attr("stroke-width", 1);

    return svg.node();
  }

  // ------------------------------------------------------------------
  const api = {
    version: "2.0.0",
    themes: THEMES,
    theme,
    frame,
    axisBottom,
    axisLeft,
    grid,
    legend,
    legendLines,
    bar,
    barh,
    line,
    area,
    scatter,
    density,
    histogram,
    boxh,
    donut,
    waterfall,
    treemap,
    radar,
    sankey,
    heatmap,
    dotplot,
    ecdf,
    likert,
    funnel,
    ridgeline,
    raincloud,
    beeswarm,
    slope,
    dumbbell,
    bump,
    stream,
    forest,
    calendar,
    strip
  };
  return api;

  // ---- OBSERVABLE PASTE END ----
});
