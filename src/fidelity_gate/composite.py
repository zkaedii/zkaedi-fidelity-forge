"""
fidelity_gate.composite — PRIME-weighted composite score.

Fuses geometry, visual, and topology metrics into a single scalar using the
ZKAEDI PRIME Recursively Coupled Hamiltonian framework (η/γ/β/σ shape from
prime_ensemble_fusion.py). Asset-class-aware weight tables encode domain priors.

Determinism: numpy and torch are seeded INSIDE compute_composite() on every
call — not at module load time. This ensures call-to-call reproducibility
regardless of external RNG state.

Parameters (convergence mode):
    η (eta)   = 0.6   — recursive feedback strength
    γ (gamma) = 0.5   — sigmoid sharpness (attractor focusing)
    β (beta)  = 0.05  — noise scaling
    σ (sigma) = 0.02  — exploration noise amplitude
    steps     = 50    — Hamiltonian evolution timesteps
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path


class AssetClass(str, Enum):
    """Supported 3D asset classes with distinct composite weight profiles."""
    CHARACTER    = "character"
    VEHICLE      = "vehicle"
    ORGANIC      = "organic"
    HARD_SURFACE = "hard_surface"
    ENVIRONMENT  = "environment"


# Asset-class weight tables (seeded domain priors — not learned).
# weights[class] = (w_geometry, w_visual, w_topology)
# All rows sum to 1.0. See implementation_plan.md for calibration note.
ASSET_CLASS_WEIGHTS: dict[AssetClass, tuple[float, float, float]] = {
    AssetClass.CHARACTER:    (0.30, 0.45, 0.25),
    AssetClass.VEHICLE:      (0.40, 0.35, 0.25),
    AssetClass.ORGANIC:      (0.25, 0.50, 0.25),
    AssetClass.HARD_SURFACE: (0.45, 0.30, 0.25),
    AssetClass.ENVIRONMENT:  (0.35, 0.40, 0.25),
}


@dataclass
class CompositeScore:
    """
    Container for PRIME-weighted composite score.

    Attributes
    ----------
    score : float
        Composite fidelity score in [0.0, 1.0].
    geom_score : float
        Normalised geometry sub-score fed into the Hamiltonian.
    visual_score : float
        Normalised visual sub-score.
    topo_score : float
        Normalised topology sub-score.
    trajectory : list[list[float]]
        PRIME Hamiltonian field trajectory over ``steps`` timesteps.
        Shape: (steps+1, 3). Useful for diagnostics.
    asset_class : AssetClass
        The asset class used for weighting.
    """
    score: float
    geom_score: float
    visual_score: float
    topo_score: float
    trajectory: list[list[float]]
    asset_class: AssetClass


def compute_composite(
    geom: dict[str, float | bool],
    visual: dict[str, float],
    topo: dict[str, float | int],
    asset_class: AssetClass,
    eta: float = 0.6,
    gamma: float = 0.5,
    beta: float = 0.05,
    sigma: float = 0.02,
    steps: int = 50,
    seed: int = 42,
) -> CompositeScore:
    """
    Compute PRIME-weighted composite fidelity score.

    The geometry, visual, and topology metric dicts are first normalised to
    [0,1] sub-scores, then arranged into a 3-vector H₀ = [g, v, t]. The
    PRIME Hamiltonian evolves this field for ``steps`` timesteps:

        H_t = H₀ + η·H_{t-1}·σ(γ·H_{t-1}) + ε·N(0, 1 + β·|H_{t-1}|)

    The final composite score is the weighted dot product with asset-class
    weights: score = w_g·H_final[0] + w_v·H_final[1] + w_t·H_final[2].

    Determinism
    -----------
    ``np.random.seed(seed)`` and ``torch.manual_seed(seed)`` are called at
    the top of this function on EVERY call, not at module load. This ensures
    call-to-call reproducibility regardless of external RNG state.

    Units
    -----
    score ∈ [0.0, 1.0] approximately (PRIME evolution may push slightly outside;
    clipped to [0,1] in the return value).

    Seed dependency
    ---------------
    Fully deterministic given fixed (geom, visual, topo, asset_class, seed).

    Parameters
    ----------
    geom : dict
        Output of ``compute_geometry_metrics()``. Expected keys:
        chamfer, f001, f005, f01, watertight, manifold, normal_consistency.
    visual : dict
        Output of ``compute_visual_metrics()``. Expected keys: lpips, ssim, dists.
    topo : dict
        Output of ``compute_topology_metrics()``. Expected keys:
        quad_ratio, edge_flow_regularity, non_manifold_edges, tri_quad_mix.
    asset_class : AssetClass
        Asset class for weight selection.
    eta : float
        Recursive feedback strength. Default 0.6 (convergence mode).
    gamma : float
        Sigmoid sharpness. Default 0.5.
    beta : float
        Noise scaling. Default 0.05.
    sigma : float
        Exploration noise amplitude. Default 0.02.
    steps : int
        Hamiltonian evolution timesteps. Default 50.
    seed : int
        Internal RNG seed for both numpy and torch. Default 42.

    Returns
    -------
    CompositeScore
        Dataclass with score, sub-scores, full trajectory, and asset_class.
    """
    raise NotImplementedError("Phase 5: implement compute_composite")
