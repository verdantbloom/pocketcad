"""Version 2 fixtures (sketch and pad) with results from closed-form maths. Used by make_fixtures.py.

check_sketches.py reaches the same results another way and shares no code with this file.
"""
import copy
import math


def sind(a):
    return math.sin(math.radians(a))


def cosd(a):
    return math.cos(math.radians(a))


# ---- closed-form values ----

def fan(r, n, sweep=360):
    """Area between the centre and n equal chords that span `sweep` degrees."""
    return n / 2 * r * r * sind(sweep / n)


def chords(r, n, sweep=360):
    """Length of those chords."""
    return 2 * n * r * sind(sweep / n / 2)


def solid(volume, area, bbox, derivation):
    return {"volume": volume, "area": area, "bbox": bbox, "derivation": derivation}


def prism(section, outline, height, bbox, derivation):
    """`outline` is the length of all loops, holes included."""
    return solid(section * height, 2 * section + outline * height, bbox, derivation)


# ---- building documents ----

def pt(i, x, y, **more):
    return {"id": i, "type": "point", "x": x, "y": y, **more}


def ln(i, a, b, **more):
    return {"id": i, "type": "line", "a": a, "b": b, **more}


def circ(i, center, r, n, **more):
    return {"id": i, "type": "circle", "center": center, "r": r, "segments": n, **more}


def arc(i, center, start, end, n, **more):
    return {"id": i, "type": "arc", "center": center, "start": start, "end": end, "segments": n, **more}


def con(i, kind, *refs, **more):
    return {"id": i, "type": kind, "refs": list(refs), **more}


AID = {"construction": True}


def poly(points, p="p", s="l"):
    """A closed chain of lines: p1.. and l1.., line k from point k to the next."""
    n = len(points)
    return ([pt(f"{p}{k + 1}", x, y) for k, (x, y) in enumerate(points)]
            + [ln(f"{s}{k + 1}", f"{p}{k + 1}", f"{p}{(k + 1) % n + 1}") for k in range(n)])


def rect(x0, y0, x1, y1, p="p", s="l"):
    return poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], p, s)


def disc(i, x, y, r, n, **more):
    return [pt(i + "c", x, y), circ(i, i + "c", r, n, **more)]


def sketch(entities, constraints=(), i="s", plane="XY", **more):
    return {"id": i, "type": "sketch", "plane": plane, **more, "entities": list(entities),
            "constraints": list(constraints)}


def pad(h=10, src="s", i="pad", **more):
    return {"id": i, "type": "pad", "sketch": src, "h": h, **more}


def boolean(i, op, *inputs):
    return {"id": i, "type": op, "inputs": list(inputs)}


def cad(*features, root=None, **more):
    return {"format": "pocketcad", "version": 2, "name": "fixture", "requires": ["sketch"],
            "features": list(features), "root": root or features[-1]["id"], **more}


def one(entities, h=10, constraints=(), **more):
    """One sketch and one pad of it."""
    return cad(sketch(entities, constraints, **more), pad(h))


ELL = [(0, 0), (30, 0), (30, 10), (10, 10), (10, 20), (0, 20)]  # area 400, outline 100


def slot(x, r, right, left):
    """Two half circles around (0, 0) and (x, 0) with the lines between them."""
    return [pt("c1", 0, 0), pt("c2", x, 0), pt("p1", 0, -r), pt("p2", x, -r), pt("p3", x, r), pt("p4", 0, r),
            ln("l1", "p1", "p2"), arc("a2", "c2", "p2", "p3", right), ln("l2", "p3", "p4"),
            arc("a1", "c1", "p4", "p1", left)]


def every_constraint():
    """A plate with a hole, with each constraint type and each form of its refs at least once, all satisfied."""
    entities = rect(0, 0, 40, 30) + disc("c", 20, 15, 5, 16) + [
        ln("diagonal", "p1", "p3", **AID), pt("m1", 20, 0), pt("m2", 20, 30), ln("axis", "m1", "m2", **AID),
        pt("twin", 20, 15), circ("ring", "twin", 5, 16, **AID),
        pt("t1", 0, 20), pt("t2", 40, 20), ln("above", "t1", "t2", **AID),
        pt("oc", 28, 15), circ("outer", "oc", 3, 8, **AID), pt("ic", 23, 15), circ("inner", "ic", 2, 8, **AID),
        pt("b1", 10, 0), pt("bc", 10, 4), pt("b2", 14, 4), arc("bend", "bc", "b1", "b2", 4, **AID),
        pt("sc", 18, 4), pt("s1", 18, 8), arc("swing", "sc", "s1", "b2", 4, **AID)]
    return entities, [
        con("k01", "coincident", "cc", "twin"),
        con("k02", "point_on", "cc", "diagonal"), con("k03", "point_on", "s1", "swing"),
        con("k04", "point_on", "b1", "l1"),
        con("k05", "horizontal", "l1"), con("k06", "horizontal", "p3", "p4"),
        con("k07", "vertical", "l2"), con("k08", "vertical", "p4", "p1"),
        con("k09", "parallel", "l1", "l3"), con("k10", "perpendicular", "l1", "l2"),
        con("k11", "equal", "l1", "l3"), con("k12", "equal", "c", "ring"), con("k13", "equal", "bend", "swing"),
        con("k14", "tangent", "above", "c"), con("k15", "tangent", "c", "outer"),
        con("k16", "tangent", "c", "inner"), con("k17", "tangent", "l1", "bend", "b1"),
        con("k18", "tangent", "bend", "swing", "b2"),
        con("k19", "symmetric", "p1", "p2", "axis"), con("k20", "symmetric", "p1", "p3", "cc"),
        con("k21", "midpoint", "cc", "axis"), con("k22", "fix", "p1"),
        con("k23", "distance", "p1", "p2", value=40), con("k24", "distance", "p3", "l1", value=30),
        con("k25", "distance_x", "cc", "p1", value=-20), con("k26", "distance_y", "p1", "cc", value=15),
        con("k27", "radius", "c", value=5), con("k28", "diameter", "bend", value=8),
        con("k29", "angle", "l1", "l2", value=90), con("k30", "angle", "l2", "l1", value=-90),
        con("k31", "distance", "p1", "p3", value=1, driving=False), con("k32", "distance", "p1", "p3", driving=False)]


