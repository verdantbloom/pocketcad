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

**Settled now** (first sketching round, capability `sketch`): `requires`, `ext`, `label`, the features `sketch`
and `pad`, and everything from "Order of evaluation and errors" to "Solving" below. **Settled second**: the
features `round` and `bevel` (capability `rims`), and "Rounding or bevelling a sketch corner", an editing
operation that needs nothing new in the file. **Later**, drafts that may still change: `params` and `expr`,
`revolve`, `solids2`, `pattern`, `datum`, `refs` (a sketch on a face), `mesh`, `exact`, `dressup`; and projected
edges and splines, which have no draft yet.

New top-level keys: `params`, `requires`, `ext`.

- `requires`: capability names needed to evaluate the file. A reader missing one refuses the file and
  names it (`E_UNSUPPORTED`). Names: `expr`, `sketch`, `revolve`, `solids2`, `pattern`, `datum`, `refs`,
  `mesh`, `exact`, `dressup`, `rims`. New names are added only by editing this file. The key may be missing, which
  means an empty list. A `sketch` or `pad` in a file that does not list `sketch` is `E_INVALID`, and so is a
  `round` or `bevel` in one that does not list `rims`. Each name is listed for itself: a bevelled box needs only
  `rims`, a bevelled pad both.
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

Without `expr` in `requires`, a string in a numeric field is `E_INVALID`. An entity's `x`, `y`, `r` and
`segments` are always plain numbers, never expressions.

### Features

| type | capability | fields |
|---|---|---|
| cone | solids2 | r1, r2, h, segments (one radius may be 0) |
| torus | solids2 | R, r, segments, tube_segments |
| plane | datum | origin, normal, x_dir |
| sketch | sketch | plane, offset (default 0), entities, constraints (default []) |
| pad | sketch | sketch, h, h2 (default 0): from -h2 to +h along the sketch normal |
| round | rims | input, at, r, segments, and loops or sides: see "Rounded and bevelled rims" |
| bevel | rims | input, at, d, d2 (default d), and loops or sides |
| revolve | revolve | sketch, axis (sketch line id), angle, segments |
| pattern_linear | pattern | input, direction, spacing, count |
| pattern_polar | pattern | input, axis_origin, axis_dir, angle, count |
| mirror | pattern | input, plane_origin, plane_normal, keep (default true) |
| mesh | mesh | vertices, triangles: an embedded closed mesh |

Cutting is always `subtract`. "Pocket" is a pad plus a subtract, presented as one step by the UI.
Only `sketch`, `pad`, `round` and `bevel` are settled; the other rows are drafts for later.
All curves carry explicit `segments`; there is no tolerance-driven tessellation in the file.
`exact` (true curved solids), `fillet`, `chamfer` and STEP import are reserved for tracks with a B-rep
kernel. Their exact fields are fixed here when the first track has one working.

### Order of evaluation and errors

1. `format` and `version`, else `E_INVALID`.
2. `requires`, else `E_UNSUPPORTED`, before anything else is judged: a newer file may hold things this reader
   would misread as mistakes.
3. The whole document is validated, features outside the root's reach included. Any fault is `E_INVALID`.
4. The features `root` depends on are evaluated in list order. A sketch produces no solid. Profiles are built
   when a `pad` uses the sketch; a fault there is `E_PROFILE`, naming the pad, the sketch and an entity.
5. An empty root is `E_EMPTY_RESULT`.

So an unfinished, open sketch can be saved and opened. It is an error only when `root` depends on a pad of it.
`root`, and the inputs of transforms and booleans, must be solids: a sketch there is `E_INVALID`. So is a pad
whose `sketch` is missing, later in the list, or not a sketch. Several pads may use one sketch.

### Sketch

    { "id": "s1", "type": "sketch", "plane": "XZ", "offset": 5, "entities": [ ... ], "constraints": [ ... ] }

| `plane` | sketch x | sketch y | normal | sketch point (x, y) at height w is |
|---|---|---|---|---|
| "XY" | +X | +Y | +Z | (x, y, w) |
| "XZ" | +X | +Z | **-Y** | (x, -w, y) |
| "YZ" | +Y | +Z | +X | (w, x, y) |

`offset` moves the plane along its **normal** and may be negative: XZ with offset 5 lies at Y = -5. All three
frames are right-handed. These names always mean the base planes, even if a feature has the id "XY". Any
other `plane` is `E_INVALID` until `datum` and `refs` are settled.

