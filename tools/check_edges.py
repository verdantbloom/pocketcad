#!/usr/bin/env python3
"""Reference reader for rounded and bevelled edges, and for sketch corners, written from SPEC.md.

It reads fixtures/cad-v2-rims and fixtures/cad-v2-corners from disk and must reach every expected result by
itself. It uses the sketch reader and solver of check_sketches.py and shares no code with edge_fixtures.py, which
writes the results from closed-form maths. Standard library only.

  check_edges.py    check these fixtures; make_fixtures.py --check runs this too
"""
import json
import math
import sys

import check_sketches as base
from check_sketches import JOIN, ROOT, SOLVED, CadError, need, number

INPUTS = ("box", "cylinder", "extrude", "pad")
RIMS = ("round", "bevel")
OPPOSITE = {"top": ("mouth",), "bottom": ("foot",), "mouth": ("top", "foot"), "foot": ("bottom", "mouth")}


# ---- validation: nothing here depends on whether the sizes fit ----

def names(f, key):
    if key not in f:
        return None
    v = f[key]
    need(isinstance(v, list) and v and all(isinstance(x, str) for x in v), f"{f['id']}: {key} must list names")
    need(len(set(v)) == len(v), f"{f['id']}: {key} repeats a name")
    return v


def chain(features, f):
    """The prism, and the rounds and bevels on it up to `f`, in order."""
    rims = []
    while f["type"] in RIMS:
        rims.insert(0, f)
        f = features[f["input"]]
    return f, rims


def positive(f, key, default=None):
    need(number(f, key, default) > 0, f"{f['id']}: {key} must be positive")


def validate(doc):
    need(doc.get("format") == "pocketcad", "wrong format")
    need(doc.get("version") in (1, 2), "unsupported version")
    requires = base.listed(doc, "requires") if doc["version"] == 2 else []
    for name in requires:
        need(name in ("sketch", "rims"), f"this file needs {name}", "E_UNSUPPORTED")
    features = {}
    for f in base.listed(doc, "features"):
        i, kind = base.check_id(f, features), f.get("type")
        if kind in RIMS:
            need("rims" in requires, f"{i}: requires does not list rims")
            source = features.get(f.get("input"))
            need(source is not None and source["type"] in INPUTS + RIMS, f"{i}: input must be an earlier prism")
            prism, before = chain(features, source)
            at = f.get("at")
            need(at in OPPOSITE, f"{i}: unknown place")
            need(prism["type"] == "pad" or at in ("top", "bottom"), f"{i}: only a pad has a mouth or a foot")
            need(all(b["at"] not in OPPOSITE[at] for b in before), f"{i}: {at} does not go with an earlier place")
            if kind == "round":
                positive(f, "r")
                base.segments(f, 1)
            else:
                positive(f, "d")
                positive(f, "d2", f["d"])
            loops, sides = names(f, "loops"), names(f, "sides")
            need(loops is None or sides is None, f"{i}: loops and sides do not go together")
            need(loops is None or prism["type"] == "pad", f"{i}: only a pad has loops to name")
        elif kind in ("sketch", "pad"):
            need("sketch" in requires, f"{i}: requires does not list sketch")
            if kind == "sketch":
                base.check_sketch(f)
            else:
                need(features.get(f.get("sketch"), {}).get("type") == "sketch", f"{i}: sketch must be an earlier sketch")
                need(number(f, "h") >= 0 and number(f, "h2", 0) >= 0 and f["h"] + f.get("h2", 0) > 0, f"{i}: heights")
        elif kind in ("transform", "union", "subtract", "intersect"):
            refs = [f.get("input")] if kind == "transform" else f.get("inputs")
            need(refs and all(r in features and features[r]["type"] != "sketch" for r in refs), f"{i}: bad input")
        else:
            need(kind in ("box", "cylinder", "sphere", "extrude"), f"{i}: unknown type {kind}")
        features[i] = f
    need(features.get(doc.get("root"), {"type": "sketch"})["type"] != "sketch", "root must name a solid")
    return features


# ---- a prism as loops with named edges ----
# A loop is a list of (point, name of the edge that starts there). Solid lies to the left of every edge.

