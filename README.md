# pocketcad

Free, open source 3D tools for the browser and the phone. Two apps, four implementations each.

Try the browser CAD app: https://cad.verdantbloom.bar

Status: first versions of five apps are built and pass the shared fixtures for their family.
cad-node and cad-rust edit, save and export STL. cad-kotlin and cad-swift are viewers with STL export; no
editing yet. mesh-node edits, saves and exports GLB. mesh-rust, mesh-swift and mesh-kotlin are specifications only.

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
- `tools/make_fixtures.py`: writes the fixtures; `--check` verifies them

The two format files win over anything in a track folder. Each track's SHARED.md is its original proposal,
kept for the record. RESEARCH.md holds sources and marks what was not verified.

## Not settled

- Building the iOS apps needs macOS. The Swift cores can be built and tested on Linux.
- Fillets and STEP are planned only in cad-node; the other CAD tracks use mesh kernels.

## Licence

0BSD. Third-party dependencies keep their own licences.
