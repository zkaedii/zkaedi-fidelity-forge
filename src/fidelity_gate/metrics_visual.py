"""
fidelity_gate.metrics_visual — Visual fidelity metrics via multi-view rendering.

OSMesa hard dependency: this module sets PYOPENGL_PLATFORM="osmesa" before
importing pyrender. If pyrender is not importable, an ImportError is raised
with the install command. OSMesa must be present — there is no soft fallback.

Install (WSL2): sudo apt install libosmesa6-dev libgl1-mesa-dri
Install (Windows native): use WSL2 or a Mesa build with osmesa support.

10-camera rig:
  6 axis-aligned: (±r,0,0), (0,±r,0), (0,0,±r)
  4 tetrahedral: (r/√3,r/√3,r/√3), (-r/√3,-r/√3,r/√3),
                 (r/√3,-r/√3,-r/√3), (-r/√3,r/√3,-r/√3)
  where r = bounding_sphere_radius * 2.5

All functions are deterministic given fixed seeds.

Public functions (via fidelity_gate.__init__ only):
    render_views     — render 10 views of a mesh to RGB arrays
    lpips_score      — mean LPIPS over 10 view pairs
    ssim_score       — mean SSIM over 10 view pairs
    dists_score      — STUB (piq dep missing); returns 0.0 with UserWarning

# TODO(piq): implement dists_score once piq>=0.8 dep is approved in a
#            follow-up dispatch. See implementation_plan.md Open Questions.
"""

from __future__ import annotations

import os
import warnings
from dataclasses import dataclass, field
from pathlib import Path


def _require_pyrender():
    """
    Lazily import pyrender with OSMesa forced.

    Called at the top of every rendering function (not at module load time)
    so that ``import fidelity_gate`` succeeds even when OSMesa is not
    installed — the error is deferred until a visual metric is actually called.

    On Windows native (no OSMesa.dll), this raises ImportError with the
    install instructions. Phase 3 gate-fails if this is not resolved.
    """
    # MUST be set before any pyrender import.
    os.environ["PYOPENGL_PLATFORM"] = "osmesa"
    # Required for pyrender 0.1.45 + pyglet 1.5.x on headless WSL2:
    # pyglet tries to create a GLX shadow window on import without this.
    os.environ["PYGLET_HEADLESS"] = "1"
    try:
        import pyrender as _pr  # noqa: F401
        return _pr
    except ImportError as _e:
        raise ImportError(
            "pyrender is not importable. OSMesa is a hard dependency for "
            "fidelity_gate visual metrics.\n"
            "Install:\n"
            "  WSL2:            sudo apt install libosmesa6-dev libgl1-mesa-dri\n"
            "  Windows native:  use WSL2 or build Mesa with osmesa support.\n"
            f"Original error: {_e}"
        ) from _e


@dataclass
class VisualMetrics:
    """Container for all visual metric results for one asset."""
    lpips: float
    ssim: float
    dists: float  # always 0.0 until piq dep is approved


def render_views(
    mesh_path: Path,
    image_size: int = 256,
    torch_seed: int = 0,
    numpy_seed: int = 0,
) -> list:
    """
    Render 10 views of a mesh using a fixed 10-camera rig and fixed lighting.

    Camera positions (r = bounding_sphere_radius * 2.5):
        Axis-aligned (6):
            ( r, 0, 0), (-r, 0, 0)
            ( 0, r, 0), ( 0,-r, 0)
            ( 0, 0, r), ( 0, 0,-r)
        Tetrahedral corners (4):
            ( r/√3,  r/√3,  r/√3)
            (-r/√3, -r/√3,  r/√3)
            ( r/√3, -r/√3, -r/√3)
            (-r/√3,  r/√3, -r/√3)

    All cameras look at the mesh centroid.
    Lighting: single directional light at (1,1,1) normalized, intensity 1.0.

    Units
    -----
    Output images are uint8 RGB arrays of shape (H, W, 3) with H=W=image_size.

    Expected range
    --------------
    List of 10 numpy arrays, dtype=uint8, values in [0, 255].

    Seed dependency
    ---------------
    ``torch.manual_seed(torch_seed)`` and ``np.random.seed(numpy_seed)``
    called at function entry. Defaults: torch_seed=0, numpy_seed=0.

    Parameters
    ----------
    mesh_path : Path
        Path to the mesh file (GLB/OBJ/PLY).
    image_size : int
        Width and height of rendered images in pixels. Default 256.
    torch_seed : int
        PyTorch RNG seed. Default 0.
    numpy_seed : int
        NumPy RNG seed. Default 0.

    Returns
    -------
    list[np.ndarray]
        10 RGB images as uint8 numpy arrays of shape (image_size, image_size, 3).
    """
    raise NotImplementedError("Phase 3: implement render_views")