Points carry the geometry; other entities refer to point ids.

    { "id": "p1", "type": "point", "x": 0, "y": 0 }
    { "id": "l1", "type": "line", "a": "p1", "b": "p2" }
    { "id": "c1", "type": "circle", "center": "p3", "r": 5, "segments": 32 }
    { "id": "a1", "type": "arc", "center": "p4", "start": "p5", "end": "p6", "segments": 8 }

- **Stored coordinates are the solved coordinates and are authoritative.** Opening a file never needs a
  solver and never moves anything. A solver runs only after an edit, and writes the new coordinates back.
- Entity and constraint ids follow the rule for feature ids and are unique within the sketch, both lists
  together. Entities may stand in any order; a line may come before its points.
- Any number of curves may share a point. Sharing one is the normal way to connect curves.
- `construction: true` (default false) keeps a curve out of the profiles. It still takes full part in the
  constraints. Points never form a profile by themselves.
- There is no built-in origin or axis. A sketch that needs one holds a point at (0, 0) with a `fix`
  constraint, and construction lines.
- `segments` is required: 3..1024 for a circle, **1**..1024 for an arc, where it counts the steps of the arc
  itself, not of a full circle.
- An unknown entity type is `E_INVALID`, because geometry would be missing. A new type gets a new capability.

**Arcs** always run counter-clockwise from `start` to `end`, seen with sketch x to the right and y up. To draw
one the other way, swap the ends. The end radius is redundant: |end - center| must equal |start - center|
within 1e-6 mm. A larger difference is `E_INVALID`; a smaller one is ignored, and the radius is
|start - center|.

One length, **1e-6 mm**, separates "the same place" from "apart" throughout a sketch. It is absolute. Every
line, every circle or arc radius, and the straight distance between an arc's ends must be longer, construction
included, else `E_INVALID`. So a full circle is always a `circle`, never an arc.

### Exact points on curves

Angles are measured in the sketch frame, counter-clockwise from sketch +x, in degrees.

- **circle**, n segments: vertex k = center + r * (cos(360*k/n), sin(360*k/n)), for k = 0..n-1.
- **arc**, n segments: a0 is the angle of start - center, and s the angle of end - center minus a0, brought
  into 0 < s < 360. The n+1 vertices are `start` itself, then center + r * (cos(a0 + s*k/n), sin(a0 + s*k/n))
  for k = 1..n-1, then `end` itself. An arc of one segment is its chord.

The area between a centre and n chords that span s degrees is (n/2) * r^2 * sin(s/n), and the chords are
2 * n * r * sin(s/(2n)) long together.

### Profiles

Everything here works on the **straight segments** made by the rule above, never on the true curves. A hole
whose polygon stays inside is fine even if its true circle would not, and outlines whose chords cross are an
error even if their true curves do not.

1. Take all lines, arcs and circles that are not construction.
2. **Join** the ends of lines and arcs. Ends are one node if they have the same point id, or if their points
   are at most 1e-6 mm apart, directly or through a chain of such ends. The node lies at the one of its points
   that is listed first in `entities`. Constraints are not consulted: `coincident` joins nothing by itself, its
   coordinates do.
3. Every node must have exactly two ends. One is an open profile, three or more a branch. A curve with both
   ends in one node is an error too. So the loops are unique, and each circle is one more loop. An arc is
   walked backwards where its loop needs that; its vertices stay the same.
4. There must be at least one loop, and each needs at least 3 vertices.
5. No contact: any two segments, of one loop or of two, must be more than 1e-6 mm apart, unless they are
   neighbours in the loop. Neighbours may be in line but must not fold back: the far end of each is more than
   1e-6 mm from the other. Every segment is longer than 1e-6 mm. This excludes crossing, touching, repeated
   and zero-area outlines.
6. A loop's depth is the number of other loops around it. Even depth is solid, odd is a hole, to any depth.
   The direction a loop is drawn in means nothing. Several separate outer loops are legal and make one solid
   in several pieces.

Any fault in steps 2 to 5 is `E_PROFILE`. The pad fails as a whole; no loop is silently dropped.

### Pad

`h` is required, `h2` defaults to 0. Both are >= 0 and their sum is > 0, else `E_INVALID`; either may be 0.
The solid fills the heights w = offset - h2 to offset + h over the solid part of the profile, placed by the
plane table above.

