"""
src/fidelity_gate/metrics_visual.py -- Phase 3 visual metrics.

OSMesa hard dependency: PYOPENGL_PLATFORM=osmesa and PYGLET_HEADLESS=1
are set in fidelity_gate/__init__.py before this module is imported, and
re-set in _require_pyrender() as belt-and-suspenders.

8-camera rig (SEALED -- do not change without re-sealing Phase 3):
  6 cardinal axis:  +/-X, +/-Y, +/-Z  (look_at = AABB centroid)
  2 isometric:      r*(+1,+1,+1)/sqrt(3),  r*(-1,-1,+1)/sqrt(3)
  r = 2.0 * max(AABB half-extents)
  fov_y = 60 deg, aspect = 1.0, near = 0.01, far = 10*r

Public functions (Phase 3.1 implemented; 3.2-3.5 are NotImplementedError stubs):
    make_camera_rig  -- build locked 8-pose rig from mesh AABB
    render_views     -- STUB Phase 3.2
    ssim_score       -- STUB Phase 3.3
    lpips_score      -- STUB Phase 3.4
    dists_score      -- STUB Phase 3.5 (returns UNVERIFIED tuple)

# TODO(piq): implement dists_score once piq>=0.8 dep is approved.
"""

from __future__ import annotations

import math
import os
import warnings
from dataclasses import dataclass
from pathlib import Path
from typing import List, Tuple

import numpy as np
import trimesh

from fidelity_gate._hashing import sha256_file as _content_hash

# -- Determinism setup (module-load time) ------------------------------------
# Must precede any torch / lpips import.
os.environ.setdefault("PYTHONHASHSEED", "0")

# -- Camera rig constants (SEALED) -------------------------------------------
_FOV_Y_DEG: float = 60.0
_ASPECT: float = 1.0
_NEAR: float = 0.01
_R_FACTOR: float = 2.0      # r = R_FACTOR * max_half_extent
_FAR_FACTOR: float = 10.0   # far = FAR_FACTOR * r


@dataclass(frozen=True)
class CameraPose:
    """A single camera pose in world space."""
    position: np.ndarray   # shape (3,), float64 -- eye/camera position
    look_at:  np.ndarray   # shape (3,), float64 -- target point
    up:       np.ndarray   # shape (3,), float64 -- up vector
    fov_y:    float        # vertical FOV in degrees
    aspect:   float        # width / height (always 1.0 for 256x256)
    near:     float        # near clip plane distance
    far:      float        # far clip plane distance

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, CameraPose):
            return NotImplemented
        return (
            np.array_equal(self.position, other.position)
            and np.array_equal(self.look_at, other.look_at)
            and np.array_equal(self.up, other.up)
            and self.fov_y == other.fov_y
            and self.aspect == other.aspect
            and self.near == other.near
            and self.far == other.far
        )

    def __hash__(self) -> int:
        return hash((
            tuple(float(x) for x in self.position),
            tuple(float(x) for x in self.look_at),
            tuple(float(x) for x in self.up),
            self.fov_y, self.aspect, self.near, self.far,
        ))


