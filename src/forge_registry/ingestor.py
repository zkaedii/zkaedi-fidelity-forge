import json
import hashlib
from datetime import datetime, timezone
from pathlib import Path
from dataclasses import asdict

from fidelity_gate import Verdict, VerdictStatus, CompositeScore, seal_verdict
from forge_ensemble.manifest_loader import IncompatibleManifestError
from forge_registry.chain import create_entry, ChainEntry, CHAIN_GENESIS_PREV, compute_multiview_artifact_sha256

def _create_unverified_verdict() -> Verdict:
    composite = CompositeScore(
        score=0.0,
        geo_subscore=0.0,
        vis_subscore=0.0,
        top_subscore=0.0,
        weights=(0.5, 0.3, 0.2),
        asset_class="default",
        chamfer=0.0,
        ssim=0.0,
        lpips=0.0,
        quad_ratio_delta=0.0,
        nm_edges_match=False,
        edge_flow_regularity=0.0,
        warnings=("Provenance-only seal: semantic scoring requires reference-asset registry",)
    )
    return Verdict(
        status=VerdictStatus.UNVERIFIED,
        composite=composite,
        asset_class="default",
        # from fidelity_gate.composite default thresholds, copied for v0.1 — TODO: import directly when fidelity_gate exposes them
        pass_threshold=0.7044,
        fail_threshold=0.5076,
        reason="Provenance-only seal (v0.1 scope-down)"
    )

def _get_last_entry_hash_and_index(registry_path: Path) -> tuple[str, int]:
    if not registry_path.exists():
        return CHAIN_GENESIS_PREV, 0
        
    last_line = None
    with open(registry_path, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                last_line = line
                
    if not last_line:
        return CHAIN_GENESIS_PREV, 0
        
    try:
        data = json.loads(last_line)
        return data["seal_sha256"], data["chain_index"] + 1
    except (json.JSONDecodeError, KeyError):
        return CHAIN_GENESIS_PREV, 0

def _serialize_sealed_verdict(sv) -> dict:
    d = asdict(sv)
    d["verdict"]["status"] = sv.verdict.status.value
    # math.nan handles serialization natively in Python's json
    # which maps to `NaN` literal.
    return d

def register_multiview(manifest_path: Path, registry_path: Path) -> ChainEntry:
    if not manifest_path.exists():
        raise FileNotFoundError(f"Manifest not found: {manifest_path}")
        
    manifest_bytes = manifest_path.read_bytes()
    try:
        manifest_data = json.loads(manifest_bytes.decode('utf-8'))
    except json.JSONDecodeError:
        raise IncompatibleManifestError("Manifest is not valid JSON")
        
    if manifest_data.get("manifest_schema_version") != "0.1":
        raise IncompatibleManifestError("manifest_schema_version must be '0.1'")
        
    views = manifest_data.get("result", {}).get("views", [])
    if len(views) != 6:
        raise IncompatibleManifestError("manifest must have exactly 6 views")
        
    artifact_sha256 = compute_multiview_artifact_sha256(manifest_path)
    
    verdict = _create_unverified_verdict()
    sealed_verdict = seal_verdict(verdict, manifest_path, manifest_path)
    
    prev_hash, idx = _get_last_entry_hash_and_index(registry_path)
    
    entry = create_entry(
        chain_index=idx,
        chain_prev_sha256=prev_hash,
        module_source="multiview_synth",
        artifact_manifest_path=str(manifest_path.absolute()),
        artifact_sha256=artifact_sha256,
        module_manifest_version="0.1",
        fidelity_gate_verdict=_serialize_sealed_verdict(sealed_verdict),
        registered_at=datetime.now(timezone.utc).isoformat()
    )
    
    with open(registry_path, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry.to_dict(), sort_keys=True, separators=(',', ':')) + "\n")
        
    return entry

def register_forge(sidecar_path: Path, registry_path: Path) -> ChainEntry:
    """
    Ingests a Module 3 sidecar manifest.
    Trust boundary: we read glb_sha256 directly from the sidecar. Recomputation
    happens during verify_chain() if requested, saving a redundant file read here.
    """
    if not sidecar_path.exists():
        raise FileNotFoundError(f"Sidecar manifest not found: {sidecar_path}")
        
    sidecar_data = json.loads(sidecar_path.read_text(encoding="utf-8"))
    
    version = sidecar_data.get("forge_ensemble_manifest_version")
    if version != "0.1":
        raise IncompatibleManifestError("forge_ensemble_manifest_version must be '0.1'")
        
    glb_sha256 = sidecar_data.get("glb_sha256")
    if not glb_sha256:
        raise IncompatibleManifestError("Missing glb_sha256 in sidecar manifest")
        
    verdict = _create_unverified_verdict()
    sealed_verdict = seal_verdict(verdict, sidecar_path, sidecar_path)
    
    prev_hash, idx = _get_last_entry_hash_and_index(registry_path)
    
    entry = create_entry(
        chain_index=idx,
        chain_prev_sha256=prev_hash,
        module_source="forge_ensemble",
        artifact_manifest_path=str(sidecar_path.absolute()),
        artifact_sha256=glb_sha256,
        module_manifest_version="0.1",
        fidelity_gate_verdict=_serialize_sealed_verdict(sealed_verdict),
        registered_at=datetime.now(timezone.utc).isoformat()
    )
    
    with open(registry_path, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry.to_dict(), sort_keys=True, separators=(',', ':')) + "\n")
        
    return entry
