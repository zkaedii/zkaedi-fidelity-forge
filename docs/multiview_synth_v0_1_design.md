# multiview_synth v0.1 — Module Design Document

**Module:** `multiview_synth` (Module 2 of 6 in ZKAEDI Fidelity Forge)
**Version:** 0.1.0
**Status:** Production-ready, GPU-verified (RTX 5070 Laptop, commit `a403aeb`)
**Sealed:** 2026-04-26 — tag `module2-phase2-sealed`

---

## 1. Module Position

```
Tripo raw .glb
    ↓
fidelity_gate   ← Module 1 (SEALED)
    ↓
multiview_synth ← Module 2 (THIS MODULE)
    ↓
forge_ensemble  ← Module 3 (downstream)
    ↓
bake_pipeline   ← Module 4 (downstream)
    ↓
texture_uplift  ← Module 5 (downstream)
    ↓
forge_registry  ← Module 6 (downstream)
```

`multiview_synth` is the novel-view synthesis layer. It accepts a single reference
image (or path) and returns 6 consistent multi-angle views at canonical Zero123++
v1.2 camera angles. These views are the primary input to Module 3 (3D reconstruction).

---

## 2. Public API Surface

The public surface is exactly 6 names. Downstream modules import ONLY from
`multiview_synth` — never from submodules directly.

```python
from multiview_synth import (
    MultiviewProvider,   # ABC — the interface contract
    MockProvider,        # CPU-only, byte-equal determinism, CI baseline
    LocalProvider,       # Zero123++ v1.2, CUDA, vendored pipeline (lazy)
    MultiviewResult,     # frozen dataclass — unified synthesis output
    MultiviewConfig,     # frozen dataclass — generation configuration
    ViewMeta,            # frozen dataclass — per-view camera parameters
)
```

### `MultiviewProvider` (ABC)
Abstract base class that every provider must implement. Three abstract methods:
- `provider_id() -> str` — unique identifier string for this provider + version
- `synthesize(input_image, config) -> MultiviewResult` — generate 6 views
- `is_available() -> bool` — check if this provider can currently run (never raises)

### `MockProvider`
Deterministic CPU-only provider using NumPy gradient images. No GPU, no network,
no heavy dependencies. The CI baseline — always `is_available() == True`. See
§3 (Determinism Contract) for byte-equality guarantees.

### `LocalProvider`
Zero123++ v1.2 wrapper using the vendored pipeline. Requires CUDA + diffusers.
Lazy-loaded — module-level import succeeds without torch/diffusers installed.
VRAM check: requires ≥ 6 GB free at synthesis time. See §6 (Toolchain Pins) for
the exact install path.

### `MultiviewResult`
Frozen dataclass containing the unified output from any provider:
```python
@dataclass(frozen=True)
class MultiviewResult:
    images: list[Image.Image]   # 6 PIL images (RGBA or RGB)
    views: list[ViewMeta]       # 6 camera descriptors, 1:1 with images
    provider_id: str            # e.g. "zero123pp-v1.2", "mock"
    seed: int                   # seed actually used
    is_deterministic: bool      # True only for MockProvider
    config: MultiviewConfig     # config that produced this result
    extra: dict                 # provider-specific metadata (model_id, etc.)
```

Invariant enforced in `__post_init__`: `len(images) == len(views) == 6`.
Any provider that violates this raises `ValueError` at result construction.

### `MultiviewConfig`
Frozen dataclass for generation parameters:
```python
@dataclass(frozen=True)
class MultiviewConfig:
    num_views: int = 6          # LOCKED to 6 in v0.1
    seed: int = 42
    image_size: int = 320       # output width == height (square)
    guidance_scale: float = 4.0 # diffusion CFG (LocalProvider only)
```

`num_views != 6` raises `ValueError` in `__post_init__` — the N=6 contract
is enforced at the data model level, not at the provider level.

### `ViewMeta`
Frozen dataclass for per-view camera parameters:
```python
@dataclass(frozen=True)
class ViewMeta:
    index: int           # 0-based, within the 6-view set
    azimuth_deg: float   # degrees, 0 = front
    elevation_deg: float # degrees, 0 = horizon
    fov_deg: float = 30.0
```

### Constants
```python
CANONICAL_AZIMUTHS: tuple[float, ...] = (30.0, 90.0, 150.0, 210.0, 270.0, 330.0)
CANONICAL_ELEVATIONS: tuple[float, ...] = (20.0, -10.0, 20.0, -10.0, 20.0, -10.0)
NUM_VIEWS: int = 6
```

