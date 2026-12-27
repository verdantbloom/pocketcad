#!/usr/bin/env python3
"""Reference reader and solver for version 2 sketches, written from SPEC.md section 3 and 4.

It reads fixtures/cad-v2 and fixtures/cad-v2-solve from disk and must reach every expected result by itself:
it shares no code with make_fixtures.py, which writes those results from closed-form maths. It is meant to be
read next to the specification, not to be fast. Standard library only.

  check_sketches.py    check every version 2 fixture; make_fixtures.py --check runs this too
"""
import json
import math
import random
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "fixtures"
JOIN = 1e-6  # mm: end points this close are one point; nothing else may come this close
SOLVED = 1e-8  # largest residual of a satisfied constraint
CAPABILITIES = {"sketch"}
ID = re.compile(r"[A-Za-z0-9_.-]{1,64}")


class CadError(Exception):
    def __init__(self, code, message):
        super().__init__(f"{code}: {message}")
        self.code = code


def need(ok, message, code="E_INVALID"):
    if not ok:
        raise CadError(code, message)


# ---- validation ----

def number(owner, key, default=None):
    v = owner.get(key, default)
    need(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v),
         f"{owner.get('id')}: {key} must be a finite number")
    return v


def segments(owner, least):
    n = number(owner, "segments")
    need(n == int(n) and least <= n <= 1024, f"{owner['id']}: segments must be a whole number {least}..1024")
    return int(n)


def check_id(owner, seen):
    i = owner.get("id") if isinstance(owner, dict) else None
    need(isinstance(i, str) and ID.fullmatch(i), f"bad id {i!r}")
    need(i not in seen, f"repeated id {i}")
    return i


def listed(owner, key):
    v = owner.get(key, [])
    need(isinstance(v, list), f"{key} must be a list")
    return v


CURVE = ("circle", "arc")
LINE = ("line",)
POINT = ("point",)
# type: allowed lists of entity kinds, and the rule for `value` (None: no value)
FORMS = {
    "coincident": ([(POINT, POINT)], None),
    "point_on": ([(POINT, LINE + CURVE)], None),
    "horizontal": ([(LINE,), (POINT, POINT)], None),
    "vertical": ([(LINE,), (POINT, POINT)], None),
    "parallel": ([(LINE, LINE)], None),
    "perpendicular": ([(LINE, LINE)], None),
    "equal": ([(LINE, LINE), (CURVE, CURVE)], None),
    "tangent": ([(LINE, CURVE), (CURVE, CURVE), (LINE, CURVE, POINT), (CURVE, CURVE, POINT)], None),
    "symmetric": ([(POINT, POINT, LINE), (POINT, POINT, POINT)], None),
    "midpoint": ([(POINT, LINE)], None),
    "fix": ([(POINT,)], None),
    "distance": ([(POINT, POINT), (POINT, LINE)], "positive"),
    "distance_x": ([(POINT, POINT)], "any"),
    "distance_y": ([(POINT, POINT)], "any"),
    "radius": ([(CURVE,)], "positive"),
    "diameter": ([(CURVE,)], "positive"),
    "angle": ([(LINE, LINE)], "any"),
}


def ends(e):
    return {"line": ("a", "b"), "arc": ("start", "end")}.get(e["type"], ())


def check_sketch(f):
    need(f.get("plane") in ("XY", "XZ", "YZ"), f"{f['id']}: unknown plane")
    number(f, "offset", 0)
    need("entities" in f, f"{f['id']}: no entities")
    by = {}
    for e in listed(f, "entities"):
        by[check_id(e, by)] = e
        need(e.get("type") in ("point", "line", "circle", "arc"), f"{e['id']}: unknown entity type")
        need(isinstance(e.get("construction", False), bool), f"{e['id']}: construction must be true or false")

    def point(e, key):
        p = by.get(e.get(key)) if isinstance(e.get(key), str) else None
        need(p is not None and p["type"] == "point", f"{e['id']}: {key} must name a point")
        return number(p, "x"), number(p, "y")

    for e in by.values():
        kind = e["type"]
        if kind == "point":
            number(e, "x"), number(e, "y")
        elif kind == "line":
            need(math.dist(point(e, "a"), point(e, "b")) > JOIN, f"{e['id']}: no length")
        elif kind == "circle":
            point(e, "center")
            need(number(e, "r") > JOIN, f"{e['id']}: r must be positive")
            segments(e, 3)
        else:
            c, s, t = point(e, "center"), point(e, "start"), point(e, "end")
            segments(e, 1)
            need(math.dist(c, s) > JOIN and math.dist(s, t) > JOIN, f"{e['id']}: no radius or no length")
            need(abs(math.dist(c, s) - math.dist(c, t)) <= JOIN, f"{e['id']}: start and end radius differ")

    seen = set(by)
    for k in listed(f, "constraints"):
        seen.add(check_id(k, seen))
        need(isinstance(k.get("type"), str), f"{k['id']}: no type")
        if k["type"] not in FORMS:
            continue  # kept, not judged
        forms, rule = FORMS[k["type"]]
        refs = listed(k, "refs")
        need(all(isinstance(r, str) and r in by for r in refs), f"{k['id']}: refs must name entities")
        need(len(set(refs)) == len(refs), f"{k['id']}: repeated ref")
        kinds = [by[r]["type"] for r in refs]
        need(any(len(x) == len(kinds) and all(a in b for a, b in zip(kinds, x)) for x in forms),
             f"{k['id']}: {k['type']} does not take {kinds}")
        if k["type"] == "tangent":
            one, two = ({by[r][key] for key in ends(by[r])} for r in refs[:2])
            if len(refs) == 2:
                need(not one & two, f"{k['id']}: name the shared end point as the third ref")
            else:
                need(refs[2] in one | two, f"{k['id']}: the third ref must be an end point of the first two")
        driving = k.get("driving", True)
        need(isinstance(driving, bool), f"{k['id']}: driving must be true or false")
        if rule and driving:
            v = number(k, "value")
            need(rule == "any" or v > 0, f"{k['id']}: value must be positive")


