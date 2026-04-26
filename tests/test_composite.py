"""
tests/test_composite.py — Composite scoring validation tests.

Verifies PRIME-weighted composite score properties:
  - Weights sum to 1.0 for all asset classes
  - Domain priors hold (hard_surface: w_geometry >= w_visual)
  - compute_composite returns CompositeScore with score in [0, 1]
  - Determinism across two calls with identical inputs
"""

from __future__ import annotations

import pytest

from fidelity_gate import AssetClass, compute_composite
from fidelity_gate.composite import ASSET_CLASS_WEIGHTS


# ── Weight table sanity ──────────────────────────────────────────────────────

def test_weights_sum_to_one() -> None:
    """All asset-class weight rows must sum to 1.0."""
    for cls, (wg, wv, wt) in ASSET_CLASS_WEIGHTS.items():
        total = wg + wv + wt
        assert total == pytest.approx(1.0, abs=1e-9), (
            f"Weights for {cls} sum to {total}, expected 1.0"
        )


def test_hard_surface_geometry_dominates() -> None:
    """hard_surface: w_geometry must be >= w_visual (domain prior)."""
    wg, wv, wt = ASSET_CLASS_WEIGHTS[AssetClass.HARD_SURFACE]
    assert wg >= wv, (
        f"hard_surface expects w_geometry >= w_visual, got {wg} < {wv}"
    )


def test_organic_visual_dominates() -> None:
    """organic: w_visual must be >= w_geometry (domain prior)."""
    wg, wv, wt = ASSET_CLASS_WEIGHTS[AssetClass.ORGANIC]
    assert wv >= wg, (
        f"organic expects w_visual >= w_geometry, got {wv} < {wg}"
    )


def test_all_classes_have_weights() -> None:
    """All five asset classes must have weight entries."""
    expected = {
        AssetClass.CHARACTER, AssetClass.VEHICLE, AssetClass.ORGANIC,
        AssetClass.HARD_SURFACE, AssetClass.ENVIRONMENT,
    }
    assert set(ASSET_CLASS_WEIGHTS.keys()) == expected


# ── CompositeScore output ────────────────────────────────────────────────────

def _perfect_metrics() -> tuple[dict, dict, dict]:
    """Return metric dicts representing a perfect asset."""
    geom = {
        "chamfer": 0.0, "f001": 1.0, "f005": 1.0, "f01": 1.0,
        "watertight": True, "manifold": True, "normal_consistency": 1.0,
    }
    visual = {"lpips": 0.0, "ssim": 1.0, "dists": 0.0}
    topo = {
        "quad_ratio": 0.0, "edge_flow_regularity": 1.0,
        "non_manifold_edges": 0,
        "tri_quad_mix": {"tri": 100, "quad": 0, "other": 0},
    }
    return geom, visual, topo


def _worst_metrics() -> tuple[dict, dict, dict]:
    """Return metric dicts representing a worst-case asset."""
    geom = {
        "chamfer": 10.0, "f001": 0.0, "f005": 0.0, "f01": 0.0,
        "watertight": False, "manifold": False, "normal_consistency": -1.0,
    }
    visual = {"lpips": 1.0, "ssim": 0.0, "dists": 0.0}
    topo = {
        "quad_ratio": 0.0, "edge_flow_regularity": 0.01,
        "non_manifold_edges": 99,
        "tri_quad_mix": {"tri": 100, "quad": 0, "other": 0},
    }
    return geom, visual, topo


def test_compute_composite_returns_dataclass() -> None:
    """compute_composite must return a CompositeScore with .score attribute."""
    from fidelity_gate import CompositeScore
    geom, visual, topo = _perfect_metrics()
    result = compute_composite(geom, visual, topo, AssetClass.HARD_SURFACE)
    assert isinstance(result, CompositeScore)
    assert hasattr(result, "score")


def test_compute_composite_score_range() -> None:
    """CompositeScore.score must be in [0.0, 1.0]."""
    geom, visual, topo = _perfect_metrics()
    result = compute_composite(geom, visual, topo, AssetClass.HARD_SURFACE)
    assert 0.0 <= result.score <= 1.0, (
        f"composite score expected in [0,1], got {result.score}"
    )


def test_compute_composite_perfect_gt_worst() -> None:
    """Perfect metrics must score higher than worst metrics."""
    geom_p, vis_p, top_p = _perfect_metrics()
    geom_w, vis_w, top_w = _worst_metrics()
    score_perfect = compute_composite(geom_p, vis_p, top_p, AssetClass.HARD_SURFACE).score
    score_worst = compute_composite(geom_w, vis_w, top_w, AssetClass.HARD_SURFACE).score
    assert score_perfect > score_worst, (
        f"Perfect score ({score_perfect}) should exceed worst ({score_worst})"
    )


def test_compute_composite_deterministic() -> None:
    """compute_composite must return identical .score across two calls (internal seed)."""
    geom, visual, topo = _perfect_metrics()
    r1 = compute_composite(geom, visual, topo, AssetClass.CHARACTER)
    r2 = compute_composite(geom, visual, topo, AssetClass.CHARACTER)
    assert r1.score == r2.score, (
        f"compute_composite not deterministic: {r1.score} != {r2.score}"
    )


def test_compute_composite_trajectory_length() -> None:
    """Trajectory must have steps+1 entries (default steps=50 → 51)."""
    geom, visual, topo = _perfect_metrics()
    result = compute_composite(geom, visual, topo, AssetClass.VEHICLE, steps=50)
    assert len(result.trajectory) == 51, (
        f"Trajectory length expected 51 (steps+1), got {len(result.trajectory)}"
    )
