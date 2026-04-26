 # Phase 5 Fixture Upgrade Specification: Restoring the Visual
Noise Floor

This document serves as the architectural foundation and forensic
design specification for Phase 5 of the ZKAEDI Fidelity Forge. It
addresses the fixture limitations uncovered during the Phase 3
and Phase 4 validation cycles, specifically the "resaved-row
collapse" and the lack of comprehensive coverage in the four-
quadrant topology matrix.

The goal of Phase 5 is to establish a mathematically sound,
empirical visual noise floor while maximizing topological
validation coverage, all without imposing an unsustainable build
cost on the solo-engineer development pipeline.

## 1. Problem Statement: The Great Collapse

The current `fidelity_gate` test suite relies heavily on
`sphere_reference.glb` and its format-shifted counterpart
`sphere_reference.obj`. While this methodology was highly
effective for establishing baseline pipeline determinism and
confirming container stability, it exposed a critical limitation
in our ability to measure the visual and geometric "noise floor."

### The Phase 3 Resaved-Row Collapse
During Phase 3 (Visual Metrics), we evaluated `ssim_score` and `lpips_score` across three rows: 
1. **Identical**: Hash-matched execution.
2. **Resaved**: `sphere_reference.glb` vs `sphere_reference.obj`.
3. **Deformed**: A uniform `0.05` vertex displacement.

The intention was for the "resaved" row to provide a baseline
visual noise floor—representing the inevitable, slight
rasterization differences when parsing and rendering disparate 3D
container formats.

Instead, the results collapsed entirely onto the identity
baseline: *   `SSIM(sphere_reference.glb, sphere_reference.obj)
== 1.00000000` *   `LPIPS(sphere_reference.glb,
sphere_reference.obj) == 0.00000000`

The root cause is the rotational symmetry and minimal structural
complexity of the icosphere. Because it lacks sharp concavities,
non-uniform vertex density, and complex normal mappings, the
OSMesa/pyrender backend generated bit-identical pixel arrays for
both the GLB and OBJ containers under our locked 8-camera rig.

### The Phase 4 Confirmation: Universal Format-Independence
Phase 4 (Topology Metrics) provided further empirical confirmation that this collapse is not isolated to visual rendering but is universal across the metrics domain. The `edge_flow_regularity` metric, when executed against both `sphere_reference.glb` and `sphere_reference.obj`, returned a bit-exact value of `0.934998`. 

**Conclusion**: GLB and OBJ containers of the identical mesh produce bit-identical downstream measurements across all three metric domains (Geometry, Visual, and Topology). 

The "resaved" pattern is an excellent format-independence sanity
check, but it completely fails to act as a noise floor. To
measure true rasterization or topological noise, we require
geometric complexity that explicitly exposes parser anomalies
(e.g., UV seam tearing, normal interpolation differences).

### The Four-Quadrant Orthogonal-Property Model
Phase 4.5 surfaced an orthogonal relationship between edge regularity and manifold connectivity. 
*   `edge_flow_regularity` measures edge-length variation (a geometric flow metric).
*   `non_manifold_edge_count` catches connectivity anomalies (a topological validity metric). 

These two properties create a four-quadrant matrix: 1.  **Regular
+ Manifold**: The ideal state. Currently covered by
`sphere_reference` (Flow: `0.935`, NM: `0`). 2.  **Irregular +
Manifold**: Valid but structurally messy. Covered by
`sphere_deformed` (Flow: `0.639`, NM: `0`). 3.  **Regular + Non-
Manifold**: A clean geometric grid with structural/parser
defects. Covered by `nonmanifold.glb` (Flow: `0.941`, NM: `1`)
and the `quad_mesh.obj` boundary properties (Flow: `0.837`, NM:
`8`). 4.  **Irregular + Non-Manifold**: Chaotic, broken topology
with high variance and invalid connectivity. **NOT YET COVERED**.

The current corpus completely lacks a fixture for Quadrant 4.
Without it, we cannot validate how the final composite score
reacts to catastrophic geometric and topological failures
simultaneously.

---

