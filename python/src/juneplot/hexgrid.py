"""Where the hexagons of june.hexmap go: one cell per area, near its place and beside its neighbours.

js/src/hexgrid.mjs is the same code line for line, so both languages give the same layout. Change both together."""

import math

import numpy as np

ROOT3 = math.sqrt(3)
SMOOTH = 0.3


def place(areas, rotate=0, groups=None):
    """A (col, row) for each area, odd rows half a cell to the right, row 0 at the top. An area is a list of polygons,
    a polygon a list of rings, a ring an array of (lon, lat). groups: areas with the same one are kept together."""
    areas = _projected(areas, rotate)
    n = len(areas)
    sizes, centres = zip(*(_size(a) for a in areas))
    centres = np.array(centres)
    touch = _neighbours(areas, sizes)
    parts = _parts(touch)
    w, x0, y0, first = _fit([areas[i] for i in parts[0]], centres[parts[0]], sum(sizes[i] for i in parts[0]))
    at = lambda c: (x0 + (c[0] + 0.5 * (c[1] & 1)) * w, y0 + c[1] * w * ROOT3 / 2)  # noqa: E731
    cells, home = [None] * n, centres.copy()
    for i, c in zip(parts[0], _assign(centres[parts[0]], first, at)):
        cells[i] = c
    for part in parts[1:]:
        taken = [c for c in cells if c is not None]
        scale = math.sqrt(len(part) * ROOT3 / 2 * w * w / max(sum(sizes[i] for i in part), 1e-300))
        own = centres[part]
        mid = own.mean(axis=0)
        to = _pulled(mid, [at(c) for c in taken], (0.6 * math.sqrt(len(part)) + 3) * w)
        home[part] = (own - mid) * scale + to
        shape = [[[(r - mid) * scale + to for r in p] for p in areas[i]] for i in part]
        for i, c in zip(part, _assign(home[part], _island(shape, to, len(part), taken, at, w, x0, y0), at)):
            cells[i] = c
    _swap(cells, home, touch, parts, groups, at, w)
    return _from_zero(cells)


def _projected(areas, rotate):
    """Planar coordinates, y down: equal-area around the middle of the data, Equal Earth for the world."""
    rings = [r for a in areas for p in a for r in p]
    filled = [False] * 360
    for r in rings:
        lo, hi = r[:, 0].min(), r[:, 0].max()
        for k in range(math.floor(lo), math.floor(hi) + 1):
            filled[(k + 720) % 360] = True
    gap, end, run = 0, 0, 0
    for k in range(720):
        run = 0 if filled[k % 360] else run + 1
        if run > gap:
            gap, end = run, k + 1
    gap = min(gap, 359)
    lon0 = end + (360 - gap) / 2
    lat0 = math.radians((min(r[:, 1].min() for r in rings) + max(r[:, 1].max() for r in rings)) / 2)
    turn = math.radians(rotate)
    cos, sin = math.cos(turn), math.sin(turn)

    def flat(r):
        lon, lat = np.radians((r[:, 0] - lon0 + 900) % 360 - 180), np.radians(r[:, 1])
        if 360 - gap > 150:
            t = np.arcsin(ROOT3 / 2 * np.sin(lat))
            t2 = t * t
            t6 = t2 * t2 * t2
            x = lon * np.cos(t) / (ROOT3 / 2 * (1.340264 - 3 * 0.081106 * t2 + t6 * (7 * 0.000893 + 9 * 0.003796 * t2)))
            y = t * (1.340264 - 0.081106 * t2 + t6 * (0.000893 + 0.003796 * t2))
        else:
            k = np.sqrt(2 / (1 + math.sin(lat0) * np.sin(lat) + math.cos(lat0) * np.cos(lat) * np.cos(lon)))
            x = k * np.cos(lat) * np.sin(lon)
            y = k * (math.cos(lat0) * np.sin(lat) - math.sin(lat0) * np.cos(lat) * np.cos(lon))
        return np.column_stack([x * cos - y * sin, -(x * sin + y * cos)])
    return [[[flat(r) for r in p] for p in a] for a in areas]


def _size(area):
    """Area and centroid; holes count against."""
    total, sx, sy = 0.0, 0.0, 0.0
    for p in area:
        for i, r in enumerate(p):
            ox, oy = r[0]
            x, y = r[:, 0] - ox, r[:, 1] - oy
            cross = x[:-1] * y[1:] - x[1:] * y[:-1]
            a = cross.sum() / 2
            sign = (1 if a > 0 else -1) * (1 if i == 0 else -1)
            total += sign * a
            sx += sign * (((x[:-1] + x[1:]) * cross).sum() / 6 + a * ox)
            sy += sign * (((y[:-1] + y[1:]) * cross).sum() / 6 + a * oy)
    if total <= 0:
        return 0.0, tuple(area[0][0][0])
    return total, (sx / total, sy / total)


