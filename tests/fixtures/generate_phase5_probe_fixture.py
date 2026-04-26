import numpy as np
import trimesh
from pathlib import Path

# Set deterministic seed
np.random.seed(42)

# Generate base primitive
mesh = trimesh.creation.icosahedron()

# Subdivide to increase vertex/face complexity
mesh = mesh.subdivide().subdivide()

# Apply micro-jitter
jitter = np.random.uniform(0.95, 1.05, size=mesh.vertices.shape)
mesh.vertices *= jitter

# Apply macroscopic spire
mask = mesh.vertices[:, 1] > 0.5
mesh.vertices[mask, 1] *= 1.5

# Deterministic face ordering
mesh.faces = mesh.faces[np.lexsort(mesh.faces.T)]

# Export to both formats (without fixing normals)
out_dir = Path("/home/zkaedi/zkaedi-fidelity-forge/tests/fixtures")
mesh.export(out_dir / "asymmetric_probe.glb")
mesh.export(out_dir / "asymmetric_probe.obj")