def make_camera_rig(mesh: trimesh.Trimesh) -> List[CameraPose]:
    """
    Return the sealed 8-pose rig centred on the mesh AABB.

    Geometry (LOCKED -- changing these values invalidates every Phase 3 seal):

        r   = 2.0 * max(AABB half-extents along each axis)
        far = 10.0 * r
        fov_y = 60 deg, aspect = 1.0, near = 0.01

        cam[0]  +X:   C + ( r,   0,   0  )  up=(0,1,0)
        cam[1]  -X:   C + (-r,   0,   0  )  up=(0,1,0)
        cam[2]  +Y:   C + ( 0,   r,   0  )  up=(0,0,1)
        cam[3]  -Y:   C + ( 0,  -r,   0  )  up=(0,0,1)
        cam[4]  +Z:   C + ( 0,   0,   r  )  up=(0,1,0)
        cam[5]  -Z:   C + ( 0,   0,  -r  )  up=(0,1,0)
        cam[6]  Iso+: C + r*(+1,+1,+1)/sqrt(3)  up=(0,1,0)
        cam[7]  Iso-: C + r*(-1,-1,+1)/sqrt(3)  up=(0,1,0)

    All cameras look at C (AABB centroid).

    Parameters
    ----------
    mesh : trimesh.Trimesh

    Returns
    -------
    List[CameraPose]
        Exactly 8 CameraPose instances in canonical order.
    """
    bounds = mesh.bounding_box.bounds            # (2, 3): [min, max]
    C = mesh.bounding_box.centroid               # (3,)
    half_extents = (bounds[1] - bounds[0]) / 2.0
    max_ext = float(half_extents.max())
    r = _R_FACTOR * max_ext
    far = _FAR_FACTOR * r
    s3 = r / math.sqrt(3.0)

    up_y = np.array([0.0, 1.0, 0.0])
    up_z = np.array([0.0, 0.0, 1.0])

    def _pose(offset: np.ndarray, up: np.ndarray) -> CameraPose:
        return CameraPose(
            position=C + offset,
            look_at=C.copy(),
            up=up.copy(),
            fov_y=_FOV_Y_DEG,
            aspect=_ASPECT,
            near=_NEAR,
            far=far,
        )

    return [
        _pose(np.array([ r,   0.0,  0.0]), up_y),  # 0: +X
        _pose(np.array([-r,   0.0,  0.0]), up_y),  # 1: -X
        _pose(np.array([ 0.0,  r,   0.0]), up_z),  # 2: +Y
        _pose(np.array([ 0.0, -r,   0.0]), up_z),  # 3: -Y
        _pose(np.array([ 0.0,  0.0,  r ]), up_y),  # 4: +Z
        _pose(np.array([ 0.0,  0.0, -r ]), up_y),  # 5: -Z
        _pose(np.array([ s3,   s3,   s3]), up_y),  # 6: Iso(+1,+1,+1)/sqrt3
        _pose(np.array([-s3,  -s3,   s3]), up_y),  # 7: Iso(-1,-1,+1)/sqrt3
    ]


# -- Pyrender lazy loader ----------------------------------------------------

def _require_pyrender():
    """
    Lazily import pyrender with OSMesa forced.

    Called at the top of every rendering function so that
    `import fidelity_gate` succeeds even when OSMesa is not installed.
    """
    os.environ["PYOPENGL_PLATFORM"] = "osmesa"
    os.environ["PYGLET_HEADLESS"] = "1"
    try:
        import pyrender as _pr  # noqa: F401
        return _pr
    except ImportError as _e:
        raise ImportError(
            "pyrender is not importable. OSMesa is a hard dependency.\n"
            "Install (WSL2): sudo apt install libosmesa6-dev libgl1-mesa-dri\n"
            f"Original error: {_e}"
        ) from _e


# -- Phase 3.2-3.5 stubs -----------------------------------------------------

def _lookat_pose(
    eye: "np.ndarray",
    target: "np.ndarray",
    up: "np.ndarray",
) -> "np.ndarray":
    """
    Build a 4x4 camera-to-world matrix using OpenGL/pyrender conventions.

    Camera looks along -Z in camera space (OpenGL convention).
    Returns a float64 (4, 4) ndarray.
    """
    eye = np.asarray(eye, dtype=np.float64)
    target = np.asarray(target, dtype=np.float64)
    up = np.asarray(up, dtype=np.float64)

    forward = target - eye
    fwd_norm = float(np.linalg.norm(forward))
    if fwd_norm < 1e-12:
        forward = np.array([0.0, 0.0, -1.0])
    else:
        forward = forward / fwd_norm

    right = np.cross(forward, up)
    right_norm = float(np.linalg.norm(right))
    if right_norm < 1e-12:
        # Degenerate: forward parallel to up - use fallback
        right = np.cross(forward, np.array([1.0, 0.0, 0.0]))
        right = right / float(np.linalg.norm(right))
    else:
        right = right / right_norm

    true_up = np.cross(right, forward)

    pose = np.eye(4, dtype=np.float64)
    pose[:3, 0] = right
    pose[:3, 1] = true_up
    pose[:3, 2] = -forward   # OpenGL: camera looks along -Z
    pose[:3, 3] = eye
    return pose


