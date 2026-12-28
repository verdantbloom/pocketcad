# pocketcad

Free, open source 3D tools for the browser and the phone. Two apps, four implementations each.

Try them in the browser:

- CAD: https://cad.verdantbloom.bar (TypeScript), https://cad-rust.verdantbloom.bar (Rust)
- Mesh modeling: https://mesh.verdantbloom.bar (TypeScript), https://mesh-rust.verdantbloom.bar (Rust)

Status: first versions of all eight apps are built and pass the shared fixtures for their family.
All four CAD apps edit, save and export STL, and have constrained sketches with pad and pocket. They
round and bevel sketch corners and the outlines of prisms, not edges in general. mesh-node, mesh-rust, mesh-kotlin and mesh-swift edit, save and export GLB. The two Swift apps
have only run in the Simulator, not on a real iPhone or iPad.

| | Browser, TypeScript | Browser, Rust + WASM | iPhone/iPad, Swift | Android, Kotlin |
|---|---|---|---|---|
| Parametric CAD (FreeCAD-style) | [cad-node](https://github.com/verdantbloom/pocketcad-node) | [cad-rust](https://github.com/verdantbloom/pocketcad-rust) | [cad-swift](https://github.com/verdantbloom/pocketcad-swift) | [cad-kotlin](https://github.com/verdantbloom/pocketcad-kotlin) |
| Mesh modeler (Blender-style) | [mesh-node](https://github.com/verdantbloom/pocketmesh-node) | [mesh-rust](https://github.com/verdantbloom/pocketmesh-rust) | [mesh-swift](https://github.com/verdantbloom/pocketmesh-swift) | [mesh-kotlin](https://github.com/verdantbloom/pocketmesh-kotlin) |

Each app is its own repo, included here as a submodule:

    git clone --recurse-submodules https://github.com/verdantbloom/pocketcad

## Shared by all tracks

- [SPEC.md](SPEC.md): the CAD document format (`.pcad`)
- [MESH-FORMAT.md](MESH-FORMAT.md): the mesh document format (`.pmesh`)
- [RECONCILIATION.md](RECONCILIATION.md): how the eight proposals were settled, and what each track must change
- `fixtures/`: documents with expected results that every core must pass
- `fixtures/cad-v2`, `fixtures/cad-v2-solve`: the same for sketches and pads (format version 2)
- `fixtures/cad-v2-rims`, `fixtures/cad-v2-corners`: rounded and bevelled edges of solids, and corners of sketches
- `tools/make_fixtures.py`: writes the fixtures; `--check` verifies them, the version 2 ones also with separate
  small readers and a solver, `tools/check_sketches.py` and `tools/check_edges.py`

The two format files win over anything in a track folder. Each track's SHARED.md is its original proposal,
kept for the record. RESEARCH.md holds sources and marks what was not verified.

## Not settled

- Building the iOS apps needs macOS. The Swift cores can be built and tested on Linux.
- Rounding and bevelling is settled for sketch corners and for the outlines of prisms. Fillets on edges in general,
  and STEP, are planned only in cad-node; the other CAD tracks use mesh kernels.

## Licence

0BSD. Third-party dependencies keep their own licences.
