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

### Rounded and bevelled corners and edges (version 2, capability `rims`)

All four apps make their own meshes for prisms and hand them to Manifold for booleans (cad-rust to a Rust port of
it). None has a B-rep kernel. So the scope is what can be built exactly as a mesh, before any boolean.

| Topic | Considered | Decision | Why |
|---|---|---|---|
| Sketch corners in the file | a corner entity, or plain entities | Plain entities and constraints | No format change; every reader of sketches opens the result |
| Old corner point | delete it and drop its constraints, or keep it | Keep it, `point_on` both lines | Sizes to the corner survive, and degrees of freedom stay the same |
| `equal`, `midpoint` on a cut line | drop, keep on the shorter line, or move to the full side | Move to a construction line along the full side | A square stays a square |
| Corners with arcs | allow | Refuse | Needs another construction with several solutions; later |
| Which solid edges | any edge by cutters and booleans; end outlines of prisms | Outlines of prisms, and the same at the sketch plane | See below |
| Construction | cut the prism with tools, or stack moved outlines | Stack of sections | Exact points without a boolean; closed-form volume and area |
| Edges of pockets and bosses | names of edges after a boolean | `mouth` and `foot` on the pad before the boolean | Needs no names that survive booleans, which are still provisional |
| Reference to an edge | mesh index, pair of faces, or sketch entity | Entity id, or edge name of a primitive, plus `at` | Stable while the model is edited; a lost name is an error, never another edge |
| Corners between edges | ball, mitre | Mitre | The planes and quarter cylinders really meet there while the upright edge is sharp; no extra surface |
| Unselected neighbour | stop short, or run out | Run out through its plane | Follows from the same rule for corners |
| Steps of a round | per full circle, or per quarter | Per quarter, 1..1024, points on the true curve | Like arcs: no rounding rule |
| Too large | shrink to fit, drop edges, or error | `E_RIM` | A silently smaller rim is a wrong part |
| When faults count | validation or evaluation | Evaluation, only when the root needs it | Changing a height or deleting a line must not make a file unopenable |
| Which sections to test | all, or the widest | The widest, with the loops still inside each other as before | See below |
| Two full rounds that meet (h/2 each) | join the levels, or refuse | Refuse | Equality of sums of doubles would differ between apps |
| Names | `fillet`, `chamfer`, `dressup` | `round`, `bevel`, `rims` | The reserved names stay free for edges in general |

**Why not edges in general.** A wedge cut along an edge is right only if its ends are right. In a trial with
Manifold, on the top edge of a plate that ends against a taller block, a wedge 1 mm too long at that end removed
44.5 instead of 40 mm3, because it cut into the block; one 0.0001 mm too short at the open end left a sliver there.
So every end needs to know the faces that meet there, by names that survive booleans, and that is not settled.

**Why the widest section is enough.** This is a test result, not a proof. Of 40,000 random outlines with random holes,
insets and selected edges, 15,395 had a widest section without contact. In 15,335 of them the loops also lay inside
each other as before, and none of those had a fault in any of 39 sections in between. In the other 60 a loop had
passed through another one; all 60 had such a fault.

**Tried on kernels**: the meshes of all valid `cad-v2-rims` fixtures, with their booleans, in Manifold 4.0.0
(WebAssembly) and in manifold-rust 0.19.10. All came out closed, with volume and area within 1e-14 relative. The
native Manifold 4.0.0 of cad-swift and cad-kotlin is the same version, but was not tried with these meshes.

Left for later: corners between a line and an arc, corners that use up a line, ball corners, different sizes on
edges that meet, and edges made by booleans.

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