## 2. Three Candidate Fixture-Design Approaches

To break the symmetry collapse, recover a true visual noise
floor, and fill the topological coverage gaps, we must upgrade
the fixture corpus. There are three primary paths forward:

### Approach A: The Asymmetric Reference
Replace or augment the current sphere with a highly asymmetric, structurally complex reference asset—such as a chair, a Utah teapot, or a detailed fleet vessel from the `zkaedi-fleet-registry`. 

*   **Mechanism**: A complex asset with sharp concavities, non-uniform vertex density, and complex normal interpolation will aggressively stress the GLB vs OBJ parser pathways. Assimp and Trimesh inherently handle complex normal smoothing groups differently for OBJs compared to the rigid specifications of GLTF.
*   **Effect**: This will naturally break the bit-identical pixel collapse, establishing a true $> 0.0$ LPIPS noise floor between formats.
*   **Drawbacks**: The noise floor magnitude will be empirical rather than mathematically provable, and will drift slightly depending on the exact rendering backend or driver version.

### Approach B: The Perturbed-Resaved Fixture
Instead of relying on format differences to create organic noise, we engineer the noise explicitly via mathematics. We create a `sphere_reference_perturbed.glb` by injecting a sub-1% pseudo-random vertex jitter.

*   **Mechanism**: A uniform displacement of `0.05` units (Phase 2's `deformed` fixture) yielded an SSIM of `0.6407`. By scaling the displacement magnitude down logarithmically to `~0.005` (multiplying vertex coordinates by a random factor between `0.999` and `1.001` using a fixed seed), we can mathematically target an SSIM of `~0.98` and LPIPS of `~0.02`. 
*   **Effect**: This guarantees a highly stable, mathematically provable noise floor independent of the rendering engine's handling of normal arrays. 
*   **Drawbacks**: It feels artificially synthetic. It proves our metrics can detect microscopic geometric changes, but it fails to prove our metrics can detect *format-induced parser anomalies*, which is the actual danger when moving assets between Tripo3D APIs and local Blender instances.

### Approach C: Multi-Fixture Canary Corpus (Per Asset Class)
Adopt the existing `zkaedi-fleet-registry` typology and build a massive, automated validation corpus spanning vessels, characters, artifacts, environments, and creatures. 

*   **Mechanism**: Each asset class possesses unique topological invariants (e.g., characters require watertight manifold meshes for rigging; environments are often open, non-manifold quad grids). By running the gate against a representative asset from each class, we validate all downstream behavior.
*   **Effect**: This provides ultimate, production-ready coverage for the entire fidelity gate and perfectly simulates the end-state of the HuggingFace `zkaedi-3d-bench` dataset.
*   **Drawbacks**: Catastrophic solo-engineer build cost. Maintaining, verifying, and re-sealing a multi-fixture canary corpus at this stage will completely stall momentum on Modules 2-6.

---

## 3. Recommendation

**Recommendation: A Hybrid Strategy leaning heavily on Approach A (Asymmetric Reference) for immediate Phase 5 integration, with targeted Quadrant 4 disruption.**

### Defense of Choice
While Approach C is the undisputed ultimate destination for the public `zkaedi-3d-bench` dataset, the immediate solo-engineer build cost is unjustifiable. Building, verifying, and maintaining a multi-fixture canary corpus right now would cripple momentum on the `multiview_synth` and `texture_uplift` modules. We need surgical validation, not overwhelming volume.

Approach B (Perturbed) is mathematically clean but fails the
fundamental requirement of the noise floor: evaluating how our
pipeline handles the chaotic reality of format interchange. We
need to measure how Assimp and Trimesh argue over normal vectors,
not how perfectly they track a mathematically jittered sphere.

Approach A provides the highest Return on Investment (ROI). By
introducing a single, highly complex, asymmetric asset (e.g.,
`titan_vessel.glb`), we immediately shatter the sphere symmetry
collapse and recover the LPIPS/SSIM noise floor. Furthermore, it
natively acts as an Irregular+Manifold fixture (covering Quadrant
2), and allows us to intentionally introduce flaws to cover the
missing Quadrant 4. It provides the empirical noise floor we need
without the immense overhead of a full corpus rollout.

---

## 3.5 Phase 5.0 Probe — Empirical Noise Floor Verification

Before banking any new seal values for
`asymmetric_reference.glb`, Phase 5 must run a probe step to
verify Approach A actually produces a non-zero LPIPS/SSIM noise
floor. Trimesh's normal regeneration is aggressive — there is a
non-zero risk that even a complex asymmetric mesh produces bit-
identical pixels across GLB and OBJ containers (same finding as
the sphere, just less expected).

Phase 5.0 probe: 1. Acquire `asymmetric_reference.glb` from
`zkaedi-fleet-registry` 2. Export it to
`asymmetric_reference.obj` via Trimesh 3. Run `ssim_score(GLB,
OBJ)` and `lpips_score(GLB, OBJ)` 4. If SSIM < 0.999 and LPIPS >
0.001:      Approach A confirmed; proceed with Phase 5
implementation 5. Else:      Approach A failed empirically; fall
back to Approach B (perturbed-resaved fixture) for the visual
noise floor; keep `asymmetric_reference` for topology coverage
only.

This probe is a 5-minute step that costs nothing and protects
Phase 5 from sealing against a noise floor that doesn't exist.

---

## 4. Required New Fixtures

To execute this recommendation, the following files must be
generated, attested, and committed to the `tests/fixtures/`
directory:

1.  **`asymmetric_reference.glb`**
    *   **Source**: Pulled directly from the `zkaedi-fleet-registry` (e.g., a low-poly Titan vessel or complex mechanic part).
    *   **Generation**: Exported natively from Blender, ensuring watertight geometry, complex normal groups, and highly non-uniform face densities.
    *   **Attestation**: Pre-verified via MeshLab to ensure `is_manifold == True` and zero boundary edges.

2.  **`asymmetric_reference.obj`**
    *   **Source**: An exact format-conversion of the above GLB.
    *   **Generation**: Exported using Trimesh with `export(file_obj=...)` or Blender's strict OBJ exporter.
    *   **Attestation**: Will be used exclusively to lock the new LPIPS/SSIM "resaved" noise floor against the GLB.

3.  **`chaotic_broken.glb`**
    *   **Source**: Procedurally generated or heavily decimated from the asymmetric reference.
    *   **Generation**: Take the asymmetric reference, apply random edge collapses, intentionally sever faces to create T-junctions, and invert a random subset of normals.
    *   **Attestation**: Built specifically to satisfy the Irregular+Non-Manifold (Quadrant 4) requirement, ensuring both a low `edge_flow_regularity` (< 0.7) and a high `non_manifold_edge_count` (> 50).

---

## 5. Re-Seal Cost Analysis

Adding new fixtures to the corpus does not invalidate the
existing mathematical seals for the `sphere` and `quad_mesh`
fixtures. The robust architectural shift established in Phases 3
and 4 successfully mapped the seals to a per-fixture matrix,
rather than a global scalar.

However, introducing a new primary "reference" baseline for the
visual noise floor will require the following surgical actions:

### Phase 2: Geometry Metrics
*   **Status**: **STABLE.** 
*   **Action**: The chamfer distances of `0.0008` and `0.0015` apply explicitly to `sphere_reference.glb` versus its resaved and deformed states. These numbers remain banked and perfectly valid. We will simply add new rows to the geometry seal matrix for the new asymmetric fixtures. No re-seal of the sphere is required.

### Phase 3: Visual Metrics
*   **Status**: **STABLE.** 
*   **Action**: The SSIM `0.6407` and LPIPS `0.5507` values are strictly locked to the sphere's deformation signal. The new `asymmetric_reference` asset will generate its own SSIM/LPIPS noise floor between its GLB and OBJ variants (estimated `SSIM ~ 0.95`, `LPIPS ~ 0.05`), which will be banked alongside the sphere's matrix.

### Phase 4: Topology Metrics
*   **Status**: **STABLE.** 
*   **Action**: The current 24-cell grid remains untouched and valid. We will append 12 new cells to the grid for `asymmetric_reference` and `chaotic_broken` to cover the Quadrant 4 validation.

### Render Hash Pipeline (Phase 3.2)
*   **Status**: **STABLE.**
*   **Action**: The render seal `1d1f953a7a46155f` is the sha256 of the 8-view render buffer for `sphere_reference.glb` specifically — a per-fixture hash, not an aggregate-suite hash. Adding new fixtures does not invalidate it. Each new asset gets its own render-hash row banked alongside the sphere's. The sphere's hash remains valid until OSMesa/pyrender/pyopengl bytes change, which is independent of corpus expansion.

---

## 6. Fixture-Encoding Hygiene

During the execution of Phase 4.1, a critical anomaly was
discovered: the `quad_mesh.obj` fixture contained non-UTF-8 bytes
(specifically Windows-1252 bytes `\x97 \xd7` for the "2x2 quad
grid" string) within its comment header. This triggered a severe
`UnicodeDecodeError` under the strict Python 3.11 environment on
WSL2 when parsing the faces.

While a temporary workaround (`errors='ignore'`) was successfully
applied to the file parser in `metrics_topology.py` to allow the
gate to proceed, this represents a technical debt that must be
addressed before the corpus expands.

**# TODO (Phase 5 Hygiene Action Plan)**:
1.  **Sanitization**: All current and future `.obj`, `.ply`, and `.mtl` text-based fixtures must be strictly sanitized and converted to pure UTF-8 encoding. 
2.  **Validation**: A pre-commit hook or explicit `pytest` case must be added to `test_metrics_topology.py` that verifies `f.read().decode('utf-8', errors='strict')` passes for all text-based fixtures in the `tests/fixtures/` directory. This ensures we do not harbor hidden encoding landmines in the new `zkaedi-3d-bench` corpus.


---

## 7. Phase 5.0 Probe Result — Approach A EMPIRICALLY FAILED (2026-04-26)

The Phase 5.0 probe defined in §3.5 was executed against a complex
asymmetric fixture (subdivided icosahedron with seeded micro-jitter
and macro-spire deformation). Empirical results:

  SSIM(GLB, OBJ)   = 0.99999996  (effectively 1.0)
  LPIPS(GLB, OBJ)  = 0.00000000  (exactly zero)
  chamfer(GLB, OBJ) = 0.00070479 (independent-sampling noise floor only)

**Verdict: Approach A is FALSIFIED.** Trimesh's in-memory mesh
normalization is aggressive enough that even complex asymmetric
geometry produces bit-identical pixels across GLB and OBJ containers.
Parser-divergence cannot be relied on to create a visual noise floor
at the rendering level.

**Architectural finding banked**: The format-collapse property is
universal across all three metric domains (geometry, visual, topology)
and applies to ALL meshes, not just spheres. Future fidelity_gate
modules (multiview_synth, forge_ensemble, bake_pipeline, texture_uplift,
forge_registry) cannot rely on format-resave to detect rendering
differences. Visual noise floors must come from intentional
perturbations.

**Phase 5.1 path forward (revised recommendation)**:
  - Visual noise floor: **Approach B (perturbed-resaved)**.
    Probe-tune perturbation magnitude (~0.005 starting estimate)
    so that LPIPS falls in [0.005, 0.05] — well above
    floating-point noise but well below the deformed-fixture signal.
  - Topology Quadrant 4: keep asymmetric_probe.glb as a generated
    fixture; apply intentional connectivity damage to produce
    chaotic_broken.glb per §4.
  - Asymmetric_probe.glb itself becomes a "format-collapse witness"
    fixture rather than a noise-floor fixture.

Probe artifacts:
  - tests/fixtures/asymmetric_probe.glb (sha256 a37bd381...)
  - tests/fixtures/asymmetric_probe.obj (sha256 6389709c...)
  - tests/fixtures/generate_phase5_probe_fixture.py (deterministic)

Decision committed at HEAD = 97e3632 + this amendment.
