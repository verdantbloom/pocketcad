"""Fixtures for rounded and bevelled edges, with results from closed-form maths. Used by make_fixtures.py.

  documents()  solids with the features `round` and `bevel` (capability `rims`)
  corners()    the sketch corner operations fillet and chamfer, before and after

check_edges.py reaches the same results another way and shares no code with this file.
"""
import copy
import math

from sketch_fixtures import (AID, ELL, arc, boolean, cad, chords, circ, con, cosd, disc, fan, ln, pad, poly, pt, rect,
                             sind, sketch, slot, solid)


def tand(a):
    return math.tan(math.radians(a))


# ---- closed-form values ----

class Outline:
    """One loop whose selected edges have all moved outward by g.

    It then encloses a0 + a1 g + a2 g^2. The moved edges are s0 + s1 g long together, the others u0 + u1 g.
    """
    def __init__(self, a0, a1, a2, s0, s1, u0=0.0, u1=0.0):
        self.a, self.s, self.u = (a0, a1, a2), (s0, s1), (u0, u1)

    def area(self, g):
        return self.a[0] + self.a[1] * g + self.a[2] * g * g

    def wall(self, g, k, rise):
        """Surface between offsets g and k that are `rise` apart in height."""
        moved = self.s[0] + self.s[1] * (g + k) / 2
        others = self.u[0] + self.u[1] * (g + k) / 2
        return moved * math.hypot(k - g, rise) + others * rise


def whole(area, length, corners):
    """Every edge selected. `corners` is the sum of tan(turn / 2), negative where the outline turns right."""
    return Outline(area, length, corners, length, 2 * corners)


def oblong(w, d):
    return whole(w * d, 2 * (w + d), 4)


def ngon(r, n):
    return whole(fan(r, n), chords(r, n), n * tand(180 / n))


def bend(sweep, n):
    """The corners of an arc of n steps between two tangent lines."""
    return 2 * tand(sweep / n / 4) + (n - 1) * tand(sweep / n / 2)


def rounded(w, d, r, n):
    """A w by d rectangle with four corner arcs of n steps."""
    return whole(w * d - 4 * r * r + 4 * fan(r, n, 90), 2 * (w + d) - 8 * r + 4 * chords(r, n, 90), 4 * bend(90, n))


def curve(r, n):
    """(inset, distance from the end) of the points of a rounded rim, starting on the wall."""
    return [(r * (1 - cosd(90 * k / n)), r * (1 - sind(90 * k / n))) for k in range(n + 1)]


def path(low, high, first=(), last=()):
    """[(height, inset)] from the bottom to the top. `first` and `last` are rims as in `curve`."""
    return ([(low + y, x) for x, y in reversed(first)] or [(low, 0)]) + ([(high - y, x) for x, y in last] or [(high, 0)])


def stack(*parts):
    """Volume and surface of loops (+1 for an outline or -1 for a hole, Outline, path) with common end heights."""
    volume = area = 0.0
    for sign, loop, levels in parts:
        for (z0, x0), (z1, x1) in zip(levels, levels[1:]):
            g, k = -sign * x0, -sign * x1
            volume += sign * (z1 - z0) * (loop.area(g) + 4 * loop.area((g + k) / 2) + loop.area(k)) / 6
            area += loop.wall(g, k, z1 - z0)
        area += sign * (loop.area(-sign * levels[0][1]) + loop.area(-sign * levels[-1][1]))
    return volume, area


# ---- documents ----

def rnd(at, r, n, src="pad", i=None, **more):
    return {"id": i or at, "type": "round", "input": src, "at": at, "r": r, "segments": n, **more}


def bev(at, d, src="pad", i=None, **more):
    return {"id": i or at, "type": "bevel", "input": src, "at": at, "d": d, **more}


def rims(*features, requires=("sketch", "rims"), **more):
    return {**cad(*features, **more), "requires": list(requires)}


BOX = {"id": "box", "type": "box", "x": 40, "y": 30, "z": 10}
CYLINDER = {"id": "cyl", "type": "cylinder", "r": 10, "h": 12, "segments": 32}


def on_box(*features, **more):
    return rims(BOX, *features, requires=["rims"], **more)


def on_pad(entities, *features, h=10, h2=None, **where):
    return rims(sketch(entities, **where), pad(h) if h2 is None else pad(h, h2=h2), *features)


def rounded_plate(w, d, r, n):
    """A rectangle from (0, 0) with a quarter arc of n steps at each corner: lines l1..l4, arcs a1..a4."""
    points = [(r, 0), (w - r, 0), (w, r), (w, d - r), (w - r, d), (r, d), (0, d - r), (0, r)]
    middles = [(w - r, r), (w - r, d - r), (r, d - r), (r, r)]
    return ([pt(f"p{k + 1}", *p) for k, p in enumerate(points)] + [pt(f"c{k + 1}", *p) for k, p in enumerate(middles)]
            + [ln(f"l{k + 1}", f"p{2 * k + 1}", f"p{2 * k + 2}") for k in range(4)]
            + [arc(f"a{k + 1}", f"c{k + 1}", f"p{2 * k + 2}", f"p{(2 * k + 2) % 8 + 1}", n) for k in range(4)])


