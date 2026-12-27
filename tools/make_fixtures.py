#!/usr/bin/env python3
"""Write fixtures/ from closed-form maths, and cross-check the formulas against meshes built from the
vertex rules in SPEC.md and MESH-FORMAT.md. Standard library only.

  make_fixtures.py          write the fixtures
  make_fixtures.py --check  verify formulas, that the files on disk match this script, and that the separate
                            readers and solver in check_sketches.py and check_edges.py reach the version 2 results
"""
import json
import math
import sys
from collections import Counter
from pathlib import Path

import check_edges
import check_sketches
import edge_fixtures
import sketch_fixtures

ROOT = Path(__file__).resolve().parent.parent / "fixtures"


def sind(a):
    return math.sin(math.radians(a))


def cosd(a):
    return math.cos(math.radians(a))


# ---- closed-form values ----

def cylinder_volume(r, h, n):
    return n / 2 * r * r * sind(360 / n) * h


def sphere_volume(r, n):
    m = math.ceil(n / 2)
    a = [r * sind(180 * j / m) for j in range(m + 1)]
    z = [r * cosd(180 * j / m) for j in range(m + 1)]
    return n / 6 * sind(360 / n) * sum(
        (z[j] - z[j + 1]) * (a[j] ** 2 + a[j] * a[j + 1] + a[j + 1] ** 2) for j in range(m))


def bounds(points):
    return [[min(p[i] for p in points) for i in range(3)], [max(p[i] for p in points) for i in range(3)]]


def rotate(p, angles):
    x, y, z = p
    a, b, c = angles
    y, z = y * cosd(a) - z * sind(a), y * sind(a) + z * cosd(a)
    x, z = x * cosd(b) + z * sind(b), -x * sind(b) + z * cosd(b)
    x, y = x * cosd(c) - y * sind(c), x * sind(c) + y * cosd(c)
    return (x, y, z)


# ---- independent meshes, used only by --check and for vertex-derived bounds ----

def cylinder_mesh(r, h, n):
    ring = [(r * cosd(360 * k / n), r * sind(360 * k / n)) for k in range(n)]
    v = [(x, y, 0.0) for x, y in ring] + [(x, y, h) for x, y in ring]
    f = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
    f += [(k, (k + 1) % n, n + (k + 1) % n, n + k) for k in range(n)]
    return v, f


def sphere_mesh(r, n):
    m = math.ceil(n / 2)
    v = [(0.0, 0.0, r)]
    for j in range(1, m):
        t = 180 * j / m
        v += [(r * sind(t) * cosd(360 * k / n), r * sind(t) * sind(360 * k / n), r * cosd(t)) for k in range(n)]
    v.append((0.0, 0.0, -r))
    south = len(v) - 1

    def at(j, k):
        return 1 + (j - 1) * n + k % n

    f = [(0, at(1, k), at(1, k + 1)) for k in range(n)]
    for j in range(1, m - 1):
        f += [(at(j, k), at(j + 1, k), at(j + 1, k + 1), at(j, k + 1)) for k in range(n)]
    f += [(south, at(m - 1, k + 1), at(m - 1, k)) for k in range(n)]
    return v, f


def mesh_volume(v, faces):
    total = 0.0
    for f in faces:
        a = v[f[0]]
        for i in range(1, len(f) - 1):
            b, c = v[f[i]], v[f[i + 1]]
            total += (a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0])
                      + a[2] * (b[0] * c[1] - b[1] * c[0])) / 6
    return total


def is_closed(faces):
    e = Counter((f[i], f[(i + 1) % len(f)]) for f in faces for i in range(len(f)))
    return all(n == 1 and e[(b, a)] == 1 for (a, b), n in list(e.items()))


def edge_count(faces):
    return len({tuple(sorted((f[i], f[(i + 1) % len(f)]))) for f in faces for i in range(len(f))})


def catmull_clark(v, faces):
    """One level for closed meshes, straight from MESH-FORMAT.md section 3."""
    def avg(ps):
        return tuple(sum(c) / len(ps) for c in zip(*ps))
    fp = [avg([v[i] for i in f]) for f in faces]
    edges = {}
    for fi, f in enumerate(faces):
        for i in range(len(f)):
            edges.setdefault(tuple(sorted((f[i], f[(i + 1) % len(f)]))), []).append(fi)
    out = []
    for i, p in enumerate(v):
        mine = [e for e in edges if i in e]
        n = len(mine)
        fav = avg([fp[k] for k, f in enumerate(faces) if i in f])
        rav = avg([avg([v[a], v[b]]) for a, b in mine])
        out.append(tuple((fav[c] + 2 * rav[c] + (n - 3) * p[c]) / n for c in range(3)))
    index = {}
    for e, fs in edges.items():
        index[e] = len(out)
        out.append(avg([v[e[0]], v[e[1]], fp[fs[0]], fp[fs[1]]]))
    base = len(out)
    out += fp
    quads = []
    for fi, f in enumerate(faces):
        for i in range(len(f)):
            nxt = tuple(sorted((f[i], f[(i + 1) % len(f)])))
            prv = tuple(sorted((f[i - 1], f[i])))
            quads.append((f[i], index[nxt], base + fi, index[prv]))
    return out, quads


