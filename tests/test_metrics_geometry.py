"""
tests/test_metrics_geometry.py — Known-answer tests for geometry metrics.

Sampling note: chamfer_distance and fscore use INDEPENDENT seeds
(seed for P, seed+1 for Q). The content-hash short-circuit fires only
when the two mesh *files* are byte-identical. Test structure:

  Identical-file tests (hash path):
    - chamfer(ref.glb, ref.glb) == 0.0   exact, no tolerance
    - fscore(ref.glb, ref.glb) == 1.0    exact at all τ

  Noise-floor tests (independent-sampling path, same geometry):
    - chamfer(ref.glb, ref.obj) < 1e-3   hash miss → sampling; CD is small
    - fscore(ref.glb, ref.obj, τ=0.05) ≈ 1.0  τ above mean inter-sample dist

  Deformed-mesh tests (independent-sampling path, different geometry):
    - chamfer(deformed, ref) in [0.0015, 0.0035]
    - fscore(deformed, ref).f001 < 1.0

  Structural tests:
    - is_watertight, is_manifold, normal_consistency, determinism
"""

from __future__ import annotations

import math
from pathlib import Path

import pytest


# ── Identical-file tests (content-hash short-circuit) ───────────────────────

def test_chamfer_identical_is_zero(sphere_reference_path: Path) -> None:
    """
    chamfer_distance(ref, ref) must be exactly 0.0.

    The content-hash short-circuit detects byte-identical files before
    sampling. No tolerance — this must be bit-exact 0.0.
    """
    from fidelity_gate import chamfer_distance
    result = chamfer_distance(sphere_reference_path, sphere_reference_path)
    assert result == 0.0, (
        f"chamfer_distance(ref, ref) expected exactly 0.0 (hash path), got {result}"
    )


def test_fscore_identical_is_one(sphere_reference_path: Path) -> None:
    """
    fscore(ref, ref) must be exactly 1.0 at all thresholds.

    Content-hash short-circuit. No tolerance — must be bit-exact 1.0.
    """
    from fidelity_gate import fscore
    result = fscore(sphere_reference_path, sphere_reference_path)
    for key, value in result.items():
        assert value == 1.0, (
            f"fscore[{key}](ref, ref) expected exactly 1.0 (hash path), got {value}"
        )


# ── Noise-floor tests (independent-sampling path, same geometry) ─────────────
# The hash short-circuit does NOT fire here (GLB vs OBJ → different bytes).
# With N=10k and unit sphere area ≈ 12.57, mean inter-sample distance ≈ 0.035.
# CD is non-zero but bounded by the sampling noise floor.

def test_chamfer_resaved_below_noise_floor(
    sphere_reference_path: Path,
    sphere_reference_obj_path: Path,
) -> None:
    """
    chamfer_distance(ref.glb, ref.obj) must be > 0 but < 1e-3.

    Same icosphere geometry, different file format → hash mismatch → independent
    sampling fires. Validates that:
      (a) independent sampling does NOT return 0.0 (not a degenerate check), AND
      (b) the noise floor is small enough not to corrupt real AI-vs-GT comparisons.
    """
    from fidelity_gate import chamfer_distance
    result = chamfer_distance(sphere_reference_path, sphere_reference_obj_path)
    assert result > 0.0, (
        f"chamfer_distance(ref.glb, ref.obj) expected > 0 (independent sampling), got {result}"
    )
    assert result < 1e-3, (
        f"chamfer_distance(ref.glb, ref.obj) expected < 1e-3 (noise floor), got {result}"
    )