def solids():
    out = {}
    base = [[-20, -15, 0], [20, 15, 10]]
    flat = [[0, 0, 0], [40, 30, 10]]
    plate = oblong(40, 30)

    def put(name, doc, parts, bbox, derivation):
        out[name] = doc, solid(*stack(*parts), bbox, derivation)

    put("bevel-box-top", on_box(bev("top", 2, "box")), [(1, plate, path(0, 10, last=[(0, 2), (2, 0)]))], base,
        "8 mm of 40*30, then a frustum from 40*30 to 36*26")
    put("bevel-two-sizes", on_box(bev("top", 1, "box", d2=4)), [(1, plate, path(0, 10, last=[(0, 4), (1, 0)]))], base,
        "d = 1 into the top face, d2 = 4 down the wall")
    put("bevel-box-bottom", on_box(bev("bottom", 3, "box", d2=2)), [(1, plate, path(0, 10, [(0, 2), (3, 0)]))], base,
        "the same at z = 0")
    put("round-box-top", on_box(rnd("top", 3, 4, "box")), [(1, plate, path(0, 10, last=curve(3, 4)))], base,
        "four frusta; their corners lie on the quarter circle of radius 3")
    put("round-one-step", on_box(rnd("top", 3, 1, "box")), [(1, plate, path(0, 10, last=[(0, 3), (3, 0)]))], base,
        "a round of one step is a bevel")
    both = [(1, plate, path(0, 10, curve(4, 5), [(0, 2), (1, 0)]))]
    put("top-and-bottom", on_box(rnd("bottom", 4, 5, "box"), bev("top", 1, "bottom", d2=2)), both, base,
        "round below, bevel above")
    put("top-and-bottom-swapped", on_box(bev("top", 1, "box", d2=2), rnd("bottom", 4, 5, "top")), both, base,
        "the order of the chain changes nothing")
    put("nearly-full-round", on_box(rnd("bottom", 4.99, 8, "box"), rnd("top", 4.99, 8, "bottom")),
        [(1, plate, path(0, 10, curve(4.99, 8), curve(4.99, 8)))], base, "0.02 mm of straight wall is left")

    rim = [(10 * cosd(k * 360 / 32), 10 * sind(k * 360 / 32)) for k in range(32)]
    put("round-cylinder", rims(CYLINDER, rnd("top", 4, 6, "cyl"), requires=["rims"]),
        [(1, ngon(10, 32), path(0, 12, last=curve(4, 6)))],
        [[min(p[0] for p in rim), min(p[1] for p in rim), 0], [10, 10, 12]], "smaller 32-gons, flat sides moved by the inset")
    seven = {**CYLINDER, "segments": 7}
    put("bevel-cylinder-7", rims(seven, bev("bottom", 5, "cyl", d2=3), requires=["rims"]),
        [(1, ngon(10, 7), path(0, 12, [(0, 3), (5, 0)]))],
        [[10 * cosd(3 * 360 / 7), -10 * sind(2 * 360 / 7), 0], [10, 10 * sind(2 * 360 / 7), 12]],
        "the flat sides move by 5, the corners by 5 / cos(180/7)")

    # ELL is 30 by 20 with a 20 by 10 bite; edge k runs from point k to the next.
    ell = whole(400, 100, 5 - 1)
    box5 = [[0, 0, 0], [30, 20, 10]]
    put("round-l-shape", on_pad(poly(ELL), rnd("top", 2, 3)), [(1, ell, path(0, 10, last=curve(2, 3)))], box5,
        "five corners turn left and one right")
    into = Outline(400, 20, 0, 20, 0, 80, 0)  # edge 3, from (30, 10) to (10, 10)
    put("side-at-inner-corner", on_pad(poly(ELL), bev("top", 3, sides=["l3"])),
        [(1, into, path(0, 10, last=[(0, 3), (3, 0)]))], box5,
        "20*3*3/2 less; the bevel ends at the planes x=30 and x=10 of the neighbours")
    back = ELL[::-1][1:] + ELL[-1:]  # clockwise, from (10, 20)
    for name, points, edge in (("ccw", ELL, "2"), ("cw", back, "1")):  # between (10, 10) and (30, 10) in both
        put(f"extrude-side-{name}", rims({"id": "e", "type": "extrude", "points": points, "h": 10},
                                         bev("top", 3, "e", sides=[edge]), requires=["rims"]),
            [(1, into, path(0, 10, last=[(0, 3), (3, 0)]))], box5,
            "edge k runs from point k to the next, in the list as written")
    put("extrude-side-last", rims({"id": "e", "type": "extrude", "points": ELL, "h": 10},
                                  bev("top", 3, "e", sides=["5"]), requires=["rims"]),
        [(1, Outline(400, 20, 0, 20, 0, 80, 2), path(0, 10, last=[(0, 3), (3, 0)]))], box5,
        "the closing edge, from the last point to the first")

    right = Outline(1200, 30, 0, 30, 0, 110, 2)
    put("one-side-of-box", on_box(rnd("top", 4, 5, "box", sides=["x+"])),
        [(1, right, path(0, 10, last=curve(4, 5)))], base, "one long edge; its neighbours only get shorter")
    put("two-opposite-sides", on_box(rnd("top", 4, 5, "box", sides=["x+", "x-"])),
        [(1, Outline(1200, 60, 0, 60, 0, 80, 4), path(0, 10, last=curve(4, 5)))], base, "a tunnel shape")
    put("two-neighbour-sides", on_pad(rect(0, 0, 40, 30), bev("top", 4, sides=["l1", "l2"])),
        [(1, Outline(1200, 70, 1, 70, 2, 70, 2), path(0, 10, last=[(0, 4), (4, 0)]))], flat,
        "(40-x)*(30-x): mitred where the two meet, open at the other ends")
    halves = [pt("p1", 0, 0), pt("m", 15, 0), pt("p2", 40, 0), pt("p3", 40, 30), pt("p4", 0, 30), ln("l1", "p1", "m"),
              ln("l5", "m", "p2"), ln("l2", "p2", "p3"), ln("l3", "p3", "p4"), ln("l4", "p4", "p1")]
    put("sides-in-line", on_pad(halves, bev("top", 4, sides=["l1", "l5"])),
        [(1, Outline(1200, 40, 0, 40, 0, 100, 2), path(0, 10, last=[(0, 4), (4, 0)]))], flat,
        "one straight side made of two lines, both selected")

    put("corner-arcs", on_pad(rounded_plate(40, 30, 6, 4), rnd("top", 4, 6), rnd("bottom", 4, 6, "top")),
        [(1, rounded(40, 30, 6, 4), path(0, 10, curve(4, 6), curve(4, 6)))], flat,
        "corner arcs of radius 6 shrink to 2 with the same steps")
    put("slot", on_pad(slot(40, 8, 5, 8), bev("top", 3)),
        [(1, whole(640 + fan(8, 5, 180) + fan(8, 8, 180), 80 + chords(8, 5, 180) + chords(8, 8, 180),
                   bend(180, 5) + bend(180, 8)), path(0, 10, last=[(0, 3), (3, 0)]))],
        [[-8, -8, 0], [40 + 8 * cosd(18), 8, 10]], "half circles of 5 and 8 steps")
    put("sharp-corner", on_pad(poly([(0, 0), (40, 0), (0, 30)]), rnd("top", 5, 4)),
        [(1, whole(600, 120, 6), path(0, 10, last=curve(5, 4)))], flat,
        "a 3-4-5 triangle: tan(turn/2) is 3, 2 and 1, so the area is (120 - 12 x)^2 / 24")

    hole = ngon(6, 12)
    drilled = rect(0, 0, 40, 30) + disc("c", 20, 15, 6, 12)
    end = [(0, 2), (2, 0)]
    put("outline-and-hole", on_pad(drilled, bev("top", 2)),
        [(1, plate, path(0, 10, last=end)), (-1, hole, path(0, 10, last=end))], flat,
        "without `loops` or `sides` the hole is bevelled too, and widens")
    only_hole = [(1, plate, path(0, 10)), (-1, hole, path(0, 10, last=end))]
    put("hole-only", on_pad(drilled, bev("top", 2, loops=["c"])), only_hole, flat, "a countersunk hole")
    put("wide-sink", on_pad(rect(0, 0, 40, 30) + disc("c", 20, 15, 3, 24), bev("top", 10, d2=2, loops=["c"])),
        [(1, plate, path(0, 10)), (-1, ngon(3, 24), path(0, 10, last=[(0, 2), (10, 0)]))], flat,
        "the top face needs triangles of its own: those of the bottom face would overlap there")
    put("outline-only", on_pad(drilled, rnd("top", 3, 4, loops=["l3"])),
        [(1, plate, path(0, 10, last=curve(3, 4))), (-1, hole, path(0, 10))], flat,
        "one line of the loop stands for all of it")
    put("two-rims-at-one-end", on_pad(drilled, rnd("top", 3, 4, loops=["l1", "l3"]), bev("top", 2, "top", "sink", loops=["c"])),
        [(1, plate, path(0, 10, last=curve(3, 4))), (-1, hole, path(0, 10, last=end))], flat,
        "different sizes on different loops")
    nest = rect(-30, -30, 30, 30) + disc("h1", 0, 0, 20, 32) + rect(-10, -10, 10, 10, "q", "m") + disc("h2", 0, 0, 3, 8)
    put("nested-island", on_pad(nest, bev("top", 1.5), bev("bottom", 1, "top", d2=2)),
        [(s, o, path(0, 10, [(0, 2), (1, 0)], [(0, 1.5), (1.5, 0)])) for s, o in
         ((1, oblong(60, 60)), (-1, ngon(20, 32)), (1, oblong(20, 20)), (-1, ngon(3, 8)))],
        [[-30, -30, 0], [30, 30, 10]], "solid loops shrink, holes grow, at every depth")

    put("plane-xz", on_pad(poly(ELL), bev("top", 1, d2=4), h=5, h2=9, plane="XZ", offset=3),
        [(1, ell, path(0, 14, last=[(0, 4), (1, 0)]))], [[0, -8, 0], [30, 6, 20]],
        "the top of a pad on XZ is its -Y end, here y=-8")
    put("plane-yz", on_pad(poly(ELL), bev("bottom", 1, d2=4), h=5, h2=9, plane="YZ", offset=3),
        [(1, ell, path(0, 14, [(0, 4), (1, 0)]))], [[-6, 0, 0], [8, 30, 20]], "the bottom is the end at -h2, x=-6")
    turned = on_pad(poly(ELL), bev("top", 2), h=5)
    turned["features"].append({"id": "m", "type": "transform", "input": "top", "translate": [1, 2, 3], "rotate": [180, 0, 90]})
    turned["root"] = "m"
    # Half a turn about X, then a quarter about Z: (x, y, z) to (y, x, -z), then the move.
    put("transformed", turned, [(1, ell, path(0, 5, last=[(0, 2), (2, 0)]))], [[1, 2, -2], [21, 32, 3]],
        "(x, y, z) goes to (y + 1, x + 2, 3 - z)")

    # Mouth and foot. The pad widens, so its insets are negative.
    wide = [(-x, y) for x, y in end]
    put("mouth-alone", on_pad(disc("c", 0, 0, 6, 12), bev("mouth", 2), h=3, h2=8),
        [(1, hole, [(-8, 0), (-2, 0), (0, -2), (3, -2)])],
        [[-6 - 2 / cosd(15), -6 - 2 / cosd(15), -8], [6 + 2 / cosd(15), 6 + 2 / cosd(15), 3]],
        "wider from 2 below the plane, and all the way above it")
    put("foot-alone", on_pad(rect(0, 0, 40, 30), rnd("foot", 4, 5), h=12, h2=2),
        [(1, plate, [(-2, -4)] + [(y, -x) for x, y in reversed(curve(4, 5))] + [(12, 0)])],
        [[-4, -4, -2], [44, 34, 12]], "wider below, narrowing to the drawn size 4 above the plane")
    put("mouth-at-the-end", on_pad(rect(0, 0, 40, 30), bev("mouth", 2), h=0, h2=10),
        [(1, plate, path(0, 10, last=wide))], [[-2, -2, -10], [42, 32, 0]], "h may be 0: the pad then ends at its widest")
    put("mouth-one-side", on_pad(rect(0, 0, 40, 30), bev("mouth", 3, sides=["l2"]), h=1, h2=10),
        [(1, right, [(-10, 0), (-3, 0), (0, -3), (1, -3)])], [[0, 0, -10], [43, 30, 1]], "only x = 40 moves out")

    slab = [sketch(rect(0, 0, 40, 30), i="s1"), pad(10, "s1", "plate")]
    sunk = stack(*only_hole)
    out["pocket-mouth"] = rims(*slab, sketch(disc("c", 20, 15, 6, 12), i="s2", offset=10), pad(1, "s2", "tool", h2=12),
                               bev("mouth", 2, "tool"), boolean("r", "subtract", "plate", "mouth")), solid(
        *sunk, flat, "the same solid as hole-only, cut with a pocket")
    r5 = rounded(24, 16, 5, 4)
    volume, area = stack((1, r5, [(-7 + y, x) for x, y in reversed(curve(3, 5))] + [(-1, 0), (0, -1)]))
    out["pocket-mouth-and-floor"] = rims(
        *slab, sketch([{**e, "x": e["x"] + 8, "y": e["y"] + 7} if e["type"] == "point" else e
                       for e in rounded_plate(24, 16, 5, 4)], i="s2", offset=10), pad(1, "s2", "tool", h2=7),
        rnd("bottom", 3, 5, "tool"), bev("mouth", 1, "bottom"), boolean("r", "subtract", "plate", "mouth")), solid(
        12000 - volume, 3800 + area - 2 * r5.area(1), flat,
        "a pocket 7 deep: rounding the bottom of the tool rounds the inner edge of the floor")
    boss = ngon(6, 9)
    volume, area = stack((1, boss, [(y, -x) for x, y in reversed(curve(3, 4))] + [(10, 0), (12, 2)]))
    out["boss-foot"] = rims(*slab, sketch(disc("c", 20, 15, 6, 9), i="s2", offset=10), pad(12, "s2", "boss", h2=3),
                            rnd("foot", 3, 4, "boss"), bev("top", 2, "foot"), boolean("r", "union", "plate", "top")), solid(
        12000 + volume, 3800 + area - 2 * boss.area(3), [[0, 0, 0], [40, 30, 22]],
        "a round in the inner edge between boss and plate, and a bevel on top")

    spare = on_box(rnd("top", 99, 4, "box"), bev("bottom", 1, "box", "lost", sides=["nowhere"]), root="box")
    out["unused-faults"] = spare, solid(12000, 3800, base, "faults that need evaluating are none while the root does not use them")
    noted = on_box({**bev("top", 2, "box"), "future": 1, "label": "Edge"})
    out["unknown-field"] = noted, {**out["bevel-box-top"][1], "derivation": "unknown fields are ignored and preserved"}
    return out


