# fidelity_gate — Phase 3: Visual Metrics

## Objective
Implement visual fidelity metrics using rendered views of 3D assets. This phase establishes a 8-camera rig, deterministic headless rendering via OSMesa, and perceptual similarity scoring (SSIM, LPIPS).

## Phase 3.0: Plan

### Public Functions (src/fidelity_gate/metrics_visual.py)
```python
def make_camera_rig(mesh: trimesh.Trimesh) -> List[CameraPose]: ...
def render_views(mesh: trimesh.Trimesh, rig: List[CameraPose]) -> np.ndarray: ...
def ssim_score(ref_path: Path, candidate_path: Path) -> float: ...
def lpips_score(ref_path: Path, candidate_path: Path) -> float: ...
def dists_score(ref_path: Path, candidate_path: Path) -> Tuple[None, str, str]: ...
```

### Camera Rig Geometry (8 Views)
The rig is centered at the mesh AABB centroid.
`r = 2.0 * max_extent` where `max_extent` is the largest half-dimension of the AABB.

| Index | Type | Position | Up Vector |
|-------|------|----------|-----------|
| 0 | +X | (r, 0, 0) + C | (0, 1, 0) |
| 1 | -X | (-r, 0, 0) + C | (0, 1, 0) |
| 2 | +Y | (0, r, 0) + C | (0, 0, 1) |
| 3 | -Y | (0, -r, 0) + C | (0, 0, 1) |
| 4 | +Z | (0, 0, r) + C | (0, 1, 0) |
| 5 | -Z | (0, 0, -r) + C | (0, 1, 0) |
| 6 | Iso 1| r·(1, 1, 1)/√3 + C | (0, 1, 0) |
| 7 | Iso 2| r·(-1, -1, 1)/√3 + C | (0, 1, 0) |
*C = AABB Centroid*

**Intrinsics**:
- Vertical FOV: 60°
- Aspect Ratio: 1:1
- Resolution: 256 × 256
- Near: 0.01
- Far: 10 * r

### Determinism Strategy
LPIPS and Torch operations introduce non-determinism. We lock them down at module load:
- `torch.use_deterministic_algorithms(True)`
- `torch.manual_seed(0)`
- `os.environ["PYTHONHASHSEED"] = "0"`
- `torch.set_num_threads(1)` (Force single-thread for bit-exactness on CPU)
- `AlexNet` weights (pinned via `lpips` package version)
- `PYGLET_HEADLESS=1` and `PYOPENGL_PLATFORM=osmesa` (Landed in Phase 2)

### Seal Table Format
The gate is passed when `tests/seal_visual.py` produces the following pattern:

| Test Case | SSIM (↑) | LPIPS (↓) | DISTS |
|-----------|----------|-----------|-------|
| **identical** (hash) | 1.00000000 | 0.00000000 | UNVERIFIED |
| **resaved** (indep) | > 0.90 | < 0.05 | UNVERIFIED |
| **deformed** (indep) | < SSIM(resaved) | > LPIPS(resaved) | UNVERIFIED |

*Note: Due to rotational symmetry of the sphere fixtures, the margin may be tight.*

## Proposed Changes

### [Component] src/fidelity_gate/

#### [MODIFY] [metrics_visual.py](file:///home/zkaedi/zkaedi-fidelity-forge/src/fidelity_gate/metrics_visual.py)
- Implement `CameraPose` dataclass.
- Implement `make_camera_rig`.
- Implement `render_views` using `pyrender.OffscreenRenderer` (OSMesa).
- Implement `ssim_score` using `skimage.metrics.structural_similarity`.
- Implement `lpips_score` using `lpips.LPIPS(model='net-lin', net='alex')`.
- Implement `dists_score` as a stub returning `(None, "UNVERIFIED", "dists backend not installed")`.
- Add `_content_hash` short-circuits.

#### [MODIFY] [__init__.py](file:///home/zkaedi/zkaedi-fidelity-forge/src/fidelity_gate/__init__.py)
- Re-export the 5 new functions.
- Ensure `PYGLET_HEADLESS` is set before imports.

### [Component] tests/

#### [NEW] [test_metrics_visual.py](file:///home/zkaedi/zkaedi-fidelity-forge/tests/test_metrics_visual.py)
- Unit tests for rig creation.
- Unit tests for rendering (shape, range).
- Identity tests (hash short-circuit).
- Determinism tests (two calls = same result).

#### [NEW] [seal_visual.py](file:///home/zkaedi/zkaedi-fidelity-forge/tests/seal_visual.py)
- Script to generate the 3-row seal table.

#### [MODIFY] [conftest.py](file:///home/zkaedi/zkaedi-fidelity-forge/tests/conftest.py)
- Ensure all fixtures are available for visual tests.

## Verification Plan

### Automated Tests
1. `pytest tests/test_metrics_geometry.py -v` (Regression check)
2. `pytest tests/test_metrics_visual.py -v` (New tests)
3. `python tests/seal_visual.py` (Generate table)
4. Compare `seal_visual.py` runs for bit-exactness.

### Manual Verification
- Visual check of rendered frames (optional, if we want to debug).
- Confirming the seal table margins are logical.
