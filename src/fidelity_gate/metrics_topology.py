"""
fidelity_gate.metrics_topology — Mesh topology quality metrics.

Topology metrics assess the structural quality of a mesh independent of its
shape fidelity. The critical invariant: ``non_manifold_edge_count() == 0``
is a necessary (not sufficient) condition for a PASS verdict.

Public functions (via fidelity_gate.__init__ only):
    quad_ratio            — fraction of faces that are quads
    edge_flow_regularity  — standard deviation of edge lengths normalized by mean
    non_manifold_edge_count — count of edges shared by != 2 faces
    tri_quad_mix          — raw polygon-count breakdown
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Tuple
import trimesh
import numpy as np

@dataclass
class TopologyMetrics:
    """Container for all topology metric results for one asset."""
    quad_ratio: float
    edge_flow_regularity: float
    non_manifold_edges: int
    tri_quad_mix: dict[str, int] = field(default_factory=dict)


def quad_ratio(path: Path) -> float:
    """
    Compute the fraction of faces that are quads (4-sided polygons) from the source file.

    GLB note: GLB files store pre-triangulated geometry. For meshes loaded
    from GLB, this will always return 0.0.

    Parameters
    ----------
    path : Path
        Path to the mesh file. OBJ recommended for quad detection.

    Returns
    -------
    float
        Fraction of faces that are quads.
    """
    ext = path.suffix.lower()
    if ext == ".glb":
        return 0.0
    if ext != ".obj":
        raise ValueError(f"quad detection not supported for {ext}; use .obj for quad-bearing fixtures")
    
    tri_count = 0
    quad_count = 0
    with open(path, errors='ignore') as f:
        for line in f:
            if line.startswith("f "):
                vert_refs = line.strip().split()[1:]
                if len(vert_refs) == 3:
                    tri_count += 1
                elif len(vert_refs) == 4:
                    quad_count += 1
                # ngons (>4) folded into tris bucket
                else:
                    tri_count += 1
    total = tri_count + quad_count
    return quad_count / total if total > 0 else 0.0


def edge_flow_regularity(path: Path) -> float:
    """
    Measure the standard deviation of edge lengths across the mesh,
    normalized by mean edge length:
        regularity = 1.0 - (std(edge_lengths) / mean(edge_lengths))
    clamped to [0.0, 1.0]

    Note: This measures post-triangulation edge geometry. Triangulating a quad
    mesh introduces diagonal edges, pulling regularity below 1.0 (e.g., ~0.83
    for an ideal grid).
    """
    mesh = trimesh.load(path, force='mesh')
    lengths = mesh.edges_unique_length
    if len(lengths) == 0:
        return 0.0
    mean_len = float(np.mean(lengths))
    if mean_len == 0.0:
        return 0.0
    std_len = float(np.std(lengths))
    regularity = 1.0 - (std_len / mean_len)
    return max(0.0, min(1.0, regularity))


def non_manifold_edge_count(path: Path) -> int:
    """Count edges shared by != 2 faces (including boundary edges)."""
    mesh = trimesh.load(path, force="mesh")
    edges = mesh.edges_sorted
    unique, counts = np.unique(edges, axis=0, return_counts=True)
    return int(np.sum(counts != 2))


def tri_quad_mix(path: Path) -> Tuple[float, float]:
    """
    Count raw polygon types before triangulation, folding ngons into tris.
    Returns (tri_fraction, quad_fraction) summing to 1.0.
    GLB files always return (1.0, 0.0).
    """
    ext = path.suffix.lower()
    if ext == ".glb":
        return (1.0, 0.0)
    if ext != ".obj":
        raise ValueError(f"tri_quad_mix not supported for {ext}; use .obj for quad-bearing fixtures")
    
    tri_count = 0
    quad_count = 0
    with open(path, errors='ignore') as f:
        for line in f:
            if line.startswith("f "):
                vert_refs = line.strip().split()[1:]
                if len(vert_refs) == 4:
                    quad_count += 1
                else:
                    tri_count += 1
    total = tri_count + quad_count
    if total == 0:
        return (1.0, 0.0)
    return (tri_count / total, quad_count / total)

def compute_topology_metrics(mesh_path: Path) -> TopologyMetrics:
    raise NotImplementedError("Phase 4: implement compute_topology_metrics")
