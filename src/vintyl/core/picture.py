"""
A picture drawn with a pen: its light and dark made of lines, in three styles.

- waves: rows of lines that wobble like a seismograph's trace, more and
  faster where the picture is darker ("squiggle" drawings);
- spiral: one line from the middle outwards, wobbling the same way;
- hatching: parallel lines, as an engraving: light parts stay empty, darker
  ones get lines in one direction, darker still a second and a third across;
- sketch: the picture's edges as contour lines (Canny's edge finder, in a
  simple form) and its dark areas hatched (only areas, not thin lines: a
  line drawing keeps its lines as contours). Good for a picture with black
  and grey areas (a comic, a poster, a photo); a drawing made of thin
  lines gets each line twice, one contour on each side;
- sketch lines: short strokes, as drawn by hand with a pencil (after
  DrawingBotV3's "Sketch Lines"): from the darkest part of the picture a
  stroke goes the darkest way, the picture is made lighter under it, and
  the next stroke goes on from its end; strokes stay on the dark parts;
- halftone: filled dots in a square grid, bigger where the picture is
  darker, as in a newspaper photo; each dot is one spiral, so the pen goes
  down once a dot. Best for photos.

The picture comes in as a Grey: rows of darkness (0 white .. 1 black), so
this module needs no Qt; the window reads the file and scales it to about
two pixels per line spacing (the averaging blurs the grain away). The lines
come out in mm, x to the right and y down from the picture's top-left
corner, as polylines ready for curves.from_polylines.

Copyright (C) 2026 Vintyl contributors
Licensed under the GNU General Public License v3 or later. See LICENSE.
"""
import math

from . import curves

STYLES = ("waves", "spiral", "hatching", "sketch", "sketch_lines", "halftone")
STEP_MM = 0.2                  # how far apart the points along a line are worked out
SIMPLIFY_MM = 0.02             # points closer than this to a straight line are dropped
HATCH_LEVELS = (0.2, 0.45, 0.7)        # darkness from which the 1st, 2nd and 3rd direction is drawn
HATCH_ANGLES = (0.0, 90.0, -45.0)      # the directions: the base angle, across it, between
SKETCH_PIXEL_MM = 0.2          # the sketch's contours are found at about this size of a pixel
SKETCH_LEVELS = (0.35, 0.6, 0.85)      # its hatching: from darker than the plain hatching's
SKETCH_TONE_MM = 1.0           # an area is hatched when about this much around it is dark too
SKETCH_MIN_MM = 1.0            # shorter contours are left out (grain)
SKETCH_GAP_MM = 0.8           # contour pieces whose ends are this close are joined (a corner, a gap)
SKETCH_TONE_PIXEL_MM = 0.5     # the sketch's shading decides where to shade on a grid this fine
SKETCH_INSET_MM = 0.1          # the shading stops this far inside the dark area (the contour lies on its edge)
LINES_PIXEL_MM = 0.25          # sketch lines: the picture at about this size of a pixel
LINES_DIRECTIONS = 48          # the ways a stroke may go from where the last one ended
LINES_ERASE = 0.5              # darkness taken away under a drawn stroke
LINES_STOP = 0.22              # a run of strokes ends when the best one is lighter than this
LINES_RUN = 80                 # strokes in one run (one pen-down line) at most
LINES_DONE = 0.30              # finished when the darkest part left is lighter than this
LINES_PAPER = 0.08             # lighter than this is paper: a stroke stays off it ...
LINES_OFF = 0.1                # ... but for this part of its length (no noise round the drawing)