# ---- CAD fixtures ----

def cad(features, root=None, **extra):
    return {"format": "pocketcad", "version": 1, "name": "fixture", "features": features,
            "root": root or features[-1]["id"], **extra}


def box(i, x, y, z):
    return {"id": i, "type": "box", "x": x, "y": y, "z": z}


def cyl(i, r, h, n):
    return {"id": i, "type": "cylinder", "r": r, "h": h, "segments": n}


def move(i, src, t=(0, 0, 0), r=(0, 0, 0)):
    return {"id": i, "type": "transform", "input": src, "translate": list(t), "rotate": list(r)}


def boolean(i, op, *inputs):
    return {"id": i, "type": op, "inputs": list(inputs)}


def solid(volume, bbox, derivation):
    return {"volume": volume, "bbox": bbox, "derivation": derivation}


def cad_fixtures():
    out = {"box": (cad([box("b", 10, 20, 30)]), solid(6000, [[-5, -10, 0], [5, 10, 30]], "x*y*z"))}
    for n in (3, 7, 32):
        out[f"cylinder-{n}"] = (cad([cyl("c", 5, 12, n)]), solid(
            cylinder_volume(5, 12, n), bounds(cylinder_mesh(5, 12, n)[0]), "(n/2) r^2 sin(360/n) h"))
    for n in (3, 4, 7, 8, 32):
        out[f"sphere-{n}"] = (cad([{"id": "s", "type": "sphere", "r": 10, "segments": n}]), solid(
            sphere_volume(10, n), bounds(sphere_mesh(10, n)[0]), "sum of frusta, SPEC.md section 2"))
    ell = [[0, 0], [30, 0], [30, 10], [10, 10], [10, 20], [0, 20]]
    for name, pts in (("ccw", ell), ("cw", ell[::-1])):
        out[f"extrude-l-{name}"] = (cad([{"id": "e", "type": "extrude", "points": pts, "h": 5}]),
                                    solid(2000, [[0, 0, 0], [30, 20, 5]], "area (30*10 + 10*10) * 5"))
    corners = [(x, y, z) for x in (-5, 5) for y in (-10, 10) for z in (0, 30)]
    t, r = (7, -3, 4), (30, 40, 50)
    moved = [tuple(a + b for a, b in zip(rotate(p, r), t)) for p in corners]
    out["transform"] = (cad([box("b", 10, 20, 30), move("m", "b", t, r)]),
                        solid(6000, bounds(moved), "volume is invariant; corners through Rz Ry Rx + t"))
    ten = box("a", 10, 10, 10)
    out["union-disjoint"] = (cad([ten, move("m", "a", (30, 0, 0)), boolean("u", "union", "a", "m")]),
                             solid(2000, [[-5, -5, 0], [35, 5, 10]], "1000 + 1000"))
    shifted = move("m", "a", (4, 3, 2))
    out["union-overlap"] = (cad([ten, shifted, boolean("u", "union", "a", "m")]),
                            solid(1664, [[-5, -5, 0], [9, 8, 12]], "2000 - 6*7*8"))
    out["intersect-offset"] = (cad([ten, shifted, boolean("i", "intersect", "a", "m")]),
                               solid(336, [[-1, -2, 2], [5, 5, 10]], "6*7*8"))
    out["subtract-hole"] = (cad([box("p", 40, 30, 10), cyl("c", 5, 20, 32), move("m", "c", (0, 0, -5)),
                                 boolean("s", "subtract", "p", "m")]),
                            solid(12000 - cylinder_volume(5, 10, 32), [[-20, -15, 0], [20, 15, 10]],
                                  "40*30*10 minus a 32-gon prism of height 10"))
    out["union-single"] = (cad([ten, boolean("u", "union", "a")]),
                           solid(1000, [[-5, -5, 0], [5, 5, 10]], "one input is the identity"))
    out["unknown-field"] = (cad([{**ten, "future": 1}], other={"keep": True}),
                            solid(1000, [[-5, -5, 0], [5, 5, 10]], "unknown fields are ignored and preserved"))

    def bad(name, doc, code):
        out["invalid/" + name] = (doc, {"error": code})

    def poly(pts):
        return cad([{"id": "e", "type": "extrude", "points": pts, "h": 5}])

    bad("empty-root", cad([ten, move("m", "a", (30, 0, 0)), boolean("i", "intersect", "a", "m")]),
        "E_EMPTY_RESULT")
    bad("wrong-format", {**cad([ten]), "format": "other"}, "E_INVALID")
    bad("newer-version", {**cad([ten]), "version": 999}, "E_INVALID")
    bad("unknown-type", cad([{"id": "a", "type": "teapot"}]), "E_INVALID")
    bad("unknown-root", cad([ten], root="zzz"), "E_INVALID")
    bad("duplicate-id", cad([ten, ten]), "E_INVALID")
    bad("missing-input", cad([move("m", "zzz")]), "E_INVALID")
    bad("later-input", cad([move("m", "a"), ten], root="m"), "E_INVALID")
    bad("repeated-input", cad([ten, boolean("u", "union", "a", "a")]), "E_INVALID")
    bad("empty-inputs", cad([boolean("u", "union")]), "E_INVALID")
    bad("zero-size", cad([box("a", 0, 1, 1)]), "E_INVALID")
    bad("negative-size", cad([box("a", 1, -1, 1)]), "E_INVALID")
    bad("segments-2", cad([cyl("c", 1, 1, 2)]), "E_INVALID")
    bad("segments-fraction", cad([cyl("c", 1, 1, 8.5)]), "E_INVALID")
    bad("segments-1025", cad([cyl("c", 1, 1, 1025)]), "E_INVALID")
    bad("polygon-2-points", poly([[0, 0], [1, 0]]), "E_INVALID")
    bad("polygon-crossing", poly([[0, 0], [10, 0], [2, 10], [8, 10]]), "E_INVALID")
    bad("polygon-zero-area", poly([[0, 0], [5, 0], [10, 0]]), "E_INVALID")
    bad("polygon-repeated-close", poly([[0, 0], [5, 0], [5, 5], [0, 0]]), "E_INVALID")
    return out


