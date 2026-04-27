import argparse
import sys
from pathlib import Path

from forge_registry.ingestor import register_multiview, register_forge
from forge_registry.verifier import verify_chain
from forge_registry.exceptions import RegistryError, ArtifactMissingError
from forge_ensemble.manifest_loader import IncompatibleManifestError

def main():
    parser = argparse.ArgumentParser(description="Zkaedi Fidelity Forge Audit Registry CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)
    
    # Subcommand: register-multiview
    parser_mv = subparsers.add_parser("register-multiview", help="Register a Module 2 multiview manifest")
    parser_mv.add_argument("--manifest", type=Path, required=True, help="Path to manifest.json")
    parser_mv.add_argument("--registry", type=Path, required=True, help="Path to JSONL registry (append-only)")
    
    # Subcommand: register-forge
    parser_forge = subparsers.add_parser("register-forge", help="Register a Module 3 sidecar manifest")
    parser_forge.add_argument("--sidecar", type=Path, required=True, help="Path to cube.glb.manifest.json")
    parser_forge.add_argument("--registry", type=Path, required=True, help="Path to JSONL registry (append-only)")
    
    # Subcommand: verify
    parser_verify = subparsers.add_parser("verify", help="Verify the cryptographic chain")
    parser_verify.add_argument("--registry", type=Path, required=True, help="Path to JSONL registry to verify")
    parser_verify.add_argument("--deep", action="store_true", help="Rehash artifacts from disk")
    
    args = parser.parse_args()
    
    if args.command == "register-multiview":
        try:
            entry = register_multiview(args.manifest, args.registry)
            print(f"Registered chain_index={entry.chain_index} seal={entry.seal_sha256[:8]}...")
            sys.exit(0)
        except IncompatibleManifestError as e:
            print(f"Error: {e}", file=sys.stderr)
            sys.exit(2)
        except (FileNotFoundError, ArtifactMissingError) as e:
            print(f"Missing File: {e}", file=sys.stderr)
            sys.exit(3)
        except RegistryError as e:
            print(f"Registry Error: {e}", file=sys.stderr)
            sys.exit(1)
        except Exception as e:
            print(f"Unexpected Error: {e}", file=sys.stderr)
            sys.exit(1)
            
    elif args.command == "register-forge":
        try:
            entry = register_forge(args.sidecar, args.registry)
            print(f"Registered chain_index={entry.chain_index} seal={entry.seal_sha256[:8]}...")
            sys.exit(0)
        except IncompatibleManifestError as e:
            print(f"Error: {e}", file=sys.stderr)
            sys.exit(2)
        except (FileNotFoundError, ArtifactMissingError) as e:
            print(f"Missing File: {e}", file=sys.stderr)
            sys.exit(3)
        except RegistryError as e:
            print(f"Registry Error: {e}", file=sys.stderr)
            sys.exit(1)
        except Exception as e:
            print(f"Unexpected Error: {e}", file=sys.stderr)
            sys.exit(1)
            
    elif args.command == "verify":
        try:
            res = verify_chain(args.registry, check_artifacts=args.deep)
            if res.valid:
                print(f"Chain VALID — {res.total_entries} entries verified")
                sys.exit(0)
            else:
                print(f"Chain BROKEN — first failure at index {res.first_failed_index}")
                for err in res.errors:
                    print(err)
                sys.exit(4)
        except Exception as e:
            print(f"Verification Failed: {e}", file=sys.stderr)
            sys.exit(1)

if __name__ == "__main__":
    main()
