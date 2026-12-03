"""
A picture drawn with a pen (vintyl.core.picture): waves, a spiral,
hatching and a sketch follow the picture's light and dark and stay inside it.

Copyright (C) 2026 Vintyl contributors
Licensed under the GNU General Public License v3 or later. See LICENSE.
"""
import math
import time

import pytest

from vintyl.core import picture
from vintyl.core.picture import Grey


def half_dark(width=40, height=20):
    """White on the left half, black on the right."""
    return Grey([[0.0 if x < width // 2 else 1.0 for x in range(width)] for _y in range(height)])


def inside(polys, w, h, room=0.0):
    return all(-room <= x <= w + room and -room <= y <= h + room for p in polys for x, y in p)


def test_a_grey_is_read_between_its_pixels_and_adjusted():
    g = Grey([[0.0, 1.0]])
    assert g.at(0.0, 0.5) == 0.0 and g.at(1.0, 0.5) == 1.0 and 0.4 < g.at(0.5, 0.5) < 0.6
    assert g.at(1.5, 0.5) == 0.0                                   # outside: white
    assert g.adjusted(invert=True).rows == [[1.0, 0.0]]
    assert g.adjusted(contrast=2.0).at(0.5, 0.5) == pytest.approx(0.5)
    assert g.adjusted(brightness=0.3).rows[0][1] == pytest.approx(0.7)
    with pytest.raises(ValueError):
        Grey([])


def test_waves_wobble_only_where_it_is_dark():
    g = half_dark()
    polys = picture.waves(g, 100.0, spacing=2.0)
    w, h = picture.size_of(g, 100.0)
    assert (w, h) == (100.0, 50.0) and len(polys) == 25            # a row every 2 mm
    assert inside(polys, w, h, room=1.0)                          # the wobble: half the spacing at most

    def spread(lo, hi):                                            # how far a row strays in x lo..hi
        ys = [y for p in polys[:1] for x, y in p if lo < x < hi]
        return max(ys) - min(ys) if ys else 0.0
    assert spread(5, 45) < 0.01 and spread(55, 95) > 1.5          # straight on white, waves on black
    # the rows go back and forth, so the next one starts where this one ended
    assert polys[0][0][0] < 1 and polys[1][0][0] > 99
    # the pen lifted on white
    lifted = picture.waves(g, 100.0, spacing=2.0, skip_light=0.1)
    assert all(min(x for x, _y in p) >= 49 for p in lifted)
    assert len(picture.waves(g, 100.0, spacing=2.0, joined=True)) == 1      # one line


def test_a_spiral_starts_in_the_middle_and_stays_in_the_picture():
    g = Grey([[0.6] * 30 for _ in range(30)])
    polys = picture.spiral(g, 60.0, spacing=3.0)
    assert inside(polys, 60.0, 60.0, room=1.6)
    x, y = polys[0][0]
    assert math.hypot(x - 30, y - 30) < 3                          # from the middle
    far = max(math.hypot(x - 30, y - 30) for p in polys for x, y in p)
    assert far > 29                                                # out to the edges


def test_hatching_has_more_directions_where_it_is_darker():
    def directions(value):
        polys = picture.hatching(Grey([[value] * 20 for _ in range(20)]), 40.0, spacing=2.0)
        return {round(math.degrees(math.atan2(p[-1][1] - p[0][1], p[-1][0] - p[0][0]))) % 180 for p in polys}
    assert directions(0.1) == set()
    assert directions(0.3) == {45} and directions(0.5) == {45, 135} and directions(0.9) == {45, 135, 0}
    polys = picture.hatching(half_dark(), 100.0, spacing=2.0)
    assert inside(polys, 100.0, 50.0) and all(max(x for x, _y in p) >= 49 for p in polys)


def test_a_sketch_outlines_the_dark_areas_and_hatches_them_not_thin_lines():
    """A black square (20 x 20 mm) and a thin line (0.4 mm) on white, at 0.2 mm a pixel:
    the square gets a contour round it and hatching inside, the line only contours."""
    def dark(x, y):
        return 25 <= x < 125 and 25 <= y < 125 or (150 <= x < 250 and 74 <= y < 76)
    g = Grey([[1.0 if dark(x, y) else 0.0 for x in range(300)] for y in range(150)])
    polys = picture.sketch(g, 60.0, spacing=1.0, angle=45.0)
    assert inside(polys, 60.0, 30.0)

    def straight45(p):
        a = math.degrees(math.atan2(p[-1][1] - p[0][1], p[-1][0] - p[0][0])) % 180
        return len(p) == 2 and abs(a - 45) < 1
    hatch = [p for p in polys if straight45(p)]
    assert hatch and all(5 <= x <= 25 and 5 <= y <= 25 for p in hatch for x, y in p)     # inside the square only
    # a contour runs along the square's edge (5 mm and 25 mm), the thin line has some too
    pts = [pt for p in polys if p not in hatch for pt in p]
    assert any(abs(x - 5) < 0.5 and 10 < y < 20 for x, y in pts)
    assert any(30 < x < 50 and abs(y - 15) < 1 for x, y in pts)
    # no contours asked: only the hatching
    assert all(straight45(p) or len(p) == 2 for p in picture.sketch(g, 60.0, spacing=1.0, edges=0))
    # drawing order: the nearest next, so little travel
    travel, pos = 0.0, (0.0, 0.0)
    for p in polys:
        travel += math.dist(pos, p[0])
        pos = p[-1]
    assert travel < 200


def test_sketch_lines_draw_the_dark_parts_and_stay_off_the_paper():
    """Sketch lines: strokes over a dark square and a thin dark line, none
    out over the white paper round them; the same picture gives the same
    strokes (a fixed seed)."""
    def dark(x, y):
        return 20 <= x < 60 and 20 <= y < 60 or (80 <= x < 140 and y == 40)
    g = Grey([[1.0 if dark(x, y) else 0.0 for x in range(160)] for y in range(80)])
    polys = picture.sketch_lines(g, 40.0, length=3.0)            # 0.25 mm a pixel
    assert polys and polys == picture.sketch_lines(g, 40.0, length=3.0)
    pts = [p for poly in polys for p in poly]
    on_square = [p for p in pts if 4.5 <= p[0] <= 15.5 and 4.5 <= p[1] <= 15.5]
    on_line = [p for p in pts if 19.5 <= p[0] <= 35.5 and 9.5 <= p[1] <= 11]
    assert on_square and on_line                                   # both drawn, the thin line too
    assert len(on_square) + len(on_line) == len(pts)               # nothing out over the paper
    # the square is covered: strokes reach near all four of its sides
    xs, ys = [p[0] for p in on_square], [p[1] for p in on_square]
    assert min(xs) < 6.5 and max(xs) > 13.5 and min(ys) < 6.5 and max(ys) > 13.5


def test_a_sketch_can_shade_with_a_fill_pattern_inside_the_dark():
    """The sketch's shading as a fill pattern (waves, honeycomb...): laid
    over the picture and kept on the dark square only."""
    g = Grey([[1.0 if 25 <= x < 125 and 25 <= y < 125 else 0.0 for x in range(300)] for y in range(150)])
    for pattern in ("waves", "honeycomb", "cross"):
        contours, shading = picture.sketch_parts(g, 60.0, spacing=1.0, angle=45.0, pattern=pattern)
        assert contours and shading, pattern
        assert all(4.5 <= x <= 25.5 and 4.5 <= y <= 25.5 for p in shading for x, y in p), pattern


def test_halftone_dots_grow_with_the_dark():
    """Halftone: dots in a square grid, none on white, bigger where darker;
    each dot one spiral (one pen-down), inside its own cell's reach."""
    g = Grey([[0.0 if x < 20 else (0.25 if x < 40 else 1.0) for x in range(60)] for _y in range(20)])
    dots = picture.halftone(g, 60.0, spacing=2.0, pen=0.4)        # 1 mm a pixel
    def middle(dot):                                           # the middle of its box
        xs, ys = [x for x, _y in dot], [y for _x, y in dot]
        return (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    def radius(dot):
        xs = [x for x, _y in dot]
        return (max(xs) - min(xs)) / 2
    assert dots and all(middle(d)[0] > 20 for d in dots)           # nothing on the white third
    grey_r = [radius(d) for d in dots if middle(d)[0] < 40]
    black_r = [radius(d) for d in dots if middle(d)[0] > 40]
    assert grey_r and black_r and max(grey_r) < min(black_r)
    assert abs(min(black_r) - 1.1) < 0.05                          # full black: 0.55 x the spacing
    assert all(abs(r - 0.55) < 0.05 for r in grey_r)               # a quarter dark: half the radius
    xs = sorted({round(middle(d)[0], 1) for d in dots})
    assert all(abs((b - a) - 2.0) < 0.15 for a, b in zip(xs, xs[1:]))   # a square grid, 2 mm


def test_hatching_is_drawn_nearest_next():
    """Two dark blocks far apart: line by line the pen would travel between
    them on every line; nearest next it finishes one block, then the other."""
    g = Grey([[1.0 if (x < 20 or x >= 80) and y < 40 else 0.0 for x in range(100)] for y in range(40)])
    def travel(polys):
        t, pos = 0.0, (0.0, 0.0)
        for p in polys:
            t += math.dist(pos, p[0])
            pos = p[-1]
        return t
    raw = picture.hatching(g, 100.0, spacing=1.0, angle=0.0)
    drawn = picture.draw("hatching", g, 100.0, spacing=1.0, angle=0.0)
    assert raw and len(drawn) == len(raw)
    assert travel(drawn) < travel(raw) / 5


def test_every_style_is_quick_enough_for_a_live_preview():
    g = Grey([[(x + y) % 7 / 7.0 for x in range(150)] for y in range(100)])
    for style in picture.STYLES:
        t = time.perf_counter()
        polys = picture.draw(style, g, 150.0, spacing=1.5)
        assert polys and time.perf_counter() - t < 6.0, style
    with pytest.raises(ValueError):
        picture.draw("dots", g, 10.0)
