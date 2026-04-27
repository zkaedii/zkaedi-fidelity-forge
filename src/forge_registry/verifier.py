import json
import hashlib
from pathlib import Path
from dataclasses import dataclass
from typing import Optional

from forge_registry.chain import compute_seal_sha256, CHAIN_GENESIS_PREV, compute_multiview_artifact_sha256
from forge_registry.exceptions import ChainBrokenError, ArtifactMissingError

@dataclass(frozen=True)
class ChainVerification:
    valid: bool
    total_entries: int
    first_failed_index: Optional[int]
    errors: list[str]

def verify_chain(registry_path: Path, *, check_artifacts: bool = False) -> ChainVerification:
    """
    Replays the registry JSONL chain on disk, validating cryptographic continuity
    and (optionally) confirming that assets on disk match their stored hashes.
    """
    if not registry_path.exists() or registry_path.stat().st_size == 0:
        return ChainVerification(valid=True, total_entries=0, first_failed_index=None, errors=[])
        
    errors = []
    expected_prev = CHAIN_GENESIS_PREV
    expected_index = 0
    valid = True
    first_failed = None
    
    with open(registry_path, "r", encoding="utf-8") as f:
        for line_no, line in enumerate(f):
            if not line.strip():
                continue
                
            try:
                entry_dict = json.loads(line)
            except json.JSONDecodeError:
                errors.append(f"JSON decode error at line {line_no+1}")
                if valid:
                    valid = False
                    first_failed = expected_index
                break
                
            c_index = entry_dict.get("chain_index")
            c_prev = entry_dict.get("chain_prev_sha256")
            c_seal = entry_dict.get("seal_sha256")
            
            recomputed_seal = compute_seal_sha256(entry_dict)
            
            if c_seal != recomputed_seal:
                errors.append(f"tampered_seal at index {c_index}")
                if valid:
                    valid = False
                    first_failed = c_index
                
            if c_prev != expected_prev:
                errors.append(f"broken_link at index {c_index}: expected {expected_prev}, got {c_prev}")
                if valid:
                    valid = False
                    first_failed = c_index
                    
            if c_index != expected_index:
                errors.append(f"non_sequential_index at index {c_index}: expected {expected_index}")
                if valid:
                    valid = False
                    first_failed = c_index
                    
            if check_artifacts:
                _verify_artifact(entry_dict, errors)
                if errors and "ArtifactMissingError" in errors[-1] or "artifact_modified" in (errors[-1] if errors else ""):
                    # check_artifacts errors invalidate the chain.
                    if valid:
                        valid = False
                        first_failed = c_index
                
            expected_prev = c_seal
            expected_index += 1
            
    # Fallback to invalidate if errors accumulated
    if errors and valid:
        valid = False
        if first_failed is None and expected_index > 0:
            first_failed = expected_index - 1
            
    return ChainVerification(
        valid=valid,
        total_entries=expected_index,
        first_failed_index=first_failed,
        errors=errors
    )

def _verify_artifact(entry_dict: dict, errors: list[str]) -> None:
    manifest_path_str = entry_dict.get("artifact_manifest_path")
    if not manifest_path_str:
        errors.append("artifact_manifest_path missing")
        return
        
    manifest_path = Path(manifest_path_str)
    module_source = entry_dict.get("module_source")
    expected_hash = entry_dict.get("artifact_sha256")
    
    if not manifest_path.exists():
        errors.append(f"ArtifactMissingError: {manifest_path_str} not found")
        return
        
    if module_source == "multiview_synth":
        try:
            computed_hash = compute_multiview_artifact_sha256(manifest_path)
            if computed_hash != expected_hash:
                errors.append(f"artifact_modified at index {entry_dict.get('chain_index')}")
        except FileNotFoundError as e:
            errors.append(f"ArtifactMissingError: {e}")
            
    elif module_source == "forge_ensemble":
        try:
            sidecar_data = json.loads(manifest_path.read_text(encoding="utf-8"))
            glb_name = sidecar_data.get("glb_path")
            if not glb_name:
                errors.append(f"ArtifactMissingError: glb_path missing in sidecar {manifest_path}")
                return
            glb_path = manifest_path.parent / glb_name
            if not glb_path.exists():
                errors.append(f"ArtifactMissingError: {glb_path} not found")
                return
                
            h = hashlib.sha256()
            with open(glb_path, "rb") as f:
                for chunk in iter(lambda: f.read(4096), b""):
                    h.update(chunk)
                    
            computed_hash = h.hexdigest()
            if computed_hash != expected_hash:
                errors.append(f"artifact_modified at index {entry_dict.get('chain_index')}")
        except Exception as e:
            errors.append(f"Artifact check failed: {str(e)}")