# ---- documents that make a solid ----

def solids():
    out = {}
    box = [[0, 0, 0], [40, 20, 10]]
    plain = prism(800, 120, 10, box, "40*20 * 10")
    out["rectangle"] = one(rect(0, 0, 40, 20)), plain
    out["rectangle-mixed"] = one([ln("l1", "p1", "p2"), ln("l3", "p3", "p4"), ln("l2", "p3", "p2"),
                                  ln("l4", "p1", "p4")] + rect(0, 0, 40, 20)[:4]), {
        **plain, "derivation": "lines in any order and direction, listed before their points"}
    out["l-shape"] = one(poly(ELL), 5), prism(400, 100, 5, [[0, 0, 0], [30, 20, 5]], "(30*10 + 10*10) * 5")
    for n in (3, 5, 32):
        xs, ys = ([f(k * 360 / n) * 10 for k in range(n)] for f in (cosd, sind))
        out[f"circle-{n}"] = one(disc("c", 3, 4, 10, n)), prism(
            fan(10, n), chords(10, n), 10, [[3 + min(xs), 4 + min(ys), 0], [3 + max(xs), 4 + max(ys), 10]],
            "(n/2) r^2 sin(360/n) h, vertex 0 on the sketch x axis")
    out["slot"] = one(slot(40, 8, 5, 8)), prism(
        640 + fan(8, 5, 180) + fan(8, 8, 180), 80 + chords(8, 5, 180) + chords(8, 8, 180), 10,
        [[-8, -8, 0], [40 + 8 * cosd(18), 8, 10]], "40*16 plus fans of 5 and 8 steps over 180 degrees")

    a = [10 * f(t) for t in (45, 315) for f in (cosd, sind)]
    out["arc-270"] = one([pt("c", 0, 0), pt("s", a[0], a[1]), pt("e", a[2], a[3]), arc("a", "c", "s", "e", 9),
                          ln("l", "e", "s")]), prism(
        fan(10, 9, 270) + 50, chords(10, 9, 270) + 10 * math.sqrt(2), 10,
        [[10 * cosd(165), -10 * sind(75), 0], [10 * cosd(45), 10 * sind(75), 10]],
        "9 steps of 30 degrees plus the triangle at the centre, r^2/2")
    bite = [pt("c", 20, 20), arc("a", "c", "p5", "p6", 6)]
    outline = [(0, 0), (40, 0), (40, 20), (0, 20), (10, 20), (30, 20)]
    out["arc-bite"] = one([pt(f"p{k + 1}", x, y) for k, (x, y) in enumerate(outline)] + bite + [
        ln("l1", "p1", "p2"), ln("l2", "p2", "p3"), ln("l3", "p3", "p6"), ln("l4", "p5", "p4"),
        ln("l5", "p4", "p1")]), prism(800 - fan(10, 6, 180), 100 + chords(10, 6, 180), 10, box,
                                      "800 minus a half disc of 6 steps; the outline runs against the arc")
    out["two-arcs"] = one([pt("c", 0, 0), pt("a", 10, 0), pt("b", -10, 0), arc("top", "c", "a", "b", 4),
                           arc("under", "c", "b", "a", 3)]), prism(
        fan(10, 4, 180) + fan(10, 3, 180), chords(10, 4, 180) + chords(10, 3, 180), 10,
        [[-10, -10 * sind(60), 0], [10, 10, 10]], "half discs of 4 and 3 steps, no lines")
    out["arc-one-step"] = one([pt("c", 0, 0), pt("a", 10, 0), pt("b", 0, 10), arc("q", "c", "a", "b", 1),
                               ln("l1", "b", "c"), ln("l2", "c", "a")]), prism(
        50, 20 + 10 * math.sqrt(2), 10, [[0, 0, 0], [10, 10, 10]], "an arc of 1 segment is its chord")

    holes = (disc("h1", 10, 10, 4, 12) + disc("h2", 50, 10, 4, 12) + disc("h3", 30, 25, 6, 7)
             + rect(20, 5, 40, 12, "q", "m"))
    out["plate-with-holes"] = one(rect(0, 0, 60, 40) + holes, 6), prism(
        2400 - 2 * fan(4, 12) - fan(6, 7) - 140, 200 + 2 * chords(4, 12) + chords(6, 7) + 54, 6,
        [[0, 0, 0], [60, 40, 6]], "60*40 minus three polygons and 20*7")
    out["nested-island"] = one(disc("h2", 0, 0, 3, 8) + rect(-10, -10, 10, 10, "q", "m") + disc("h1", 0, 0, 20, 32)
                               + rect(-30, -30, 30, 30)), prism(
        3600 - fan(20, 32) + 400 - fan(3, 8), 240 + chords(20, 32) + 80 + chords(3, 8), 10,
        [[-30, -30, 0], [30, 30, 10]], "depths 0 to 3: solid, hole, solid, hole")
    out["separate-islands"] = one(rect(0, 0, 10, 10) + rect(20, 0, 25, 30, "q", "m")), prism(
        250, 110, 10, [[0, 0, 0], [25, 30, 10]], "10*10 + 5*30, one solid in two pieces")
    top = 10.2
    out["faceted-not-true-curve"] = one(rect(-20, -15, 20, 15) + disc("c", 0, top, 5, 6)), prism(
        1200 - fan(5, 6), 140 + chords(5, 6), 10, [[-20, -15, 0], [20, 15, 10]],
        "the true circle would cross the edge at y=15; its 6 chords stay inside")

    out["plane-xy"] = one(poly(ELL), 5, plane="XY"), prism(400, 100, 5, [[0, 0, 0], [30, 20, 5]], "x, y, +Z")
    out["plane-xz"] = one(poly(ELL), 5, plane="XZ"), prism(400, 100, 5, [[0, -5, 0], [30, 0, 20]], "x, z, -Y")
    out["plane-yz"] = one(poly(ELL), 5, plane="YZ"), prism(400, 100, 5, [[0, 0, 0], [5, 30, 20]], "y, z, +X")
    out["offset-xy"] = one(poly(ELL), 5, plane="XY", offset=-12), prism(
        400, 100, 5, [[0, 0, -12], [30, 20, -7]], "z from -12 to -7")
    out["offset-xz"] = one(poly(ELL), 5, plane="XZ", offset=12), prism(
        400, 100, 5, [[0, -17, 0], [30, -12, 20]], "the offset runs along the normal, so y is -12 to -17")
    out["offset-yz"] = one(poly(ELL), 5, plane="YZ", offset=12), prism(
        400, 100, 5, [[12, 0, 0], [17, 30, 20]], "x from 12 to 17")
    c = [5 * cosd(72 * k) for k in range(5)], [5 * sind(72 * k) for k in range(5)]
    out["circle-xz"] = one(disc("c", 0, 0, 5, 5), plane="XZ"), prism(
        fan(5, 5), chords(5, 5), 10, [[min(c[0]), -10, min(c[1])], [5, 0, max(c[1])]], "vertex 0 towards +X")
    out["circle-yz"] = one(disc("c", 0, 0, 5, 5), plane="YZ"), prism(
        fan(5, 5), chords(5, 5), 10, [[0, min(c[0]), min(c[1])], [10, 5, max(c[1])]], "vertex 0 towards +Y")
    out["two-directions"] = cad(sketch(poly(ELL), plane="XZ", offset=3), pad(5, h2=9)), prism(
        400, 100, 14, [[0, -8, 0], [30, 6, 20]], "from 9 behind to 5 in front of the plane y=-3")
    out["second-direction-only"] = cad(sketch(poly(ELL)), pad(0, h2=9)), prism(
        400, 100, 9, [[0, 0, -9], [30, 20, 0]], "h may be 0 when h2 is not")

    plate = [sketch(rect(0, 0, 40, 30), i="s1"), pad(10, "s1", "plate")]
    whole = [[0, 0, 0], [40, 30, 10]]
    out["pocket-through"] = cad(*plate, sketch(disc("c", 15, 15, 5, 12), i="s2", offset=10),
                                pad(1, "s2", "tool", h2=12), boolean("r", "subtract", "plate", "tool")), solid(
        12000 - fan(5, 12) * 10, 3800 - 2 * fan(5, 12) + chords(5, 12) * 10, whole, "40*30*10 minus a 12-gon prism")
    out["pocket-blind"] = cad(*plate, sketch([{**e, "x": e["x"] + 10, "y": e["y"] + 15} if e["type"] == "point" else e
                                              for e in slot(10, 4, 4, 4)], i="s2", offset=10),
                              pad(1, "s2", "tool", h2=6), boolean("r", "subtract", "plate", "tool")), solid(
        12000 - (80 + 2 * fan(4, 4, 180)) * 6, 3800 + (20 + 2 * chords(4, 4, 180)) * 6, whole,
        "a slot 6 deep: its floor replaces the opening, its walls are added")
    hexagon = disc("c", 20, 10, 5, 6)
    out["pocket-from-the-side"] = cad(
        sketch(rect(0, -15, 40, 30), i="s1"), pad(20, "s1", "block"), sketch(hexagon, i="s2", plane="XZ", offset=15),
        pad(1, "s2", "tool", h2=10), boolean("r", "subtract", "block", "tool")), solid(
        36000 - fan(5, 6) * 10, 7000 + chords(5, 6) * 10, [[0, -15, 0], [40, 30, 20]],
        "a hexagon 10 deep into the face y=-15; the tool runs from y=-16 to y=-5")
    out["boss-union"] = cad(*plate, sketch(disc("c", 20, 15, 6, 9), i="s2", offset=10), pad(7, "s2", "boss", h2=3),
                            boolean("r", "union", "plate", "boss")), solid(
        12000 + fan(6, 9) * 7, 3800 + chords(6, 9) * 7, [[0, 0, 0], [40, 30, 17]], "a 9-gon boss 7 high, rooted 3 deep")
    out["pad-transformed"] = cad(sketch(poly(ELL)), pad(5), {
        "id": "m", "type": "transform", "input": "pad", "translate": [1, 2, 3], "rotate": [0, 0, 90]}), prism(
        400, 100, 5, [[-19, 2, 3], [1, 32, 8]], "x becomes y, y becomes -x, then the move")

    extra = [pt("loose", 90, 90), pt("d1", -50, 0), pt("d2", 90, 5), ln("aid", "d1", "d2", **AID)]
    out["construction"] = one(rect(0, 0, 40, 20) + extra + disc("ring", 5, 5, 80, 8, **AID)), {
        **plain, "derivation": "construction curves and loose points do not count"}
    apart = [pt("p1", 0, 0), pt("p2", 40, 0), pt("q2", 40, 5e-7), pt("p3", 40, 20), pt("q3", 40, 20),
             pt("p4", 0, 20), ln("l1", "p1", "p2"), ln("l2", "q2", "p3"), ln("l3", "q3", "p4"), ln("l4", "p4", "p1")]
    out["join-by-distance"] = one(apart), {**plain, "derivation": "end points 0 and 5e-7 apart are joined"}

    entities, constraints = every_constraint()
    hole = prism(1200 - fan(5, 16), 140 + chords(5, 16), 10, whole, "every constraint type and form of refs")
    out["every-constraint"] = one(entities, constraints=constraints), hole
    out["unknown-constraint"] = one(rect(0, 0, 40, 20), constraints=[
        {"id": "k1", "type": "from_the_future", "refs": ["nothing", 7], "value": {"a": 1}}, con("k2", "horizontal", "l1")]), {
        **plain, "derivation": "an unknown constraint type never stops a reader"}
    out["unsatisfied-constraint"] = one(rect(0, 0, 40, 20), constraints=[
        con("k1", "distance", "p1", "p2", value=99), con("k2", "vertical", "l1")]), {
        **plain, "derivation": "the stored coordinates win"}
    out["unknown-field"] = cad({**sketch([{**e, "future": 1} for e in rect(0, 0, 40, 20)]), "future": 1},
                               {**pad(), "label": "Base"}, ext={"track": [1]}), {
        **plain, "derivation": "unknown fields are ignored and preserved"}
    scribble = sketch([pt("a", 0, 0), pt("b", 5, 0), ln("l", "a", "b")], i="open")
    out["unused-open-sketch"] = cad(*one(rect(0, 0, 40, 20))["features"], scribble, pad(5, "open", "later"),
                                    root="pad"), {
        **plain, "derivation": "an open sketch, and a pad of it, are no error while the root does not use them"}
    out["version-1-features"] = {**cad({"id": "b", "type": "box", "x": 10, "y": 20, "z": 30}), "requires": []}, solid(
        6000, 2200, [[-5, -10, 0], [5, 10, 30]], "x*y*z")
    return out