# ---- mesh fixtures ----

CUBE_V = [(-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1), (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)]
CUBE_F = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]


def pmesh(v, faces, modifiers=(), mesh_extra=None, **extra):
    mesh = {"id": "m1", "positions": [c for p in v for c in p], "faceSizes": [len(f) for f in faces],
            "corners": [i for f in faces for i in f], **(mesh_extra or {})}
    obj = {"id": "o1", "name": "Object", "parent": None, "mesh": "m1", "translate": [0, 0, 0],
           "rotate": [0, 0, 0], "scale": [1, 1, 1], "visible": True, "materialSlots": [],
           "modifiers": list(modifiers)}
    return {"format": "pocketmesh", "version": 1, "name": "fixture", "materials": [], "meshes": [mesh],
            "objects": [obj], "extras": {}, **extra}


def mod(kind, **params):
    return {"id": "mod1", "type": kind, "enabled": True, "params": params}


def counts(v, e, f, closed, **rest):
    return {"level": 1, "vertices": v, "edges": e, "faces": f, "closed": closed, **rest}


def mesh_fixtures():
    unit = [[-1, -1, -1], [1, 1, 1]]
    plain = counts(8, 12, 6, True, volume=8, area=24, bbox=unit)
    out = {
        "cube": (pmesh(CUBE_V, CUBE_F), plain),
        "quad": (pmesh([(0, 0, 0), (2, 0, 0), (2, 3, 0), (0, 3, 0)], [(0, 1, 2, 3)]),
                 counts(4, 4, 1, False, area=6, bbox=[[0, 0, 0], [2, 3, 0]])),
        "three-faces-one-edge": (
            pmesh([(0, 0, 0), (0, 0, 1), (1, 0, 0), (0, 1, 0), (-1, 0, 0)], [(0, 1, 2), (0, 1, 3), (0, 1, 4)]),
            counts(5, 7, 3, False, area=1.5)),
        "loose-parts": (pmesh([(0, 0, 0), (1, 0, 0), (5, 5, 5)], [], mesh_extra={"looseEdges": [0, 1]}),
                        counts(3, 1, 0, False)),
        "array-3": (pmesh(CUBE_V, CUBE_F, [mod("array", count=3, offset=[5, 0, 0])]),
                    counts(24, 36, 18, True, volume=24, area=72, bbox=[[-1, -1, -1], [11, 1, 1]])),
        "triangulate": (pmesh(CUBE_V, CUBE_F, [mod("triangulate")]),
                        counts(8, 18, 12, True, volume=8, area=24, bbox=unit)),
        "subdivide-simple": (pmesh(CUBE_V, CUBE_F, [mod("subdivide", levels=1, scheme="simple")]),
                             counts(26, 48, 24, True, volume=8, area=24, bbox=unit)),
        "subdivide-catmull-clark": (
            pmesh(CUBE_V, CUBE_F, [mod("subdivide", levels=1, scheme="catmull-clark")]),
            counts(26, 48, 24, True, bbox=unit)),
        "unknown-modifier": (pmesh(CUBE_V, CUBE_F, [mod("from-the-future", x=1)]), plain),
        "unknown-key": (pmesh(CUBE_V, CUBE_F, future={"keep": [1, 2]}), plain),
    }
    # A box open at x=0, mirrored and welded into a closed 4 x 2 x 2 box.
    half = [(x + 1, y, z) for x, y, z in CUBE_V]
    out["mirror-merge"] = (
        pmesh(half, CUBE_F[:5], [mod("mirror", axes=[True, False, False], merge=True, mergeDistance=0.001)]),
        counts(12, 20, 10, True, volume=16, area=40, bbox=[[-2, -1, -1], [2, 1, 1]]))

    def bad(name, doc):
        out["invalid/" + name] = (doc, {"level": 1, "error": "E_INVALID"})

    bad("index-out-of-range", pmesh(CUBE_V, [(0, 1, 99)]))
    bad("two-corner-face", pmesh(CUBE_V, [(0, 1)]))
    bad("repeated-vertex", pmesh(CUBE_V, [(0, 1, 1)]))
    bad("wrong-length", pmesh(CUBE_V, CUBE_F, mesh_extra={"faceSmooth": [1]}))
    bad("newer-version", {**pmesh(CUBE_V, CUBE_F), "version": 999})
    self_parent = pmesh(CUBE_V, CUBE_F)
    self_parent["objects"][0]["parent"] = "o1"
    bad("parent-not-earlier", self_parent)
    return out