def outline(prism, features):
    """(loops, low, high, sketch or None); heights count from the sketch plane."""
    kind = prism["type"]
    if kind == "pad":
        sketch = features[prism["sketch"]]
        return named_profile(sketch), -prism.get("h2", 0), prism["h"], sketch
    if kind == "box":
        x, y = prism["x"] / 2, prism["y"] / 2
        return [[((-x, -y), "y-"), ((x, -y), "x+"), ((x, y), "y+"), ((-x, y), "x-")]], 0, prism["z"], None
    if kind == "cylinder":
        n, r = prism["segments"], prism["r"]
        return [[((r * math.cos(math.tau * k / n), r * math.sin(math.tau * k / n)), "side") for k in range(n)]
                ], 0, prism["h"], None
    points = [tuple(p) for p in prism["points"]]
    loop = [(p, str(k)) for k, p in enumerate(points)]
    if base.signed_area(points) < 0:  # walk backwards; the edge that starts at point k is now edge k - 1
        n = len(points)
        loop = [(points[k], str((k - 1) % n)) for k in reversed(range(n))]
    return [loop], 0, prism["h"], None


def named_profile(sketch):
    """The profile, with the curve each edge comes from: the one whose steps include that edge."""
    at = {e["id"]: (e["x"], e["y"]) for e in sketch["entities"] if e["type"] == "point"}
    steps = []
    for e in sketch["entities"]:
        if e["type"] != "point" and not e.get("construction"):
            path = base.polyline(e, at, None)
            steps += [(a, b, e["id"]) for a, b in zip(path, path[1:] + path[:1] if e["type"] == "circle" else path[1:])]

    def source(a, b):
        near = 3 * JOIN  # joined ends may have moved
        found = {i for p, q, i in steps for c, d in ((p, q), (q, p)) if math.dist(a, c) < near and math.dist(b, d) < near}
        assert len(found) == 1, f"edge {a} {b} comes from {found}"
        return found.pop()
    return [[(a, source(a, b)) for a, b in zip(loop, loop[1:] + loop[:1])] for loop in base.profile(sketch)]


# ---- rims ----
# `wrong` names one deliberate mistake; see MISTAKES.

def section(loop, inset):
    """The loop with edge k moved left by inset[k]: each corner is where the two moved lines meet."""
    n = len(loop)
    lines = []
    for k in range(n):
        (x0, y0), (x1, y1) = loop[k], loop[(k + 1) % n]
        size = math.hypot(x1 - x0, y1 - y0)
        dx, dy = (x1 - x0) / size, (y1 - y0) / size
        lines.append((dx, dy, dx * y0 - dy * x0 + inset[k]))  # points with dx*y - dy*x = c
    out = []
    for k, p in enumerate(loop):
        (ax, ay, a), (bx, by, b) = lines[k - 1], lines[k]
        sine = ax * by - ay * bx
        if inset[k - 1] == inset[k]:
            # The same move for both edges; this form also works where they are in line.
            t = inset[k] / (1 + ax * bx + ay * by)
            out.append((p[0] - t * (ay + by), p[1] + t * (ax + bx)))
        else:
            need(abs(sine) > JOIN, "a selected edge runs straight on into one that is not selected", "E_RIM")
            out.append(((a * bx - b * ax) / sine, (a * by - b * ay) / sine))
    return out


def around(loops):
    return [{j for j, other in enumerate(loops) if j != i and base.contains(other, loop[0])}
            for i, loop in enumerate(loops)]


def check_section(old, new, wrong):
    """The widest section must still be the same outline, only with moved edges."""
    def bad(message):
        raise CadError("E_RIM", message)
    edges = []
    for i, (was, now) in enumerate(zip(old, new)):
        n = len(was)
        for k in range(n):
            a, b, c, d = was[k], was[(k + 1) % n], now[k], now[(k + 1) % n]
            along = ((b[0] - a[0]) * (d[0] - c[0]) + (b[1] - a[1]) * (d[1] - c[1])) / math.dist(a, b)
            if along <= JOIN:
                bad(f"nothing is left of the edge at {a}")
            edges.append((i, k, n, c, d))
    for x, (i, k, n, a, b) in enumerate(edges):
        for j, m, _, c, d in edges[x + 1:]:
            if i == j and m == k + 1:
                gap = min(base.point_gap(d, a, b), base.point_gap(a, c, d))
            elif i == j and k == 0 and m == n - 1:
                gap = min(base.point_gap(c, a, b), base.point_gap(b, c, d))
            else:
                gap = base.edge_gap(a, b, c, d)
            if gap <= JOIN and wrong != "contact is allowed":
                bad(f"the moved outline touches itself near {a}")
    if around(old) != around(new) and wrong != "nesting is not looked at":
        bad("one outline has moved past another")


