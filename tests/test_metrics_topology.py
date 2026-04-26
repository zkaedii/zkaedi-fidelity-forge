"""
tests/test_metrics_topology.py — Topology metric known-answer tests.

Key gate invariant: non_manifold_edge_count(nonmanifold_fixture) > 0.
Quad detection uses OBJ fixture (GLB always returns 0.0 for quads).
"""

from __future__ import annotations

from pathlib import Path

import pytest


def test_quad_ratio_quad_mesh(quad_mesh_path: Path) -> None:
    """2×2 quad OBJ mesh must have quad_ratio == 1.0."""
    from fidelity_gate import quad_ratio
    result = quad_ratio(quad_mesh_path)
    assert result == pytest.approx(1.0, abs=1e-6), (
        f"quad_ratio for quad-only OBJ mesh expected 1.0, got {result}"
    )


def test_quad_ratio_tri_mesh(tri_mesh_path: Path) -> None:
    """Icosphere (triangulated GLB) must have quad_ratio == 0.0."""
    from fidelity_gate import quad_ratio
    result = quad_ratio(tri_mesh_path)
    assert result == pytest.approx(0.0, abs=1e-6), (
        f"quad_ratio for tri-only mesh expected 0.0, got {result}"
    )


def test_non_manifold_edge_count_manifold(sphere_reference_path: Path) -> None:
    """Clean icosphere must have 0 non-manifold edges."""
    from fidelity_gate import non_manifold_edge_count
    result = non_manifold_edge_count(sphere_reference_path)
    assert result == 0, (
        f"non_manifold_edge_count for icosphere expected 0, got {result}"
    )


def test_non_manifold_edge_count_nonmanifold(nonmanifold_mesh_path: Path) -> None:
    """Two-tet fixture must have at least 1 non-manifold edge. GATE INVARIANT."""
    from fidelity_gate import non_manifold_edge_count
    result = non_manifold_edge_count(nonmanifold_mesh_path)
    assert result > 0, (
        f"non_manifold_edge_count for non-manifold fixture expected > 0, got {result}"
    )


def test_edge_flow_regularity_returns_float(sphere_reference_path: Path) -> None:
    """edge_flow_regularity must return a float in (0, 1]."""
    from fidelity_gate import edge_flow_regularity
    result = edge_flow_regularity(sphere_reference_path)
    assert isinstance(result, float), f"Expected float, got {type(result)}"
    assert 0.0 < result <= 1.0, (
        f"edge_flow_regularity expected in (0, 1], got {result}"
    )


def test_tri_quad_mix_tri_only(tri_mesh_path: Path) -> None:
    """Triangulated mesh must have tri_quad_mix['quad'] == 0."""
    from fidelity_gate import tri_quad_mix
    result = tri_quad_mix(tri_mesh_path)
    assert "tri" in result and "quad" in result and "other" in result
    assert result["quad"] == 0, (
        f"tri_quad_mix['quad'] for tri-only mesh expected 0, got {result['quad']}"
    )
    assert result["tri"] > 0


def test_tri_quad_mix_quad_only(quad_mesh_path: Path) -> None:
    """Quad OBJ mesh must have tri_quad_mix['quad'] == 4 and tri == 0."""
    from fidelity_gate import tri_quad_mix
    result = tri_quad_mix(quad_mesh_path)
    assert result["quad"] == 4, (
        f"tri_quad_mix['quad'] for 2×2 quad mesh expected 4, got {result['quad']}"
    )
    assert result["tri"] == 0, (
        f"tri_quad_mix['tri'] for quad-only mesh expected 0, got {result['tri']}"
    )