These are the exact camera parameters emitted by Zero123++ v1.2. MockProvider
mirrors them. Any future provider must produce views at these angles or declare
incompatibility explicitly.

---

## 3. Determinism Contract

| Property | MockProvider | LocalProvider |
|---|---|---|
| **Same seed guarantee** | ✅ | ✅ |
| **Byte-equal across runs** | ✅ | ❌ (CUDA non-determinism) |
| **Structurally equal** | ✅ | ✅ |
| **`is_deterministic` flag** | `True` | `False` |

**Byte-equal** is defined as: `r1.images[i].tobytes() == r2.images[i].tobytes()`
for all i in 0..5. This compares the **raw pixel buffer** (PIL mode + uint8 array),
NOT encoded PNG bytes. `Image.tobytes()` is Pillow-version-independent — it does
not invoke any codec. Equivalent to `np.array(img).tobytes()`.

**Structural equality** (LocalProvider guarantee): same `len(result.images)`,
same `result.views` (identical camera angles), same `result.provider_id`,
same `result.seed`. Pixel values are not bit-identical across CUDA runs.

**Input fingerprinting in MockProvider**: The mock output is a function of both
the seed AND the input image, via `_input_fingerprint()` — a sum-of-bytes over
a 32×32 thumbnail. This prevents tests from accidentally passing because mock
ignores its input.

---

## 4. View Count Contract

**v0.1:** `NUM_VIEWS = 6`, fixed. `MultiviewConfig(num_views=N)` for N ≠ 6
raises `ValueError` at construction. Providers that don't natively produce 6
views must declare incompatibility — no padding, no resampling.

**v0.2 relaxation path:** Variable view counts may be introduced with:
1. An explicit `MultiviewConfig` field change (not a default change)
2. Deprecation notice in `known_limitations_v0_1.md`
3. Downstream module (Module 3) validation that variable input is handled