def curve(f, wrong):
    """(inset, distance from the end), from the wall to the end."""
    if f["type"] == "bevel":
        d, d2 = f["d"], f.get("d2", f["d"])
        return [(0.0, d), (d2, 0.0)] if wrong == "d and d2 change places" else [(0.0, d2), (d, 0.0)]
    r, n = f["r"], int(f["segments"])
    if wrong == "a round is a bevel":
        n = 1
    quarter = [math.pi / 2 * k / n for k in range(n + 1)]
    if wrong == "a round is hollow":
        return [(r * math.sin(t), r * math.cos(t)) for t in quarter]
    return [(r - r * math.cos(t), r - r * math.sin(t)) for t in quarter]


def rimmed(f, features, wrong=None):
    """The solid of a prism, round or bevel: (sketch or None, [(height, loops)]) from the bottom to the top."""
    prism, rims = chain(features, f)
    loops, low, high, sketch = outline(prism, features)
    plain = [[p for p, _ in loop] for loop in loops]
    if wrong == "extrude edges are counted after turning" and prism["type"] == "extrude":
        loops = [[(p, str(k)) for k, (p, _) in enumerate(loop)] for loop in loops]
    if wrong == "holes keep their size":
        for i, rings in enumerate(around(plain)):
            if len(rings) % 2:
                loops[i] = [(p, "") for p, _ in loops[i]]

    # First the names, for all rims, then the sizes.
    chosen = []
    for rim in rims:
        sides, wanted = rim.get("sides"), rim.get("loops")
        known = {name for loop in loops for _, name in loop}
        for name in sides or wanted or []:
            need(name in known or wrong == "holes keep their size",
                 f"{rim['id']}: {name} is no edge of the outline", "E_BROKEN_REF")
        if wrong == "a loop is only the named edge":
            sides, wanted = sides or wanted, None
        chosen.append([[name != "" and (name in sides if sides else not wanted or any(m in wanted for _, m in loop))
                        for _, name in loop] for loop in loops])

    # insets[place]: for each rim there, its curve and the edges it moves
    ends = {"top": [], "bottom": []}
    for rim, edges in zip(rims, chosen):
        at = rim["at"]
        if wrong == "top and bottom change places":
            at = {"top": "bottom", "bottom": "top"}.get(at, at)
        end = {"mouth": "top", "foot": "bottom"}.get(at, at)
        for _, _, others in ends[end]:
            for a, b in zip(edges, others):
                need(not (any(a) and any(b)), f"{rim['id']}: this outline already has a rim here", "E_RIM")
        steps = curve(rim, wrong)
        if at in ("mouth", "foot") and wrong != "a mouth gets narrower":
            steps = [(-x, y) for x, y in steps]
        ends[end].append((at, steps, edges))

    def levels(end, limit, up):
        """[(height, {rim: inset})] of one end. `up` is +1 at the top."""
        place = [at for at, _, _ in ends[end]]
        start = 0 if place and place[0] in ("mouth", "foot") else limit
        if wrong == "a mouth starts at the end of the pad":
            start = limit
        heights = {start - up * y for _, steps, _ in ends[end] for _, y in steps} | {limit}

        def inset(steps, w):
            away = up * (start - w)  # distance from the end or the plane, towards the middle
            if away <= 0:
                return steps[-1][0]
            for (x0, y0), (x1, y1) in zip(steps, steps[1:]):
                if y1 <= away <= y0:
                    return x0 + (x1 - x0) * (y0 - away) / (y0 - y1)
            return 0.0
        out = []
        for w in sorted(heights):
            moved = []
            for i, loop in enumerate(plain):
                each = [0.0] * len(loop)
                for _, steps, edges in ends[end]:
                    x = inset(steps, w)
                    each = [x if yes else v for v, yes in zip(each, edges[i])]
                moved.append(each)
            out.append((w, moved))
        return out
    below, above = levels("bottom", low, -1), levels("top", high, 1)
    if wrong != "rims may overlap":
        need(above[0][0] - below[-1][0] > JOIN, f"{f['id']}: no straight wall is left", "E_RIM")
    for moved in (below[0][1], above[-1][1]):
        if any(map(any, moved)):
            check_section(plain, [section(p, m) for p, m in zip(plain, moved)], wrong)
    return sketch, [(w, [section(p, m) for p, m in zip(plain, moved)]) for w, moved in below + above]