A pocket is a pad and a `subtract` with that pad as a tool; nothing in the file marks it. To cut down from a
face, put the sketch at the face, set `h2` to the depth and `h` to a little more than 0, such as 1 mm, so that
the tool leaves the solid instead of ending exactly on its face.

### Constraints

    { "id": "k1", "type": "distance", "refs": ["p1", "p2"], "value": 30, "driving": true }

`value` is in mm, for `angle` in degrees. It is required where the table lists one and ignored elsewhere.
`driving` defaults to true. With `driving: false` a constraint of any type contributes no equation. It is a
reference dimension: its `value` may be missing and is never read, and an app shows the measured size.

Symbols: p, q, m are points. L is a line from its `a` to its `b`, standing for the whole infinite line, with
d = b - a. K is a circle or an arc, always meaning the full circle, with centre C and radius R; an arc's R is
|start - C|. u x v = u.x*v.y - u.y*v.x, and u . v is the dot product. The signed distance of p from L is
s(p, L) = d x (p - a) / |d|, positive on the left. A solver brings each residual to 0.

| type | refs, in this order | value | residual |
|---|---|---|---|
| coincident | p, q | | q.x - p.x; q.y - p.y |
| point_on | p, L | | s(p, L) |
| | p, K | | \|p - C\| - R |
| horizontal | L | | d.y |
| | p, q | | q.y - p.y |
| vertical | L | | d.x |
| | p, q | | q.x - p.x |
| parallel | L1, L2 | | (d1 x d2) / (\|d1\| \|d2\|), so opposite directions are parallel too |
| perpendicular | L1, L2 | | (d1 . d2) / (\|d1\| \|d2\|) |
| equal | L1, L2 | | \|d2\| - \|d1\| |
| | K1, K2 | | R2 - R1 |
| tangent | L, K | | \|s(C, L)\| - R |
| | K1, K2 | | outside: \|C2 - C1\| - (R1 + R2); inside: \|C2 - C1\| - \|R1 - R2\| |
| | L, K, p | | d . (p - C) / (\|d\| \|p - C\|) |
| | K1, K2, p | | (p - C1) x (p - C2) / (\|p - C1\| \|p - C2\|) |
| symmetric | p, q, L | | s((p + q)/2, L); d . (q - p) / \|d\| |
| | p, q, m | | m.x - (p.x + q.x)/2; m.y - (p.y + q.y)/2 |
| midpoint | p, L | | p.x - (a.x + b.x)/2; p.y - (a.y + b.y)/2 |
| fix | p | | p.x - x0; p.y - y0, where (x0, y0) is p when the solve starts |
| distance | p, q | > 0 | \|q - p\| - value |
| | p, L | > 0 | \|s(p, L)\| - value |
| distance_x | p, q | any | q.x - p.x - value |
| distance_y | p, q | any | q.y - p.y - value |
| radius | K | > 0 | R - value |
| diameter | K | > 0 | 2R - value |
| angle | L1, L2 | any | angle from d1 counter-clockwise to d2, minus value, in **radians**, brought into -pi..pi |

- **Every arc adds one equation**, with no constraint in the file: |end - C| - |start - C| = 0.
- **Sides are kept.** The sign of s in `tangent` (L, K) and `distance` (p, L), the choice of outside or
  inside, and the sign of R1 - R2 are read from the coordinates at which the solve starts and hold until it
  ends: the residual uses that sign times s, not |s|. A sign of 0 counts as +. Outside or inside is whichever
  residual is nearer to 0, outside on a tie. To change side, an app moves the points first.
- **Tangent at a joint needs the third ref.** Where two curves meet in a point, the two-ref residual is at an
  extreme: its derivatives vanish or only repeat the arc equation, and a solver stalls and miscounts. p must
  be an end point, by id, of one of the two curves. The constraint sets only the direction there: that p lies
  on both curves must come from shared ids, `coincident` or `point_on`. Two refs for curves that share an end
  point id are `E_INVALID`. Ends that meet through another constraint need the third ref too, but a reader
  need not detect that.
- `angle` uses the stored directions of the lines. A line that points into the corner instead of out of it
  changes the value by 180. Write values in -180 < value <= 180; readers accept any, modulo 360.