class Grey:
    """A picture as darkness: rows (lists) of values 0 (white) .. 1 (black),
    all of the same length."""

    def __init__(self, rows):
        if not rows or not rows[0]:
            raise ValueError("an empty picture")
        self.rows = rows
        self.height = len(rows)
        self.width = len(rows[0])

    def adjusted(self, contrast=1.0, brightness=0.0, invert=False):
        """A copy with the contrast (1: as it is, 2: twice) about the middle
        grey, brighter (brightness > 0: lighter, -1..1) and the light turned
        round (invert)."""
        def f(v):
            if invert:
                v = 1.0 - v
            v = (v - 0.5) * contrast + 0.5 - brightness
            return min(1.0, max(0.0, v))
        return Grey([[f(v) for v in row] for row in self.rows])

    def at(self, u, v):
        """The darkness at (u, v), 0..1 across and down the picture, between
        the pixels (bilinear); outside the picture: white."""
        if not (0.0 <= u <= 1.0 and 0.0 <= v <= 1.0):
            return 0.0
        x = u * self.width - 0.5
        y = v * self.height - 0.5
        x0 = min(max(int(math.floor(x)), 0), self.width - 1)
        y0 = min(max(int(math.floor(y)), 0), self.height - 1)
        x1, y1 = min(x0 + 1, self.width - 1), min(y0 + 1, self.height - 1)
        fx = min(max(x - x0, 0.0), 1.0)
        fy = min(max(y - y0, 0.0), 1.0)
        r0, r1 = self.rows[y0], self.rows[y1]
        top = r0[x0] + (r0[x1] - r0[x0]) * fx
        bottom = r1[x0] + (r1[x1] - r1[x0]) * fx
        return top + (bottom - top) * fy


def size_of(grey, width_mm):
    """(width, height) in mm of the picture drawn width_mm wide."""
    return width_mm, width_mm * grey.height / grey.width


def _finish(polys):
    """The polylines simplified (fewer points, the same line) and without
    the ones too short to draw."""
    out = []
    for p in polys:
        if len(p) < 2:
            continue
        p = curves.simplify(p, SIMPLIFY_MM)
        if len(p) >= 2 and _length(p) >= 2 * STEP_MM:
            out.append(p)
    return out


def _length(p):
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(p, p[1:]))


class _Wobble:
    """A line's wobble as it goes along: the phase grows faster where it is
    dark (so the waves stay smooth from light to dark), the height grows
    with the darkness."""

    def __init__(self, amplitude, frequency):
        self.amplitude = amplitude           # mm at full black
        self.frequency = frequency           # waves per mm at full black
        self.phase = 0.0

    def step(self, dark, ds):
        # a little wobble even where it is light, so the line is not dead straight
        # next to a dark part; none at all on white
        self.phase += 2 * math.pi * self.frequency * (0.25 + 0.75 * dark) * ds if dark > 0 else 0.0
        return self.amplitude * dark * math.sin(self.phase)


def waves(grey, width_mm, spacing=1.5, amplitude=None, frequency=1.0, skip_light=0.0, joined=False):
    """Rows of wobbling lines, spacing mm apart; amplitude: the wobble's
    height at full black (default: half the spacing, so neighbours just
    touch); frequency: waves per mm at full black. skip_light: the pen is
    lifted where the picture is lighter than this (0: never). joined: the
    rows go back and forth as one line (the pen hardly lifts; a short
    stroke joins them at the edges). Returns polylines in mm."""
    w, h = size_of(grey, width_mm)
    if amplitude is None:
        amplitude = spacing / 2.0
    rows = max(1, int(h / spacing))
    top = (h - (rows - 1) * spacing) / 2.0          # the rows in the middle of the picture
    n = max(2, int(w / STEP_MM))
    polys = []
    for k in range(rows):
        y = top + k * spacing
        xs = [w * i / n for i in range(n + 1)]
        if k % 2:
            xs.reverse()                             # back and forth: no long travel
        wobble = _Wobble(amplitude, frequency)
        line = []
        for x in xs:
            dark = grey.at(x / w, y / h)
            if dark < skip_light:
                if len(line) > 1:
                    polys.append(line)
                line = []
                continue
            line.append((x, y + wobble.step(dark, w / n)))
        if len(line) > 1:
            polys.append(line)
    if joined and not skip_light:
        whole = []
        for p in polys:
            whole.extend(p)
        polys = [whole]
    return _finish(polys)