# ---- measuring ----

def placed(sketch, p, w, wrong=None):
    x, y = p
    if sketch is None:
        return x, y, w
    w += sketch.get("offset", 0)
    if wrong == "XZ faces +Y" and sketch["plane"] == "XZ":
        return x, w, y
    return {"XY": (x, y, w), "XZ": (x, -w, y), "YZ": (w, x, y)}[sketch["plane"]]


def surface(solid, wrong=None):
    """Faces counter-clockwise from outside. Between two sections every edge makes one flat four-sided face."""
    sketch, levels = solid
    at = [[[placed(sketch, p, w, wrong) for p in loop] for loop in loops] for w, loops in levels]
    faces = [[loop[::-1] for loop in at[0]], at[-1]]
    for lower, upper in zip(at, at[1:]):
        for a, b in zip(lower, upper):
            n = len(a)
            for k in range(n):
                quad = [a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]]
                u, v, t = ([q - p for p, q in zip(quad[0], corner)] for corner in quad[1:])
                normal = base.cross(u, v)
                assert abs(sum(map(lambda p, q: p * q, normal, t))) <= 1e-9 * max(1, math.hypot(*normal)), "not flat"
                faces.append([quad])
    return faces


def between(levels, i, t):
    """Edges, with their slope factor, of the section a part t of the way from level i to the next."""
    (w0, below), (w1, above) = levels[i], levels[i + 1]
    out = []
    for a, b in zip(below, above):
        n = len(a)
        mix = [tuple(p + t * (q - p) for p, q in zip(*pair)) for pair in zip(a, b)]
        for k in range(n):
            (px, py), (qx, qy) = a[k], a[(k + 1) % n]
            size = math.dist(a[k], a[(k + 1) % n])
            move = ((qx - px) * (b[k][1] - py) - (qy - py) * (b[k][0] - px)) / size
            out.append((mix[k], mix[(k + 1) % n], math.hypot(1, move / (w1 - w0))))
    return out


def measure_tree(op, solids):
    """Exact measures of one boolean of solids along the same sketch normal, slab by slab between all levels.

    Within a slab all edges move evenly. As long as no two solids start or stop crossing inside a slab, areas are
    quadratic and lengths linear in the height, so Simpson's rule is exact.
    """
    frame = solids[0][0]
    stacks = []
    for sketch, levels in solids:
        assert sketch["plane"] == frame["plane"] == "XY"
        stacks.append([(w + sketch.get("offset", 0), loops) for w, loops in levels])
    heights = sorted({w for s in stacks for w, _ in s})
    heights = [w for k, w in enumerate(heights) if k == 0 or w - heights[k - 1] > 1e-9]

    def cut(w0, w1, w):
        """The section at w, belonging to the slab from w0 to w1: edges, and a test for points of the solid."""
        parts = []
        for s in stacks:
            i = next((i for i in range(len(s) - 1) if s[i][0] <= (w0 + w1) / 2 <= s[i + 1][0]), None)
            parts.append([] if i is None else between(s, i, (w - s[i][0]) / (s[i + 1][0] - s[i][0])))

        def test(p):
            got = [sum((a[1] > p[1]) != (b[1] > p[1]) and p[0] < a[0] + (p[1] - a[1]) * (b[0] - a[0]) / (b[1] - a[1])
                       for a, b, _ in edges) % 2 == 1 for edges in parts]
            return any(got) if op == "union" else got[0] and not any(got[1:])
        return [e for edges in parts for e in edges], test

    def flat(edges, test):
        return base.region(list({(a, b) for a, b, _ in edges}), test)

    volume = area = 0.0
    points = []
    slabs = list(zip(heights, heights[1:]))
    for w0, w1 in slabs:
        for w, weight in ((w0, 1 / 6), ((w0 + w1) / 2, 4 / 6), (w1, 1 / 6)):
            edges, test = cut(w0, w1, w)
            size, _, corners = flat(edges, test)
            volume += (w1 - w0) * weight * size
            points += [(x, y, w) for x, y in corners]
            for a, b, slope in edges:
                nx, ny = (a[1] - b[1]) / math.dist(a, b) * 1e-5, (b[0] - a[0]) / math.dist(a, b) * 1e-5
                x, y = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
                assert not any(base.turn(a, b, c) * base.turn(a, b, d) < 0 and base.turn(c, d, a) * base.turn(c, d, b) < 0
                               for c, d, _ in edges), "this checker wants outlines that do not cross"
                if test((x + nx, y + ny)) != test((x - nx, y - ny)):
                    area += (w1 - w0) * weight * math.dist(a, b) * slope
    for k, w in enumerate(heights):
        under = cut(*slabs[k - 1], w) if k else ([], lambda p: False)
        over = cut(*slabs[k], w) if k < len(slabs) else ([], lambda p: False)
        area += flat(under[0] + over[0], lambda p: under[1](p) != over[1](p))[0]
    return volume, area, [[f(p[i] for p in points) for i in range(3)] for f in (min, max)]