def refs_of(f):
    if f["type"] == "pad":
        return [f.get("sketch")]
    return [f.get("input")] if f["type"] == "transform" else f.get("inputs", [])


def validate(doc):
    need(doc.get("format") == "pocketcad", "wrong format")
    need(doc.get("version") in (1, 2), "unsupported version")
    v2 = doc["version"] == 2
    requires = listed(doc, "requires") if v2 else []
    need(all(isinstance(r, str) for r in requires), "requires must list names")
    for name in requires:
        need(name in CAPABILITIES, f"this file needs {name}", "E_UNSUPPORTED")
    features = {}
    for f in listed(doc, "features"):
        i, kind = check_id(f, features), f.get("type")
        need(kind in ("box", "transform", "union", "subtract", "intersect") or v2 and kind in ("sketch", "pad"),
             f"{i}: unknown type {kind}")
        if kind in ("sketch", "pad"):
            need("sketch" in requires, f"{i}: requires does not list sketch")
        if kind == "sketch":
            check_sketch(f)
        elif kind == "box":
            need(all(number(f, k) > 0 for k in "xyz"), f"{i}: sizes must be positive")
        else:
            refs = refs_of(f)
            need(refs and len(set(refs)) == len(refs), f"{i}: empty or repeated input")
            for r in refs:
                need(r in features, f"{i}: {r} is not an earlier feature")
                need((features[r]["type"] == "sketch") == (kind == "pad"), f"{i}: {r} is the wrong kind of input")
        if kind == "pad":
            h, h2 = number(f, "h"), number(f, "h2", 0)
            need(h >= 0 and h2 >= 0 and h + h2 > 0, f"{i}: h and h2 must not be negative or both 0")
        features[i] = f
    root = features.get(doc.get("root"))
    need(root is not None and root["type"] != "sketch", "root must name a solid")
    return features


# ---- profiles ----
# `wrong` names one deliberate mistake; see MISTAKES. It is None in every real evaluation.

def polyline(e, at, wrong):
    """Vertices of a line or arc from its first to its second end, or of a whole circle."""
    if e["type"] == "line":
        return [at[e["a"]], at[e["b"]]]
    cx, cy = at[e["center"]]
    n = e["segments"]
    if e["type"] == "circle":
        first, sweep, r = (180 / n if wrong == "circle starts half a step late" else 0), 360, e["r"]
        return [(cx + r * math.cos(math.radians(first + sweep * k / n)),
                 cy + r * math.sin(math.radians(first + sweep * k / n))) for k in range(n)]
    s, t = at[e["start"]], at[e["end"]]
    r = math.dist((cx, cy), s)
    a0 = math.atan2(s[1] - cy, s[0] - cx)
    sweep = (math.atan2(t[1] - cy, t[0] - cx) - a0) % math.tau
    if wrong == "arcs run clockwise" or wrong == "arcs take the short way" and sweep > math.pi:
        sweep -= math.tau
    if wrong == "arcs are chords":
        n = 1
    return [s] + [(cx + r * math.cos(a0 + sweep * k / n), cy + r * math.sin(a0 + sweep * k / n))
                  for k in range(1, n)] + [t]


def point_gap(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy)
    t = min(1, max(0, t))
    return math.dist(p, (a[0] + t * dx, a[1] + t * dy))


