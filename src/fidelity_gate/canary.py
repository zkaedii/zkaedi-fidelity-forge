import hashlib
import struct
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Tuple, Optional
from fidelity_gate.verdict import Verdict

@dataclass(frozen=True)
class SealedVerdict:
    verdict: Verdict
    reference_hash: str
    candidate_hash: str
    seal: str
    seal_schema_version: int = 1

def _safe_pack_double(val: float) -> bytes:
    if math.isnan(val):
        return struct.pack('>d', float('nan'))
    if math.isinf(val):
        return struct.pack('>d', float('inf') if val > 0 else float('-inf'))
    return struct.pack('>d', val)

def _compute_file_hash(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        # Read in chunks to avoid memory issues with large assets
        for chunk in iter(lambda: f.read(4096), b""):
            h.update(chunk)
    return h.hexdigest()

def _canonical_bytes(
    verdict: Verdict,
    reference_hash: str,
    candidate_hash: str,
) -> bytes:
    """Build the 16-field position-locked canonical bytestring."""
    c = verdict.composite
    parts = [
        reference_hash.encode('utf-8'),
        candidate_hash.encode('utf-8'),
        verdict.asset_class.encode('utf-8'),
        _safe_pack_double(c.score),
        _safe_pack_double(c.geo_subscore),
        _safe_pack_double(c.vis_subscore),
        _safe_pack_double(c.top_subscore),
        _safe_pack_double(c.chamfer),
        _safe_pack_double(c.ssim),
        _safe_pack_double(c.lpips),
        _safe_pack_double(c.quad_ratio_delta),
        struct.pack('>B', 1 if c.nm_edges_match else 0),
        _safe_pack_double(c.edge_flow_regularity),
        _safe_pack_double(verdict.pass_threshold),
        _safe_pack_double(verdict.fail_threshold),
        verdict.status.value.encode('utf-8')
    ]
    return b''.join(parts)

def seal_verdict(
    verdict: Verdict,
    reference_path: Path,
    candidate_path: Path,
) -> SealedVerdict:
    ref_hash = _compute_file_hash(reference_path)
    cand_hash = _compute_file_hash(candidate_path)
    
    payload = _canonical_bytes(verdict, ref_hash, cand_hash)
    seal = hashlib.sha256(payload).hexdigest()
    
    return SealedVerdict(
        verdict=verdict,
        reference_hash=ref_hash,
        candidate_hash=cand_hash,
        seal=seal,
        seal_schema_version=1
    )

def verify_seal(
    sealed: SealedVerdict,
    reference_path: Path,
    candidate_path: Path,
) -> Tuple[bool, Optional[str]]:
    ref_hash = _compute_file_hash(reference_path)
    cand_hash = _compute_file_hash(candidate_path)
    
    if ref_hash != sealed.reference_hash:
        return False, "Canary seal mismatch: reference_hash drift"
        
    if cand_hash != sealed.candidate_hash:
        return False, "Canary seal mismatch: candidate_hash drift"
        
    if sealed.seal_schema_version != 1:
        return False, f"Canary seal mismatch: schema_version v1 != v{sealed.seal_schema_version}"
        
    payload = _canonical_bytes(sealed.verdict, ref_hash, cand_hash)
    recomputed_seal = hashlib.sha256(payload).hexdigest()
    
    if recomputed_seal != sealed.seal:
        return False, "Canary seal mismatch: seal recomputation failed"
        
    return True, None