def rejected():
    out = {}

    def bad(name, doc, code="E_INVALID"):
        out["invalid/" + name] = doc, {"error": code}

    good = bev("top", 2, "box")
    bad("requires-missing", {**on_box(good), "requires": ["sketch"]})
    bad("requires-sketch-missing", {**on_pad(rect(0, 0, 40, 30), bev("top", 2)), "requires": ["rims"]})
    bad("version-1", {**on_box(good), "version": 1})
    bad("input-missing", on_box({k: v for k, v in good.items() if k != "input"}))
    bad("input-unknown", on_box({**good, "input": "nope"}))
    bad("input-later", rims(good, BOX, requires=["rims"], root="top"))
    bad("input-sketch", rims(sketch(rect(0, 0, 40, 30)), bev("top", 2, "s")))
    bad("input-transform", on_box({"id": "m", "type": "transform", "input": "box", "translate": [1, 0, 0],
                                   "rotate": [0, 0, 0]}, bev("top", 2, "m")))
    bad("input-boolean", on_box(boolean("u", "union", "box"), bev("top", 2, "u")))
    bad("input-sphere", rims({"id": "ball", "type": "sphere", "r": 10, "segments": 8}, bev("top", 2, "ball"), requires=["rims"]))
    bad("at-missing", on_box({k: v for k, v in good.items() if k != "at"}))
    bad("at-unknown", on_box(bev("z+", 2, "box")))
    bad("mouth-on-box", on_box(bev("mouth", 2, "box")))
    bad("top-and-mouth", on_pad(rect(0, 0, 40, 30), bev("top", 2), bev("mouth", 2, "top"), h2=10))
    bad("mouth-and-foot", on_pad(rect(0, 0, 40, 30), bev("foot", 2), bev("mouth", 2, "foot"), h2=10))
    bad("r-zero", on_box(rnd("top", 0, 4, "box")))
    bad("r-missing", on_box({"id": "top", "type": "round", "input": "box", "at": "top", "segments": 4}))
    bad("r-text", on_box(rnd("top", "2", 4, "box")))
    bad("segments-missing", on_box({"id": "top", "type": "round", "input": "box", "at": "top", "r": 2}))
    bad("segments-0", on_box(rnd("top", 2, 0, "box")))
    bad("segments-1025", on_box(rnd("top", 2, 1025, "box")))
    bad("d-negative", on_box(bev("top", -2, "box")))
    bad("d2-zero", on_box(bev("top", 2, "box", d2=0)))
    bad("sides-empty", on_box(bev("top", 2, "box", sides=[])))
    bad("sides-repeated", on_box(bev("top", 2, "box", sides=["x+", "x+"])))
    bad("sides-number", rims({"id": "e", "type": "extrude", "points": ELL, "h": 10}, bev("top", 2, "e", sides=[2]),
                             requires=["rims"]))
    bad("loops-empty", on_pad(rect(0, 0, 40, 30), bev("top", 2, loops=[])))
    bad("loops-and-sides", on_pad(rect(0, 0, 40, 30), bev("top", 2, loops=["l1"], sides=["l1"])))
    bad("loops-on-box", on_box(bev("top", 2, "box", loops=["x+"])))

    def lost(name, doc):
        bad("lost-" + name, doc, "E_BROKEN_REF")
    square = rect(0, 0, 40, 30)
    lost("side", on_pad(square, bev("top", 2, sides=["l1", "l9"])))
    lost("loop", on_pad(square, bev("top", 2, loops=["l9"])))
    lost("side-is-point", on_pad(square, bev("top", 2, sides=["p1"])))
    lost("side-is-construction", on_pad(square + [ln("x", "p1", "p3", **AID)], bev("top", 2, sides=["x"])))
    lost("box-side", on_box(bev("top", 2, "box", sides=["z+"])))
    lost("extrude-side", rims({"id": "e", "type": "extrude", "points": ELL, "h": 10}, bev("top", 2, "e", sides=["6"]),
                              requires=["rims"]))
    lost("before-too-big", on_pad(square, bev("top", 99, sides=["l9"])))
    bad("profile-before-lost", on_pad(square[:-1], bev("top", 2, sides=["l9"])), "E_PROFILE")

    def tight(name, doc):
        bad("fit-" + name, doc, "E_RIM")
    tight("higher-than-wall", on_box(bev("top", 2, "box", d2=11)))
    tight("rims-meet", on_box(rnd("top", 5, 4, "box"), rnd("bottom", 5, 4, "top")))
    tight("mouth-deeper-than-h2", on_pad(square, bev("mouth", 4), h=20, h2=3))
    tight("foot-meets-top", on_pad(square, bev("foot", 6), bev("top", 4, "foot"), h=10, h2=20))
    tight("wider-than-face", on_box(bev("top", 15, "box", d2=2)))
    tight("one-side-crosses-face", on_box(bev("top", 41, "box", d2=2, sides=["x+"])))
    tight("corner-arc-too-small", on_pad(rounded_plate(40, 30, 3, 4), rnd("top", 3, 4)))
    tight("side-beside-smooth-arc", on_pad(rounded_plate(40, 30, 6, 4), rnd("top", 3, 4, sides=["l1"])))
    tight("half-of-a-straight-side", on_pad(
        [pt("p1", 0, 0), pt("m", 15, 0), pt("p2", 40, 0), pt("p3", 40, 30), pt("p4", 0, 30), ln("l1", "p1", "m"),
         ln("l5", "m", "p2"), ln("l2", "p2", "p3"), ln("l3", "p3", "p4"), ln("l4", "p4", "p1")], bev("top", 2, sides=["l1"])))
    tight("hole-meets-outline", on_pad(square + disc("c", 20, 6, 4, 12), bev("top", 2)))
    ring = rect(-10, -10, 10, 10) + rect(-9, -9, 9, 9, "q", "m")
    tight("hole-passes-outline", on_pad(ring, bev("top", 2)))
    notch = [(0, 0), (40, 0), (40, 30), (25, 30), (25, 4), (15, 4), (15, 30), (0, 30)]
    tight("side-crosses-notch", on_pad(poly(notch), bev("top", 6, sides=["l1"], d2=2)))
    tight("islands-grow-together", on_pad(rect(0, 0, 10, 10) + rect(13, 0, 23, 10, "q", "m"), bev("mouth", 2), h=1, h2=9))
    tight("same-loop-twice", on_box(bev("top", 2, "box", sides=["x+"]), bev("top", 2, "top", "again", sides=["x-"])))
    return out


