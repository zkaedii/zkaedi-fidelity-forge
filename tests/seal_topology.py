import sys
from pathlib import Path
from fidelity_gate.metrics_topology import (
    quad_ratio,
    edge_flow_regularity,
    non_manifold_edge_count,
    tri_quad_mix,
)

fixtures = [
    'sphere_reference.glb',
    'sphere_reference.obj',
    'sphere_deformed.glb',
    'quad_mesh.obj',
    'tri_mesh.glb',
    'nonmanifold.glb',
]

print("Phase 4 Topology Metrics Seal Table")
print("===================================")
print(f"{'Fixture':<25} | {'Quad Ratio':<10} | {'Edge Flow':<10} | {'NM Edges':<8} | {'Tri/Quad Mix'}")
print("-" * 80)

for f in fixtures:
    p = Path(f"tests/fixtures/{f}")
    q = quad_ratio(p)
    e = edge_flow_regularity(p)
    nm = non_manifold_edge_count(p)
    tmix = tri_quad_mix(p)
    print(f"{f:<25} | {q:<10.4f} | {e:<10.6f} | {nm:<8} | ({tmix[0]:.1f}, {tmix[1]:.1f})")
