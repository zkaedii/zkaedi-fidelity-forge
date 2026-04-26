"""
fidelity_gate.metrics_topology — Mesh topology quality metrics.

Topology metrics assess the structural quality of a mesh independent of its
shape fidelity. The critical invariant: ``non_manifold_edge_count() == 0``
is a necessary (not sufficient) condition for a PASS verdict.

GLB triangulation note: most DCC tools export GLB with pre-triangulated
geometry. ``quad_ratio()`` will return 0.0 for any fully-triangulated GLB.
For quad detection, supply OBJ or PLY files with raw polygon data.
This limitation is documented here and in Known Limitations v0.1.

Public functions (via fidelity_gate.__init__ only):
    quad_ratio            — fraction of faces that are quads
    edge_flow_regularity  — valence histogram entropy → regularity scalar
    non_manifold_edge_count — count of edges shared by != 2 faces
    tri_quad_mix          — raw polygon-count breakdown
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class TopologyMetrics:
    """Container for all topology metric results for one asset."""
    quad_ratio: float
    edge_flow_regularity: float
    non_manifold_edges: int
    tri_quad_mix: dict[str, int] = field(default_factory=dict)


def quad_ratio(mesh_path: Path) -> float:
    """
    Compute the fraction of faces that are quads (4-sided polygons).

    Formula
    -------
    quad_ratio = |{f ∈ F : |vertices(f)| == 4}| / |F|

    GLB note: GLB files store pre-triangulated geometry. For meshes loaded
    from GLB, this will always return 0.0 regardless of the original quad
    topology. Use OBJ or PLY for accurate quad detection.

    Units
    -----
    Unitless ratio.

    Expected range
    --------------
    [0.0, 1.0]. Pure quad mesh → 1.0. Pure tri mesh → 0.0.

    Seed dependency
    ---------------
    None.

    Parameters
    ----------
    mesh_path : Path
        Path to the mesh file. OBJ/PLY recommended for quad detection.

    Returns
    -------
    float
        Fraction of faces that are quads.
    """
    raise NotImplementedError("Phase 4: implement quad_ratio")


def edge_flow_regularity(mesh_path: Path) -> float:
    """
    Compute a regularity scalar derived from the vertex valence histogram.

    Formula
    -------
    valence(v) = number of edges incident on vertex v
    p(k) = fraction of vertices with valence k
    H = -Σ_k p(k) · log(p(k))           (Shannon entropy of valence dist)
    regularity = 1 / (1 + H)             → maps to [0, 1]

    A perfectly regular mesh (all vertices with same valence, e.g. a grid)
    has H=0 → regularity=1.0. An irregular mesh has high H → regularity→0.

    Units
    -----
    Unitless scalar.

    Expected range
    --------------
    (0.0, 1.0]. Regular grid → 1.0. Highly irregular → near 0.

    Seed dependency
    ---------------
    None.

    Parameters
    ----------
    mesh_path : Path
        Path to the mesh file.

    Returns
    -------
    float
        Regularity scalar in (0, 1].
    """
    raise NotImplementedError("Phase 4: implement edge_flow_regularity")


def non_manifold_edge_count(mesh_path: Path) -> int:
    """
    Count the number of non-manifold edges in the mesh.

    Formula
    -------
    A non-manifold edge is shared by != 2 faces (either 1 = boundary, or
    >= 3 = non-manifold in the traditional sense). Uses
    ``trimesh.graph.is_edge_manifold`` internally.

    non_manifold_edges = Σ_{e ∈ E} [not is_manifold(e)]

    Gate invariant: this value MUST be 0 for a PASS verdict.

    Units
    -----
    Integer count.

    Expected range
    --------------
    [0, ∞). Watertight manifold mesh → 0. Two tetrahedra sharing one edge → >= 1.

    Seed dependency
    ---------------
    None.

    Parameters
    ----------
    mesh_path : Path
        Path to the mesh file.

    Returns
    -------
    int
        Number of non-manifold edges. Must be 0 to contribute to PASS.
    """
    raise NotImplementedError("Phase 4: implement non_manifold_edge_count")


def tri_quad_mix(mesh_path: Path) -> dict[str, int]:
    """
    Count raw polygon types before triangulation.

    Formula
    -------
    Iterates raw face data (pre-triangulation if available):
      tri   = count of 3-sided faces
      quad  = count of 4-sided faces
      other = count of faces with 5+ sides (n-gons)

    Returns
    -------
    dict with keys ``"tri"``, ``"quad"``, ``"other"``.

    GLB note: always ``{"tri": N, "quad": 0, "other": 0}`` for GLB files.

    Units
    -----
    Integer counts.

    Expected range
    --------------
    All values >= 0. Sum equals total face count.

    Seed dependency
    ---------------
    None.

    Parameters
    ----------
    mesh_path : Path
        Path to the mesh file.

    Returns
    -------
    dict[str, int]
        ``{"tri": int, "quad": int, "other": int}``
    """
    raise NotImplementedError("Phase 4: implement tri_quad_mix")


def compute_topology_metrics(mesh_path: Path) -> TopologyMetrics:
    """
    Compute all topology metrics in one call.

    Returns a ``TopologyMetrics`` dataclass. Raises NotImplementedError
    until Phase 4 is complete.
    """
    raise NotImplementedError("Phase 4: implement compute_topology_metrics")
