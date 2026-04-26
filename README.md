# zkaedi-fidelity-forge — `fidelity_gate` (Module 1 of 6)

Sealed-canary 3D-asset evaluation framework. Issues **PASS / FAIL / UNVERIFIED**
verdicts with JSONL evidence trails, per-asset, never batched.

---

## Install

### Prerequisites

OSMesa is a **hard dependency** for visual metrics (no soft fallback):

```bash
# WSL2 / Ubuntu
sudo apt install libosmesa6-dev libgl1-mesa-dri

# macOS (not officially supported; use WSL2 for CI)
# Windows native: use WSL2
```

### Environment setup

```bash
uv sync
# or
uv sync --extra dev   # includes pytest
```

---

## Public API

All downstream modules import **exclusively** from `fidelity_gate`. The
implementation modules (`metrics_geometry`, `metrics_visual`, etc.) are private.

```python
from fidelity_gate import (
    # Verdict issuance
    evaluate, Verdict, VerdictLabel,
    # Asset class enum
    AssetClass,
    # Composite score
    compute_composite, CompositeScore,
    # Geometry metrics
    chamfer_distance, fscore, is_watertight, is_manifold, normal_consistency,
    GeometryMetrics,
    # Visual metrics
    render_views, lpips_score, ssim_score, dists_score,
    VisualMetrics,
    # Topology metrics
    quad_ratio, edge_flow_regularity, non_manifold_edge_count, tri_quad_mix,
    TopologyMetrics,
    # Canary registry
    CanaryRegistry, seal_canary, is_sealed,
    # Audit registry
    AuditRegistry, write_record,
    # Exceptions
    SealedRecordError,
    # CLI entry point
    main,
)
```

### Quick example — single-asset evaluation

```python
from pathlib import Path
from fidelity_gate import evaluate, AssetClass, AuditRegistry

registry = AuditRegistry()  # writes to runs/audit.jsonl by default
verdict = evaluate(
    asset_path=Path("my_model.glb"),
    gt_path=Path("ground_truth.glb"),
    asset_class=AssetClass.HARD_SURFACE,
    registry=registry,
)
print(verdict.label)           # PASS | FAIL | UNVERIFIED
print(verdict.composite_score) # float in [0, 1]
```

### CLI

```bash
uv run python -m fidelity_gate.cli evaluate \
  --asset           path/to/asset.glb       \
  --ground-truth    path/to/gt.glb          \
  --asset-class     hard_surface            \
  --output          runs/dryrun.jsonl       \
  [--seal]          # check sealed-canary registry
  [--new-evidence-token "RE-EVAL-2026-001"]
```

---

## Invariants

| Invariant | Detail |
|-----------|--------|
| Per-asset verdicts | Never batched. 27/30 green ≠ 30/30 green. |
| Sealed canaries | `SealedRecordError` on re-eval of sealed PASS without token |
| UNVERIFIED default | GT missing or stale → UNVERIFIED, never silently PASS |
| JSONL evidence trail | Every `evaluate()` writes one record before returning |
| Determinism | All metrics seeded; composite seeds numpy+torch internally per call |
| Non-manifold gate | `non_manifold_edge_count == 0` required for PASS |

---

## Metric formulas

| Metric | Formula | Units | Range |
|--------|---------|-------|-------|
| Chamfer distance | Σ bidirectional mean-squared NN | squared mesh units | [0, ∞) |
| F-score @ τ | 2·P·R/(P+R), P/R = fraction within τ | unitless | [0, 1] |
| Normal consistency | Mean cosine of adjacent face normals | unitless | [-1, 1] |
| Edge-flow regularity | 1/(1+H), H = valence histogram entropy | unitless | (0, 1] |
| Non-manifold edges | Count of edges shared by ≠ 2 faces | integer | [0, ∞) |
| LPIPS | VGG perceptual distance, mean over 10 views | unitless | [0, ∞) |
| SSIM | Structural similarity, mean over 10 views | unitless | [-1, 1] |

---

## Composite scoring

PRIME-weighted scalar using the ZKAEDI PRIME Recursively Coupled Hamiltonian:

```
H_t = H₀ + η·H_{t-1}·σ(γ·H_{t-1}) + ε·N(0, 1 + β|H_{t-1}|)
```

Parameters (convergence mode): η=0.6, γ=0.5, β=0.05, σ=0.02, steps=50.

Asset-class weight tables:

| Class | w_geometry | w_visual | w_topology |
|-------|-----------|----------|------------|
| character | 0.30 | 0.45 | 0.25 |
| vehicle | 0.40 | 0.35 | 0.25 |
| organic | 0.25 | 0.50 | 0.25 |
| hard_surface | 0.45 | 0.30 | 0.25 |
| environment | 0.35 | 0.40 | 0.25 |

---

## Log files

| File | Env var override | Content |
|------|-----------------|---------|
| `canaries/seal_log.jsonl` | `FIDELITY_SEAL_LOG` | Canary seal events |
| `runs/audit.jsonl` | `FIDELITY_AUDIT_LOG` | Evaluation evidence trail |

---

## How downstream modules call fidelity_gate

Downstream modules (multiview_synth, forge_ensemble, bake_pipeline, etc.)
follow this pattern:

```python
# In multiview_synth (Module 2):
from fidelity_gate import evaluate, AssetClass, AuditRegistry, VerdictLabel

registry = AuditRegistry()
verdict = evaluate(
    asset_path=synthesized_asset,
    gt_path=reference_scan,
    asset_class=AssetClass.CHARACTER,
    registry=registry,
)
if verdict.label != VerdictLabel.PASS:
    raise ValueError(f"Fidelity gate rejected asset: {verdict.reason}")
```

---

## Known limitations of v0.1

<!-- filled in Phase 7 -->

---

## Running tests

```bash
uv run pytest tests/ -v --tb=short
```

Gate commands (paste verbatim output for each phase):

```bash
# Phase 1 gate
uv run python -c "import fidelity_gate; print(sorted(fidelity_gate.__all__))"

# CLI help gate
uv run python -m fidelity_gate.cli evaluate --help

# Full test suite
uv run pytest tests/ -v
```
