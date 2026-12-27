# pocketcad: shared CAD document format

Binding for cad-node, cad-rust, cad-swift and cad-kotlin, and for mesh tracks that import CAD files.
Where a track's SPEC.md or SHARED.md disagrees with this file, this file wins. The mesh format is in
MESH-FORMAT.md. The reasons for each choice are in RECONCILIATION.md.

## 1. Conventions

Millimetres, degrees, right-handed, Z up. Triangles wind counter-clockwise seen from outside.
Numbers are finite IEEE-754 doubles, written so that they read back to the same double.
UTF-8, no byte-order mark. File extension `.pcad`, content is plain JSON.

## 2. Version 1

    { "format": "pocketcad", "version": 1, "name": "...", "features": [ ... ], "root": "<feature id>" }

Every feature has a unique `id` matching `[A-Za-z0-9_.-]{1,64}` and a `type`. Inputs name EARLIER
features only, so evaluation is one in-order pass and cycles are impossible.

| type | fields |
|---|---|
| box | x, y, z |
| cylinder | r, h, segments |
| sphere | r, segments |
| extrude | points [[x,y], ...], h |
| transform | input, translate [x,y,z], rotate [x,y,z] |
| union | inputs [id, ...] |
| subtract | inputs [base, tool, ...] |
| intersect | inputs [id, ...] |

### Exact geometry

- **box**: centred on x and y, bottom face at z=0, top face at the height given by its `z` field.
- **cylinder**: regular prism, axis +Z, z=0 to z=h. Vertex k at angle 360*k/n on radius r, n = segments.
  Volume (n/2) * r^2 * sin(360/n) * h.
- **sphere**: UV sphere centred on the origin. n = segments meridians, m = ceil(n/2) bands, poles at
  (0,0,+r) and (0,0,-r). Ring j (1..m-1) is at polar angle 180*j/m from +Z; its vertex k is at azimuth
  360*k/n. With a_j = r*sin(180*j/m) and z_j = r*cos(180*j/m):
  volume = (n/6) * sin(360/n) * sum over j=0..m-1 of (z_j - z_(j+1)) * (a_j^2 + a_j*a_(j+1) + a_(j+1)^2).
- **extrude**: polygon in the z=0 plane, either winding, extruded to z=h. The closing edge is implicit.
- **transform**: fixed world axes, p' = Rz * Ry * Rx * p + translate. Positive angles are
  counter-clockwise looking down the axis toward the origin.

Kernel-provided spheres must not be used unless they match this vertex rule. cad-kotlin's research found
that Manifold's does not.

### Edge cases

- One input is allowed for union, intersect and subtract, and is the identity.
- An empty solid is legal as an intermediate result. An empty `root` is the error `E_EMPTY_RESULT`.
- Features not reachable from `root` are validated but need not be evaluated.
- Unknown fields are ignored and preserved on save. Unknown feature types are an error.

### Reject with a readable error (`E_INVALID`) naming the feature

Wrong `format`; unsupported `version`; missing or unknown `root`; duplicate or malformed id; unknown
type; missing, later or repeated input; empty `inputs`; size <= 0; `segments` not an integer or outside
3..1024; non-finite number; polygon with fewer than 3 points, a repeated consecutive point (including a
repeated closing point), zero area, or self-intersection.

## 3. Version 2 (additive)

Every v1 document stays valid and evaluates identically. Writers emit the LOWEST version that can
represent the document. No app implements v2 before its own M0 passes the v1 fixtures.

New top-level keys: `params`, `requires`, `ext`.

- `requires`: capability names needed to evaluate the file. A reader missing one refuses the file and
  names it. Names: `expr`, `sketch`, `revolve`, `solids2`, `pattern`, `datum`, `refs`, `mesh`, `exact`,
  `dressup`. New names are added only by editing this file.
- `ext`: private data keyed by track name. Never changes geometry; always preserved.
- Any feature may carry `label` (display text).

### Parameters and expressions (`expr`)

`params` is an ordered list such as { "id": "wall", "value": 3 }. Ids match `[A-Za-z_][A-Za-z0-9_]*`; a
value may use earlier params only. Any numeric field may be a JSON number or a STRING holding an expression.

    expr   := term (('+' | '-') term)*
    term   := unary (('*' | '/') unary)*
    unary  := '-' unary | power
    power  := atom ('^' unary)?
    atom   := number | name | name '(' expr (',' expr)* ')' | '(' expr ')'