- `distance` 0 is not allowed; use `coincident` or `point_on`.
- **An unknown `type`** is kept as it is and ignored, whatever its other fields hold; only its `id`, and that
  `type` is a string, are checked. The file opens and evaluates normally. That sketch must not be solved, so
  its geometry and constraints are read-only in this app until the user deletes the constraint, and the app
  says so. Everything else in the document stays editable.
- For a known type, a wrong number or kind of refs, a ref that is no entity of this sketch, a repeated ref, or
  a missing or bad `value` is `E_INVALID`. `driving: false` lifts only the rule about `value`.
- **Stored coordinates that do not satisfy the constraints** are not an error. The reader uses them, may warn,
  and moves nothing until the user edits that sketch.

### Solving

The unknowns are x and y of every point and r of every circle, construction and unused ones included.
Residuals are compared as they are: mm for lengths, plain numbers for directions, radians for `angle`.

- **Solved** means that every residual, the arc equations included, is at most **1e-8** in size, and that the
  sketch is still valid (no line or radius has shrunk to 1e-6 mm). Solvers should aim lower, near 1e-12. The
  limit is far below 1e-6 so that ends held by `coincident` always join.
- If the start is already solved, nothing moves, not even in the last digit.
- `fix` holds a point where the edit left it. To move a fixed point, change its coordinates, then solve.
- An under-constrained sketch has many solutions. Any is valid; start from the present coordinates and stay
  close to them.
- If solving fails, the app keeps the last solved coordinates and never writes those of the failed attempt.
  It then refuses the edit, or keeps the constraint with `driving: false`.
- An app that changes a constraint's value by any route solves that sketch before saving.

**Degrees of freedom, redundant, conflicting.** J holds the derivatives of all residuals by all unknowns, one
row per residual, with the arc rows and both `fix` rows. Divide each row by its length; a row shorter than
1e-12 is zero. The rank counts the singular values, or the pivots, above 1e-6.

- **dof** = number of unknowns - rank(J), at the solved coordinates.
- **Redundant**: in a solved sketch, every constraint whose rows can all be removed without lowering rank(J).
  Two equal dimensions are both listed: *either* can go, not both at once. A constraint with only one of its
  two rows superfluous is not listed.
- **Conflicting**: when there is no solution, minimise the sum of the squared residuals from the same start,
  with sides kept and `fix` as ordinary rows. Once that has settled, every constraint with a residual above
  1e-4 is conflicting. This names all that take part, not only the last one added.
- Arc equations belong to no constraint and are never listed.

### Rounding or bevelling a sketch corner

An app's fillet and chamfer tools for a sketch make ordinary entities and constraints. Nothing in the file marks
them, no capability is needed, and any reader of sketches opens the result.

The operation names two lines, L1 and L2, and a fillet radius r with `segments`, or chamfer lengths d along L1
and d2 along L2 (default d). E1 and E2 are the ends of L1 and L2 at the corner: one point id, or two ids that a
driving `coincident` joins directly. u1 and u2 are the unit vectors from the corner to the other end of each line.

It is **refused**, and nothing changes, for the first of these reasons that applies:

| reason | when |
|---|---|
| locked | the sketch holds a constraint of unknown type |
| unsolved | the stored coordinates do not satisfy the constraints; solve first |
| corner | L1 or L2 is not a line or is construction; they do not share exactly one corner as above (ends that are only close do not count); or another curve that is not construction ends in E1 or E2 |
| angle | \|u1 x u2\| < sin 1 degree: the lines are nearly in line, or folded back |
| size | r, d, d2 or a setback is <= 1e-6 mm, or a line would keep <= 1e-6 mm. A corner cannot use up a whole line |
| tangent | a `tangent` with three refs names E1 or E2 as its joint together with L1 or L2 |

The setback of a fillet is t = r * (1 + u1 . u2) / |u1 x u2| on both lines, which is r / tan(half the angle).

1. **New points** T1 = E1 + t * u1 and T2 = E1 + t * u2 (chamfer: d and d2 instead of t). L1 ends in T1 instead of
   E1, L2 in T2 instead of E2. Both keep their id, their direction from `a` to `b` and their other end.
2. **The corner points stay**, with their coordinates, and get `point_on` [E1, L1] and `point_on` [E2, L2].
3. **Fillet**: a centre point C, r away from both lines on the inner side; an arc around C, from T1 to T2 if
   u1 x u2 < 0, else from T2 to T1; `tangent` [L1, arc, T1], `tangent` [L2, arc, T2] and `radius` [arc] = r.
   **Chamfer**: a line from T1 to T2; `distance` [E1, T1] = d and `distance` [E2, T2] = d2.
