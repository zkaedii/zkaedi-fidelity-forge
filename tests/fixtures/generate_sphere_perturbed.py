"""
Generator for tests/fixtures/sphere_perturbed.glb.

This fixture exists for Phase 5.1+ composite scoring noise-floor
purposes. It mathematically establishes an empirical visual noise floor
using a targeted Gaussian vertex jitter (m=0.002). It is NOT intended
for format-collapse testing (the dead Approach A).
"""
import numpy as np
import trimesh
from pathlib import Path

def main():
    # Paths
    base_dir = Path("/home/zkaedi/zkaedi-fidelity-forge/tests/fixtures")
    ref_path = base_dir / "sphere_reference.glb"
    out_path = base_dir / "sphere_perturbed.glb"
    
    # Load reference
    mesh = trimesh.load(ref_path, force='mesh')
    
    # Apply Gaussian noise (local random state for hash stability)
    rng = np.random.RandomState(42)
    noise = rng.normal(0, 0.002, mesh.vertices.shape)
    mesh.vertices += noise
    
    # Deterministic face order
    mesh.faces = mesh.faces[np.lexsort(mesh.faces.T)]
    
    # Export
    mesh.export(out_path)

if __name__ == "__main__":
    main()
