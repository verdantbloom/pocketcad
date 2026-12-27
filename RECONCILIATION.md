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