def render_views(
    mesh: trimesh.Trimesh,
    rig: List[CameraPose],
    width: int = 256,
    height: int = 256,
) -> np.ndarray:
    """
    Render mesh from each pose in rig using OSMesa/pyrender.

    Lighting: per-camera directional headlight (intensity=3.0) +
    scene ambient (0.3, 0.3, 0.3). Both are fixed and deterministic.

    Parameters
    ----------
    mesh : trimesh.Trimesh
    rig : List[CameraPose]
        Camera poses from make_camera_rig or equivalent.
    width, height : int
        Render resolution. Default 256x256.

    Returns
    -------
    np.ndarray
        Shape (len(rig), height, width, 3), dtype float32, range [0, 1].
        Bit-identical across calls with the same mesh and rig.
    """
    pr = _require_pyrender()

    # Build pyrender mesh. smooth=False uses face normals -> deterministic.
    mesh_pr = pr.Mesh.from_trimesh(mesh, smooth=False)

    # Scene with fixed ambient light
    scene = pr.Scene(ambient_light=np.array([0.3, 0.3, 0.3, 1.0], dtype=np.float32))
    mesh_node = scene.add(mesh_pr)

    renderer = pr.OffscreenRenderer(viewport_width=width, viewport_height=height)

    frames: list = []
    try:
        for pose in rig:
            cam = pr.PerspectiveCamera(
                yfov=math.radians(pose.fov_y),
                aspectRatio=pose.aspect,
                znear=pose.near,
                zfar=pose.far,
            )
            cam_pose_mat = _lookat_pose(pose.position, pose.look_at, pose.up)

            # Per-camera headlight: directional light co-located with camera
            light = pr.DirectionalLight(color=np.ones(3, dtype=np.float32), intensity=3.0)

            cam_node = scene.add(cam, pose=cam_pose_mat)
            light_node = scene.add(light, pose=cam_pose_mat)

            color_uint8, _ = renderer.render(scene)   # (H, W, 3) uint8
            frames.append(color_uint8)

            scene.remove_node(cam_node)
            scene.remove_node(light_node)
    finally:
        renderer.delete()

    # Stack and normalise: (N, H, W, 3) float32 in [0, 1]
    return np.stack(frames, axis=0).astype(np.float32) / 255.0


def ssim_score(ref_path: Path, candidate_path: Path) -> float:
    """
    Mean structural similarity (SSIM) over 8 rendered views.

    Hash short-circuit: if sha256(ref_path) == sha256(candidate_path),
    returns 1.0 exactly without rendering or calling scikit-image.
    This mirrors the chamfer_distance identity pattern.

    Otherwise: loads both meshes, builds the rig from ref_mesh, renders
    both with the same rig, computes per-view SSIM with skimage, returns
    the mean over all 8 views.

    Parameters
    ----------
    ref_path : Path
        Path to the reference mesh file.
    candidate_path : Path
        Path to the candidate mesh file.

    Returns
    -------
    float
        In [0.0, 1.0]; 1.0 = structurally identical (or hash-identical).
        Higher is better.
    """
    # -- Hash short-circuit (MUST be first) ----------------------------------
    if _content_hash(ref_path) == _content_hash(candidate_path):
        return 1.0   # analytical identity; bypass all rendering

    # -- Load meshes ---------------------------------------------------------
    ref_mesh  = trimesh.load(str(ref_path),  force="mesh")
    cand_mesh = trimesh.load(str(candidate_path), force="mesh")

    # -- Build rig from reference AABB; use SAME rig for both ----------------
    rig = make_camera_rig(ref_mesh)

    # -- Render both meshes --------------------------------------------------
    ref_views  = render_views(ref_mesh,  rig)   # (N, H, W, 3) float32 [0,1]
    cand_views = render_views(cand_mesh, rig)

    # -- Per-view SSIM, averaged ---------------------------------------------
    from skimage.metrics import structural_similarity  # deterministic; no RNG

    ssim_vals: list = []
    for i in range(len(rig)):
        val = structural_similarity(
            ref_views[i],
            cand_views[i],
            channel_axis=2,   # (H, W, C) layout
            data_range=1.0,   # float32 images in [0, 1]
        )
        ssim_vals.append(float(val))

    return float(np.mean(ssim_vals))


