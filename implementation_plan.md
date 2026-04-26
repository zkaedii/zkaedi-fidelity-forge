# fidelity_gate — Phase 4: Topology Metrics

## Background

Implement four public functions in `src/fidelity_gate/metrics_topology.py`:
- `quad_ratio(path: Path) -> float`
- `edge_flow_regularity(path: Path) -> float`
- `non_manifold_edge_count(path: Path) -> int`
- `tri_quad_mix(path: Path) -> Tuple[float, float]`

Phase 4 relies purely on algorithmic properties of the mesh geometry graph. There are no torch/neural network dependencies, and no rendering required. Pure `trimesh` and `numpy`.

## Pre-Resolved Methodology

1. **Seal-table architecture**: Unlike Phase 2/3 (which used identical/resaved/deformed rows for a single fixture), Phase 4 uses a per-fixture × per-metric grid. This prevents trivial row collapse for topology metrics (e.g., all sphere fixtures are 100% triangles).

2. **Quad detection**: Trimesh always triangulates upon load. To recover quad fractions, we must parse the source file:
    - `.obj`: Direct file read. Count `f` lines with 3 vs 4 vertices. Faces with >4 vertices (ngons) fold into the triangle bucket.
    - `.glb` (and others): GLTF does not natively store quads. Automatically returns `0.0` or `(1.0, 0.0)`.

3. **edge_flow_regularity**: Measures standard deviation of edge lengths normalized by mean:
    - `regularity = 1.0 - (std(edge_lengths) / mean(edge_lengths))`, clamped to `[0.0, 1.0]`.

4. **non_manifold_edge_count**: Uses Trimesh's `mesh.edges_sorted`. Boundary edges (shared by 1 face) and non-manifold edges (shared by >2 faces) are both considered non-manifold for Euclidean consistency. Count is `np.sum(counts != 2)`.

## Proposed Changes

### `src/fidelity_gate/metrics_topology.py`
Implement the four public functions using the pre-resolved logic.

### `src/fidelity_gate/__init__.py`
Export the four new public functions in `__all__`.

### `tests/test_metrics_topology.py`
Implement a 13-test suite covering:
- `quad_ratio` across formats.
- `edge_flow_regularity` value ranges and fixture orderings.
- `non_manifold_edge_count` values for sphere and non-manifold fixtures.
- `tri_quad_mix` properties (sum to 1.0, pure cases).
- Determinism.

### `tests/seal_topology.py`
Create the script to generate the Phase 4 seal table per the specified per-fixture grid.

### `docs/phase5_fixture_spec.md` (BONUS)
Write the 200-400 line design doc specifying the fixture upgrades needed for Phase 5 (to resolve the sphere symmetry collapse observed in Phase 3), recommending one of three candidate paths.

## Verification Plan

### Automated Tests
- Run `pytest tests/test_metrics_geometry.py tests/test_metrics_visual.py -v` (Must stay 25/25).
- Run `pytest tests/test_metrics_topology.py -v` (13+ tests).

### Manual Verification
- Execute `seal_topology.py` twice to confirm bit-identical output determinism.
- Review `phase5_fixture_spec.md` for logic and thoroughness.

## Open Questions
None. The user has pre-resolved all edge-cases and fixture gaps (all 3 fixtures exist).

## Phase 4 Forensic Findings (recorded during execution)

### Phase 4.1 — quad_ratio
- `quad_mesh.obj` contains non-UTF-8 bytes in its header comment
  (Windows-1252 encoded "2×2 quad grid"). Implementation uses
  `errors='ignore'` on `open()`. Phase 5 fixture corpus should
  standardize on UTF-8 encoding throughout.
- Fixture is 9 verts / 4 quad faces in source / 8 tris after triangulation.

### Phase 4.2 — edge_flow_regularity
- Metric operates on **post-triangulation** edge geometry, not source-file
  face connectivity. For a 2×2 quad grid, trimesh introduces √2 diagonal
  edges that pull regularity from a hypothetical 1.0 down to ~0.83.
  This is the correct semantic — the metric measures the actual mesh as
  rendered, not modeler intent.
- Empirical seal values:
  - sphere_reference.glb: 0.934998
  - sphere_deformed.glb:  0.638959 (32% drop, cross-validates with SSIM)
  - quad_mesh.obj:        0.837471 (post-triangulation)
  - tri_mesh.glb:         0.935488

### Phase 4.3 — non_manifold_edge_count
- `nonmanifold.glb` is a minimal T-junction — 6 verts, 8 faces, exactly
  1 edge with face-incidence != 2. Cleaner than the 5-vert/3-face spec
  in the original dispatch; better representative of real-world
  non-manifold bugs.
- `quad_mesh.obj` (open 2×2 grid) returns 8 — the 8 perimeter boundary
  edges. Confirms the metric counts boundaries (count==1) alongside
  true non-manifold edges (count>2), as specified.
- All closed manifold fixtures (sphere_*, tri_mesh.glb) return 0.

### Phase 4.4 — tri_quad_mix
*To be filled after execution.*

### Phase 4.5 — Seal Table
*To be filled after execution.*

### Phase 4.6 — Test Suite
*To be filled after execution.*