4. **`equal` and `midpoint` that name L1 or L2**, driving or not, now name a new construction line instead: the
   full side, from L's old `a` to its old `b`. It is made only for a line that needs it.

Every other constraint stays as it is. So a size measured to the corner is still measured to the sharp corner,
`fix` still holds it, and `horizontal`, `angle` and the like see the same infinite lines. No old point moves, all
residuals are met without solving, and the **degrees of freedom and the redundant constraints are the same as
before**: the new sizes are driving, so they add no freedom.

A later edit of a size is an ordinary solve. Whether the new curve hits something else is not checked here; a pad
of such a sketch is `E_PROFILE`.

### Rounded and bevelled rims (`rims`)

    { "id": "r1", "type": "round", "input": "pad1", "at": "top", "r": 2, "segments": 6 }
    { "id": "b1", "type": "bevel", "input": "r1", "at": "bottom", "d": 1, "d2": 3, "sides": ["l1", "l2"] }

These treat the outline of a **prism** where its walls meet an end face, or where they pass the sketch plane. The
result is a solid like any other. `fillet` and `chamfer` stay reserved for edges in general.

- `input` is an earlier `box`, `cylinder`, `extrude` or `pad`, or an earlier `round` or `bevel`. That makes a chain
  down to one prism. Any other input, a transform or a boolean too, is `E_INVALID`. Treat edges first, move and
  combine afterwards. The input stays usable by itself.
- `at` is one of these. Widths are those of the material: under `top` a hole gets wider, under `mouth` narrower.

| `at` | where | the solid |
|---|---|---|
| top | the end at +h of a pad; z = h, or the box's z+ | gets narrower towards the end |
| bottom | the end at -h2 of a pad; z = 0 | gets narrower towards the end |
| mouth | the sketch plane of a pad | gets wider from below up to the plane, and stays so up to +h |
| foot | the sketch plane of a pad | gets wider from above down to the plane, and stays so down to -h2 |

- **Pockets and bosses.** Subtracting a pad with a `mouth` rounds or bevels the opening of a pocket whose sketch
  lies on the face. Rounding the `bottom` of a pocket's pad rounds the inner edge of its floor. A union with a pad
  that has a `foot` fills the inner edge around a boss.
- One chain may hold `top` or `mouth`, not both; `bottom` or `foot`, not both; and not `mouth` with `foot`. Only a
  pad has `mouth` and `foot`. Everything else is `E_INVALID`.
- `r`, `d` and `d2` are > 0. d and r are measured into the end face, d2 along the wall. `segments` is required,
  1..1024, and counts the steps of the quarter circle.
- `loops` or `sides`, not both, choose edges; without them all loops are taken. Each is a non-empty list of
  different strings. `loops`, for pads only, takes every whole loop that has one of the named entities in it.
  `sides` takes single walls, by the names of the face table without `side:`: an entity id for a pad; "0", "1",
  ... for an extrude, where edge k runs from point k to the next **in the list as written**; `x-` `x+` `y-` `y+` for
  a box; `side` for a cylinder. An arc or circle is one side.
- **Prefer `loops` for whole outlines**: it still fits after a corner of the sketch has been rounded, when `sides`
  would leave out the new arc.

**Sections.** Turn every loop of the prism so that the material is on its left. An inset x moves the line of an
edge to the left by x, a negative x to the right. Selected edges take the inset, the others 0. Each corner goes to
the point where the moved lines of its two edges meet. For unit directions u1 and u2 of the edges before and after
corner p, their left normals n = (-u.y, u.x), and their insets x1 and x2, that point is

    p + x1 * (n1 + n2) / (1 + n1 . n2)            if x1 = x2; also right for edges that are in line
    p + (x1 * u2 - x2 * u1) / (u1 x u2)           otherwise

This is the **corner rule**: neighbouring rims meet in a mitre, and a rim whose neighbour is not selected runs out
through the plane of that neighbour. There are no ball corners.

**Levels.** Let y be the distance from the end face (for mouth and foot from the sketch plane) towards the
untreated middle. The rim is made of straight pieces between these (inset, y):