def documents():
    return copy.deepcopy({**solids(), **rejected()})


# ---- sketch corners ----

def corners():
    out = {}

    def trimmed(entities, lines, ends, new):
        """`lines` end at new points instead of `ends`; both and `new` are pairs in the same order."""
        result = copy.deepcopy(entities)
        for e in result:
            for line, end, point in zip(lines, ends, new):
                if e["id"] == line:
                    e.update({key: point for key in "ab" if e[key] == end})
        return result

    def swap(constraints, helpers):
        """`equal` and `midpoint` follow the full sides."""
        return [{**k, "refs": [helpers.get(r, r) for r in k["refs"]]} if k["type"] in ("equal", "midpoint") else k
                for k in constraints]

    def case(name, entities, constraints, operation, after, dof, derivation, redundant=(), then=()):
        out[name] = {"sketch": sketch(entities, constraints), "operation": operation, "expected": {
            "status": "done", "sketch": sketch(*after), "dof": dof, "redundant": sorted(redundant),
            "derivation": derivation}, "then": [{"edit": e, "expected": x} for e, x in then]}

    def solved(dof, **coordinates):
        return {"status": "solved", "dof": dof, "redundant": [], "conflicting": [], "unchanged": False,
                "residual_limit": 1e-8, "coordinates": {i: dict(zip("xy", c)) for i, c in coordinates.items()}}

    def fillet(entities, constraints, lines, ends, r, n, t1, t2, center, leftward, helpers=()):
        """(operation, after). `leftward`: the arc runs from the first line to the second."""
        order = ("t1", "t2") if leftward else ("t2", "t1")
        full = [ln(i, a, b, **AID) for i, _, a, b in helpers]
        after = trimmed(entities, lines, ends, ("t1", "t2")) + [
            pt("t1", *t1), pt("t2", *t2), pt("m", *center), arc("bend", "m", *order, n)] + full
        return {"type": "fillet", "lines": list(lines), "r": r, "segments": n}, (after, swap(
            constraints, {old: i for i, old, _, _ in helpers}) + [
            con("on1", "point_on", ends[0], lines[0]), con("on2", "point_on", ends[1], lines[1]),
            con("tan1", "tangent", lines[0], "bend", "t1"), con("tan2", "tangent", lines[1], "bend", "t2"),
            con("size", "radius", "bend", value=r)])

    def chamfer(entities, constraints, lines, ends, d, d2, t1, t2, helpers=()):
        full = [ln(i, a, b, **AID) for i, _, a, b in helpers]
        after = trimmed(entities, lines, ends, ("t1", "t2")) + [pt("t1", *t1), pt("t2", *t2), ln("cut", "t1", "t2")] + full
        return {"type": "chamfer", "lines": list(lines), "d": d, "d2": d2}, (after, swap(
            constraints, {old: i for i, old, _, _ in helpers}) + [
            con("on1", "point_on", ends[0], lines[0]), con("on2", "point_on", ends[1], lines[1]),
            con("size1", "distance", ends[0], "t1", value=d), con("size2", "distance", ends[1], "t2", value=d2)])

    plate = rect(0, 0, 40, 30)
    square = [con("fix", "fix", "p1"), con("h1", "horizontal", "l1"), con("v2", "vertical", "l2"),
              con("h3", "horizontal", "l3"), con("v4", "vertical", "l4")]
    sized = square + [con("width", "distance", "p1", "p2", value=40), con("height", "distance", "p2", "p3", value=30)]

    op, after = fillet(plate, sized, ("l1", "l2"), ("p2", "p2"), 5, 8, (35, 0), (40, 5), (35, 5), True)
    case("fillet-rectangle", plate, sized, op, after, 0, "a right angle: the setback equals the radius", then=[
        ({"id": "width", "set": {"value": 60}}, solved(0, p1=(0, 0), p2=(60, 0), p3=(60, 30), p4=(0, 30), t1=(55, 0),
                                                      t2=(60, 5), m=(55, 5))),
        ({"id": "size", "set": {"value": 8}}, solved(0, p1=(0, 0), p2=(40, 0), p3=(40, 30), p4=(0, 30), t1=(32, 0),
                                                    t2=(40, 8), m=(32, 8)))])
    second, last = fillet(after[0], after[1], ("l2", "l3"), ("p3", "p3"), 4, 6, (40, 26), (36, 30), (36, 26), True)
    names = {"t1": "u1", "t2": "u2", "m": "n", "bend": "bend2", "on1": "on3", "on2": "on4", "tan1": "tan3",
             "tan2": "tan4", "size": "size2"}
    fresh = {id(e) for e in last[0][len(after[0]):] + last[1][len(after[1]):]}

    def renamed(e):
        """The second corner needs names of its own."""
        if id(e) not in fresh:
            return {**e, "a": "u2"} if e["id"] == "l3" else {**e, "b": "u1"} if e["id"] == "l2" else e
        keep = {**e, "id": names[e["id"]]}
        for key in ("center", "start", "end"):
            if key in e:
                keep[key] = names[e[key]]
        return {**keep, "refs": [names.get(r, r) for r in e["refs"]]} if "refs" in e else keep
    last = [renamed(e) for e in last[0]], [renamed(e) for e in last[1]]
    case("fillet-second-corner", *after, second, last, 0, "a line that was already shortened at its other end")
    case("fillet-fixed-corner", plate, sized, *fillet(plate, sized, ("l4", "l1"), ("p1", "p1"), 5, 8, (0, 5), (5, 0),
                                                     (5, 5), True), 0, "the fixed corner point stays where it was")
    case("fillet-free", plate, [], *fillet(plate, [], ("l1", "l2"), ("p2", "p2"), 5, 1, (35, 0), (40, 5), (35, 5), True), 8,
         "without constraints the four corners stay free")
    case("fillet-lines-swapped", plate, sized, *fillet(plate, sized, ("l2", "l1"), ("p2", "p2"), 5, 8, (40, 5), (35, 0),
                                                       (35, 5), False), 0, "the arc still runs counter-clockwise")

    ell = poly(ELL)
    case("fillet-inner-corner", ell, [], *fillet(ell, [], ("l3", "l4"), ("p4", "p4"), 3, 4, (13, 10), (10, 13), (13, 13),
                                                 False), 12, "at (10, 10) of an L the arc bends the other way")
    s3 = math.sqrt(3)
    tri = poly([(0, 0), (40, 0), (20, 20 * s3)])
    turn = [con("fix", "fix", "p1"), con("h", "horizontal", "l1"), con("side", "distance", "p1", "p2", value=40),
            con("a1", "angle", "l1", "l2", value=120), con("a2", "angle", "l2", "l3", value=120)]
    op, after = fillet(tri, turn, ("l1", "l2"), ("p2", "p2"), 5, 8, (40 - 5 * s3, 0), (40 - 2.5 * s3, 7.5), (40 - 5 * s3, 5), True)
    case("fillet-60-degrees", tri, turn, op, after, 0, "setback 5 / tan 30 = 5 sqrt 3; angles keep their lines", then=[
        ({"id": "side", "set": {"value": 60}}, solved(0, p1=(0, 0), p2=(60, 0), p3=(30, 30 * s3), t1=(60 - 5 * s3, 0),
                                                     t2=(60 - 2.5 * s3, 7.5), m=(60 - 5 * s3, 5)))])
    hexagon = poly([(20 * cosd(60 * k), 20 * sind(60 * k)) for k in range(6)])
    case("fillet-120-degrees", hexagon, [], *fillet(hexagon, [], ("l6", "l1"), ("p1", "p1"), 6, 5,
                                                    (20 - s3, -3), (20 - s3, 3), (20 - 4 * s3, 0), True), 12,
         "setback 6 / tan 60 = 2 sqrt 3, centre 6 / sin 60 = 4 sqrt 3 from the corner")

    pair = [pt("a", 0, 0), pt("b", 40, 0), pt("c", 40, 0), pt("d", 40, 30), ln("l1", "a", "b"), ln("l2", "d", "c")]
    held = [con("join", "coincident", "b", "c")]
    case("fillet-coincident-ends", pair, held, *fillet(pair, held, ("l1", "l2"), ("b", "c"), 5, 8, (35, 0), (40, 5),
                                                      (35, 5), True), 6, "each line keeps its own corner point; l2 points into the corner")
    even = [con("fix", "fix", "p1"), con("h1", "horizontal", "l1"), con("v2", "vertical", "l2"), con("h3", "horizontal", "l3"),
            con("v4", "vertical", "l4"), con("width", "distance", "p1", "p2", value=30), con("same", "equal", "l2", "l3")]
    tile = rect(0, 0, 30, 30)
    op, after = fillet(tile, even, ("l1", "l2"), ("p2", "p2"), 5, 8, (25, 0), (30, 5), (25, 5), True,
                       [("full", "l2", "p2", "p3")])
    case("fillet-keeps-equal", tile, even, op, after, 0,
         "`equal` moves to a construction line along the full side, so the tile stays square", then=[
             ({"id": "width", "set": {"value": 50}}, solved(0, p1=(0, 0), p2=(50, 0), p3=(50, 50), p4=(0, 50), t1=(45, 0),
                                                           t2=(50, 5), m=(45, 5)))])
    both = [con("same", "equal", "l1", "l2")]
    case("fillet-equal-neighbours", tile, both, *fillet(
        tile, both, ("l1", "l2"), ("p2", "p2"), 5, 8, (25, 0), (30, 5), (25, 5), True,
        [("full1", "l1", "p1", "p2"), ("full2", "l2", "p2", "p3")]), 7, "both sides are cut, so both get a full side")
    middle = plate + [pt("half", 20, 0)]
    mid = sized + [con("mid", "midpoint", "half", "l1")]
    case("fillet-keeps-midpoint", middle, mid, *fillet(middle, mid, ("l1", "l2"), ("p2", "p2"), 5, 8, (35, 0), (40, 5),
                                                      (35, 5), True, [("full", "l1", "p1", "p2")]), 0,
         "the middle of the full side, not of what is left of it")
    crossed = [pt("o", 20, 15)] + plate + [ln("diagonal", "p1", "p3", **AID)]
    centre = square[1:] + [con("fix", "fix", "o"), con("middle", "symmetric", "p1", "p3", "o")] + sized[-2:]
    case("fillet-construction-at-corner", crossed, centre, *fillet(
        crossed, centre, ("l2", "l3"), ("p3", "p3"), 5, 8, (40, 25), (35, 30), (35, 25), True), 0,
        "construction lines and constraints stay on the corner point")

    op, after = chamfer(plate, sized, ("l1", "l2"), ("p2", "p2"), 5, 5, (35, 0), (40, 5))
    del op["d2"]
    case("chamfer-rectangle", plate, sized, op, after, 0, "d2 defaults to d", then=[
        ({"id": "size1", "set": {"value": 9}}, solved(0, p1=(0, 0), p2=(40, 0), p3=(40, 30), p4=(0, 30), t1=(31, 0),
                                                     t2=(40, 5)))])
    case("chamfer-two-sizes", plate, sized, *chamfer(plate, sized, ("l2", "l1"), ("p2", "p2"), 8, 3, (40, 8), (37, 0)), 0,
         "d belongs to the first line named, d2 to the second")
    case("chamfer-60-degrees", tri, [], *chamfer(tri, [], ("l1", "l2"), ("p2", "p2"), 6, 6, (34, 0), (37, 3 * s3)), 6,
         "6 mm along each line")
    case("chamfer-keeps-equal", tile, even, *chamfer(tile, even, ("l1", "l2"), ("p2", "p2"), 5, 5, (25, 0), (30, 5),
                                                    [("full", "l2", "p2", "p3")]), 0, "as for a fillet")

    def refuse(name, reason, entities, lines, constraints=(), r=5, **chamfer_sizes):
        operation = {"type": "chamfer", "lines": lines, **chamfer_sizes} if chamfer_sizes else {
            "type": "fillet", "lines": lines, "r": r, "segments": 8}
        out["refused/" + name] = {"sketch": sketch(entities, constraints), "operation": operation,
                                  "expected": {"status": "refused", "reason": reason}}
    refuse("lines-apart", "corner", plate, ["l1", "l3"])
    refuse("branch", "corner", plate + [ln("x", "p2", "p4")], ["l1", "l2"])
    refuse("other-line-at-corner", "corner", plate + [pt("q", 50, -10), ln("x", "p2", "q"), ln("y", "q", "p1")], ["l1", "x"])
    refuse("arc-at-corner", "corner", slot(40, 8, 5, 8), ["l1", "a2"])
    refuse("construction-line", "corner", plate + [pt("q", 60, 0), ln("x", "p2", "q", **AID)], ["l2", "x"])
    refuse("ends-only-near", "corner", [e for e in pair], ["l1", "l2"])
    refuse("in-line", "angle", poly([(0, 0), (20, 0), (40, 0), (40, 30)]), ["l1", "l2"])
    refuse("nearly-in-line", "angle", poly([(0, 0), (20, -0.1), (40, 0), (40, 30)]), ["l1", "l2"], r=1)
    refuse("nearly-folded", "angle", poly([(0, 0), (40, 0), (0, 0.5)]), ["l1", "l2"], r=0.01)
    refuse("too-big", "size", plate, ["l1", "l2"], r=31)
    refuse("uses-up-a-line", "size", plate, ["l1", "l2"], r=30)
    refuse("too-big-for-the-angle", "size", tri, ["l1", "l2"], r=24)
    refuse("zero-radius", "size", plate, ["l1", "l2"], r=0)
    refuse("chamfer-too-big", "size", plate, ["l1", "l2"], d=5, d2=30)
    round_corner = plate + [pt("cc", 40, 10), circ("o", "cc", 10, 16)]
    refuse("tangent-names-corner", "tangent", round_corner, ["l1", "l2"], [con("t", "tangent", "l1", "o", "p2")])
    refuse("unknown-constraint", "locked", plate, ["l1", "l2"], [{"id": "k", "type": "from_the_future", "refs": []}])
    refuse("not-solved", "unsolved", plate, ["l1", "l2"], [con("k", "distance", "p1", "p2", value=50)])
    return copy.deepcopy(out)