def _neighbours(areas, sizes):
    """Which areas share a border. Points along the borders are compared, so borders needn't match exactly."""
    step = 0.05 * math.sqrt(sorted(sizes)[len(sizes) // 2] or 1e-12)
    spots, near = [], {}
    for i, a in enumerate(areas):
        own = []
        for r in (r for p in a for r in p):
            along = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(r, axis=0).T))])
            d = np.arange(math.floor(along[-1] / step) + 1) * step
            own += zip(np.floor(np.interp(d, along, r[:, 0]) / step).astype(int).tolist(),
                       np.floor(np.interp(d, along, r[:, 1]) / step).astype(int).tolist())
        spots.append(own)
        for q in own:
            near.setdefault(q, set()).add(i)
    count = {}
    for i, own in enumerate(spots):
        for x, y in own:
            beside = set()
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    beside |= near.get((x + dx, y + dy), set())
            for j in beside:
                if j != i:
                    count[min(i, j), max(i, j)] = count.get((min(i, j), max(i, j)), 0) + 1
    touch = [set() for _ in areas]
    for (i, j), k in count.items():
        if k >= 10:
            touch[i].add(j)
            touch[j].add(i)
    return touch


def _parts(touch):
    """Groups of areas joined by borders, the largest first."""
    seen, out = set(), []
    for i in range(len(touch)):
        if i in seen:
            continue
        part, k = [i], 0
        seen.add(i)
        while k < len(part):
            for j in sorted(touch[part[k]]):
                if j not in seen:
                    seen.add(j)
                    part.append(j)
            k += 1
        out.append(sorted(part))
    return sorted(out, key=lambda p: (-len(p), p[0]))


def _edges(areas):
    rings = [r for a in areas for p in a for r in p]
    return np.concatenate([np.hstack([r[:-1], r[1:]]) for r in rings])


def _inside(edges, y, xs):
    """How many outlines each x on the line y is inside, as odd or even."""
    e = edges[(edges[:, 1] > y) != (edges[:, 3] > y)]
    cross = np.sort(e[:, 0] + (y - e[:, 1]) / (e[:, 3] - e[:, 1]) * (e[:, 2] - e[:, 0]))
    return np.searchsorted(cross, xs, side="right") % 2 == 1


