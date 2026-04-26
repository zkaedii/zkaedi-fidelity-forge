"""
fidelity_gate — Public API surface for the ZKAEDI Fidelity Forge gate module.

This is the ONLY module downstream consumers import. All implementation
modules (metrics_geometry, metrics_visual, etc.) are private.

Downstream usage::

    from fidelity_gate import composite_score, classify, seal_verdict
    from fidelity_gate import append_entry, verify_registry
    from fidelity_gate import Verdict, VerdictStatus, SealedVerdict
    from fidelity_gate import SealedRecordError

Version: 0.1.0
"""


from fidelity_gate.metrics_geometry import (
    GeometryMetrics,
    chamfer_distance,
    fscore,
    is_watertight,
    is_manifold,
    normal_consistency,
)
from fidelity_gate.metrics_visual import (
    CameraPose,
    make_camera_rig,
    render_views,
    lpips_score,
    ssim_score,
    dists_score,
)
from fidelity_gate.metrics_topology import (
    TopologyMetrics,
    quad_ratio,
    edge_flow_regularity,
    non_manifold_edge_count,
    tri_quad_mix,
)
from fidelity_gate.composite import (
    CompositeScore,
    composite_score,
)
from fidelity_gate.exceptions import SealedRecordError
from fidelity_gate.verdict import (
    Verdict,
    VerdictStatus,
    classify,
)
from fidelity_gate.canary import (
    SealedVerdict,
    seal_verdict,
    verify_seal,
)
from fidelity_gate.registry import (
    RegistryEntry,
    append_entry,
    verify_registry,
    replay_registry,
)
from fidelity_gate.cli import main


def preflight() -> None:
    """
    Run all hard-dependency checks and raise ``ImportError`` with install
    instructions for any missing dependency.

    Downstream modules call this on initialisation::

        import fidelity_gate
        fidelity_gate.preflight()   # fails fast with clear install message

    Checks performed
    ----------------
    - trimesh      (geometry loading)
    - open3d       (geometry processing)
    - numpy        (numeric)
    - torch        (LPIPS, composite PRIME step)
    - lpips        (visual metric)
    - skimage      (SSIM)
    - sklearn      (KDTree for Chamfer)
    - pyrender     (headless rendering; requires OSMesa on Linux/WSL2)

    Raises
    ------
    ImportError
        On the first missing or broken dependency, with the package name and
        install instructions in the error message.
    """
    _checks = [
        ("trimesh",   "pip install trimesh>=4.0"),
        ("open3d",    "pip install open3d>=0.18  (requires Python 3.11/3.12)"),
        ("numpy",     "pip install numpy>=1.26"),
        ("torch",     "pip install torch>=2.2"),
        ("lpips",     "pip install lpips>=0.1.4"),
        ("skimage",   "pip install scikit-image>=0.22"),
        ("sklearn",   "pip install scikit-learn>=1.4"),
    ]
    missing = []
    for mod, hint in _checks:
        try:
            __import__(mod)
        except ImportError:
            missing.append(f"  {mod}: {hint}")

    # OSMesa / pyrender checked separately with the env var pre-set
    import os as _os
    _os.environ["PYOPENGL_PLATFORM"] = "osmesa"
    # Required for pyrender 0.1.45 + pyglet 1.5.x on headless WSL2
    _os.environ["PYGLET_HEADLESS"] = "1"
    try:
        import pyrender as _  # noqa: F401
    except ImportError as _e:
        missing.append(
            "  pyrender (OSMesa required):\n"
            "    WSL2:   sudo apt install libosmesa6-dev libgl1-mesa-dri\n"
            "    Win:    use WSL2 or Mesa build with OSMesa support"
        )

    if missing:
        raise ImportError(
            "fidelity_gate.preflight() found missing dependencies:\n"
            + "\n".join(missing)
        )


__version__: str = "0.1.0"

__all__: list[str] = [
    # Exceptions
    "SealedRecordError",
    # Geometry metrics
    "GeometryMetrics",
    "chamfer_distance",
    "fscore",
    "is_watertight",
    "is_manifold",
    "normal_consistency",
    # Visual metrics
    "CameraPose",
    "make_camera_rig",
    "render_views",
    "lpips_score",
    "ssim_score",
    "dists_score",
    # Topology metrics
    "TopologyMetrics",
    "quad_ratio",
    "edge_flow_regularity",
    "non_manifold_edge_count",
    "tri_quad_mix",
    # Composite
    "CompositeScore",
    "composite_score",
    # Verdict
    "Verdict",
    "VerdictStatus",
    "classify",
    # Canary
    "SealedVerdict",
    "seal_verdict",
    "verify_seal",
    # Registry
    "RegistryEntry",
    "append_entry",
    "verify_registry",
    "replay_registry",
    # CLI
    "main",
    # Preflight
    "preflight",
    # Version
    "__version__",
]