def spiral(grey, width_mm, spacing=1.5, amplitude=None, frequency=1.0, skip_light=0.0):
    """One line from the middle outwards, its turns spacing mm apart,
    wobbling across its way as waves do; only inside the picture (it is cut
    where it leaves it). Returns polylines in mm."""
    w, h = size_of(grey, width_mm)
    if amplitude is None:
        amplitude = spacing / 2.0
    cx, cy = w / 2.0, h / 2.0
    reach = math.hypot(cx, cy)                       # to the corners
    wobble = _Wobble(amplitude, frequency)
    polys, line = [], []
    theta = 0.0
    while True:
        r = spacing * theta / (2 * math.pi)
        if r > reach:
            break
        x, y = cx + r * math.cos(theta), cy + r * math.sin(theta)
        inside = 0.0 <= x <= w and 0.0 <= y <= h
        dark = grey.at(x / w, y / h) if inside else 0.0
        # the next point STEP_MM further along (the first turns are small: no more than 10 degrees)
        turn = min(STEP_MM / max(r, 1e-6), math.radians(10))
        if not inside or dark < skip_light:
            if len(line) > 1:
                polys.append(line)
            line = []
        else:
            off = wobble.step(dark, max(r * turn, 1e-6))
            line.append((x + off * math.cos(theta), y + off * math.sin(theta)))   # across the way: outwards
        theta += turn
    if len(line) > 1:
        polys.append(line)
    return _finish(polys)


def hatching(grey, width_mm, spacing=1.0, angle=45.0, levels=HATCH_LEVELS):
    """Engraving: lines spacing mm apart at angle degrees where the picture
    is darker than levels[0], a second direction across them where darker
    than levels[1], a third where darker than levels[2]. Returns polylines in
    mm (each direction's lines back and forth)."""
    w, h = size_of(grey, width_mm)
    cx, cy = w / 2.0, h / 2.0
    half = math.hypot(w, h) / 2.0
    polys = []
    for level, turn in zip(levels, HATCH_ANGLES):
        a = math.radians(angle + turn)
        dx, dy = math.cos(a), math.sin(a)            # along the lines
        nx, ny = -dy, dx                             # from one line to the next
        count = int(2 * half / spacing)
        for k in range(count + 1):
            off = -half + k * spacing
            ox, oy = cx + nx * off, cy + ny * off
            span = _inside(ox, oy, dx, dy, w, h)
            if span is None:
                continue
            t0, t1 = span
            ts = [t0 + i * STEP_MM for i in range(int((t1 - t0) / STEP_MM) + 1)]
            if k % 2:
                ts.reverse()
            line = []
            for t in ts:
                x, y = ox + dx * t, oy + dy * t
                if grey.at(x / w, y / h) >= level:
                    line.append((x, y))
                    continue
                if len(line) > 1:
                    polys.append(line)
                line = []
            if len(line) > 1:
                polys.append(line)
    return _finish(polys)


def _inside(ox, oy, dx, dy, w, h):
    """(t0, t1): where the line (ox, oy) + t (dx, dy) is inside the picture
    0..w x 0..h (Liang-Barsky), None when it misses it."""
    t0, t1 = -1e9, 1e9
    for p, d, lo, hi in ((ox, dx, 0.0, w), (oy, dy, 0.0, h)):
        if abs(d) < 1e-12:
            if not lo <= p <= hi:
                return None
            continue
        a, b = (lo - p) / d, (hi - p) / d
        t0, t1 = max(t0, min(a, b)), min(t1, max(a, b))
    return (t0, t1) if t1 - t0 > STEP_MM else None


# ---- sketch -------------------------------------------------------------------------------

def _blur(rows, sigma):
    """The rows blurred (Gaussian, sigma in pixels), the edges repeated."""
    if sigma <= 0:
        return rows
    r = max(1, int(math.ceil(2.5 * sigma)))
    kernel = [math.exp(-(i * i) / (2.0 * sigma * sigma)) for i in range(-r, r + 1)]
    total = sum(kernel)
    kernel = [k / total for k in kernel]

    def one(line):
        n = len(line)
        padded = [line[0]] * r + list(line) + [line[-1]] * r
        return [sum(k * padded[x + j] for j, k in enumerate(kernel)) for x in range(n)]
    across = [one(row) for row in rows]
    down = [one(col) for col in zip(*across)]
    return [list(row) for row in zip(*down)]