def _fit(areas, centres, total):
    """The grid whose cells inside the outline are as many as the areas and closest to them: its cell width, origin and cells."""
    n = len(areas)
    edges = _edges(areas)
    x0, y0, x1, y1 = edges[:, 0].min(), edges[:, 1].min(), edges[:, 0].max(), edges[:, 1].max()
    usual = math.sqrt(total / n * 2 / ROOT3)
    best = None
    for k in range(60):
        # sizes around the usual one, then smaller until enough cells fit
        w = usual * (1 + (k + 1) // 2 * (0.01 if k % 2 else -0.01)) if k < 21 else usual * (0.9 - 0.02 * (k - 20))
        if k >= 21 and (best or w <= 0):
            break
        h = w * ROOT3 / 2
        for a in range(5):
            for b in range(5):
                ox, oy = x0 + (a / 5 - 1) * w, y0 + (b / 5 - 1) * h
                cells = []
                for r in range(math.ceil((y1 - oy) / h) + 1):
                    qs = np.arange(math.ceil((x1 - ox) / w) + 1)
                    keep = _inside(edges, oy + r * h, ox + (qs + 0.5 * (r & 1)) * w)
                    cells += [(q, r) for q in qs[keep].tolist()]
                if len(cells) < n:
                    continue
                c = np.array(cells)
                far = (centres[:, None, 0] - ox - (c[:, 0] + 0.5 * (c[:, 1] & 1)) * w) ** 2 + (centres[:, None, 1] - oy - c[:, 1] * h) ** 2
                have = set(cells)
                open_sides = sum(o not in have for q in cells for o in _around(q))  # few on a smooth outline
                off = math.floor(((far.min(axis=0).sum() + far.min(axis=1).sum()) / (w * w) + SMOOTH * open_sides) * 1e6 + 0.5)
                if best is None or (len(cells) - n, off) < best[0]:
                    best = ((len(cells) - n, off), w, ox, oy, cells)
    if best is None:  # slivers: a block of cells around the middle
        mid = centres.mean(axis=0)
        k = math.ceil(math.sqrt(n))
        cells = [(q, r) for r in range(-k, k + 1) for q in range(-k, k + 1)]
        cells.sort(key=lambda c: ((c[0] + 0.5 * (c[1] & 1)) ** 2 + 0.75 * c[1] ** 2, c[1], c[0]))
        return usual or 1.0, mid[0], mid[1], cells[:n]
    return best[1:]


def _around(c):
    q, r = c
    s = r & 1
    return ((q - 1, r), (q + 1, r), (q - 1 + s, r - 1), (q + s, r - 1), (q - 1 + s, r + 1), (q + s, r + 1))


def _pulled(mid, taken, most):
    """The middle of an island, brought closer when it is further than `most` from the rest."""
    far = [math.hypot(x - mid[0], y - mid[1]) for x, y in taken]
    d = min(far)
    if d <= most:
        return np.array(mid)
    x, y = taken[far.index(d)]
    return np.array([x + (mid[0] - x) * most / d, y + (mid[1] - y) * most / d])


def _island(shape, mid, n, taken, at, w, x0, y0):
    """n free cells for a part that stands apart, a cell of space around it: those inside its outline, then the nearest."""
    edges = _edges(shape)
    blocked = {q for c in taken for q in (c, *_around(c))}
    row, col = math.floor((mid[1] - y0) / (w * ROOT3 / 2) + 0.5), math.floor((mid[0] - x0) / w + 0.5)
    reach = math.ceil(math.sqrt(n)) + 3
    while True:
        free = []
        for r in range(row - reach, row + reach + 1):
            qs = [q for q in range(col - reach, col + reach + 1) if (q, r) not in blocked]
            if not qs:
                continue
            y = at((0, r))[1]
            for q, ok in zip(qs, _inside(edges, y, np.array([at((q, r))[0] for q in qs]))):
                x = at((q, r))[0]
                free.append((0 if ok else 1, math.floor(((x - mid[0]) ** 2 + (y - mid[1]) ** 2) / (w * w) * 1e6 + 0.5), r, q))
        if len(free) >= n and (reach > 60 or sorted(free)[n - 1][1] <= (0.8 * reach) ** 2 * 1e6):
            return [(q, r) for _, _, r, q in sorted(free)[:n]]
        reach *= 2


def _assign(points, cells, at):
    """A cell for each point with the least total squared distance (the Hungarian method). There may be spare cells."""
    xy = np.array([at(c) for c in cells])
    cost = ((np.asarray(points)[:, None] - xy[None]) ** 2).sum(axis=2)
    n, m = cost.shape
    cost /= cost.max() or 1
    u, v, owner = np.zeros(n + 1), np.zeros(m + 1), np.zeros(m + 1, int)
    for i in range(1, n + 1):
        owner[0], j0 = i, 0
        low, way, used = np.full(m + 1, np.inf), np.zeros(m + 1, int), np.zeros(m + 1, bool)
        while True:
            used[j0] = True
            i0 = owner[j0]
            now = cost[i0 - 1] - u[i0] - v[1:]
            better = ~used[1:] & (now < low[1:])
            low[1:][better], way[1:][better] = now[better], j0
            j1 = int(np.argmin(np.where(used, np.inf, low)))
            d = low[j1]
            u[owner[used]] += d
            v[used] -= d
            low[~used] -= d
            j0 = j1
            if owner[j0] == 0:
                break
        while j0:
            owner[j0] = owner[way[j0]]
            j0 = way[j0]
    out = [None] * n
    for j in range(1, m + 1):
        if owner[j]:
            out[owner[j] - 1] = cells[j - 1]
    return out


def _swap(cells, home, touch, parts, groups, at, w):
    """Swap areas so that more neighbours touch and groups hold together, without moving them far (simulated annealing)."""
    n = len(cells)
    part = [0] * n
    for k, p in enumerate(parts):
        for i in p:
            part[i] = k
    if len(parts[0]) < 3:
        return
    group = [None] * n if groups is None else groups
    slot = [cells[i] for i in range(n)]
    index = {c: s for s, c in enumerate(slot)}
    beside = [[index[c] for c in _around(q) if c in index] for q in slot]
    xy = [at(c) for c in slot]
    hx, hy = home[:, 0].tolist(), home[:, 1].tolist()
    who = [*range(n)]
    state = 20261226

    def random():
        nonlocal state
        state = (state * 1664525 + 1013904223) % 4294967296
        return state / 4294967296

    def worth(s, i, skip):
        out = -0.28 * ((xy[s][0] - hx[i]) ** 2 + (xy[s][1] - hy[i]) ** 2) / (w * w)
        for b in beside[s]:
            if b != skip:
                j = who[b]
                if j in touch[i]:
                    out += 1
                if group[i] is not None and group[i] == group[j]:
                    out += 0.8
        return out

    steps = max(5000, min(240000, 600 * n))
    for k in range(steps):
        heat = 0.7 * (1 - k / steps) + 0.01
        a = math.floor(random() * n)
        near, pick = random() < 0.8, random()
        b = beside[a][math.floor(pick * len(beside[a]))] if near and beside[a] else math.floor(pick * n)
        i, j = who[a], who[b]
        luck = random()
        if a == b or part[i] != part[j]:
            continue
        gain = worth(b, i, a) + worth(a, j, b) - worth(a, i, b) - worth(b, j, a)
        if gain > 0 or luck < math.exp(gain / heat):
            who[a], who[b] = j, i
    for s, i in enumerate(who):
        cells[i] = slot[s]


def _from_zero(cells):
    top = min(r for _, r in cells)
    if top & 1:  # odd rows stay half a cell to the right
        cells = [(q + (r & 1), r) for q, r in cells]
    left = min(q for q, _ in cells)
    return [(q - left, r - top) for q, r in cells]