- bevel: (0, d2), (d, 0)
- round, n = `segments`: (r * (1 - cos(90*k/n)), r * (1 - sin(90*k/n))) for k = 0..n

For `mouth` and `foot` the inset is negated, and past the plane it stays at its last value.

**Solid.** One section at every level, one flat four-sided face per edge between neighbouring sections, and the
first and last section as end faces. All rims of a chain are applied together to the prism, so their order means
nothing. The two end faces need **separate triangulations**: the triangles of one section can overlap in another.

**Faults** when the root needs the feature, in this order. A document that has them opens and can be saved.

1. The sketch has no profile: `E_PROFILE`.
2. A name in `loops` or `sides` is no edge of the outline, for example because the line was deleted or is
   construction now: `E_BROKEN_REF`. Never treat the others alone.
3. The rims do not fit: `E_RIM`, naming the round or bevel. They fit when
   - no loop has two rims at the same end (different loops may have different ones);
   - more than 1e-6 mm of untreated wall is left between the two rims, or between a rim and the far end. So two
     rounds of h/2 do not fit;
   - no selected edge runs straight on, |u1 x u2| <= 1e-6, into one that is not selected;
   - the **widest section** of each treated end, the one with the full insets, is still the same outline: every edge
     runs in its old direction and is longer than 1e-6 mm, step 5 of "Profiles" holds, and each loop lies inside
     the same other loops as before. The last point catches a hole that has passed right through a thin wall. The
     sections between need no test.

So a corner arc must have more radius than an inward rim on it, and a side that joins an arc smoothly cannot be
treated without the arc.

**Not covered**, because no rule gave the right answer in every case: edges that a boolean made (except by `mouth`,
`foot` and a pocket's `bottom`), edges of spheres, edges after a transform, different sizes on edges that meet, and
ball corners. The upright edges of a pad are done in its sketch; those of a box need a pad instead of the box.

Face names, as provisional as the table below: the faces of a rim belong to the `round` or `bevel` and are called
`rim:<side>`; all others keep the name they have on the prism.

### Face references (`refs`, later)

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

### Version 2

More folders, each separate so that apps without the capability still pass.

**`fixtures/cad-v2/`**, for cores with the `sketch` capability: laid out and judged like `fixtures/cad/`, plus
`area`, the surface area of the whole solid, within 1e-3 relative. `error` is the code only; the wording is up
to the app.

**`fixtures/cad-v2-solve/`**, for apps with a sketch solver. One file per case: `sketch` (a sketch feature that
is solved as stored), `edit`, and `expected`.

- `edit` is null (solve what is there); or `id` and `set`, new field values for that entity or constraint; or
  `add`, a constraint to append. Apply it, then solve from the resulting coordinates.
- `expected.status` is `solved` or `conflicting`.
- `solved`: every residual is at most `residual_limit`, `dof` matches, and `redundant` matches as a set
  (`conflicting` is empty). `coordinates` lists every number that has only one possible answer near the start;
  each must be met within 1e-6. A number that is not listed is free, and only the residuals judge it. With
  `unchanged` true nothing needed solving: all numbers are listed and must be exactly the stored ones.
- `conflicting`: the solver reports failure, leaves the coordinates alone, and `conflicting` matches as a set.

**`fixtures/cad-v2-rims/`**, for cores with the `rims` capability: laid out and judged like `fixtures/cad-v2/`.

**`fixtures/cad-v2-corners/`**, for apps that round or bevel sketch corners. One file per case: `sketch`,
`operation` (`type` `fillet` or `chamfer`, `lines` [L1, L2], and `r` with `segments`, or `d` and perhaps `d2`), and
`expected`.

- `expected.status` is `refused` with a `reason` from the table, or `done` with the resulting `sketch`, its `dof` and
  `redundant`. Old ids and coordinates must match exactly. Ids and order of new things are free: match new points by
  place within 1e-9 mm, and other new things by type, refs and numbers.
- `then` lists edits of the resulting sketch, each with an `edit` and an `expected` as in `cad-v2-solve`.

`tools/check_edges.py` is the reference reader for these two folders. `tools/check_sketches.py` is a small reader
and solver written from this file, which checks `cad-v2` and `cad-v2-solve`. Both are references to read, not apps:
they are slow, and evaluate only what the fixtures need.

### STL

Binary STL export: little-endian float32, millimetres, header starts with `pocketcad`, computed normals.