def _edges(rows, high, low):
    """Edge pixels (x, y) of a picture (Canny): the slope (Sobel), only its
    peaks across the edge, the strong ones and the weak ones joined to them."""
    h, w = len(rows), len(rows[0])
    mag = [[0.0] * w for _ in range(h)]
    way = [[0] * w for _ in range(h)]
    for y in range(1, h - 1):
        a, b, c = rows[y - 1], rows[y], rows[y + 1]
        for x in range(1, w - 1):
            gx = (a[x + 1] + 2 * b[x + 1] + c[x + 1]) - (a[x - 1] + 2 * b[x - 1] + c[x - 1])
            gy = (c[x - 1] + 2 * c[x] + c[x + 1]) - (a[x - 1] + 2 * a[x] + a[x + 1])
            m = math.hypot(gx, gy) / 4.0
            mag[y][x] = m
            if m:
                t = math.degrees(math.atan2(gy, gx)) % 180.0
                way[y][x] = 0 if t < 22.5 or t >= 157.5 else 1 if t < 67.5 else 2 if t < 112.5 else 3
    across = ((1, 0), (1, 1), (0, 1), (-1, 1))
    strong, weak = [], set()
    for y in range(1, h - 1):
        for x in range(1, w - 1):
            m = mag[y][x]
            if m < low:
                continue
            dx, dy = across[way[y][x]]
            if m < mag[y + dy][x + dx] or m < mag[y - dy][x - dx]:
                continue                                  # not the peak across the edge
            if m >= high:
                strong.append((x, y))
            else:
                weak.add((x, y))
    keep = set(strong)
    todo = list(strong)
    while todo:
        x, y = todo.pop()
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                q = (x + dx, y + dy)
                if q in weak and q not in keep:
                    keep.add(q)
                    todo.append(q)
    return keep


def _chains(pixels):
    """Neighbouring pixels followed into polylines: from the ends first, then
    the rings. A side neighbour goes before a diagonal one, so a walk
    follows the line and not its corners."""
    left = set(pixels)
    steps = ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, 1), (1, -1), (-1, -1))

    def next_of(p):
        for dx, dy in steps:
            q = (p[0] + dx, p[1] + dy)
            if q in left:
                return q
        return None

    def walk(p):
        line = [p]
        left.discard(p)
        q = next_of(p)
        while q is not None:
            left.discard(q)
            line.append(q)
            q = next_of(q)
        return line

    def ends(p):
        return sum(1 for dx, dy in steps if (p[0] + dx, p[1] + dy) in left)
    out = []
    for p in sorted(pixels, key=lambda q: (q[1], q[0])):
        if p in left and ends(p) <= 1:
            out.append(walk(p))
    while left:
        out.append(walk(min(left, key=lambda q: (q[1], q[0]))))
    return out


def _smoothed(points, reach=2):
    """A line of pixel centres without its stair steps: each point the
    average of its neighbours up to reach either side. An open line keeps
    its ends; a ring (its end next to its start) wraps round and comes out
    closed."""
    n = len(points)
    if n < 2 * reach + 2:
        return points
    closed = n > 8 and math.dist(points[0], points[-1]) <= 1.5 * math.dist(points[0], points[1])
    out = []
    for i in range(n):
        if not closed and (i < reach or i >= n - reach):
            out.append(points[i])
            continue
        xs = ys = 0.0
        for j in range(i - reach, i + reach + 1):
            px, py = points[j % n]
            xs += px
            ys += py
        out.append((xs / (2 * reach + 1), ys / (2 * reach + 1)))
    if closed:
        out.append(out[0])
    return out