def evaluate(doc, wrong=None):
    features = validate(doc)
    root = features[doc["root"]]
    if root["type"] in ("union", "subtract"):
        return measure_tree(root["type"], [rimmed(features[i], features, wrong) for i in root["inputs"]])
    solid = rimmed(features[root["input"]] if root["type"] == "transform" else root, features, wrong)
    faces = surface(solid, wrong)
    if root["type"] == "transform":
        faces = [[[base.turned(p, root) for p in loop] for loop in face] for face in faces]
    got = base.measure_faces(faces)
    if solid[0] is not None and solid[0]["plane"] == "XY" and root["type"] != "transform":  # two methods must agree
        problem = base.problem_with(measure_tree("union", [solid]), got, 1e-9)
        assert problem is None, problem
    return got


# ---- sketch corners ----

LIMIT = math.sin(math.radians(1))


def corner(sketch, operation, wrong=None):
    """The sketch after the operation, with new ids of its own, or the reason for refusing it."""
    by = {e["id"]: e for e in sketch["entities"]}
    constraints = sketch["constraints"]
    if any(k["type"] not in base.FORMS for k in constraints):
        return "locked"
    if base.worst(base.System(sketch), base.System(sketch).start) > SOLVED:
        return "unsolved"
    lines = [by[i] for i in operation["lines"]]
    if any(e["type"] != "line" or e.get("construction") for e in lines):
        return "corner"
    joined = [set(k["refs"]) for k in constraints if k["type"] == "coincident" and k.get("driving", True)]
    pairs = [(p, q) for p in (lines[0]["a"], lines[0]["b"]) for q in (lines[1]["a"], lines[1]["b"])
             if p == q or {p, q} in joined]
    if len(pairs) != 1:
        return "corner"
    ends = pairs[0]
    meeting = [e for e in by.values() if not e.get("construction") for key in base.ends(e) if e[key] in ends]
    if len(meeting) != 2:
        return "corner"

    at = {i: (e["x"], e["y"]) for i, e in by.items() if e["type"] == "point"}
    tip = at[ends[0]]
    away, room = [], []
    for e, end in zip(lines, ends):
        far = at[e["b"] if e["a"] == end else e["a"]]
        size = math.dist(at[end], far)
        away.append(((far[0] - at[end][0]) / size, (far[1] - at[end][1]) / size))
        room.append(size)
    (ux, uy), (vx, vy) = away
    sine = ux * vy - uy * vx
    if abs(sine) < LIMIT:
        return "angle"
    if operation["type"] == "fillet":
        r = operation["r"]
        back = [r * (1 + ux * vx + uy * vy) / abs(sine)] * 2  # r / tan(half the angle)
        sizes = [r]
    else:
        sizes = back = [operation["d"], operation.get("d2", operation["d"])]
    if min(sizes) <= JOIN or min(back) <= JOIN or any(size - b <= JOIN for size, b in zip(room, back)):
        return "size"
    if any(k["type"] == "tangent" and len(k["refs"]) == 3 and k["refs"][2] in ends
           and set(k["refs"][:2]) & set(operation["lines"]) for k in constraints):
        return "tangent"

    t1, t2 = ((tip[0] + b * x, tip[1] + b * y) for b, (x, y) in zip(back, away))
    new = [{"id": i, "type": "point", "x": x, "y": y} for i, (x, y) in (("new.t1", t1), ("new.t2", t2))]
    result = []
    for e in sketch["entities"]:
        for line, end, name in zip(lines, ends, ("new.t1", "new.t2")):
            if e is line:
                e = {**e, **{key: name for key in "ab" if e[key] == end}}
        result.append(e)
    rules = [("point_on", [ends[k], lines[k]["id"]], None) for k in (0, 1)]
    if operation["type"] == "fillet":
        # The centre is square to each line at its tangent point, r away on the inner side.
        left = 1 if sine > 0 else -1
        new.append({"id": "new.c", "type": "point", "x": t1[0] - left * r * uy, "y": t1[1] + left * r * ux})
        start, end = ("new.t2", "new.t1") if left > 0 else ("new.t1", "new.t2")
        if wrong == "the arc runs the wrong way":
            start, end = end, start
        new.append({"id": "new.arc", "type": "arc", "center": "new.c", "start": start, "end": end,
                    "segments": operation["segments"]})
        rules += [("tangent", [lines[k]["id"], "new.arc", ("new.t1", "new.t2")[k]], None) for k in (0, 1)]
        rules += [("radius", ["new.arc"], r)]
    else:
        new.append({"id": "new.cut", "type": "line", "a": "new.t1", "b": "new.t2"})
        rules += [("distance", [ends[k], ("new.t1", "new.t2")[k]], back[k]) for k in (0, 1)]
    kept = []
    full = {}
    for k in constraints:
        if k["type"] in ("equal", "midpoint") and wrong != "equal stays on the cut line":
            for e in lines:
                if e["id"] in k["refs"] and e["id"] not in full:
                    full[e["id"]] = "new.full." + e["id"]
                    new.append({"id": full[e["id"]], "type": "line", "a": e["a"], "b": e["b"], "construction": True})
            k = {**k, "refs": [full.get(i, i) for i in k["refs"]]}
        kept.append(k)
    kept += [{"id": f"new.k{n}", "type": kind, "refs": refs, **({} if v is None else {"value": v})}
             for n, (kind, refs, v) in enumerate(rules)]
    return {**sketch, "entities": result + new, "constraints": kept}


