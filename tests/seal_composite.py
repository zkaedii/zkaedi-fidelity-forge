import sys
from pathlib import Path
from fidelity_gate.composite import composite_score, WEIGHTS

def main():
    base = Path("tests/fixtures")
    fixtures = [
        ("sphere_reference", base / "sphere_reference.glb"),
        ("sphere_deformed", base / "sphere_deformed.glb"),
        ("sphere_perturbed", base / "sphere_perturbed.glb"),
    ]
    ref = base / "sphere_reference.glb"

    # Header
    print(f"{'fixture':<20} ", end="")
    for ac in WEIGHTS.keys():
        print(f"{ac:<12} ", end="")
    print()
    print("-" * 95)

    # Rows
    for name, path in fixtures:
        print(f"{name:<20} ", end="")
        for ac in WEIGHTS.keys():
            res = composite_score(ref, path, asset_class=ac)
            print(f"{res.score:<12.6f} ", end="")
        print()

if __name__ == "__main__":
    main()