def _join_gaps(chains, reach):
    """Contour pieces (pixel chains) joined where an end lies within reach
    pixels of another piece's end (the edge finder breaks a line at a sharp
    corner or a faint spot); a piece whose ends meet is closed (its first
    point repeated at its end)."""
    chains = [list(c) for c in chains if len(c) > 1]
    alive = [True] * len(chains)
    grid = {}

    def cell(p):
        return (p[0] // reach, p[1] // reach)
    for i, c in enumerate(chains):
        for end in (0, -1):
            grid.setdefault(cell(c[end]), []).append(i)

    def nearest(p, me):
        best = None
        cx, cy = cell(p)
        for gx in (cx - 1, cx, cx + 1):
            for gy in (cy - 1, cy, cy + 1):
                for j in grid.get((gx, gy), ()):
                    if j == me or not alive[j]:
                        continue
                    for end in (0, -1):
                        q = chains[j][end]
                        d = (q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2
                        if d <= reach * reach and (best is None or d < best[0]):
                            best = (d, j, end)
        return best

    out = []
    for i in range(len(chains)):
        if not alive[i]:
            continue
        alive[i] = False
        c = chains[i]
        for _side in (0, 1):
            while True:
                found = nearest(c[-1], i)
                if found is None:
                    break
                _d, j, end = found
                alive[j] = False
                c = c + (chains[j] if end == 0 else chains[j][::-1])
            c.reverse()
        tail, head = c[-1], c[0]
        if len(c) > 8 and (tail[0] - head[0]) ** 2 + (tail[1] - head[1]) ** 2 <= reach * reach:
            c.append(head)                              # the ring closes
        out.append(c)
    return out


def _nearest_order(polys, start=(0.0, 0.0), cell=5.0):
    """The polylines in drawing order: always the nearest next one, from its
    nearer end. Their ends are kept in a grid of cells (mm), so thousands of
    lines are ordered quickly."""
    grid = {}
    for i, p in enumerate(polys):
        for end in (0, -1):
            x, y = p[end]
            grid.setdefault((int(x // cell), int(y // cell)), []).append((i, end))
    if not grid:
        return []
    reach = max(max(abs(cx), abs(cy)) for cx, cy in grid) + 2
    left = set(range(len(polys)))
    out, (x, y) = [], start
    while left:
        cx, cy = int(x // cell), int(y // cell)
        best = None
        r = 0
        while best is None or best[0] > ((r - 1) * cell) ** 2:
            if r > reach + abs(cx) + abs(cy):
                break
            for gx in range(cx - r, cx + r + 1):
                for gy in (range(cy - r, cy + r + 1) if gx in (cx - r, cx + r) else (cy - r, cy + r)):
                    items = grid.get((gx, gy))
                    if not items:
                        continue
                    items[:] = [t for t in items if t[0] in left]
                    for i, end in items:
                        px, py = polys[i][end]
                        d = (px - x) ** 2 + (py - y) ** 2
                        if best is None or d < best[0]:
                            best = (d, i, end)
            r += 1
        _d, i, end = best
        left.discard(i)
        p = polys[i] if end == 0 else polys[i][::-1]
        out.append(p)
        x, y = p[-1]
    return out


def _smaller(rows, cols):
    """The picture averaged down to cols pixels across (and as many down as keeps its shape)."""
    h, w = len(rows), len(rows[0])
    if cols >= w:
        return rows
    n_rows = max(1, int(round(cols * h / w)))
    out = []
    for j in range(n_rows):
        y0, y1 = j * h // n_rows, max(j * h // n_rows + 1, (j + 1) * h // n_rows)
        line = []
        for i in range(cols):
            x0, x1 = i * w // cols, max(i * w // cols + 1, (i + 1) * w // cols)
            total = sum(sum(rows[y][x0:x1]) for y in range(y0, y1))
            line.append(total / ((y1 - y0) * (x1 - x0)))
        out.append(line)
    return out


def _dark_inside(rows, reach):
    """The dark area of a picture (darker than half) made narrower by reach
    pixels all round: rows of booleans (a square neighbourhood, separable)."""
    h, w = len(rows), len(rows[0])
    dark = [[v >= 0.5 for v in row] for row in rows]
    if reach <= 0:
        return dark

    def narrow(line):
        n = len(line)
        return [all(line[max(0, i - reach):min(n, i + reach + 1)]) for i in range(n)]
    across = [narrow(row) for row in dark]
    down = [narrow(col) for col in zip(*across)]
    return [list(row) for row in zip(*down)]


def _cut_to(polys, inside, px_mm, step=0.1):
    """The polylines kept only over the `inside` pixels (px_mm a pixel): each
    worked along every `step` mm and split where it leaves."""
    h, w = len(inside), len(inside[0])
    out = []
    for line in polys:
        run = []
        for a, b in zip(line, line[1:]):
            n = max(1, int(math.ceil(math.dist(a, b) / step)))
            for i in range(n + (1 if b is line[-1] else 0)):
                x, y = a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n
                cx, cy = int(x / px_mm), int(y / px_mm)
                if 0 <= cx < w and 0 <= cy < h and inside[cy][cx]:
                    run.append((x, y))
                    continue
                if len(run) > 1:
                    out.append(run)
                run = []
        if len(run) > 1:
            out.append(run)
    return _finish(out)


def _pattern_on_dark(pattern, tone, w, h, spacing, angle):
    """A fill pattern (vintyl.core.patterns: lines, waves, honeycomb...) laid
    over the whole picture, w x h mm, and kept only where the tone is dark
    (from SKETCH_LEVELS[0]): the sketch's shading in that pattern."""
    from .patterns import pattern_lines
    lines = pattern_lines(pattern, [[(0.0, 0.0), (w, 0.0), (w, h), (0.0, h), (0.0, 0.0)]], spacing, angle)
    out = []
    for line in lines:
        run = []
        for a, b in zip(line, line[1:]):
            n = max(1, int(math.ceil(math.dist(a, b) / STEP_MM)))
            for i in range(n + (1 if b is line[-1] else 0)):
                x, y = a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n
                if tone.at(x / w, y / h) >= SKETCH_LEVELS[0]:
                    run.append((x, y))
                    continue
                if len(run) > 1:
                    out.append(run)
                run = []
        if len(run) > 1:
            out.append(run)
    return _finish(out)


def sketch(grey, width_mm, spacing=1.0, angle=45.0, edges=50.0, pattern="tone"):
    """A sketch: contour lines along the picture's edges and its dark areas
    hatched as an engraving (sketch_parts), as one drawing: polylines in mm,
    always the nearest next (a pen draws them in this order)."""
    contours, shading = sketch_parts(grey, width_mm, spacing, angle, edges, pattern)
    return _nearest_order(contours + shading)


def sketch_parts(grey, width_mm, spacing=1.0, angle=45.0, edges=50.0, pattern="tone"):
    """(contours, shading): a sketch's contour lines along the picture's
    edges and its dark areas hatched (hatching, from SKETCH_LEVELS), each
    in drawing order (the nearest next), for two pens. grey: the picture at
    about SKETCH_PIXEL_MM a pixel; edges: 0..100, how faint an edge still
    becomes a contour (0: no contours); pattern: "tone" hatches by the
    darkness (one direction, two across, three), or a fill pattern's code
    (lines, cross, waves, zigzag, circles, honeycomb, diamonds, bricks)
    over the dark areas. Polylines in mm."""
    w, h = size_of(grey, width_mm)
    k = w / grey.width
    contours = []
    if edges > 0:
        high = max(0.02, 0.45 - 0.004 * min(100.0, edges))      # 50 -> 0.25 (darkness per pixel)
        soft = _blur(grey.rows, 1.2)
        for chain in _join_gaps(_chains(_edges(soft, high, high * 0.4)), max(2, int(round(SKETCH_GAP_MM / k)))):
            line = _smoothed([((x + 0.5) * k, (y + 0.5) * k) for x, y in chain])
            if _length(line) >= SKETCH_MIN_MM:
                contours.append(curves.simplify(line, 0.05))
    # the hatching: about two pixels a line; an area, not a thin line: the darkness is
    # what is dark here and all around (a thin line is light on average)
    # the tone at about SKETCH_TONE_PIXEL_MM a pixel, whatever the spacing: a pattern of big cells
    # on a coarse tone lost the narrow parts of the dark (a letter's stroke) and broke up
    rows = _smaller(grey.rows, max(8, min(grey.width, int(w / SKETCH_TONE_PIXEL_MM))))
    around = _blur(rows, SKETCH_TONE_MM / (w / len(rows[0])))
    # where to shade, and how dark: the darkness all round (a thin line is light on average);
    # where it ends: the sharp picture, cut below (a coarse tone ended it short of the contour)
    tone = Grey(around) if edges > 0 else Grey([[min(a, b) for a, b in zip(r1, r2)] for r1, r2 in zip(rows, around)])
    if pattern and pattern != "tone":
        shading = _pattern_on_dark(pattern, tone, w, h, spacing, angle)
    else:
        shading = hatching(tone, width_mm, spacing=spacing, angle=angle, levels=SKETCH_LEVELS)
    # the tone is coarse (two pixels a line): cut the shading to the sharp picture's dark area,
    # a little inside it, so it never crosses the contour drawn on its edge
    if edges > 0:
        shading = _cut_to(shading, _dark_inside(grey.rows, int(round(SKETCH_INSET_MM / k))), k)
    return _nearest_order(contours), _nearest_order(shading)


def _pixels_of_line(x0, y0, x1, y1):
    """The pixels (x, y) a straight line from (x0, y0) to (x1, y1) crosses."""
    n = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
    k = max(1, n - 1)
    return [(int(round(x0 + (x1 - x0) * i / k)), int(round(y0 + (y1 - y0) * i / k))) for i in range(n)]


def sketch_lines(grey, width_mm, length=3.5, seed=1):
    """Short strokes, as drawn by hand (after DrawingBotV3's Sketch Lines):
    find the darkest area, from its darkest pixel draw the stroke (length
    0.3..1 x length mm) that goes over the darkest pixels, make the picture
    lighter under it, go on from its end; a run ends where nothing dark is
    left nearby and the next one starts at the darkest area again. A stroke
    stays on the dark parts (no noise over the paper); where no stroke of
    its length fits (a thin line, a dot), a shorter one is tried. grey: the
    picture at about LINES_PIXEL_MM a pixel. Returns polylines in mm, one
    per run, nearest next."""
    import random
    rnd = random.Random(seed)
    w, h = grey.width, grey.height
    px_mm = width_mm / w
    d = [list(row) for row in grey.rows]
    paper = [[v < LINES_PAPER for v in row] for row in d]
    block = 8
    bw, bh = (w + block - 1) // block, (h + block - 1) // block
    sums = [[0.0] * bw for _ in range(bh)]
    for y in range(h):
        for x in range(w):
            sums[y // block][x // block] += d[y][x]
    angles = [(math.cos(2 * math.pi * k / LINES_DIRECTIONS), math.sin(2 * math.pi * k / LINES_DIRECTIONS))
              for k in range(LINES_DIRECTIONS)]
    longest = max(2.0, length / px_mm)

    def lighten(px, py, amount):
        old = d[py][px]
        new = max(0.0, old - amount)
        d[py][px] = new
        sums[py // block][px // block] -= old - new

    runs = []
    while True:
        by, bx = max(((j, i) for j in range(bh) for i in range(bw)), key=lambda t: sums[t[0]][t[1]])
        x, y = max(((x, y) for y in range(by * block, min(h, by * block + block))
                    for x in range(bx * block, min(w, bx * block + block))), key=lambda p: d[p[1]][p[0]])
        if d[y][x] < LINES_DONE:
            break
        run = [(x, y)]
        for _stroke in range(LINES_RUN):
            best = None
            reach = rnd.uniform(0.3 * longest, longest)
            while best is None and reach >= 2:
                for cx, cy in angles:
                    x1, y1 = x + cx * reach, y + cy * reach
                    if not (0 <= x1 <= w - 1 and 0 <= y1 <= h - 1):
                        continue
                    pix = _pixels_of_line(x, y, x1, y1)[1:]
                    if sum(1 for px, py in pix if paper[py][px]) > LINES_OFF * len(pix):
                        continue                       # it would run out over the paper
                    v = sum(d[py][px] for px, py in pix) / len(pix)
                    if best is None or v > best[0]:
                        best = (v, x1, y1, pix)
                reach /= 2
            if best is None or best[0] < LINES_STOP:
                break
            _v, x1, y1, pix = best
            for px, py in [(int(round(x)), int(round(y)))] + pix:
                lighten(px, py, LINES_ERASE)
            x, y = x1, y1
            run.append((x, y))
        sx, sy = int(round(run[0][0])), int(round(run[0][1]))
        lighten(sx, sy, 1.0)                           # never the start of a run again
        if len(run) > 1:
            runs.append([((px + 0.5) * px_mm, (py + 0.5) * px_mm) for px, py in run])
    return _nearest_order(runs)


HALFTONE_TOLERANCE_MM = 0.05   # a dot's spiral strays at most this far from a true circle


def _spiral_dot(x, y, r, pen):
    """A filled dot: a spiral from (x, y) out to radius r, pen mm between its
    turns, then once round the edge (a clean outline). As few points as keep
    it within HALFTONE_TOLERANCE_MM of round: a plotter slows down at every
    point, and thousands of dots make a big drawing."""
    turns = max(1.0, r / pen)
    end = 2 * math.pi * turns

    def step(radius):                    # the angle a chord of this radius may take
        radius = max(radius, HALFTONE_TOLERANCE_MM * 2)
        return 2 * math.acos(max(-1.0, 1 - HALFTONE_TOLERANCE_MM / radius))
    pts = [(x, y)]
    a = 0.0
    while a < end:
        a = min(end, a + step(r * a / end))
        rr = r * a / end
        pts.append((x + rr * math.cos(a), y + rr * math.sin(a)))
    n = max(6, int(math.ceil(2 * math.pi / step(r))))
    pts += [(x + r * math.cos(end + 2 * math.pi * k / n), y + r * math.sin(end + 2 * math.pi * k / n))
            for k in range(1, n + 1)]
    return pts


def halftone(grey, width_mm, spacing=1.8, pen=0.4):
    """Filled dots in a square grid spacing mm apart, each as dark as the
    picture round it: its area grows with the darkness (a full black cell is
    covered, the dots just touch past each other). A dot is one spiral from
    its middle out, pen mm between the turns, with a round at the edge; dots
    smaller than the pen leaves are left out. Polylines in mm, nearest next."""
    w, h = size_of(grey, width_mm)
    px = w / grey.width
    r_full = spacing * 0.55
    dots = []
    y = spacing / 2.0
    while y < h:
        x = spacing / 2.0
        while x < w:
            x0, x1 = int((x - spacing / 2) / px), max(int((x - spacing / 2) / px) + 1, int((x + spacing / 2) / px))
            y0, y1 = int((y - spacing / 2) / px), max(int((y - spacing / 2) / px) + 1, int((y + spacing / 2) / px))
            cells = [grey.rows[yy][xx] for yy in range(max(0, y0), min(grey.height, y1))
                     for xx in range(max(0, x0), min(grey.width, x1))]
            dark = sum(cells) / len(cells) if cells else 0.0
            r = r_full * math.sqrt(max(0.0, dark))
            if r >= pen * 0.6:
                dot = _spiral_dot(x, y, r, pen)
                dots.append(dot)
            x += spacing
        y += spacing
    return _nearest_order(dots)


def draw(style, grey, width_mm, **values):
    """The lines of a picture in a style (STYLES), with its values."""
    if style == "waves":
        keys = ("spacing", "amplitude", "frequency", "skip_light", "joined")
        return waves(grey, width_mm, **{k: values[k] for k in keys if k in values})
    if style == "spiral":
        keys = ("spacing", "amplitude", "frequency", "skip_light")
        return spiral(grey, width_mm, **{k: values[k] for k in keys if k in values})
    if style == "hatching":
        keys = ("spacing", "angle")
        # the nearest next: a hatching line crosses the whole picture, and drawn line by
        # line the pen travelled over every white gap between its pieces
        return _nearest_order(hatching(grey, width_mm, **{k: values[k] for k in keys if k in values}))
    if style == "sketch":
        keys = ("spacing", "angle", "edges", "pattern")
        return sketch(grey, width_mm, **{k: values[k] for k in keys if k in values})
    if style == "sketch_lines":
        return sketch_lines(grey, width_mm, **{k: values[k] for k in ("length",) if k in values})
    if style == "halftone":
        return halftone(grey, width_mm, **{k: values[k] for k in ("spacing", "pen") if k in values})
    raise ValueError("no such style: %r" % (style,))
