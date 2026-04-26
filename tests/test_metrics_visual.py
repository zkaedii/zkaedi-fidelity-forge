"""
tests/test_metrics_visual.py — Visual metric tests with 10-camera rig.

OSMesa is a HARD dependency. These tests fail (not skip) if pyrender is
not importable. Install libosmesa6-dev before running.

10-camera rig positions (r = bounding_sphere_radius * 2.5):
    Axis-aligned (6): (±r,0,0), (0,±r,0), (0,0,±r)
    Tetrahedral (4):  (r/√3,r/√3,r/√3), (-r/√3,-r/√3,r/√3),
                      (r/√3,-r/√3,-r/√3), (-r/√3,r/√3,-r/√3)
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest


def test_lpips_identical_near_zero(sphere_reference_path: Path) -> None:
    """LPIPS(ref_views, ref_views) must be < 0.01."""
    from fidelity_gate import render_views, lpips_score
    views = render_views(sphere_reference_path)
    assert len(views) == 10, f"Expected 10 views, got {len(views)}"
    score = lpips_score(views, views)
    assert score < 0.01, f"LPIPS(identical) expected < 0.01, got {score}"


def test_ssim_identical_near_one(sphere_reference_path: Path) -> None:
    """SSIM(ref_views, ref_views) must be > 0.99."""
    from fidelity_gate import render_views, ssim_score
    views = render_views(sphere_reference_path)
    score = ssim_score(views, views)
    assert score > 0.99, f"SSIM(identical) expected > 0.99, got {score}"


def test_lpips_shuffled_views_high(sphere_reference_path: Path) -> None:
    """LPIPS(ref_views, shuffled_views) must be > 0.1."""
    from fidelity_gate import render_views, lpips_score
    views = render_views(sphere_reference_path)
    shuffled = views[5:] + views[:5]  # shift by 5 cameras
    score = lpips_score(views, shuffled)
    assert score > 0.1, (
        f"LPIPS(original, shuffled) expected > 0.1, got {score}. "
        "Different camera angles should give distinct renders."
    )


def test_render_views_returns_10(sphere_reference_path: Path) -> None:
    """render_views must return exactly 10 images."""
    from fidelity_gate import render_views
    views = render_views(sphere_reference_path)
    assert len(views) == 10


def test_render_views_shape(sphere_reference_path: Path) -> None:
    """Each rendered view must be (256, 256, 3) uint8."""
    from fidelity_gate import render_views
    views = render_views(sphere_reference_path)
    for i, v in enumerate(views):
        arr = np.asarray(v)
        assert arr.shape == (256, 256, 3), (
            f"View {i} shape expected (256,256,3), got {arr.shape}"
        )
        assert arr.dtype == np.uint8, (
            f"View {i} dtype expected uint8, got {arr.dtype}"
        )


def test_render_views_deterministic(sphere_reference_path: Path) -> None:
    """render_views must produce identical output across two calls (fixed seed)."""
    from fidelity_gate import render_views
    views_a = render_views(sphere_reference_path)
    views_b = render_views(sphere_reference_path)
    for i, (a, b) in enumerate(zip(views_a, views_b)):
        np.testing.assert_array_equal(
            np.asarray(a), np.asarray(b),
            err_msg=f"View {i} not deterministic across calls",
        )


def test_dists_stub_returns_zero(sphere_reference_path: Path) -> None:
    """dists_score is a stub and must return 0.0 with a UserWarning."""
    import warnings
    from fidelity_gate import render_views, dists_score
    views = render_views(sphere_reference_path)
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        result = dists_score(views, views)
    assert result == 0.0
    assert any("piq" in str(warning.message).lower() for warning in w), (
        "dists_score should emit a UserWarning mentioning 'piq'"
    )