def test_fscore_resaved_large_tau_near_one(
    sphere_reference_path: Path,
    sphere_reference_obj_path: Path,
) -> None:
    """
    fscore(ref.glb, ref.obj) at τ=0.05 must be ≈ 1.0.

    τ=0.05 > mean inter-sample distance (~0.035 at N=10k on unit sphere),
    so most independently sampled points find neighbors within τ.
    At τ=0.01 (below mean spacing), F-score would be low even for identical
    geometry — that threshold is only meaningful for AI-vs-GT comparison where
    geometric differences are much larger than the noise floor.
    """
    from fidelity_gate import fscore
    result = fscore(
        sphere_reference_path,
        sphere_reference_obj_path,
        thresholds=(0.05,),
    )
    key = next(iter(result))
    assert result[key] > 0.90, (
        f"fscore(ref.glb, ref.obj, τ=0.05) expected > 0.90 (noise-robust), got {result[key]}"
    )


# ── Deformed-mesh tests (independent-sampling path, different geometry) ──────

def test_chamfer_deformed_in_expected_range(
    sphere_deformed_path: Path,
    sphere_reference_path: Path,
) -> None:
    """
    chamfer_distance(deformed, ref) for 0.05 uniform displacement must be in [0.0015, 0.0035].

    The theoretical Chamfer for uniform random displacements of magnitude δ on a
    unit sphere is approximately 2·δ²/3. At δ=0.05 this is ~0.0017. The band
    accounts for finite-sample variance (N=10k, seed=42).
    Displacement signal dominates the sampling noise floor (~3e-4), so this
    assertion is valid with independent sampling.
    """
    from fidelity_gate import chamfer_distance
    result = chamfer_distance(sphere_deformed_path, sphere_reference_path)
    assert 0.0015 <= result <= 0.0035, (
        f"chamfer_distance(deformed, ref) expected in [0.0015, 0.0035], got {result}"
    )


def test_fscore_deformed_lt_one(
    sphere_deformed_path: Path,
    sphere_reference_path: Path,
) -> None:
    """
    fscore(deformed, ref).f001 must be < 1.0.

    τ=0.001 << mean inter-sample distance (~0.035), AND the 0.05-unit
    displacement means most deformed-surface points are further than 0.001
    from the reference surface. F-score at this τ is low for both reasons;
    the deformation signal dominates. Valid with independent sampling.
    """
    from fidelity_gate import fscore
    result = fscore(sphere_deformed_path, sphere_reference_path)
    assert result["f001"] < 1.0, (
        f"fscore(deformed, ref)[f001] expected < 1.0, got {result['f001']}"
    )


# ── Structural tests ─────────────────────────────────────────────────────────

def test_is_watertight_sphere(sphere_reference_path: Path) -> None:
    """Icosphere must be watertight."""
    from fidelity_gate import is_watertight
    assert is_watertight(sphere_reference_path) is True


def test_is_manifold_sphere(sphere_reference_path: Path) -> None:
    """Icosphere must be manifold."""
    from fidelity_gate import is_manifold
    assert is_manifold(sphere_reference_path) is True


def test_is_manifold_nonmanifold_fixture(nonmanifold_mesh_path: Path) -> None:
    """Two tetrahedra sharing one edge must NOT be manifold."""
    from fidelity_gate import is_manifold
    assert is_manifold(nonmanifold_mesh_path) is False


def test_normal_consistency_sphere(sphere_reference_path: Path) -> None:
    """Smooth icosphere must have normal_consistency > 0.99."""
    from fidelity_gate import normal_consistency
    result = normal_consistency(sphere_reference_path)
    assert result > 0.99, (
        f"Normal consistency for smooth sphere expected > 0.99, got {result}"
    )


def test_chamfer_deterministic(
    sphere_deformed_path: Path,
    sphere_reference_path: Path,
) -> None:
    """
    chamfer_distance must produce identical results across two calls.

    Validates that seed=42 (P) and seed=43 (Q) fix the RNG state and that
    no global state leaks between calls.
    """
    from fidelity_gate import chamfer_distance
    r1 = chamfer_distance(sphere_deformed_path, sphere_reference_path)
    r2 = chamfer_distance(sphere_deformed_path, sphere_reference_path)
    assert r1 == r2, f"chamfer_distance not deterministic: {r1} != {r2}"