Constant `pi`. Functions sin cos tan asin acos atan atan2 (degrees), sqrt abs min max floor ceil round.
No units. A non-finite result or unknown name is `E_EXPR`. Integer fields must evaluate to within 1e-9
of an integer.

### Features

| type | capability | fields |
|---|---|---|
| cone | solids2 | r1, r2, h, segments (one radius may be 0) |
| torus | solids2 | R, r, segments, tube_segments |
| plane | datum | origin, normal, x_dir |
| sketch | sketch | plane, entities, constraints |
| pad | sketch | sketch, h, h2 (default 0): from -h2 to +h along the sketch normal |
| revolve | revolve | sketch, axis (sketch line id), angle, segments |
| pattern_linear | pattern | input, direction, spacing, count |
| pattern_polar | pattern | input, axis_origin, axis_dir, angle, count |
| mirror | pattern | input, plane_origin, plane_normal, keep (default true) |
| mesh | mesh | vertices, triangles: an embedded closed mesh |

Cutting is always `subtract`. "Pocket" is a pad plus a subtract, presented as one step by the UI.
All curves carry explicit `segments`; there is no tolerance-driven tessellation in the file.
`exact` (true curved solids), `fillet`, `chamfer` and STEP import are reserved for tracks with a B-rep
kernel. Their exact fields are fixed here when the first track has one working.

### Sketch

Points carry the geometry; other entities refer to point ids.

    { "id": "p1", "type": "point", "x": 0, "y": 0 }
    { "id": "l1", "type": "line", "a": "p1", "b": "p2" }
    { "id": "c1", "type": "circle", "center": "p3", "r": 5, "segments": 32 }
    { "id": "a1", "type": "arc", "center": "p4", "start": "p5", "end": "p6", "segments": 8 }

- **Stored coordinates are the solved coordinates and are authoritative.** Opening a file never needs a
  solver. A solver runs only after an edit, and writes the new coordinates back.
- `plane` is "XY", "XZ", "YZ", a plane feature id, or a face reference. XY: x=+X, y=+Y, normal +Z.
  XZ: x=+X, y=+Z, normal -Y. YZ: x=+Y, y=+Z, normal +X.
- Arcs run counter-clockwise. `construction: true` excludes an entity from profiles.
- Profiles are closed loops; even nesting depth is solid, odd is a hole.
- Constraints are { id, type, refs, value?, driving? }. Types: coincident, point_on, horizontal, vertical,
  parallel, perpendicular, tangent, equal, symmetric, midpoint, fix, distance, distance_x, distance_y,
  radius, diameter, angle.

### Face references (`refs`)

    { "feature": "pad1", "face": "top", "hint": { "point": [x,y,z], "normal": [x,y,z] } }

| feature | face names |
|---|---|
| box | x- x+ y- y+ z- z+ |
| cylinder, cone | bottom, top, side |
| extrude, pad | bottom, top, side:<edge index> (extrude) or side:<entity id> (pad) |
| sphere, torus | surface |
| revolve | start, end, side:<entity id> |

Names come from the feature definition, never from a kernel's index. Transforms and booleans keep them.
`hint` only chooses between several matches. No match is `E_BROKEN_REF`; never silently pick another face.
PROVISIONAL: frozen only after two tracks show face names surviving booleans.

## 4. Conformance

Every CAD core runs `fixtures/cad/`, including `invalid/`. `<name>.pcad` is the document and
`<name>.expected.json` holds either `volume`, `bbox` and `derivation`, or `error`.

A result passes when, on the core's indexed mesh before export:

- every directed edge is matched by exactly one opposite edge, and signed volume is positive;
- volume is within 1e-3 relative;
- each bounding-box number is within 1e-3 * D, where D is the expected bounding-box diagonal.

Expected values describe the faceted solid, come from closed-form maths, and are never copied from an app.
Fixtures avoid solids that touch only along an edge, at a point or on coplanar faces.

Binary STL export: little-endian float32, millimetres, header starts with `pocketcad`, computed normals.