def files():
    for folder, ext, items in (("cad", ".pcad", cad_fixtures()), ("mesh", ".pmesh", mesh_fixtures()),
                               ("cad-v2", ".pcad", sketch_fixtures.documents()),
                               ("cad-v2-rims", ".pcad", edge_fixtures.documents())):
        for name, (doc, expected) in items.items():
            yield ROOT / folder / (name + ext), doc
            yield ROOT / folder / (name + ".expected.json"), expected
    for name, case in sketch_fixtures.solver_cases().items():
        yield ROOT / "cad-v2-solve" / (name + ".json"), case
    for name, case in edge_fixtures.corners().items():
        yield ROOT / "cad-v2-corners" / (name + ".json"), case


def check():
    def near(a, b, what):
        assert abs(a - b) <= 1e-9 * max(1, abs(b)), f"{what}: {a} != {b}"
    for n in list(range(3, 65)) + [1024]:
        v, f = cylinder_mesh(5, 12, n)
        assert is_closed(f), f"cylinder {n} not closed"
        near(mesh_volume(v, f), cylinder_volume(5, 12, n), f"cylinder {n}")
    for n in range(3, 65):
        v, f = sphere_mesh(10, n)
        assert is_closed(f), f"sphere {n} not closed"
        near(mesh_volume(v, f), sphere_volume(10, n), f"sphere {n}")
    assert is_closed(CUBE_F)
    near(mesh_volume(CUBE_V, CUBE_F), 8, "cube")
    v, f = catmull_clark(CUBE_V, CUBE_F)
    assert (len(v), edge_count(f), len(f), is_closed(f)) == (26, 48, 24, True)
    assert all(abs(abs(c) - 5 / 9) < 1e-12 for p in v[:8] for c in p), "catmull-clark corners"
    assert all(sorted(round(abs(c), 12) for c in p) == [0, 0.75, 0.75] for p in v[8:20]), "edge points"
    wanted = dict(files())
    for path, value in wanted.items():
        assert json.loads(path.read_text()) == json.loads(json.dumps(value)), f"stale: {path}"
    extra = {p for p in ROOT.rglob("*") if p.is_file()} - set(wanted)
    assert not extra, f"unexpected files: {extra}"
    count = sum(not p.name.endswith(".expected.json") for p in wanted)
    print(f"ok: formulas match built meshes; {count} fixtures on disk are current")
    check_sketches.main()
    check_edges.main()


if __name__ == "__main__":
    if "--check" in sys.argv:
        check()
    else:
        n = 0
        for path, value in files():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(value, indent=2) + "\n")
            n += 1
        print(f"wrote {n} files under {ROOT}")