def lpips_score(ref_path: Path, candidate_path: Path) -> float:
    """
    Mean LPIPS (AlexNet, CPU) over 8 rendered views.

    Hash short-circuit: if sha256(ref_path) == sha256(candidate_path),
    returns 0.0 exactly without rendering or instantiating torch/LPIPS.

    Otherwise: loads both meshes, builds the rig from ref_mesh, renders
    both with the same rig, and computes per-view LPIPS using torch.

    Parameters
    ----------
    ref_path : Path
        Path to the reference mesh file.
    candidate_path : Path
        Path to the candidate mesh file.

    Returns
    -------
    float
        Distance >= 0.0; 0.0 = perceptual identity. Lower is better.
    """
    # -- Hash short-circuit (MUST be first) ----------------------------------
    if _content_hash(ref_path) == _content_hash(candidate_path):
        return 0.0   # analytical identity; bypass rendering and neural net

    # -- Load meshes ---------------------------------------------------------
    ref_mesh  = trimesh.load(str(ref_path),  force="mesh")
    cand_mesh = trimesh.load(str(candidate_path), force="mesh")

    # -- Build rig from reference AABB; use SAME rig for both ----------------
    rig = make_camera_rig(ref_mesh)

    # -- Render both meshes --------------------------------------------------
    ref_views  = render_views(ref_mesh,  rig)   # (N, H, W, 3) float32 [0,1]
    cand_views = render_views(cand_mesh, rig)

    # -- Perceptual distance (LPIPS) -----------------------------------------
    import torch
    import lpips

    # Enforce strict determinism for the neural network pass
    torch.use_deterministic_algorithms(True)
    torch.manual_seed(0)

    # LPIPS expects NCHW format in [-1, 1] range.
    # render_views returns NHWC in [0, 1].
    ref_tensor = torch.from_numpy(ref_views).permute(0, 3, 1, 2) * 2.0 - 1.0
    cand_tensor = torch.from_numpy(cand_views).permute(0, 3, 1, 2) * 2.0 - 1.0

    # Instantiate AlexNet backend on CPU
    # TODO(lpips-deprecation): lpips package triggers torchvision deprecation warning for 'pretrained' kwarg.
    loss_fn = lpips.LPIPS(net='alex', version='0.1', verbose=False)

    with torch.no_grad():
        distances = loss_fn(ref_tensor, cand_tensor)  # (N, 1, 1, 1)

    return float(distances.mean().item())


_dists_warned: bool = False


def dists_score(
    ref_path: Path,
    candidate_path: Path,
) -> Tuple[None, str, str]:
    """
    DISTS stub. piq backend not approved in Phase 3.

    Emits a single warnings.warn per process (not per call).

    Returns:
        Tuple[None, str, str]: (None, "UNVERIFIED", "dists backend not installed")

    # TODO(piq): replace with real implementation once piq>=0.8 dep is approved.
    """
    global _dists_warned
    if not _dists_warned:
        warnings.warn(
            "dists_score is a stub: piq dep not approved. "
            "Returns UNVERIFIED. See # TODO(piq) in metrics_visual.py.",
            UserWarning,
            stacklevel=2,
        )
        _dists_warned = True
    return (None, "UNVERIFIED", "dists backend not installed")
