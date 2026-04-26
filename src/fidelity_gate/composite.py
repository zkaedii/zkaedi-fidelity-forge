from dataclasses import dataclass
from typing import Tuple, List
import math
from pathlib import Path

from fidelity_gate.metrics_geometry import chamfer_distance, fscore, is_watertight, is_manifold, normal_consistency
from fidelity_gate.metrics_visual import ssim_score, lpips_score, dists_score
from fidelity_gate.metrics_topology import quad_ratio, edge_flow_regularity, non_manifold_edge_count, tri_quad_mix

@dataclass(frozen=True)
class CompositeScore:
    score: float            # final composite, [0, 1]
    geo_subscore: float     # geometry domain, [0, 1]
    vis_subscore: float     # visual domain, [0, 1]
    top_subscore: float     # topology domain, [0, 1]
    weights: Tuple[float, float, float]   # (w_geo, w_vis, w_top)
    asset_class: str        # "default" | "vessel" | "character" | "artifact" | "environment" | "creature"
    # Provenance for audit trail
    chamfer: float
    ssim: float
    lpips: float
    quad_ratio_delta: float
    nm_edges_match: bool
    edge_flow_regularity: float
    warnings: Tuple[str, ...]

WEIGHTS = {
    "default": (0.5, 0.3, 0.2),
    "vessel": (0.4, 0.4, 0.2),
    "character": (0.3, 0.3, 0.4),
    "artifact": (0.5, 0.4, 0.1),
    "environment": (0.4, 0.5, 0.1),
    "creature": (0.3, 0.3, 0.4),
}

def _clamp(val: float, min_val: float, max_val: float) -> float:
    return max(min_val, min(val, max_val))

def composite_score(reference_path: Path, candidate_path: Path, asset_class: str = "default") -> CompositeScore:
    if asset_class not in WEIGHTS:
        valid = list(WEIGHTS.keys())
        raise ValueError(f"Invalid asset_class '{asset_class}'. Valid classes: {valid}")
    
    w_geo, w_vis, w_top = WEIGHTS[asset_class]
    assert abs((w_geo + w_vis + w_top) - 1.0) < 1e-9
    
    warnings_list = []
    
    # --- Geometry ---
    chamfer = chamfer_distance(reference_path, candidate_path)
    if math.isnan(chamfer) or math.isinf(chamfer):
        warnings_list.append("Geometry broken: chamfer is NaN/Inf")
        return CompositeScore(
            score=0.0, geo_subscore=0.0, vis_subscore=0.0, top_subscore=0.0,
            weights=(w_geo, w_vis, w_top), asset_class=asset_class,
            chamfer=float('nan'), ssim=float('nan'), lpips=float('nan'),
            quad_ratio_delta=float('nan'), nm_edges_match=False,
            edge_flow_regularity=float('nan'), warnings=tuple(warnings_list)
        )
    
    # fscore returns a dict with 'f001', 'f005', 'f01'
    fscore_dict = fscore(reference_path, candidate_path)
    fscore_val = fscore_dict.get('f005', 0.0)
    
    watertight = is_watertight(candidate_path)
    manifold = is_manifold(candidate_path)
    nc_score = 1.0 if (watertight and manifold) else (0.5 if manifold else 0.0)
    
    geo_subscore = 0.5 * fscore_val + 0.3 * (1.0 - _clamp(chamfer / 0.005, 0.0, 1.0)) + 0.2 * nc_score
    
    # --- Visual ---
    ssim = ssim_score(reference_path, candidate_path)
    lpips = lpips_score(reference_path, candidate_path)
    
    if math.isnan(lpips) or math.isinf(lpips):
        warnings_list.append("Visual degraded: lpips is NaN/Inf, falling back to ssim only")
        vis_subscore = ssim
    else:
        vis_subscore = 0.5 * ssim + 0.5 * (1.0 - _clamp(lpips / 0.5, 0.0, 1.0))
        
    # --- Topology ---
    q_ref = quad_ratio(reference_path)
    q_cand = quad_ratio(candidate_path)
    q_delta = abs(q_ref - q_cand)
    
    try:
        nm_ref = non_manifold_edge_count(reference_path)
        nm_cand = non_manifold_edge_count(candidate_path)
        nm_match = (nm_ref == nm_cand)
        ef_cand = edge_flow_regularity(candidate_path)
        
        top_subscore = 0.4 * (1.0 - q_delta) + 0.4 * (1.0 if nm_match else 0.0) + 0.2 * ef_cand
    except Exception as e:
        warnings_list.append("Topology broken: nm_count raised")
        nm_match = False
        ef_cand = float('nan')
        top_subscore = 0.0
        
    # --- Composite ---
    final_score = w_geo * geo_subscore + w_vis * vis_subscore + w_top * top_subscore
    
    return CompositeScore(
        score=final_score,
        geo_subscore=geo_subscore,
        vis_subscore=vis_subscore,
        top_subscore=top_subscore,
        weights=(w_geo, w_vis, w_top),
        asset_class=asset_class,
        chamfer=chamfer,
        ssim=ssim,
        lpips=lpips,
        quad_ratio_delta=q_delta,
        nm_edges_match=nm_match,
        edge_flow_regularity=ef_cand if not math.isnan(ef_cand) else 0.0,
        warnings=tuple(warnings_list)
    )