# ---- documents to reject ----

def rejected():
    out = {}

    def bad(name, doc, code="E_INVALID"):
        out["invalid/" + name] = doc, {"error": code}

    def shape(name, entities, constraints=(), **more):
        bad(name, one(entities, constraints=constraints, **more))

    base = rect(0, 0, 40, 20)
    good = one(base)
    bad("requires-unknown", {**good, "requires": ["sketch", "not-a-capability"]}, "E_UNSUPPORTED")
    bad("requires-missing", {k: v for k, v in good.items() if k != "requires"})
    bad("version-1", {**good, "version": 1})
    bad("root-is-sketch", {**good, "root": "s"})
    bad("sketch-as-solid", cad(sketch(base), boolean("u", "union", "s")))
    bad("pad-of-solid", cad({"id": "s", "type": "box", "x": 1, "y": 1, "z": 1}, pad()))
    bad("pad-before-sketch", cad(pad(), sketch(base), root="pad"))
    bad("pad-no-height", cad(sketch(base), {"id": "pad", "type": "pad", "sketch": "s"}))
    bad("pad-zero-height", cad(sketch(base), pad(0)))
    bad("pad-negative-height", cad(sketch(base), pad(-5)))
    bad("pad-negative-h2", cad(sketch(base), pad(5, h2=-1)))
    bad("pad-text-height", cad(sketch(base), pad("5")))
    shape("plane-unknown", base, plane="ZX")
    shape("offset-text", base, offset="3")

    shape("entity-repeated-id", base + [pt("p1", 1, 1)])
    shape("entity-and-constraint-same-id", base, [con("l1", "horizontal", "l1")])
    shape("entity-unknown-type", base + [{"id": "e", "type": "ellipse"}])
    shape("line-unknown-point", base + [ln("x", "p1", "nope")])
    shape("line-to-line", base + [ln("x", "p1", "l1")])
    shape("line-no-length", base + [pt("q", 0, 0), ln("x", "p1", "q", **AID)])
    shape("circle-zero-radius", disc("c", 0, 0, 0, 8))
    shape("circle-2-segments", disc("c", 0, 0, 5, 2))
    shape("circle-no-segments", [pt("m", 0, 0), {"id": "c", "type": "circle", "center": "m", "r": 5}])

    def quarter(end, n=4):
        return [pt("c", 0, 0), pt("a", 10, 0), pt("b", *end), arc("q", "c", "a", "b", n), ln("l1", "b", "c"),
                ln("l2", "c", "a")]
    shape("arc-0-segments", quarter((0, 10), 0))
    shape("arc-radii-differ", quarter((0, 10.001)))
    shape("arc-ends-meet", quarter((10, 0)))

    shape("constraint-unknown-ref", base, [con("k", "horizontal", "nope")])
    shape("constraint-wrong-kind", base, [con("k", "radius", "l1", value=5)])
    shape("constraint-wrong-count", base, [con("k", "parallel", "l1")])
    shape("constraint-repeated-ref", base, [con("k", "parallel", "l1", "l1")])
    shape("constraint-no-value", base, [con("k", "distance", "p1", "p2")])
    shape("constraint-negative-distance", base, [con("k", "distance", "p1", "p2", value=-40)])
    shape("constraint-equal-line-and-circle", base + disc("c", 20, 10, 5, 8), [con("k", "equal", "l1", "c")])
    shape("tangent-shared-end-not-named", slot(40, 8, 5, 8), [con("k", "tangent", "l1", "a1")])
    shape("tangent-point-elsewhere", slot(40, 8, 5, 8), [con("k", "tangent", "l1", "a1", "p3")])

    def profile(name, entities):
        bad("profile-" + name, one(entities), "E_PROFILE")
    profile("empty", [pt("p", 0, 0)])
    profile("construction-only", disc("c", 0, 0, 5, 8, **AID))
    profile("open", base[:-1])
    profile("gap", rect(0, 0, 40, 20)[:-1] + [pt("q", 0, 0.001), ln("l4", "p4", "q")])
    profile("open-chain-beside", base + [pt("q1", 50, 0), pt("q2", 60, 0), ln("x", "q1", "q2")])
    profile("branch", base + [ln("x", "p1", "p3")])
    profile("corner-shared-by-two-loops", base + [pt("q1", 50, 20), pt("q2", 50, 30), ln("m1", "p3", "q1"),
                                                  ln("m2", "q1", "q2"), ln("m3", "q2", "p3")])
    profile("self-crossing", poly([(0, 0), (10, 0), (2, 10), (8, 10)]))
    profile("loops-cross", disc("a", 0, 0, 5, 16) + disc("b", 6, 0, 5, 16))
    profile("loops-touch", base + rect(40, 5, 50, 15, "q", "m"))
    profile("hole-touches-outline", base + disc("c", 30, 10, 10, 8))
    profile("repeated-line", [pt("a", 0, 0), pt("b", 10, 0), ln("l1", "a", "b"), ln("l2", "b", "a")])
    profile("folded-back", poly([(0, 0), (20, 0), (10, 0), (10, 10)]))
    profile("repeated-circle", disc("a", 0, 0, 5, 16) + disc("b", 0, 0, 5, 16))
    profile("chords-cross", [pt("c", 0, 0), pt("a", 10, 0), pt("b", -10, 0), arc("q", "c", "a", "b", 2),
                             ln("l", "b", "a")] + disc("h", 5.3, 5.3, 1, 8))
    out["invalid/pocket-removes-all"] = cad(
        sketch(base, i="s1"), pad(10, "s1", "plate"), sketch(rect(-5, -5, 45, 25), i="s2"),
        pad(12, "s2", "tool", h2=2), boolean("r", "subtract", "plate", "tool")), {"error": "E_EMPTY_RESULT"}
    return out