The Zero123++ canonical grid is 3×2 = 6 tiles. Any future provider with a
different native count (e.g., SV3D's 21 orbital views) must either:
- Subsample to 6 at the canonical angles, OR
- Declare `num_views != 6` and wait for v0.2.

---

## 5. Provider Lazy-Loading Mechanism

`LocalProvider` requires `torch` + `diffusers` which are heavy optional dependencies.
The package uses Python's `__getattr__` hook on the module object to defer the import:

```python
# src/multiview_synth/__init__.py

_LAZY_PROVIDERS = {"LocalProvider": "multiview_synth.local_provider"}

def __getattr__(name: str):
    if name in _LAZY_PROVIDERS:
        try:
            import importlib
            mod = importlib.import_module(_LAZY_PROVIDERS[name])
            return getattr(mod, name)
        except (ImportError, ModuleNotFoundError):
            raise AttributeError(
                f"multiview_synth.{name} requires additional dependencies. "
                f"Install with: uv pip install -e '.[multiview-local]'"
            )
    raise AttributeError(f"module 'multiview_synth' has no attribute {name!r}")
```

**Effect:**
- `from multiview_synth import MultiviewProvider, MockProvider` — works on any
  Python 3.11+ system, no torch/diffusers required
- `hasattr(multiview_synth, 'LocalProvider')` — returns `True` when
  `local_provider.py` exists and `False` (not raises) when diffusers is missing
- `LocalProvider()` — only fails (with `AttributeError`) when deps absent

`local_provider.py` itself uses `from __future__ import annotations` and
`TYPE_CHECKING` guard for torch type hints, ensuring the module file is parseable
even without torch installed.

---

## 6. Toolchain Pin Rationale

The torch+CUDA stack is fully pinned in `pyproject.toml`. This is not optional
hardening — it is required for reproducible builds. Four Module 2 lessons drove
this decision (documented in `zkaedi-antigravity-prompts` skill):

**Lesson 1 — Pin the full torch+CUDA stack from line one.**
Relying on `pip install torch` post-`uv sync` causes uv to revert to whatever
the resolver picks (often a CUDA version mismatching the host driver). Mixed
cu12+cu13 installs produce `ncclDevCommDestroy` undefined-symbol crashes.
Prescription: pin `torch==X.Y.Z+cuNNN`, `torchvision`, `triton`, AND every
`nvidia-*-cu12` transitive package by exact version. Add `[tool.uv.sources]`
with an explicit pytorch wheel index.

**Lesson 2 — Vendor HuggingFace `custom_pipeline=` code, never proxy through it.**
`DiffusionPipeline.from_pretrained(..., custom_pipeline=X)` is fragile across
diffusers minor versions. The `_get_pipeline_class` resolver has breaking changes.
Network dependency at model-load time. Prescription: copy upstream `pipeline.py`
into repo, add 5-line provenance header, load directly as
`VendoredClass.from_pretrained(model_id)`.

**Lesson 3 — Use `pytest.fixture(scope="module")` for any test loading >1 GB to VRAM.**
Per-test model instantiation causes the second test's `is_available()` VRAM
check to false-negative (prior load still in CUDA cache). Only first test runs.
Prescription: module-scope fixture, single `is_available()` call.

**Lesson 4 — Set `CUBLAS_WORKSPACE_CONFIG=:4096:8` in repo-root `conftest.py`.**
An upstream module (LPIPS metrics) flips `torch.use_deterministic_algorithms(True)`
globally. Every subsequent CuBLAS op RuntimeErrors: "operation is not deterministic."
This surfaces only under full repo regression, not isolated file runs.
Prescription: `conftest.py` at repo root with
`os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")`.

---

## 7. Manifest Schema v0.1

The CLI writes `manifest.json` to the output directory:

```json
{
  "manifest_schema_version": "0.1",
  "result": {
    "provider_id": "mock",
    "seed": 42,
    "is_deterministic": true,
    "num_views": 6,
    "image_size": [320, 320],
    "views": [
      {"index": 0, "azimuth_deg": 30.0, "elevation_deg": 20.0, "fov_deg": 30.0},
      {"index": 1, "azimuth_deg": 90.0, "elevation_deg": -10.0, "fov_deg": 30.0},
      {"index": 2, "azimuth_deg": 150.0, "elevation_deg": 20.0, "fov_deg": 30.0},
      {"index": 3, "azimuth_deg": 210.0, "elevation_deg": -10.0, "fov_deg": 30.0},
      {"index": 4, "azimuth_deg": 270.0, "elevation_deg": 20.0, "fov_deg": 30.0},
      {"index": 5, "azimuth_deg": 330.0, "elevation_deg": -10.0, "fov_deg": 30.0}
    ],
    "config": {
      "num_views": 6,
      "seed": 42,
      "image_size": 320,
      "guidance_scale": 4.0
    },
    "extra": {}
  }
}
```

**Schema notes:**
- `manifest_schema_version`: string, currently `"0.1"`. Downstream consumers
  must check this before parsing `result`.
- `result`: the output of `MultiviewResult.to_dict()`. No PIL.Image objects —
  images are saved as `view_0.png` through `view_5.png` adjacent to the manifest.
- `image_size`: `[width, height]` of each view PNG. Always square in v0.1.
- `extra`: provider-specific metadata. For LocalProvider: includes `model_id`,
  `grid_size`, `native_tile_size`.

**CLI command:**
```bash
python -m multiview_synth synth \
    --provider {mock,local} \
    --input PATH \
    --out DIR \
    [--seed N]          # default: 42
    [--image-size N]    # default: 320
```

Exit codes: `0` = success, `1` = user error (bad input, provider unavailable),
`2` = synthesis runtime error.

**Smoke fixture:** `tests/fixtures/synth_smoke_input.png` — 128×128 RGB PNG
generated via `numpy.random.default_rng(42).integers(0, 255, (128, 128, 3))`.
Seed 42 matches `MultiviewConfig` default for forensic reproducibility.

---

## 8. Known Limitations

### 8.1 No Hosted Provider in v0.1

**Status:** Explicitly deferred. Every fal.ai 3D endpoint (Trellis, Hunyuan3D v2,
Hunyuan3D Mini, Hyper3D Rodin) outputs GLB meshes — not multi-view images.
Using any of these as a `MultiviewProvider` would create a tautological test loop:

```
multiview_synth (Module 2) → [hypothetical hosted provider] → GLB
                                                                ↓
forge_ensemble (Module 3)  → 3D reconstruction → GLB  ←  input is already GLB
```

Module 3 reconstructs 3D from multi-view images. If Module 2 outputs a GLB,
Module 3's signal is contaminated by the prior reconstruction step — you'd be
reconstructing from a reconstruction.

**v0.2 candidates:**
- Replicate: `jd7h/zero123plusplus` — true image→6-view images, correct shape
- HuggingFace Inference Endpoint: self-hosted, zero tautology risk
- NOT fal.ai until they add a native multiview-image (not GLB) endpoint

### 8.2 N=6 Fixed

`MultiviewConfig(num_views=N)` for N ≠ 6 raises `ValueError`. SV3D (21 orbital
views) is not supported at default config — VRAM requirements (~12–17 GB) exceed
the RTX 5070's budget at standard settings. Aggressive optimization (xformers,
fp16, sliced attention) may fit but is not worth the engineering cost for v0.1.