def turn(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def edge_gap(a, b, c, d):
    if turn(a, b, c) * turn(a, b, d) < 0 and turn(c, d, a) * turn(c, d, b) < 0:
        return 0.0
    return min(point_gap(a, c, d), point_gap(b, c, d), point_gap(c, a, b), point_gap(d, a, b))


def signed_area(loop):
    return sum(a[0] * b[1] - a[1] * b[0] for a, b in zip(loop, loop[1:] + loop[:1])) / 2


def contains(loop, p):
    odd = False
    for a, b in zip(loop, loop[1:] + loop[:1]):
        if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < a[0] + (p[1] - a[1]) * (b[0] - a[0]) / (b[1] - a[1]):
            odd = not odd
    return odd


def profile(sketch, wrong=None):
    """Loops of (x, y): solid ones counter-clockwise, holes clockwise."""
    def bad(message):
        raise CadError("E_PROFILE", f"{sketch['id']}: {message}")

    entities = sketch["entities"]
    at = {e["id"]: (e["x"], e["y"]) for e in entities if e["type"] == "point"}
    live = [e for e in entities if wrong == "construction is drawn" or not e.get("construction")]
    chain = [e for e in live if ends(e)]

    # Join end points: same id, or close enough, including through a third point.
    used = {e[key] for e in chain for key in ends(e)}
    order = [e["id"] for e in entities if e["id"] in used]
    node = {i: i for i in order}
    if wrong != "only shared ids join":
        for i in order:
            for j in order:
                if node[i] != node[j] and math.dist(at[i], at[j]) <= JOIN:
                    keep, drop = sorted((node[i], node[j]), key=order.index)
                    node = {k: keep if v == drop else v for k, v in node.items()}
    where = {**at, **{i: at[node[i]] for i in order}}
    meets = {}
    for e in chain:
        a, b = (node[e[key]] for key in ends(e))
        if a == b:
            bad(f"{e['id']} starts and ends at the same point")
        meets.setdefault(a, []).append(e)
        meets.setdefault(b, []).append(e)
    for i, es in meets.items():
        if len(es) != 2:
            bad(f"{len(es)} curves meet at {i}, expected 2")

    loops = [polyline(e, where, wrong) for e in live if e["type"] == "circle"]
    left = list(chain)
    while left:
        first = e = left[0]
        start = here = node[e[ends(e)[0]]]
        loop = []
        while True:
            left.remove(e)
            a, b = (node[e[key]] for key in ends(e))
            path = polyline(e, where, wrong)
            if here != a:
                path.reverse()
            loop += path[:-1]
            here = b if here == a else a
            if here == start:
                break
            e = next(x for x in meets[here] if x is not e)
        if len(loop) < 3:
            bad(f"the loop through {first['id']} has no area")
        loops.append(loop)
    if not loops:
        bad("there is no closed loop")

    if wrong != "contact is allowed":
        edges = [(li, k, len(loop), loop[k], loop[(k + 1) % len(loop)])
                 for li, loop in enumerate(loops) for k in range(len(loop))]
        for i, (li, k, n, a, b) in enumerate(edges):
            if math.dist(a, b) <= JOIN:
                bad("a segment is too short")
            for lj, m, _, c, d in edges[i + 1:]:
                if li == lj and m == k + 1:  # b is c
                    gap = min(point_gap(d, a, b), point_gap(a, c, d))
                elif li == lj and k == 0 and m == n - 1:  # d is a
                    gap = min(point_gap(c, a, b), point_gap(b, c, d))
                else:
                    gap = edge_gap(a, b, c, d)
                if gap <= JOIN:
                    bad(f"the outline crosses or touches itself near {a}")

    out = []
    for loop in loops:
        depth = sum(contains(other, loop[0]) for other in loops if other is not loop)
        hole = depth % 2 == 1
        if wrong == "holes are ignored" and hole:
            continue
        if wrong == "islands are ignored" and depth > 1:
            continue
        out.append(loop[::-1] if (signed_area(loop) < 0) != hole else loop)
    return out


# ---- solids: a tree of prisms ----
# ("prism", axis, loops, low, high): `loops` in the two other world axes in x, y, z order, solid ones
# counter-clockwise in that order.

def to_world(axis, p, w):
    return {0: (w, p[0], p[1]), 1: (p[0], w, p[1]), 2: (p[0], p[1], w)}[axis]


def pad(f, sketch, wrong):
    loops = profile(sketch, wrong)
    h, h2 = f["h"], 0 if wrong == "h2 is ignored" else f.get("h2", 0)
    d = 0 if wrong == "offset is ignored" else sketch.get("offset", 0)
    low, high = d - h2, d + h
    axis = {"XY": 2, "XZ": 1, "YZ": 0}[sketch["plane"]]
    if axis == 1 and wrong != "XZ faces +Y":
        low, high = -high, -low  # the normal is -Y
    if axis == 0 and wrong == "YZ is mirrored":
        loops = [[(-x, y) for x, y in loop][::-1] for loop in loops]
    return "prism", axis, loops, low, high


def faces(prism):
    """Faces as lists of loops, counter-clockwise from outside."""
    _, axis, loops, low, high = prism
    flip = axis == 1  # x, z, y is left-handed
    out = [[[to_world(axis, p, low) for p in loop[::-1]] for loop in loops],
           [[to_world(axis, p, high) for p in loop] for loop in loops]]
    for loop in loops:
        for a, b in zip(loop, loop[1:] + loop[:1]):
            out.append([[to_world(axis, a, low), to_world(axis, b, low),
                         to_world(axis, b, high), to_world(axis, a, high)]])
    return [[loop[::-1] for loop in face] for face in out] if flip else out


def cross(a, b):
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


def measure_faces(fs):
    edges, volume, area = Counter(), 0.0, 0.0
    points = [p for face in fs for loop in face for p in loop]
    for face in fs:
        total = [0.0, 0.0, 0.0]
        for loop in face:
            for a, b in zip(loop, loop[1:] + loop[:1]):
                edges[a, b] += 1
                total = [t + c / 2 for t, c in zip(total, cross(a, b))]
        volume += sum(p * t for p, t in zip(face[0][0], total)) / 3
        area += math.hypot(*total)
    assert all(n == 1 and edges[b, a] == 1 for (a, b), n in list(edges.items())), "the mesh is not closed"
    return volume, area, [[f(p[i] for p in points) for i in range(3)] for f in (min, max)]


def turned(p, f):
    x, y, z = p
    a, b, c = (math.radians(v) for v in f.get("rotate", [0, 0, 0]))
    y, z = y * math.cos(a) - z * math.sin(a), y * math.sin(a) + z * math.cos(a)
    x, z = x * math.cos(b) + z * math.sin(b), z * math.cos(b) - x * math.sin(b)
    x, y = x * math.cos(c) - y * math.sin(c), x * math.sin(c) + y * math.cos(c)
    return tuple(v + t for v, t in zip((x, y, z), f.get("translate", [0, 0, 0])))


def along(prism, axis):
    """The same solid as a prism along `axis`; possible for a cuboid only."""
    if prism[1] == axis:
        return prism
    loop, = prism[2]
    assert len(loop) == 4 and len({p[0] for p in loop}) == len({p[1] for p in loop}) == 2, "not a cuboid"
    _, _, (lo, hi) = measure_faces(faces(prism))
    i, j = (k for k in range(3) if k != axis)
    return "prism", axis, [[(lo[i], lo[j]), (hi[i], lo[j]), (hi[i], hi[j]), (lo[i], hi[j])]], lo[axis], hi[axis]


def leaves(tree):
    return [tree] if tree[0] == "prism" else [x for t in tree[1] for x in leaves(t)]


def inside(tree, p, w):
    if tree[0] == "prism":
        return tree[3] < w < tree[4] and sum(contains(loop, p) for loop in tree[2]) % 2 == 1
    got = [inside(t, p, w) for t in tree[1]]
    return {"union": any(got), "intersect": all(got), "subtract": got[0] and not any(got[1:])}[tree[0]]


def region(edges, test):
    """Area, boundary length and bounds of the plane region where `test(p)` holds. `edges` include its boundary."""
    cuts = {p[0] for e in edges for p in e}
    splits = {e: {0.0, 1.0} for e in edges}
    for i, (a, b) in enumerate(edges):
        for c, d in edges[i + 1:]:
            s1, s2, t1, t2 = turn(a, b, c), turn(a, b, d), turn(c, d, a), turn(c, d, b)
            if s1 * s2 < 0 and t1 * t2 < 0:
                t = t1 / (t1 - t2)
                splits[a, b].add(t)
                splits[c, d].add(s1 / (s1 - s2))
                cuts.add(a[0] + t * (b[0] - a[0]))
    area, length, points = 0.0, 0.0, []
    xs = sorted(cuts)
    for x0, x1 in zip(xs, xs[1:]):
        x = (x0 + x1) / 2
        ys = sorted(a[1] + (x - a[0]) * (b[1] - a[1]) / (b[0] - a[0])
                    for a, b in edges if min(a[0], b[0]) < x < max(a[0], b[0]))
        area += sum((x1 - x0) * (v - u) for u, v in zip(ys, ys[1:]) if v - u > 1e-9 and test((x, (u + v) / 2)))
    for (a, b), ts in splits.items():
        ts = sorted(ts)
        size = math.dist(a, b)
        nx, ny = (a[1] - b[1]) / size * 1e-5, (b[0] - a[0]) / size * 1e-5
        for t0, t1 in zip(ts, ts[1:]):
            x, y = (a[k] + (t0 + t1) / 2 * (b[k] - a[k]) for k in (0, 1))
            if test((x + nx, y + ny)) != test((x - nx, y - ny)):
                length += (t1 - t0) * size
                points += [tuple(a[k] + t * (b[k] - a[k]) for k in (0, 1)) for t in (t0, t1)]
    return area, length, points


def measure_tree(tree):
    """Exact measures of a boolean of prisms along one axis, slab by slab."""
    axis = next((p[1] for p in leaves(tree) if len(p[2]) != 1 or len(p[2][0]) != 4), leaves(tree)[0][1])

    def aligned(t):
        return along(t, axis) if t[0] == "prism" else (t[0], [aligned(x) for x in t[1]])
    tree = aligned(tree)
    prisms = leaves(tree)
    edges = list({(a, b) for p in prisms for loop in p[2] for a, b in zip(loop, loop[1:] + loop[:1])})
    levels = sorted({w for p in prisms for w in p[3:]})
    slabs = list(zip(levels, levels[1:]))
    volume = area = 0.0
    points = []
    for low, high in slabs:
        a, length, outline = region(edges, lambda p: inside(tree, p, (low + high) / 2))
        volume += a * (high - low)
        area += length * (high - low)
        points += [to_world(axis, p, w) for p in outline for w in (low, high)]
    for (w0, w1), (w2, w3) in zip([(levels[0] - 2, levels[0])] + slabs, slabs + [(levels[-1], levels[-1] + 2)]):
        area += region(edges, lambda p: inside(tree, p, (w0 + w1) / 2) != inside(tree, p, (w2 + w3) / 2))[0]
    if volume <= 1e-9:
        return 0.0, 0.0, None
    return volume, area, [[f(p[i] for p in points) for i in range(3)] for f in (min, max)]


def evaluate(doc, wrong=None):
    """(volume, surface area, bounds), or CadError."""
    features = validate(doc)
    wanted, todo = set(), [doc["root"]]
    while todo:
        i = todo.pop()
        if i not in wanted:
            wanted.add(i)
            todo += [r for r in refs_of(features[i])] if features[i]["type"] not in ("box", "sketch") else []
    solids = {}
    for i, f in features.items():
        if i not in wanted or f["type"] == "sketch":
            continue
        if f["type"] == "pad":
            solids[i] = pad(f, features[f["sketch"]], wrong)
        elif f["type"] == "box":
            x, y = f["x"] / 2, f["y"] / 2
            solids[i] = "prism", 2, [[(-x, -y), (x, -y), (x, y), (-x, y)]], 0, f["z"]
        elif f["type"] == "transform":
            solid = solids[f["input"]]
            if i == doc["root"] and solid[0] == "prism":
                return measure_faces([[[turned(p, f) for p in loop] for loop in face] for face in faces(solid)])
            raise AssertionError("this checker transforms a single prism at the root only")
        else:
            solids[i] = f["type"], [solids[r] for r in f["inputs"]]
    solid = solids[doc["root"]]
    result = measure_tree(solid)
    need(result[2] is not None, "nothing is left", "E_EMPTY_RESULT")
    if solid[0] == "prism":  # two methods must agree
        other = measure_faces(faces(solid))
        assert problem_with(result, other, 1e-9) is None, f"{result} against {other}"
        return other
    return result


def problem_with(got, want, tolerance):
    size = math.dist(*want[2])
    for name, a, b in zip(("volume", "area"), got, want):
        if abs(a - b) > tolerance * b:
            return f"{name} {a}, expected {b}"
    if any(abs(a - b) > tolerance * size for p, q in zip(got[2], want[2]) for a, b in zip(p, q)):
        return f"bounds {got[2]}, expected {want[2]}"
    return None


# ---- constraints: numbers that carry their derivatives ----

class Num:
    __slots__ = ("v", "g")

    def __init__(self, v, g=None):
        self.v, self.g = v, g or {}

    def mix(self, v, by_self, other=None, by_other=0.0):
        g = {k: d * by_self for k, d in self.g.items()}
        for k, d in (other.g if other else {}).items():
            g[k] = g.get(k, 0.0) + d * by_other
        return Num(v, g)

    def __add__(self, o):
        return self.mix(self.v + o.v, 1, o, 1) if isinstance(o, Num) else self.mix(self.v + o, 1)

    def __sub__(self, o):
        return self.mix(self.v - o.v, 1, o, -1) if isinstance(o, Num) else self.mix(self.v - o, 1)

    def __mul__(self, o):
        return self.mix(self.v * o.v, o.v, o, self.v) if isinstance(o, Num) else self.mix(self.v * o, o)

    def __truediv__(self, o):
        return self.mix(self.v / o.v, 1 / o.v, o, -self.v / o.v ** 2)


def root(n):
    v = math.sqrt(n.v)
    return n.mix(v, 0.5 / max(v, 1e-150))


def dot(p, q):
    return p[0] * q[0] + p[1] * q[1]


def det(p, q):
    return p[0] * q[1] - p[1] * q[0]


def size_of(p):
    return root(dot(p, p))


def minus(p, q):
    return p[0] - q[0], p[1] - q[1]


def half_way(p, q):
    return (p[0] + q[0]) * 0.5, (p[1] + q[1]) * 0.5


class System:
    """The equations of one sketch. Sides are taken from the coordinates it is made with, and then kept."""

    def __init__(self, sketch):
        self.by = {e["id"]: e for e in sketch["entities"]}
        self.names = [(e["id"], k) for e in sketch["entities"]
                      for k in {"point": ("x", "y"), "circle": ("r",)}.get(e["type"], ())]
        self.start = [float(self.by[i][k]) for i, k in self.names]
        self.constraints = [k for k in sketch.get("constraints", []) if k.get("driving", True)]
        assert all(k["type"] in FORMS for k in self.constraints), "a sketch with an unknown constraint is not solved"
        self.sides = None
        self.sides = self.equations(self.start)[1]

    def equations(self, q):
        """([(constraint id, or None for an arc's own equation, residual)], sides)"""
        x = {name: Num(v, {i: 1.0}) for i, (name, v) in enumerate(zip(self.names, q))}
        by, rows, sides = self.by, [], {}

        def p(i):
            return x[i, "x"], x[i, "y"]

        def line(i):
            a, b = p(by[i]["a"]), p(by[i]["b"])
            return a, minus(b, a)

        def center(i):
            return p(by[i]["center"])

        def radius(i):
            return x[i, "r"] if by[i]["type"] == "circle" else size_of(minus(p(by[i]["start"]), center(i)))

        def left_of(i, point):
            a, d = line(i)
            return det(d, minus(point, a)) / size_of(d)

        for e in by.values():
            if e["type"] == "arc":
                rows.append((None, size_of(minus(p(e["end"]), center(e["id"]))) - radius(e["id"])))

        for k in self.constraints:
            i, kind, refs, v = k["id"], k["type"], k["refs"], k.get("value")
            types = [by[r]["type"] for r in refs]

            def side(options):
                """The first option, or the one kept from the start."""
                sides[i] = self.sides[i] if self.sides else min(
                    range(len(options)), key=lambda n: (abs(options[n].v), n))
                return options[sides[i]]

            if kind == "coincident":
                a, b = map(p, refs)
                r = minus(b, a)
            elif kind == "point_on":
                r = [left_of(refs[1], p(refs[0])) if types[1] == "line"
                     else size_of(minus(p(refs[0]), center(refs[1]))) - radius(refs[1])]
            elif kind in ("horizontal", "vertical"):
                d = line(refs[0])[1] if len(refs) == 1 else minus(p(refs[1]), p(refs[0]))
                r = [d[kind == "horizontal"]]
            elif kind in ("parallel", "perpendicular"):
                a, b = (line(j)[1] for j in refs)
                r = [(det if kind == "parallel" else dot)(a, b) / (size_of(a) * size_of(b))]
            elif kind == "equal":
                a, b = (size_of(line(j)[1]) if by[j]["type"] == "line" else radius(j) for j in refs)
                r = [b - a]
            elif kind == "tangent" and len(refs) == 3:
                t = p(refs[2])
                u = minus(t, center(refs[1]))
                w = line(refs[0])[1] if types[0] == "line" else minus(t, center(refs[0]))
                r = [(dot if types[0] == "line" else det)(w, u) / (size_of(w) * size_of(u))]
            elif kind == "tangent" and types[0] == "line":
                s, size = left_of(refs[0], center(refs[1])), radius(refs[1])
                sides[i] = self.sides[i] if self.sides else (1 if s.v >= 0 else -1)
                r = [s * sides[i] - size]
            elif kind == "tangent":
                gap = size_of(minus(center(refs[1]), center(refs[0])))
                a, b = map(radius, refs)
                r = [side([gap - (a + b), gap - (a - b), gap - (b - a)])]
            elif kind == "symmetric":
                a, b = p(refs[0]), p(refs[1])
                if types[2] == "point":
                    r = minus(p(refs[2]), half_way(a, b))
                else:
                    d = line(refs[2])[1]
                    r = [left_of(refs[2], half_way(a, b)), dot(d, minus(b, a)) / size_of(d)]
            elif kind == "midpoint":
                e = by[refs[1]]
                r = minus(p(refs[0]), half_way(p(e["a"]), p(e["b"])))
            elif kind == "fix":
                at = [self.start[self.names.index((refs[0], c))] for c in "xy"]
                a = p(refs[0])
                r = [a[0] - at[0], a[1] - at[1]]
            elif kind == "distance" and types[1] == "point":
                r = [size_of(minus(p(refs[1]), p(refs[0]))) - v]
            elif kind == "distance":
                s = left_of(refs[1], p(refs[0]))
                sides[i] = self.sides[i] if self.sides else (1 if s.v >= 0 else -1)
                r = [s * sides[i] - v]
            elif kind in ("distance_x", "distance_y"):
                r = [minus(p(refs[1]), p(refs[0]))[kind == "distance_y"] - v]
            elif kind in ("radius", "diameter"):
                r = [radius(refs[0]) * (1 if kind == "radius" else 2) - v]
            elif kind == "angle":
                a, b = (line(j)[1] for j in refs)
                s, c = det(a, b), dot(a, b)
                n = s.v ** 2 + c.v ** 2
                theta = s.mix(math.atan2(s.v, c.v), c.v / n, c, -s.v / n)
                off = math.remainder(theta.v - math.radians(v), math.tau)
                r = [theta.mix(off, 1)]
            rows += [(i, one) for one in r]
        return rows, sides

    def rows(self, q):
        return self.equations(q)[0]


def solve_dense(m, b):
    """Gauss with row pivoting; m is symmetric positive definite."""
    n = len(b)
    a = [row[:] + [b[i]] for i, row in enumerate(m)]
    for i in range(n):
        k = max(range(i, n), key=lambda j: abs(a[j][i]))
        a[i], a[k] = a[k], a[i]
        for j in range(i + 1, n):
            f = a[j][i] / a[i][i]
            if f:
                for c in range(i, n + 1):
                    a[j][c] -= f * a[i][c]
    out = [0.0] * n
    for i in reversed(range(n)):
        out[i] = (a[i][n] - sum(a[i][c] * out[c] for c in range(i + 1, n))) / a[i][i]
    return out


def least_squares(system, damping=1e-3, weights=None):
    """Levenberg-Marquardt from the start coordinates. Returns the coordinates it stops at."""
    q, n = system.start[:], len(system.start)
    weights = weights or [1.0] * len(system.rows(q))

    def at(q):
        rows = [r for _, r in system.rows(q)]
        return rows, sum((w * r.v) ** 2 for w, r in zip(weights, rows))
    rows, cost = at(q)
    for _ in range(3000):
        if max((abs(r.v) for r in rows), default=0) < 1e-13:
            break
        m = [[0.0] * n for _ in range(n)]
        g = [0.0] * n
        for w, r in zip(weights, rows):
            for i, d in r.g.items():
                g[i] -= w * w * d * r.v
                for j, e in r.g.items():
                    m[i][j] += w * w * d * e
        moved = False
        while damping < 1e12:
            step = solve_dense([[v + (damping if i == j else 0) for j, v in enumerate(row)]
                                for i, row in enumerate(m)], g)
            new = [a + b for a, b in zip(q, step)]
            new_rows, new_cost = at(new)
            if new_cost < cost:
                q, rows, cost, moved = new, new_rows, new_cost, max(map(abs, step)) > 1e-14
                damping = max(damping / 10, 1e-12)
                break
            damping *= 10
        if not moved:
            break
    return q


def rank(rows, n, limit=1e-6):
    """Rank after scaling each row to length 1. The answer must not hang on the limit."""
    m = []
    for _, r in rows:
        size = math.hypot(*r.g.values())
        if size > 1e-12:
            m.append([r.g.get(i, 0.0) / size for i in range(n)])
    basis = []
    while m:
        big = max(m, key=lambda v: math.hypot(*v))
        size = math.hypot(*big)
        if size <= limit:
            assert size <= 1e-10, f"unclear rank: {size}"
            break
        assert size > 1e-3, f"unclear rank: {size}"
        m.remove(big)
        unit = [v / size for v in big]
        basis.append(unit)
        for _ in range(2):  # the second pass removes rounding
            m = [[a - s * b for a, b in zip(v, unit)]
                 for v in m for s in [sum(a * b for a, b in zip(v, unit))]]
    return basis


def dependent(system, q):
    """Constraints whose removal leaves the rank as it is."""
    rows, n = system.rows(q), len(q)
    full = len(rank(rows, n))
    return {k["id"] for k in system.constraints if len(rank([r for r in rows if r[0] != k["id"]], n)) == full}


def worst(system, q):
    return max((abs(r.v) for _, r in system.rows(q)), default=0.0)


def edited(sketch, edit):
    sketch = json.loads(json.dumps(sketch))
    if edit and "add" in edit:
        sketch["constraints"].append(edit["add"])
    elif edit:
        item, = (x for x in sketch["entities"] + sketch["constraints"] if x["id"] == edit["id"])
        item.update(edit["set"])
    return sketch


def check_solve(case):
    sketch, edit, want = case["sketch"], case["edit"], case["expected"]
    check_sketch(sketch)
    before = System(sketch)
    assert worst(before, before.start) <= SOLVED, f"the start is not solved: {worst(before, before.start)}"
    after = edited(sketch, edit)
    check_sketch(after)
    system = System(after)
    n = len(system.start)
    rng = random.Random(1)
    runs = [least_squares(system)]
    for damping in (1e-6, 1.0):  # other paths to the answer
        runs.append(least_squares(system, damping, [rng.uniform(0.5, 2) for _ in system.rows(system.start)]))

    if want["status"] == "conflicting":
        for q in runs:
            stuck = {i for i, r in system.rows(q) if abs(r.v) > 1e-4}
            assert not any(1e-6 < abs(r.v) < 1e-2 for _, r in system.rows(q)), "unclear conflict"
            assert stuck == set(want["conflicting"]), f"conflicting {sorted(map(str, stuck))}"
        return

    assert want["status"] == "solved"
    if worst(system, system.start) <= SOLVED:
        runs = [system.start]
    for q in runs:
        assert worst(system, q) <= want["residual_limit"] == SOLVED, f"not solved: {worst(system, q)}"
        basis = rank(system.rows(q), n)
        assert n - len(basis) == want["dof"], f"dof {n - len(basis)}"
        assert dependent(system, q) == set(want["redundant"]), f"redundant {dependent(system, q)}"
        told = {(i, k): v for i, c in want["coordinates"].items() for k, v in c.items()}
        for name, v in told.items():
            got = q[system.names.index(name)]
            assert abs(got - v) <= 1e-6, f"{name}: {got}, expected {v}"
        # A coordinate is determined when no free motion changes it: its unit vector is in the row space.
        fixed = {name for i, name in enumerate(system.names) if abs(sum(b[i] ** 2 for b in basis) - 1) < 1e-9}
        assert set(told) == (set(system.names) if want["unchanged"] else fixed), f"determined: {sorted(fixed)}"
    if want["unchanged"]:
        assert worst(system, system.start) <= SOLVED, "the start must already be solved"
        assert all(q == system.start[system.names.index(name)] for name, q in told.items())


# ---- the run ----

# A reader with one of these mistakes must fail at least one fixture at the ordinary tolerance.
MISTAKES = ["arcs run clockwise", "arcs take the short way", "arcs are chords", "circle starts half a step late",
            "XZ faces +Y", "YZ is mirrored", "offset is ignored", "h2 is ignored", "holes are ignored",
            "islands are ignored", "construction is drawn", "only shared ids join", "contact is allowed"]


def verdict(doc, want, tolerance, wrong=None):
    try:
        got = evaluate(doc, wrong)
    except CadError as e:
        return None if want.get("error") == e.code else f"{e}, expected {want}"
    if "error" in want:
        return f"accepted, expected {want['error']}"
    return problem_with(got, (want["volume"], want["area"], want["bbox"]), tolerance)


def main():
    cases = {}
    for path in sorted((ROOT / "cad-v2").rglob("*.pcad")):
        expected = path.with_name(path.name.removesuffix(".pcad") + ".expected.json")
        cases[path.relative_to(ROOT).as_posix()] = json.loads(path.read_text()), json.loads(expected.read_text())
    solves = sorted((ROOT / "cad-v2-solve").glob("*.json"))
    assert cases and solves, "no version 2 fixtures"
    loose = {"cad-v2/unsatisfied-constraint.pcad", "cad-v2/unknown-constraint.pcad"}
    for name, (doc, want) in cases.items():
        problem = verdict(doc, want, 1e-9)
        assert problem is None, f"{name}: {problem}"
        for f in doc["features"] if "error" not in want else []:
            if f["type"] == "sketch" and name not in loose:
                s = System(f)
                assert worst(s, s.start) <= SOLVED, f"{name}: stored constraints are off by {worst(s, s.start)}"
    for path in solves:
        try:
            check_solve(json.loads(path.read_text()))
        except (AssertionError, CadError) as e:
            raise AssertionError(f"{path.name}: {e}") from e
    for wrong in MISTAKES:
        def fails(item):
            try:
                return verdict(*item, 1e-3, wrong) is not None
            except (AssertionError, ZeroDivisionError):
                return True
        assert any(map(fails, cases.values())), f"no fixture notices: {wrong}"
    bad = sum("error" in want for _, want in cases.values())
    print(f"ok: reference reader agrees with {len(cases) - bad} solids and {bad} rejections, reference solver with "
          f"{len(solves)} solver cases; {len(MISTAKES)} planted reader mistakes are all noticed")


if __name__ == "__main__":
    try:
        main()
    except AssertionError as e:
        sys.exit(f"FAILED: {e}")
