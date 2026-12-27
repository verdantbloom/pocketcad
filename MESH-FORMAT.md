# pocketmesh: shared mesh document format, v1

Binding for mesh-node, mesh-rust, mesh-swift and mesh-kotlin. Where a track's SPEC.md or SHARED.md
disagrees with this file, this file wins. Reasons are in RECONCILIATION.md.

Two formats, two jobs: `.pmesh` (this file) is the editable document; glTF 2.0 `.glb` is interchange only,
because glTF stores no quads, n-gons or modifiers.

## 1. Conventions

Same as SPEC.md: millimetres, degrees, right-handed, Z up, counter-clockwise from outside. One UTF-8 JSON
file. Colours are linear 0..1. `displayUnit` (mm, cm, m, in) is a UI hint; stored numbers stay in mm.
Numbers are written as doubles. A core may compute in float32, so round-trip tests compare reals after
rounding to float32. Unknown keys and `extras` are preserved. Selection, camera and tool state never go in
shared keys; use `extras["<track>"]`.

## 2. Document

    { "format": "pocketmesh", "version": 1, "name": "...",
      "materials": [], "meshes": [], "objects": [], "extras": {} }

**Mesh**

| field | meaning |
|---|---|
| id | unique string |
| positions | x,y,z per vertex, flat |
| faceSizes | corners per face, each >= 3 |
| corners | vertex index per corner, faces concatenated |
| faceMaterial | optional, index into the object's materialSlots, default 0 |
| faceSmooth | optional, 0 or 1, default 0 |
| looseEdges | optional vertex pairs belonging to no face |
| edgeAttrs | optional { edges, crease, sharp, seam }; pairs smaller index first, sorted |
| cornerAttrs | optional { uv0 (2 per corner, origin bottom-left), color0 (4 per corner) } |

Edges are implied by consecutive corners and identified by their vertex pair. Element identity is array
position only; in-memory handles are never saved. Normals are derived: Newell normal for flat faces,
area-weighted average for smooth ones, split at sharp edges.

**Material**: id, name, baseColor, metallic, roughness, emissive, alphaMode, alphaCutoff, doubleSided, with
glTF defaults. No textures in v1.

**Object**: id, name, parent (EARLIER object or null), mesh (id or null), translate, rotate, scale, visible,
materialSlots, modifiers, source. Local matrix = T * Rz * Ry * Rx * S. No scale component may be 0.

Reject: wrong format or newer version, duplicate id, missing or later reference, index out of range, face
with fewer than 3 corners or a repeated vertex, wrong array length, non-finite number, zero scale.
Accept: non-manifold edges, open boundaries, loose elements, bad winding, non-planar faces. A modeler has to
hold unfinished work.

## 3. Modifiers

{ id, type, enabled, params }, applied in order in object space. An unknown or unimplemented type is kept,
skipped, and reported to the user.

| type | level | params |
|---|---|---|
| mirror | 1 | axes [bool x3], merge, mergeDistance |
| array | 1 | count >= 1, offset [x,y,z] |
| triangulate | 1 | none |
| subdivide | 1 | levels 0..6, scheme "catmull-clark" or "simple" |
| solidify | 2 | thickness, offset -1..1 |
| boolean | 2 | operation union/subtract/intersect, operand (EARLIER object id) |

Level 1 is pure code and mandatory. Level 2 may need a native library; each track states its level.
Bevel, weld and decimate wait for v2.

- **mirror**: axes in X, Y, Z order. Append a reflected copy with reversed winding. With `merge`, a vertex
  within mergeDistance of the plane is moved onto it and shared, and a face lying wholly on the plane is
  not duplicated.
- **array**: copy k is moved by k * offset. No merging.
- **triangulate**: quads split on the shorter diagonal, v0-v2 on a tie. Larger faces are ear-clipped on the
  Newell plane; the choice of ears is free.
- **boolean**: both inputs must be closed. Output is a closed triangle mesh; merging coplanar triangles is
  optional.
- **solidify**: PROVISIONAL until its vertex-normal rule and fixtures are written.

### Subdivision, one level

Each n-corner face becomes n quads: (vertex, next edge point, face point, previous edge point).
`simple`: centroids and midpoints, nothing moves. `catmull-clark`:

- face point = average of the face's vertices;
- edge point with exactly two faces = average of both ends and both face points, otherwise the midpoint;
- interior vertex = (F + 2R + (n-3)P) / n, with F the average of adjacent face points and R of adjacent edge
  midpoints;
- vertex with exactly two boundary edges = A/8 + 3P/4 + B/8; any other boundary or non-manifold vertex stays.

`crease` is stored and preserved but ignored in v1. These rules were written from memory by the tracks and
must be checked against a primary source before the format is frozen.

## 4. CAD import

One-way. Evaluate the `.pcad` file as SPEC.md defines, weld within 1e-6 mm, optionally merge coplanar
triangles, and create one object with `"source": { "kind": "pocketcad", "document": <original, verbatim> }`.
No unit or axis conversion. A level 1 app refuses CAD files containing booleans, with a clear message, and
never imports a partial result.

## 5. glTF

Export: evaluate, triangulate, map (x, y, z) mm to (x, z, -y) * 0.001 m, one node per object, one primitive
per used material slot, v flipped. Import is the inverse, triangles only, with a warning listing what was
dropped. Exports must pass the Khronos glTF-Validator with zero errors.

## 6. Conformance

Every mesh core runs `fixtures/mesh/`. `<name>.expected.json` holds `level` plus any of `vertices`, `edges`,
`faces`, `closed`, `volume`, `area`, `bbox`, or `error`. Counts match exactly; volume and area within 1e-3
relative; bounding box within 1e-3 of the expected diagonal. Load, save, load must preserve everything,
unknown keys included.
