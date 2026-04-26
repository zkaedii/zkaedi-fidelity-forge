"""
fidelity_gate.metrics_geometry — Geometry fidelity metrics.

All sampling-based functions use INDEPENDENT seeds for the two point clouds
(seed for P, seed+1 for Q). This is load-bearing: Chamfer distance is a
set-similarity measure, not a paired-displacement estimator. Identical files
are detected via SHA-256 content hash before sampling and short-circuited
to the exact analytical value (CD=0.0, F=1.0).

Sampling noise floor: O(sqrt(area/N)). For N=10,000 on a unit sphere
(area ≈ 12.57), mean inter-sample distance ≈ 0.035 mesh units.

Public functions (called via fidelity_gate.__init__ only):
    chamfer_distance  — bidirectional mean-squared point-cloud distance
    fscore            — precision/recall F-score at threshold τ
    is_watertight     — boolean watertightness test
    is_manifold       — boolean manifoldness test
    normal_consistency — mean cosine alignment of adjacent face normals
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import trimesh
from sklearn.neighbors import KDTree

from fidelity_gate._hashing import sha256_file as _content_hash


@dataclass
class GeometryMetrics:
    """Container for all geometry metric results for one asset."""
    chamfer: float
    f001: float
    f005: float
    f01: float
    watertight: bool
    manifold: bool
    normal_consistency: float


def _load_mesh(path: Path) -> trimesh.Trimesh:
    """Load a mesh from GLB/OBJ/PLY, force triangulation, return Trimesh."""
    scene_or_mesh = trimesh.load(str(path), force="mesh")
    if isinstance(scene_or_mesh, trimesh.Scene):
        meshes = [g for g in scene_or_mesh.geometry.values()
                  if isinstance(g, trimesh.Trimesh)]
        if not meshes:
            raise ValueError(f"No triangle geometry found in {path}")
        scene_or_mesh = trimesh.util.concatenate(meshes)
    return scene_or_mesh


def _sample_points(mesh: trimesh.Trimesh, n: int, seed: int) -> np.ndarray:
    """Sample n surface points from mesh with fixed seed. Returns (n, 3) float64."""
    np.random.seed(seed)
    pts, _ = trimesh.sample.sample_surface(mesh, n)
    return pts.astype(np.float64)


def chamfer_distance(
    mesh_path: Path,
    gt_path: Path,
    n_samples: int = 10_000,
    seed: int = 42,
) -> float:
    """
    Compute bidirectional mean-squared Chamfer Distance between two meshes.

    Formula
    -------
    CD(P, Q) = (1/|P|) Σ_{p∈P} min_{q∈Q} ||p-q||²
             + (1/|Q|) Σ_{q∈Q} min_{p∈P} ||p-q||²

    P is sampled with ``seed``, Q with ``seed+1``. Independent seeds are
    load-bearing: Chamfer is a set-similarity measure, not a paired-
    displacement estimator. Using the same seed on identical geometry would
    produce trivially zero distances by pairing identical points — this is
    not Chamfer distance and is meaningless for AI-vs-GT comparison.

    Content-hash short-circuit
    --------------------------
    If SHA-256(mesh_path) == SHA-256(gt_path), returns 0.0 exactly without
    sampling. This is the only path that guarantees CD=0.0.

    Sample-based estimator note
    ---------------------------
    For two meshes with different content but identical geometry (e.g.
    re-exported with different metadata), expect CD < 1e-3 at N=10k on a
    unit sphere, NOT exactly 0. The noise floor scales as O(area / N).
    Use the content hash for exact identity checks.

    Units
    -----
    Squared distance in mesh-space units.

    Expected range
    --------------
    [0.0, ∞). Identical file content → exactly 0.0 (hash path). Same
    geometry, different file bytes → < 1e-3 at N=10k. Unit sphere deformed
    by 0.05 uniform displacement → approximately [0.0015, 0.0035].

    Seed dependency
    ---------------
    P sampled with ``np.random.seed(seed)``, Q with ``np.random.seed(seed+1)``.
    Deterministic given fixed seed, mesh geometry, and sample count.

    Parameters
    ----------
    mesh_path : Path
        Path to the candidate mesh (GLB/OBJ/PLY).
    gt_path : Path
        Path to the ground-truth mesh.
    n_samples : int
        Number of points to sample from each surface. Default 10,000.
    seed : int
        NumPy random seed for P. Q uses seed+1. Default 42.

    Returns
    -------
    float
        Bidirectional mean-squared Chamfer Distance.
    """
    # Content-hash short-circuit: identical file bytes → CD is exactly 0.
    if _content_hash(mesh_path) == _content_hash(gt_path):
        return 0.0

    mesh_p = _load_mesh(mesh_path)
    mesh_q = _load_mesh(gt_path)

    # Independent seeds: P uses seed, Q uses seed+1.
    P = _sample_points(mesh_p, n_samples, seed)
    Q = _sample_points(mesh_q, n_samples, seed + 1)

    tree_q = KDTree(Q)
    tree_p = KDTree(P)

    dist_pq, _ = tree_q.query(P, k=1)   # L2 distances P→Q, shape (n, 1)
    dist_qp, _ = tree_p.query(Q, k=1)   # L2 distances Q→P, shape (n, 1)

    cd = float(np.mean(dist_pq ** 2) + np.mean(dist_qp ** 2))
    return cd


def fscore(
    mesh_path: Path,
    gt_path: Path,
    thresholds: tuple[float, ...] = (0.001, 0.005, 0.01),
    n_samples: int = 10_000,
    seed: int = 42,
) -> dict[str, float]:
    """
    Compute F-score (harmonic mean of precision and recall) at distance thresholds.

    Formula
    -------
    Precision(τ) = |{q∈Q : min_{p∈P} ||p-q|| < τ}| / |Q|
    Recall(τ)    = |{p∈P : min_{q∈Q} ||p-q|| < τ}| / |P|
    F(τ) = 2 · Precision(τ) · Recall(τ) / (Precision(τ) + Recall(τ))

    Distances are L2 (not squared). P uses seed, Q uses seed+1 (independent).

    Content-hash short-circuit
    --------------------------
    If SHA-256(mesh_path) == SHA-256(gt_path), returns F=1.0 for all
    thresholds without sampling.

    Sample-based estimator note
    ---------------------------
    For independently sampled identical geometry, F-score approaches 1.0
    only when τ exceeds the mean inter-sample distance (~0.035 at N=10k
    on a unit sphere). At τ=0.01 (below mean spacing), expect F << 1.0
    even for geometrically identical meshes. Use τ ≥ 0.05 for noise-
    robust identity-equivalent comparison; use the content hash for exact
    identity checks. The gate thresholds τ ∈ {0.001, 0.005, 0.01} are
    calibration placeholders — they are meaningful for AI-vs-GT comparison
    where geometric differences are much larger than the noise floor.

    Units
    -----
    Unitless ratio. Thresholds τ in mesh-space units.

    Expected range
    --------------
    [0.0, 1.0]. Identical file → 1.0 at all τ (hash path). Deformed mesh
    with 0.05 displacement → f001 < 1.0.

    Seed dependency
    ---------------
    P: seed=42, Q: seed=43 (seed+1). Deterministic.

    Parameters
    ----------
    mesh_path : Path
    gt_path : Path
    thresholds : tuple[float, ...]
    n_samples : int
    seed : int

    Returns
    -------
    dict[str, float]
        Keys: ``"f001"``, ``"f005"``, ``"f01"`` for τ=0.001, 0.005, 0.01.
    """
    # Content-hash short-circuit: identical file bytes → F=1.0 at all τ.
    tau_keys = {0.001: "f001", 0.005: "f005", 0.01: "f01"}
    if _content_hash(mesh_path) == _content_hash(gt_path):
        return {tau_keys.get(tau, f"f{int(tau * 1000):03d}"): 1.0
                for tau in thresholds}

    mesh_p = _load_mesh(mesh_path)
    mesh_q = _load_mesh(gt_path)

    # Independent seeds: P uses seed, Q uses seed+1.
    P = _sample_points(mesh_p, n_samples, seed)
    Q = _sample_points(mesh_q, n_samples, seed + 1)

    tree_q = KDTree(Q)
    tree_p = KDTree(P)

    dist_pq, _ = tree_q.query(P, k=1)   # L2 distances P→Q
    dist_qp, _ = tree_p.query(Q, k=1)   # L2 distances Q→P

    dist_pq = dist_pq.ravel()
    dist_qp = dist_qp.ravel()

    result: dict[str, float] = {}
    for tau in thresholds:
        precision = float(np.mean(dist_qp < tau))
        recall    = float(np.mean(dist_pq < tau))
        if precision + recall < 1e-12:
            f = 0.0
        else:
            f = 2.0 * precision * recall / (precision + recall)
        key = tau_keys.get(tau, f"f{int(tau * 1000):03d}")
        result[key] = f

    return result


def is_watertight(mesh_path: Path) -> bool:
    """
    Test whether a mesh is watertight (closed, no boundary edges).

    Formula
    -------
    Delegates to ``trimesh.Trimesh.is_watertight``:
    True iff every edge is shared by exactly two faces.

    Units
    -----
    Boolean. No units.

    Expected range
    --------------
    {True, False}. Synthetic icospheres → True.

    Seed dependency
    ---------------
    None. Deterministic for fixed mesh geometry.

    Parameters
    ----------
    mesh_path : Path

    Returns
    -------
    bool
    """
    mesh = _load_mesh(mesh_path)
    return bool(mesh.is_watertight)


def is_manifold(mesh_path: Path) -> bool:
    """
    Test whether a mesh is manifold (no non-manifold edges or vertices).

    Formula
    -------
    True iff ``trimesh.Trimesh.is_volume`` is True AND every unique edge
    appears in exactly 2 faces (no T-junction edges).

    Units
    -----
    Boolean. No units.

    Expected range
    --------------
    {True, False}. Two tets sharing one edge → False.

    Seed dependency
    ---------------
    None.

    Parameters
    ----------
    mesh_path : Path

    Returns
    -------
    bool
    """
    mesh = _load_mesh(mesh_path)
    if not mesh.is_volume:
        return False
    edge_counts = np.bincount(
        mesh.edges_unique_inverse,
        minlength=len(mesh.edges_unique),
    )
    return bool(np.all(edge_counts == 2))


def normal_consistency(mesh_path: Path) -> float:
    """
    Compute the mean cosine alignment of normals across adjacent face pairs.

    Formula
    -------
    NC = (1 / |E_adj|) Σ_{(i,j)∈E_adj} (n̂_i · n̂_j)

    Where E_adj is the set of pairs of faces sharing an edge, and n̂_i is the
    unit face normal from trimesh (pre-normalised).

    Units
    -----
    Unitless cosine similarity.

    Expected range
    --------------
    [-1.0, 1.0]. Smooth icosphere (subdivisions=4) → >0.99.

    Seed dependency
    ---------------
    None. Purely geometric.

    Parameters
    ----------
    mesh_path : Path

    Returns
    -------
    float
    """
    mesh = _load_mesh(mesh_path)
    normals = mesh.face_normals          # (F, 3), unit-length

    adj = mesh.face_adjacency            # (K, 2) adjacent face-index pairs
    if len(adj) == 0:
        return 0.0

    n_i = normals[adj[:, 0]]
    n_j = normals[adj[:, 1]]
    cos_vals = np.einsum("ij,ij->i", n_i, n_j)
    return float(np.mean(cos_vals))


def compute_geometry_metrics(
    mesh_path: Path,
    gt_path: Path,
    n_samples: int = 10_000,
    seed: int = 42,
) -> GeometryMetrics:
    """
    Compute all geometry metrics in one call.

    Returns a ``GeometryMetrics`` dataclass with all fields populated.
    """
    cd = chamfer_distance(mesh_path, gt_path, n_samples=n_samples, seed=seed)
    fs = fscore(mesh_path, gt_path, n_samples=n_samples, seed=seed)
    wt = is_watertight(mesh_path)
    mf = is_manifold(mesh_path)
    nc = normal_consistency(mesh_path)
    return GeometryMetrics(
        chamfer=cd,
        f001=fs["f001"],
        f005=fs["f005"],
        f01=fs["f01"],
        watertight=wt,
        manifold=mf,
        normal_consistency=nc,
    )
