# fidelity_gate — Task Checklist (Module 1 of 6)

## Phase 0 — Plan  ← APPROVED
- [x] Read PRIME ensemble fusion skill (η/γ/β/σ shape confirmed)
- [x] Write `task.md` and `implementation_plan.md`

## Phase 1 — Repo skeleton — PASS ✓
- [x] `git init`
- [x] `pyproject.toml`
- [x] `src/fidelity_gate/__init__.py`
- [x] `src/fidelity_gate/exceptions.py`
- [x] `src/fidelity_gate/canary.py` (stub)
- [x] `src/fidelity_gate/metrics_geometry.py` (stub)
- [x] `src/fidelity_gate/metrics_visual.py` (stub — OSMesa deferred to function call)
- [x] `src/fidelity_gate/metrics_topology.py` (stub)
- [x] `src/fidelity_gate/composite.py` (stub)
- [x] `src/fidelity_gate/verdict.py` (stub)
- [x] `src/fidelity_gate/registry.py` (stub)
- [x] `src/fidelity_gate/cli.py` (stub)
- [x] `tests/__init__.py`
- [x] `tests/conftest.py`
- [x] `canaries/sealed/.gitkeep`
- [x] `runs/.gitkeep`
- [x] `README.md`
- [x] `uv sync --python 3.11` passes (79 packages, Python 3.11.15 via uv managed)
- [x] **Gate PASSED**: `import fidelity_gate; print(sorted(__all__))` exits 0
- [x] **CLI help gate PASSED**: all flags listed correctly
- Note: Python 3.14 only on system; uv fetched Python 3.11.15 (open3d has no cp314 wheel)
- Note: OSMesa not present on Windows; lazy import defers check to function call time

## Phase 2 — Geometry metrics — PASS ✓ (corrected re-dispatch)
- [x] `src/fidelity_gate/_hashing.py` — SHA-256 utility, private module
- [x] `metrics_geometry.py` — independent seeds restored (P: seed, Q: seed+1)
- [x] Content-hash short-circuit at top of `chamfer_distance` and `fscore`
- [x] Docstring notes: noise floor, τ calibration, sampling independence
- [x] `conftest.py` — `sphere_reference_obj_path` fixture (same geo, different bytes)
- [x] `tests/test_metrics_geometry.py` — 11 corrected tests (11 passed)
- Post-mortem: same-seed phantom closure — paired-displacement ≠ Chamfer.
  Green test validated broken metric. Fixed: independent seeds + hash short-circuit.
- **Gate PASSED** `pytest tests/test_metrics_geometry.py -v` — 11 passed in 1.87s

## Environment Migration — PASS ✓
- [x] Migrated from Windows (NTFS) to WSL2 (ext4: /home/zkaedi/zkaedi-fidelity-forge)
- [x] Fixture byte-parity: SHA-256 matched for all 6 files
- [x] Windows baseline seals: 0.00000000 / 0.00080014 / 0.00152885
- [x] WSL2 post-migration seals: 0.00000000 / 0.00080014 / 0.00152885 (BIT-EXACT MATCH)
- [x] Determinism verified: run 1 == run 2
- [x] Geometry gate: 11 passed in WSL2
- [x] `preflight()`: PASSED (after libglu1-mesa + PYGLET_HEADLESS=1 fix)
- [x] Windows tree archived to `D:\_stego\archive\`

## Phase 3 — Visual metrics — PASS ✓ (sealed at d6110aa, tag phase-3-sealed)
- [x] `metrics_visual.py` full: 8-camera rig, render_views, lpips_score, ssim_score, dists_score (stub)
    - [x] Phase 3.1: `make_camera_rig` (8 views: 6 cardinal + 2 iso)
    - [x] Phase 3.2: `render_views` (OSMesa, deterministic) — render sha256 1d1f953a7a46155f
    - [x] Phase 3.3: `ssim_score` (scikit-image, hash short-circuit) — SSIM(deformed)=0.64072858
    - [x] Phase 3.4: `lpips_score` (AlexNet/CPU, deterministic setup) — LPIPS(deformed)=0.55072927
    - [x] Phase 3.5: `dists_score` (stub returns UNVERIFIED tuple)
    - [x] Phase 3.6: `tests/seal_visual.py` (3-row table)
- [x] `tests/test_metrics_visual.py` green (14 tests); LPIPS(identical) == 0.0 exactly
- [x] Pyopengl override 3.1.10 (lockfile-legal via [tool.uv.override-dependencies])
- **Gate PASSED**: 25/25 tests (11 geometry + 14 visual)
- Forensic findings:
  - Visual 'resaved' row collapses onto 'identical' (1.0 SSIM, 0.0 LPIPS)
    — GLB and OBJ render bit-identically. Phase 5 needs asymmetric fixture.
  - torchvision 'pretrained' kwarg deprecation from lpips internals;
    tagged with # TODO(lpips-deprecation)
  - AlexNet weights cached at ~/.cache/torch/hub/checkpoints/ (244 MB);
    cross-machine reproducibility requires SHA-256 pin (Phase 6 work)

## Phase 4 — Topology metrics (in progress)
- [x] Phase 4.0: Fixture audit (quad_mesh.obj, tri_mesh.glb, nonmanifold.glb verified present)
- [x] Phase 4.0a: Fixture generation (skipped — all fixtures exist)
- [x] Phase 4.1: `quad_ratio` — pure-tri = 0.0, pure-quad = 1.0 ✓
- [x] Phase 4.2: `edge_flow_regularity` — sphere_ref=0.935, deformed=0.639 (32% drop) ✓
- [x] Phase 4.3: `non_manifold_edge_count` — sphere=0, nonmanifold.glb=1, quad_mesh.obj=8 (boundary) ✓
- [/] Phase 4.4: `tri_quad_mix` — in progress
- [ ] Phase 4.5: `tests/seal_topology.py` (per-fixture × per-metric grid)
- [ ] Phase 4.6: `tests/test_metrics_topology.py` (~13 tests)
- [ ] Phase 4.7: BONUS — `docs/phase5_fixture_spec.md` design doc
- [ ] Phase 4.8: Final regression — 37+ tests passing
- Forensic findings recorded in implementation_plan.md

## Phase 5 — Composite + verdict + canary + registry
- [ ] `composite.py` full: PRIME-weighted score, asset-class weights
- [ ] `verdict.py` full: PASS/FAIL/UNVERIFIED, SealedRecordError
- [ ] `canary.py` full: SHA-256, append-only seal log
- [ ] `registry.py` full: JSONL audit log
- [ ] `tests/test_canary_seal.py`, `test_composite.py`, `test_verdict.py` green
- **Gate:** full suite passes

## Phase 6 — CLI dry-run
- [ ] `cli.py` full: evaluate subcommand with --asset, --ground-truth, --asset-class, --output, --seal
- [ ] `tests/fixtures/sphere_reference.glb` and `sphere_deformed.glb`
- [ ] Deterministic JSONL output
- **Gate:** paste JSONL line

## Phase 7 — Honest summary
- [ ] README "Known limitations of v0.1" section
- **Gate:** human accepts