def same_sketch(got, want, old_ids):
    """Equal up to the ids of new things. New points are matched by place, everything else by what it names."""
    points = [e for e in want["entities"] if e["type"] == "point"]
    name = {}
    for e in got["entities"]:
        if e["type"] == "point":
            if e["id"] in old_ids:
                name[e["id"]] = e["id"]
            else:
                near = [p["id"] for p in points if p["id"] not in old_ids and math.dist((p["x"], p["y"]), (e["x"], e["y"])) <= 1e-9]
                assert len(near) == 1, f"no single point at {e['x']}, {e['y']}"
                name[e["id"]] = near[0]

    def content(e, keys):
        return tuple((k, tuple(name.get(i, i) for i in v) if isinstance(v, list) else name.get(v, v) if isinstance(v, str) else v)
                     for k, v in sorted(e.items()) if k in keys)
    curves = ("type", "a", "b", "center", "start", "end", "r", "segments", "construction")
    for e in got["entities"]:
        if e["type"] != "point":
            twins = [w["id"] for w in want["entities"] if w["type"] != "point" and (w["id"] == e["id"] or not {w["id"], e["id"]} & old_ids)
                     and tuple((k, v) for k, v in sorted(w.items()) if k in curves) == content(e, curves)]
            assert len(twins) == 1, f"no single match for {e}"
            name[e["id"]] = twins[0]
    assert len(got["entities"]) == len(want["entities"]) == len(set(name.values())), "different numbers of entities"

    def rule(k, own):
        refs = k["refs"] if own else [name[r] for r in k["refs"]]
        return k["id"] if k["id"] in old_ids else "", k["type"], tuple(refs), round(k.get("value", 0), 9), k.get("driving", True)
    a, b = sorted(rule(k, False) for k in got["constraints"]), sorted(rule(k, True) for k in want["constraints"])
    assert a == b, f"constraints {set(a) ^ set(b)}"


def state(sketch):
    """(largest residual, degrees of freedom, redundant)"""
    system = base.System(sketch)
    q = system.start
    return base.worst(system, q), len(q) - len(base.rank(system.rows(q), len(q))), base.dependent(system, q)


