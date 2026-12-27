# Reconciliation of the eight format proposals

Inputs: the SHARED.md in each track folder. Outcome: SPEC.md (CAD) and MESH-FORMAT.md (mesh).

## CAD

| Topic | Proposals | Decision | Why |
|---|---|---|---|
| Sphere bands | floor(n/2), min 2: node, swift. ceil(n/2): rust, kotlin | ceil(n/2) | No special case at n=3. Even n is identical either way |
| Bounding-box tolerance | four variants | 1e-3 * expected diagonal | Works at 0; two tracks proposed exactly this |
| Empty boolean | error: node. Legal: others | Legal inside, error at root | Majority; no empty STL |
| Single-input boolean | needs 2: node. Identity: others | Identity | Majority |
| Closing point repeated | rust accepts, others reject | Reject | Majority |
| Expressions | string: node, kotlin. Object: rust, swift | String | Shortest; numeric fields never hold strings otherwise |
| Curve tessellation | chord tolerance: rust. Exact: node. Explicit: swift, kotlin | Explicit segments; `exact` reserved | Same vertices in every app |
| Pocket | feature: rust, kotlin. Pad + subtract: swift. Op on extrude: node | Pad + subtract | One boolean path |
| Sketch geometry | inline coordinates: node. Shared points: others | Shared points | Majority |
| Solved coordinates stored | all four | Yes | No track needs a solver to open a file |
| Face names | all four, differing words | One table, plus node's hint | Provisional until proven through booleans |
| Private data | ext, x-, extras | `ext` | Two of four |

### First sketching round (version 2, capability `sketch`)

SPEC.md had a one-page draft. These decisions close it. Names in the draft were kept, so it is `fix`, not `fixed`.

| Topic | Before | Decision | Why |
|---|---|---|---|
| Plane offset | object with base and offset: node, swift. Missing in the draft | `offset` beside `plane`, along the normal | Keeps the draft's plain string; works for datum planes later |
| Missing capability | no code | `E_UNSUPPORTED`, checked before validation | An app can say "needs a newer app" instead of "broken file" |
| Profile faults | validation error or evaluation error | `E_PROFILE`, only when the root needs the pad | Half-drawn sketches must be savable |
| Open chains | ignored if some loop is closed: swift. Error: others | Error | A dropped chain is a silent wrong part |
| Joining ends | shared ids: rust, swift. Not said: others | Shared id or within 1e-6 mm; constraints not consulted | A reader without a solver sees the same loops |
| What is tested for crossing | not said | The straight segments, not the true curves | It is the solid that is built; same answer everywhere |
| Touching outlines | not said | Error | Corner contact gives a solid that is not closed under section 4 |
| Arc steps | per full circle: kotlin. Per arc: swift | Per arc, 1..1024 | Follows the draft; no rounding rule needed |
| Arc end radius | not said | Must agree within 1e-6 mm; start radius is used | One tolerance for the whole sketch |
| Pad heights | h > 0 only, or a direction: others | h and h2 both >= 0, not both 0 | Cutting down from a face needs no sign rule |
| Solved limit | 1e-6: node, rust, swift. 1e-9: kotlin | 1e-8 | Must be well below the joining distance, or solved sketches could fall open |
| Tangent at a joint | not said | Third ref names the joint | With two refs the `slot-radius` case counts 4 degrees of freedom instead of 0 |
| Signs and sides | rust: taken from the start | Same, for every type with two sides | One answer per edit without extra fields |
| Redundant | order of rows: swift. Removal test: rust | Removal test, lists all that could go | Does not depend on order or pivoting |
| Conflicting | non-zero residual at the least-squares end: rust. Dependent rows: swift | Least-squares end | Also names impossible triangles, where no rows depend on each other at the start |
| Unknown constraint type | not said | Kept and ignored; that sketch is not solved | The solid does not depend on it, but an edit could break it |
| Unknown entity type | not said | Error | The solid would depend on it |
| Fixtures | one folder | `cad-v2` and `cad-v2-solve` beside `cad` | Every runner reads only its `fixtures/cad` folder, so version 1 apps are not affected |

Left for later: revolve, sketch on a face, projected edges, splines, expressions, distance between two parallel
lines or to a circle, and an angle of one line to the x axis (use a construction line).

Where a track's own text differs, SPEC.md wins:

- cad-node: inline coordinates, arcs given by angles, sub-points such as `e1.start`, the `plane` object, the
  name `cad.sketch`, and an extrude that takes a sketch are all out. A solver library's own lists of redundant and
  conflicting constraints may follow other definitions; compare them with the solver cases before relying on them.
- cad-rust: lower-case plane names, chord-tolerance arcs, `symmetric` and `base` on a pad, and the `pocket`
  feature are out. The limit for solved is 1e-8, not 1e-6.
- cad-swift: the `plane` object, `reference: true` (now `driving: false`), `profiles` on a pad, the capability
  `sketch-solve`, and ignoring open chains are out. Substituting `fix` and `coincident` before solving is fine,
  but the counts and sets must come out as if they were ordinary rows.
- cad-kotlin: `kind` and `of` are `type` and `refs`; `segments` sits on each curve, not on the sketch; `direction`
  and `taper` on a pad are out.

## Mesh

| Topic | Proposals | Decision | Why |
|---|---|---|---|
| Field names | node, adopted by swift; rust and kotlin differ | node's | Already shared by two tracks |
| Container | JSON: node, rust, swift. JSON + binary: kotlin | JSON in v1 | Majority; binary is scheduled once load times are measured |
| Extension | .pocketmesh: node, swift. .pmesh: rust, kotlin | .pmesh | Tie; shorter |
| Rotation | Euler: node, rust, swift. Quaternion: kotlin | Euler degrees | Majority; matches CAD |
| Reals | double: node, swift. float32: rust, kotlin | Doubles in file, float32 compute allowed | Both kinds of core can pass |
| Modifier levels | swift, similar in rust | Levels 1 and 2 | Phones can ship before a native boolean |
| Crease | ignored: node, swift. Blend: rust. 1.0 only: kotlin | Stored, ignored in v1 | No checked source for a rule |
| Quad diagonal | shorter: node, swift. Fixed: kotlin. Free: rust | Shorter, v0-v2 on tie | Better on bent quads |
| CAD import | baked: node, swift, kotlin. Linked object: rust | Baked, original kept in `source` | Majority; nothing is lost |

## What each track must change in its own SPEC.md when building

- cad-node: sphere bands, single-input and empty booleans, point-based sketches, cutting through subtract.
  `exact`, fillets and STEP remain its own extras.
- cad-rust: string expressions, explicit segments instead of chord tolerance, no `pocket` feature, reject a
  repeated closing point.
- cad-swift: sphere bands, string expressions, `ext`/`params` names.
- cad-kotlin: no `pocket`, `groove` or `hole` feature types in the file, `ext` instead of `extras`.
- mesh-node: `.pmesh` extension, boolean and solidify are level 2.
- mesh-rust: node's field names, baked CAD import, no crease evaluation, weld/bevel/decimate move to v2.
- mesh-swift: `.pmesh` extension only.
- mesh-kotlin: JSON container, Euler rotation, node's field names, materials by id, slots on the object.

## Licensing notes

The owner chose 0BSD for all of the project's own code. Dependencies keep their own licences and notices.
cad-node plans two LGPL parts (OpenCascade via occt-wasm, and planegcs), which stay LGPL; the other tracks
plan none.