def lpips_score(
    views_a: list,
    views_b: list,
    torch_seed: int = 0,
) -> float:
    """
    Compute mean LPIPS (Learned Perceptual Image Patch Similarity) over view pairs.

    Formula
    -------
    LPIPS = (1/N) Σ_{i=1}^{N} lpips_net(views_a[i], views_b[i])

    Where N=10 (number of camera views) and lpips_net is lpips.LPIPS(net='vgg').

    Units
    -----
    Unitless perceptual distance. Lower is more similar.

    Expected range
    --------------
    [0.0, ∞). Identical images → ~0.0 (< 0.01 for identical mesh renders).
    Shuffled/mismatched views → typically > 0.1.

    Seed dependency
    ---------------
    ``torch.manual_seed(torch_seed)`` called at entry. VGG weights are fixed;
    seed only affects any stochastic dropout if present (none in eval mode).

    Parameters
    ----------
    views_a : list[np.ndarray]
        10 RGB images from the candidate mesh.
    views_b : list[np.ndarray]
        10 RGB images from the ground-truth mesh (same camera positions).
    torch_seed : int
        PyTorch RNG seed. Default 0.

    Returns
    -------
    float
        Mean LPIPS across all 10 view pairs.
    """
    raise NotImplementedError("Phase 3: implement lpips_score")


def ssim_score(
    views_a: list,
    views_b: list,
) -> float:
    """
    Compute mean SSIM (Structural Similarity Index) over view pairs.

    Formula
    -------
    SSIM = (1/N) Σ_{i=1}^{N} ssim(views_a[i], views_b[i])

    Using ``skimage.metrics.structural_similarity`` with ``channel_axis=-1``.

    Units
    -----
    Unitless index. Higher is more similar.

    Expected range
    --------------
    [-1.0, 1.0]. Identical images → ~1.0 (> 0.99 for identical mesh renders).
    Random noise vs blank → near 0.

    Seed dependency
    ---------------
    None. SSIM is deterministic given fixed input arrays.

    Parameters
    ----------
    views_a : list[np.ndarray]
        10 RGB images from the candidate mesh.
    views_b : list[np.ndarray]
        10 RGB images from the ground-truth mesh.

    Returns
    -------
    float
        Mean SSIM across all 10 view pairs.
    """
    raise NotImplementedError("Phase 3: implement ssim_score")


def dists_score(
    views_a: list,
    views_b: list,
) -> float:
    """
    Compute DISTS (Deep Image Structure and Texture Similarity) over view pairs.

    Formula
    -------
    DISTS = (1/N) Σ_{i=1}^{N} dists_net(views_a[i], views_b[i])

    Where dists_net comes from the ``piq`` library (piq.DISTS).

    Units
    -----
    Unitless perceptual distance. Lower is more similar.

    Expected range
    --------------
    [0.0, 1.0] approximately. Currently always returns 0.0 (stub).

    Seed dependency
    ---------------
    None (stub).

    # TODO(piq): Replace stub with real implementation once piq>=0.8 dep
    # is approved in a follow-up dispatch. Import: from piq import DISTS.

    Parameters
    ----------
    views_a : list[np.ndarray]
        10 RGB images from the candidate mesh.
    views_b : list[np.ndarray]
        10 RGB images from the ground-truth mesh.

    Returns
    -------
    float
        Always 0.0 until piq dep is approved. Emits UserWarning.
    """
    warnings.warn(
        "dists_score is a stub: piq dep not yet approved. "
        "Returns 0.0. See # TODO(piq) in metrics_visual.py.",
        UserWarning,
        stacklevel=2,
    )
    return 0.0


def compute_visual_metrics(
    mesh_path: Path,
    gt_path: Path,
    image_size: int = 256,
) -> VisualMetrics:
    """
    Compute all visual metrics in one call.

    Returns a ``VisualMetrics`` dataclass. Raises NotImplementedError
    for lpips_score and ssim_score until Phase 3 is complete.
    dists_score always returns 0.0 with UserWarning (stub).
    """
    raise NotImplementedError("Phase 3: implement compute_visual_metrics")