def documents():
    return {**solids(), **rejected()}


# ---- solver cases ----

def solver_cases():
    out = {}

    def case(name, entities, constraints, edit, expected, derivation):
        out[name] = {"sketch": sketch(entities, constraints), "edit": edit,
                     "expected": {**expected, "derivation": derivation}}

    def solved(coordinates, dof=0, redundant=(), unchanged=False):
        """`coordinates` maps a point to (x, y), None where it is not determined, and a circle to its radius."""
        told = {}
        for i, c in coordinates.items():
            pairs = zip("xy", c) if isinstance(c, tuple) else [("r", c)]
            told[i] = {k: v for k, v in pairs if v is not None}
        return {"status": "solved", "dof": dof, "redundant": sorted(redundant), "conflicting": [],
                "unchanged": unchanged, "residual_limit": 1e-8, "coordinates": told}

    def stuck(*conflicting):
        return {"status": "conflicting", "conflicting": sorted(conflicting)}

    def to(i, **values):
        return {"id": i, "set": values}

    def add(*a, **k):
        return {"add": con(*a, **k)}

    square = [con("fix", "fix", "p1"), con("h1", "horizontal", "l1"), con("v2", "vertical", "l2"),
              con("h3", "horizontal", "l3"), con("v4", "vertical", "l4")]
    width, height = con("width", "distance", "p1", "p2", value=30), con("height", "distance", "p2", "p3", value=20)
    plate = rect(0, 0, 30, 20)

    def corners(w, h, x=0, y=0):
        return {"p1": (x, y), "p2": (x + w, y), "p3": (x + w, y + h), "p4": (x, y + h)}

    case("rectangle-width", plate, square + [width, height], to("width", value=40), solved(corners(40, 20)),
         "the right side moves by 10")
    case("rectangle-free-height", plate, square + [width], to("width", value=40),
         solved({"p1": (0, 0), "p2": (40, 0), "p3": (40, None), "p4": (0, None)}, 1), "the height is free")
    case("already-solved", plate, square, None, solved(corners(30, 20), 2, unchanged=True),
         "nothing may move, although width and height are free")
    case("move-fixed-point", plate, square + [width, height], to("p1", x=10, y=-5), solved(corners(30, 20, 10, -5)),
         "the fixed point is where the edit puts it; the rest follows")
    case("reference-dimension", plate, square + [width, height, con("note", "distance", "p3", "p4", value=30, driving=False)],
         to("width", value=40), solved(corners(40, 20)), "a reference dimension adds no equation, so it cannot conflict")
    case("equal-sides", rect(0, 0, 30, 30), square + [width, con("same", "equal", "l1", "l2")], to("width", value=50),
         solved(corners(50, 50)), "a square")
    triangle = [pt("a", 0, 0), pt("b", 40, 0), pt("c", 0, 30), ln("ab", "a", "b"), ln("bc", "b", "c"), ln("ca", "c", "a")]
    case("triangle-sides", triangle,
         [con("fix", "fix", "a"), con("level", "horizontal", "ab"), con("k1", "distance", "a", "b", value=40),
          con("k2", "distance", "a", "c", value=30), con("k3", "distance", "b", "c", value=50)],
         to("k3", value=math.sqrt(2500 - 2400 * 0.6)),
         solved({"a": (0, 0), "b": (40, 0), "c": (18, 24)}), "cosine rule with cos = 0.6 at a: c = 30 * (0.6, 0.8)")
    two = [pt("a", 0, 0), pt("b", -10, 5)]
    case("signed-distances", two, [con("fix", "fix", "a"), con("dx", "distance_x", "a", "b", value=-10),
                                   con("dy", "distance_y", "b", "a", value=-5)], to("dx", value=-25),
         solved({"a": (0, 0), "b": (-25, 5)}), "dx = b.x - a.x and dy = a.y - b.y, in the order of the refs")
    slope = [pt("a", 0, 0), pt("b", 30, 40), pt("q", 4, -3), ln("l", "a", "b"), ln("m", "a", "q")]
    case("distance-to-line", slope,
         [con("f1", "fix", "a"), con("f2", "fix", "b"), con("square", "perpendicular", "l", "m"),
          con("gap", "distance", "q", "l", value=5)], to("gap", value=10),
         solved({"a": (0, 0), "b": (30, 40), "q": (8, -6)}), "q stays on its side of the line: 10 * (0.8, -0.6)")

    def hand(start, end, swap=False, turn=0):
        """A line of length 20 at an angle to the x axis."""
        entities = [pt("o", 0, 0), pt("x", 10, 0), pt("t", 20 * cosd(start), 20 * sind(start)), ln("base", "o", "x"),
                    ln("hand", *(("t", "o") if swap else ("o", "t")))]
        return entities, [con("f1", "fix", "o"), con("f2", "fix", "x"), con("long", "distance", "o", "t", value=20),
                          con("turn", "angle", "base", "hand", value=start + turn)], to("turn", value=end + turn), solved(
            {"o": (0, 0), "x": (10, 0), "t": (20 * cosd(end), 20 * sind(end))})
    case("angle", *hand(30, 60), "counter-clockwise from the first line to the second")
    case("angle-negative", *hand(-30, -75), "clockwise is negative")
    case("angle-past-180", *hand(170, 190), "angles are compared modulo 360")
    case("angle-line-direction", *hand(30, 60, True, -180), "the second line points at the corner, which adds 180")
    lean = [pt("p1", 0, 0), pt("p2", 40, 0), pt("p3", 50, 10 * math.sqrt(3)), pt("p4", 10, 10 * math.sqrt(3)),
            ln("l1", "p1", "p2"), ln("l2", "p2", "p3"), ln("l3", "p4", "p3"), ln("l4", "p1", "p4")]
    case("parallelogram", lean,
         [con("fix", "fix", "p1"), con("level", "horizontal", "l1"), con("k1", "parallel", "l1", "l3"),
          con("k2", "parallel", "l4", "l2"), con("k3", "distance", "p1", "p2", value=40),
          con("k4", "distance", "p1", "p4", value=20), con("k5", "angle", "l1", "l4", value=60)], to("k4", value=30),
         solved({"p1": (0, 0), "p2": (40, 0), "p3": (55, 15 * math.sqrt(3)), "p4": (15, 15 * math.sqrt(3))}),
         "30 at 60 degrees")

    dial = [pt("c", 0, 0), pt("q", 0, 5), circ("o", "c", 5, 16)]
    on = [con("fix", "fix", "c"), con("up", "vertical", "c", "q"), con("on", "point_on", "q", "o")]
    case("diameter", dial, on + [con("size", "diameter", "o", value=10)], to("size", value=16),
         solved({"c": (0, 0), "q": (0, 8), "o": 8}), "radius 8, and the point follows the circle")
    under = [pt("c", 0, 0), pt("a", -20, -5), pt("b", 15, -5), circ("o", "c", 5, 16), ln("l", "a", "b")]
    case("tangent-line-side", under,
         [con("fix", "fix", "c"), con("size", "radius", "o", value=5), con("level", "horizontal", "l"),
          con("t", "tangent", "l", "o"), con("k1", "distance_x", "c", "a", value=-20),
          con("k2", "distance_x", "c", "b", value=15)], to("size", value=7),
         solved({"c": (0, 0), "a": (-20, -7), "b": (15, -7), "o": 7}), "the line stays under the circle")
    touch = [pt("c", 0, 0), pt("far", 10, 0), pt("t", 2.5, 2.5 * math.sqrt(3)), circ("o", "c", 5, 16), ln("l", "far", "t")]
    case("tangent-at-point", touch,
         [con("fix", "fix", "c"), con("size", "radius", "o", value=5), con("level", "horizontal", "c", "far"),
          con("reach", "distance", "c", "far", value=10), con("on", "point_on", "t", "o"),
          con("tan", "tangent", "l", "o", "t")], to("reach", value=13),
         solved({"c": (0, 0), "far": (13, 0), "t": (25 / 13, 60 / 13), "o": 5}), "a 5-12-13 triangle")

    def pair(r1, r2, x, new_r, new_x):
        return ([pt("c1", 0, 0), pt("c2", x, 0), circ("o1", "c1", r1, 16), circ("o2", "c2", r2, 16)],
                [con("fix", "fix", "c1"), con("level", "horizontal", "c1", "c2"), con("k1", "radius", "o1", value=r1),
                 con("k2", "radius", "o2", value=r2), con("t", "tangent", "o1", "o2")], to("k2", value=new_r),
                solved({"c1": (0, 0), "c2": (new_x, 0), "o1": r1, "o2": new_r}))
    case("circles-touch-outside", *pair(5, 3, 8, 4, 9), "5 + 4")
    case("circles-touch-inside", *pair(10, 3, 7, 4, 6), "10 - 4: inside before the edit, so inside after it")
    wave = [pt("c1", 0, 0), pt("s", 10, 0), pt("j", 0, 10), pt("c2", 0, 15), pt("e", 5, 15),
            arc("a1", "c1", "s", "j", 4), arc("a2", "c2", "j", "e", 4)]
    case("arcs-tangent", wave,
         [con("fix", "fix", "c1"), con("k1", "horizontal", "c1", "s"), con("k2", "radius", "a1", value=10),
          con("k3", "vertical", "c1", "j"), con("t", "tangent", "a1", "a2", "j"), con("k4", "radius", "a2", value=5),
          con("k5", "horizontal", "c2", "e")], to("k4", value=8),
         solved({"c1": (0, 0), "s": (10, 0), "j": (0, 10), "c2": (0, 18), "e": (8, 18)}),
         "both centres and the joint stay on one line")
    case("slot-radius", slot(40, 5, 8, 8),
         [con("fix", "fix", "c1"), con("level", "horizontal", "c1", "c2"), con("reach", "distance", "c1", "c2", value=40),
          con("size", "radius", "a1", value=5), con("same", "equal", "a1", "a2"), con("t1", "tangent", "l1", "a1", "p1"),
          con("t2", "tangent", "l1", "a2", "p2"), con("t3", "tangent", "l2", "a2", "p3"),
          con("t4", "tangent", "l2", "a1", "p4")], to("size", value=8),
         solved({"c1": (0, 0), "c2": (40, 0), "p1": (0, -8), "p2": (40, -8), "p3": (40, 8), "p4": (0, 8)}),
         "12 coordinates; 10 equations from constraints and 2 from the arcs")

    mirror = [pt("a", 0, 0), pt("b", 10, 10), ln("axis", "a", "b", **AID), pt("p", 10, 4), pt("q", 4, 10)]
    case("symmetric-line", mirror,
         [con("f1", "fix", "a"), con("f2", "fix", "b"), con("mirror", "symmetric", "p", "q", "axis"),
          con("dx", "distance_x", "a", "p", value=10), con("dy", "distance_y", "a", "p", value=4)], to("dx", value=15),
         solved({"a": (0, 0), "b": (10, 10), "p": (15, 4), "q": (4, 15)}), "x and y change places across y = x")
    case("centred-rectangle", [pt("o", 0, 0)] + rect(-15, -10, 15, 10),
         [con("fix", "fix", "o"), *square[1:], con("middle", "symmetric", "p1", "p3", "o"), width, height],
         to("width", value=40), solved({"o": (0, 0), **corners(40, 20, -20, -10)}), "half of the change on each side")
    case("midpoint", [pt("a", 0, 0), pt("b", 20, 10), ln("l", "a", "b"), pt("m", 10, 5)],
         [con("fix", "fix", "a"), con("dx", "distance_x", "a", "b", value=20), con("dy", "distance_y", "a", "b", value=10),
          con("mid", "midpoint", "m", "l")], to("dx", value=30), solved({"a": (0, 0), "b": (30, 10), "m": (15, 5)}),
         "half of (30, 10)")
    case("coincident-ends", [pt("a", 0, 0), pt("b", 20, 0), pt("c", 20, 0), pt("d", 20, 10), ln("l1", "a", "b"),
                             ln("l2", "c", "d")],
         [con("fix", "fix", "a"), con("level", "horizontal", "l1"), con("k1", "distance", "a", "b", value=20),
          con("join", "coincident", "b", "c"), con("up", "vertical", "l2"), con("k2", "distance", "c", "d", value=10)],
         to("k1", value=35), solved({"a": (0, 0), "b": (35, 0), "c": (35, 0), "d": (35, 10)}), "the second line follows")
    case("free-chain", [pt("a", 0, 0), pt("b", 10, 3), pt("c", 25, -4), circ("o", "c", 5, 16), ln("l1", "a", "b"),
                        ln("l2", "b", "c")], [con("k", "distance", "a", "c", value=math.sqrt(641))], to("k", value=30),
         solved({}, 6), "7 unknowns, 1 equation; no coordinate is determined")

    case("redundant-parallel", plate, square + [width, height], add("extra", "parallel", "l1", "l3"),
         solved(corners(30, 20), 0, ("h1", "h3", "extra"), True), "any one of the three follows from the other two")
    case("redundant-radius", dial, on + [con("size", "diameter", "o", value=10)], add("extra", "radius", "o", value=5),
         solved({"c": (0, 0), "q": (0, 5), "o": 5}, 0, ("size", "extra"), True), "both say the same")
    case("redundant-one-sided", two[:1] + [pt("b", 0, 0)], [con("join", "coincident", "a", "b")],
         add("extra", "horizontal", "a", "b"), solved({"a": (0, 0), "b": (0, 0)}, 2, ("extra",), True),
         "the coincident constraint also fixes x, so only the horizontal one can go")
    case("conflict-two-widths", plate, square + [width, height], add("extra", "distance", "p3", "p4", value=40),
         stuck("width", "extra", "v2", "v4"), "30 and 40 between the same two vertical sides")
    case("conflict-triangle", [pt("a", 0, 0), pt("b", 5, 0), pt("c", 3.2, 2.4), ln("ab", "a", "b")],
         [con("fix", "fix", "a"), con("level", "horizontal", "ab"), con("k1", "distance", "a", "b", value=5),
          con("k2", "distance", "a", "c", value=4), con("k3", "distance", "b", "c", value=3)], to("k1", value=10),
         stuck("k1", "k2", "k3"), "4 + 3 cannot span 10")
    case("conflict-fixed-ends", [pt("a", 0, 0), pt("b", 5, 0)],
         [con("f1", "fix", "a"), con("f2", "fix", "b"), con("k", "distance", "a", "b", value=5)], to("k", value=8),
         stuck("f1", "f2", "k"), "a distance between two fixed points")
    case("conflict-radius", dial, on + [con("size", "diameter", "o", value=10), con("extra", "radius", "o", value=5)],
         to("extra", value=6), stuck("size", "extra"), "diameter 10 against radius 6")
    case("conflict-parallel-angle", [pt("a", 0, 0), pt("b", 10, 0), pt("c", 0, 5), pt("d", 10, 5), ln("l", "a", "b"),
                                     ln("m", "c", "d")],
         [con("fix", "fix", "a"), con("level", "horizontal", "l"), con("same", "parallel", "l", "m")],
         add("extra", "angle", "l", "m", value=30), stuck("same", "extra"), "0 against 30 degrees")
    return copy.deepcopy(out)
