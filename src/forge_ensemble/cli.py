import argparse
import json
import sys
import os
import hashlib
from pathlib import Path

import forge_ensemble
from forge_ensemble.manifest_loader import IncompatibleManifestError

def main() -> int:
    parser = argparse.ArgumentParser(description="ZKAEDI Fidelity Forge - Module 3: Forge Ensemble")
    subparsers = parser.add_subparsers(dest="command", required=True)
    
    recon_parser = subparsers.add_parser("reconstruct", help="Reconstruct 3D GLB from multiview manifest")
    recon_parser.add_argument("--manifest", type=Path, required=True, help="Path to Module 2 manifest.json")
    recon_parser.add_argument("--provider", choices=["mock", "fal"], default="mock", help="Reconstruction provider (default: mock)")
    recon_parser.add_argument("--out", type=Path, required=True, help="Output path for the generated .glb file")
    recon_parser.add_argument("--seed", type=int, default=42, help="Seed for generation (default: 42)")
    recon_parser.add_argument("--cassette", type=Path, help="Path to fal-ai cassette JSON (only used with fal provider)")
    
    args = parser.parse_args()
    
    if args.provider == "fal":
        if not args.cassette and not os.environ.get("FAL_KEY"):
            print("ERROR: FalProvider requires either --cassette or FAL_KEY", file=sys.stderr)
            return 1
        
        if args.cassette:
            os.environ["FORGE_ENSEMBLE_CASSETTE_PATH"] = str(args.cassette.resolve())
            
        provider = forge_ensemble.FalProvider()
    else:
        provider = forge_ensemble.MockProvider()
        
    config = forge_ensemble.ForgeConfig(seed=args.seed)
    
    # Read source manifest verbatim
    source_manifest_dict = json.loads(args.manifest.read_text(encoding="utf-8"))
    
    # manifest_loader requires 'filename' in views and a Path to infer base_dir.
    # Module 2 CLI might not output 'filename'. We inject it and create a temporary manifest.
    tmp_manifest_path = args.manifest.with_name(args.manifest.name + ".tmp")
    needs_tmp = False
    
    for idx, view in enumerate(source_manifest_dict.get("result", {}).get("views", [])):
        if "filename" not in view:
            view["filename"] = f"view_{idx}.png"
            needs_tmp = True
            
    manifest_to_use = args.manifest
    if needs_tmp:
        tmp_manifest_path.write_text(json.dumps(source_manifest_dict), encoding="utf-8")
        manifest_to_use = tmp_manifest_path
    
    try:
        result = provider.reconstruct(manifest_to_use, config)
    except IncompatibleManifestError as e:
        print(f"MANIFEST ERROR: {e}", file=sys.stderr)
        if needs_tmp and tmp_manifest_path.exists(): tmp_manifest_path.unlink()
        return 2
    except Exception as e:
        print(f"RUNTIME ERROR: {e}", file=sys.stderr)
        if needs_tmp and tmp_manifest_path.exists(): tmp_manifest_path.unlink()
        return 1
        
    if needs_tmp and tmp_manifest_path.exists(): tmp_manifest_path.unlink()
        
    # Write GLB
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(result.glb_bytes)
    
    # Calculate SHA256 of the generated file
    glb_sha256 = hashlib.sha256(result.glb_bytes).hexdigest()
    
    # We use the original verbatim dict
    source_manifest_dict = json.loads(args.manifest.read_text(encoding="utf-8"))
    
    sidecar_path = args.out.with_name(args.out.name + ".manifest.json")
    sidecar_manifest = {
        "forge_ensemble_manifest_version": "0.1",
        "source_manifest": source_manifest_dict,
        "forge_result": result.to_dict(),
        "glb_path": args.out.name,
        "glb_sha256": glb_sha256
    }
    
    with open(sidecar_path, "w", encoding="utf-8") as f:
        json.dump(sidecar_manifest, f, indent=2)
        
    return 0

if __name__ == "__main__":
    sys.exit(main())