def check_corner(case, wrong=None):
    sketch, want = case["sketch"], case["expected"]
    base.check_sketch(sketch)
    got = corner(sketch, case["operation"], wrong)
    if want["status"] == "refused":
        assert got == want["reason"], f"got {got}, expected refusal: {want['reason']}"
        return
    assert not isinstance(got, str), f"refused: {got}"
    old = {x["id"] for x in sketch["entities"] + sketch["constraints"]}
    same_sketch(got, want["sketch"], old)
    after = {e["id"]: e for e in want["sketch"]["entities"]}
    assert all(after[e["id"]] == e for e in sketch["entities"] if e["type"] == "point"), "an old point moved"
    for result in (got, want["sketch"]):
        base.check_sketch(result)
        off, dof, redundant = state(result)
        assert off <= SOLVED, f"not solved: {off}"
        assert dof == want["dof"] == state(sketch)[1], f"dof {state(sketch)[1]} became {dof}"
        assert redundant == set(want["redundant"]) == state(sketch)[2], f"redundant {redundant}"
    for step in case["then"]:
        base.check_solve({"sketch": want["sketch"], **step})


# ---- the run ----

# A reader with one of these mistakes must fail at least one fixture at the ordinary tolerance.
MISTAKES = ["d and d2 change places", "a round is a bevel", "a round is hollow", "holes keep their size",
            "extrude edges are counted after turning", "a loop is only the named edge", "top and bottom change places",
            "a mouth gets narrower", "a mouth starts at the end of the pad", "XZ faces +Y", "contact is allowed",
            "nesting is not looked at", "rims may overlap"]
CORNER_MISTAKES = ["the arc runs the wrong way", "equal stays on the cut line"]


def verdict(doc, want, tolerance, wrong=None):
    try:
        got = evaluate(doc, wrong)
    except CadError as e:
        return None if want.get("error") == e.code else f"{e}, expected {want}"
    if "error" in want:
        return f"accepted, expected {want['error']}"
    return base.problem_with(got, (want["volume"], want["area"], want["bbox"]), tolerance)


def main():
    solids, corners = {}, {}
    for path in sorted((ROOT / "cad-v2-rims").rglob("*.pcad")):
        expected = path.with_name(path.name.removesuffix(".pcad") + ".expected.json")
        solids[path.relative_to(ROOT).as_posix()] = json.loads(path.read_text()), json.loads(expected.read_text())
    for path in sorted((ROOT / "cad-v2-corners").rglob("*.json")):
        corners[path.relative_to(ROOT).as_posix()] = json.loads(path.read_text())
    assert solids and corners, "no fixtures for edges"
    for name, (doc, want) in solids.items():
        problem = verdict(doc, want, 1e-9)
        assert problem is None, f"{name}: {problem}"
        if doc["version"] == 2 and "rims" in doc["requires"]:
            try:  # a reader without the capability
                base.validate(doc)
                raise AssertionError(f"{name}: an older reader accepts it")
            except CadError as e:
                assert e.code == "E_UNSUPPORTED", f"{name}: an older reader says {e}"
    for name, case in corners.items():
        try:
            check_corner(case)
        except (AssertionError, CadError) as e:
            raise AssertionError(f"{name}: {e}") from e

    def fails(check, *args):
        try:
            return check(*args) is not None
        except (AssertionError, CadError, ZeroDivisionError):
            return True
    for wrong in MISTAKES:
        assert any(fails(verdict, *item, 1e-3, wrong) for item in solids.values()), f"no fixture notices: {wrong}"
    for wrong in CORNER_MISTAKES:
        assert any(fails(check_corner, case, wrong) for case in corners.values()), f"no fixture notices: {wrong}"
    bad = sum("error" in want for _, want in solids.values())
    refused = sum(case["expected"]["status"] == "refused" for case in corners.values())
    print(f"ok: reference reader agrees with {len(solids) - bad} rounded or bevelled solids and {bad} rejections, and with "
          f"{len(corners) - refused} sketch corners and {refused} refusals; "
          f"{len(MISTAKES) + len(CORNER_MISTAKES)} planted mistakes are all noticed")


if __name__ == "__main__":
    try:
        main()
    except AssertionError as e:
        sys.exit(f"FAILED: {e}")