### 8.3 VRAM Threshold is Conservative

The 6 GB free VRAM threshold in `LocalProvider.is_available()` may be too
conservative on cards with fast memory bandwidth that can tolerate higher
utilization. If `is_available()` returns `False` on a machine with 6–8 GB free,
lower the threshold by patching `_VRAM_THRESHOLD_BYTES` in `local_provider.py`.
This is not exposed as a config knob in v0.1.

### 8.4 LocalProvider is Not Thread-Safe

`LocalProvider._pipeline` is a module-level mutable state set during `_load_pipeline()`.
Concurrent calls from multiple threads will race. v0.1 is single-threaded CLI only.

### 8.5 First-Run Model Download is ~4 GB

Zero123++ v1.2 is downloaded from HuggingFace on first use and cached at
`~/.cache/huggingface/hub/`. No progress bar is shown in the current implementation.
Add `huggingface_hub.snapshot_download(..., tqdm_class=...)` for progress feedback
in v0.2.

---

## 9. Vendored Pipeline Provenance

The Zero123++ custom pipeline is vendored at:
```
src/multiview_synth/_zero123plus_pipeline.py
```

Provenance header (lines 1–6 of the file):
```python
# Vendored from: https://huggingface.co/sudo-ai/zero123plus-pipeline/blob/983e66d/pipeline.py
# Commit: 983e66d28a3637ddd8e3e2fd8165cdff32230872
# License: Apache-2.0 (SPDX: Apache-2.0)
# Vendored: 2026-04-26
# Reason: Eliminates HuggingFace custom_pipeline= network lookup at model-load time
#         and insulates against upstream diffusers custom_pipeline loader breakage.
```

**Why vendored, not `custom_pipeline=`:**
The upstream `pipeline.py` uses fragile internal diffusers APIs:
- `AttnProcessor2_0` (moved across versions)
- `VaeImageProcessor` (import path changed)
- `_encode_prompt` vs `encode_prompt` (renamed in diffusers 0.28)
- `set_attn_processor` (signature changed)

The `custom_pipeline=` HuggingFace loader had multiple breaking changes across
diffusers 0.20→0.35. Vendoring eliminates the network dependency at model-load
time and gives the repo full control over any patches needed.

**Drift management:** If the upstream pipeline changes and fixes a bug, the
vendored file must be manually updated. The provenance header records the exact
upstream commit to diff against. The diffusers pin in `pyproject.toml`
(`diffusers>=0.31,<0.36`) gates the compatible range.

---

## 10. Test Architecture

```
tests/
  test_multiview_synth_provider.py   # 21 tests — interface + MockProvider (always runs)
  test_multiview_synth_local.py      # 10 tests — LocalProvider light/heavy/skip-gate
  test_multiview_synth_parity.py     # 14 tests — cross-provider schema parity
```

**Markers:**
- No marker → runs always, CPU-only
- `@pytest.mark.gpu_heavy` → excluded from `pytest -m "not gpu_heavy"` (fast CI)

**Run modes:**
```bash
# Full test suite
uv run pytest tests/test_multiview_synth_*.py -v

# CI fast path (no GPU inference)
uv run pytest tests/test_multiview_synth_*.py -v -m "not gpu_heavy"

# GPU-gated tests only
uv run pytest tests/test_multiview_synth_*.py -v -m "gpu_heavy"
```

**Fixture scopes:**
- `test_multiview_synth_provider.py` — function-scope fixtures (MockProvider is fast)
- `test_multiview_synth_parity.py` — module-scope fixtures for both mock result and
  local provider (per Lesson 3: module-scope for any fixture touching VRAM)
- `test_multiview_synth_local.py` — function-scope for light tests;
  heavy tests use `loaded_local_provider` via module-scope pattern
