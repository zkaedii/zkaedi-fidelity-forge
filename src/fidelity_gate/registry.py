import json
import hashlib
import uuid
import struct
import math
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, List, Tuple

from fidelity_gate.canary import SealedVerdict
from fidelity_gate.verdict import Verdict, VerdictStatus
from fidelity_gate.composite import CompositeScore

@dataclass(frozen=True)
class RegistryEntry:
    entry_id: str
    previous_hash: Optional[str]
    schema_version: int
    sealed_verdict: SealedVerdict

def _encode_float(v: float):
    if math.isnan(v):
        return "NaN"
    if math.isinf(v):
        return "Infinity" if v > 0 else "-Infinity"
    return v

def _get_last_line_hash(f) -> Optional[str]:
    f.seek(0, os.SEEK_END)
    size = f.tell()
    if size == 0:
        return None
    
    chunk_size = min(4096, size)
    pos = size
    last_line = b""
    while pos > 0:
        pos = max(0, pos - chunk_size)
        f.seek(pos)
        chunk = f.read(chunk_size)
        last_line = chunk + last_line
        
        # Look for newline starting from the end, but ignore a trailing newline at EOF
        # Let's cleanly separate lines.
        lines = last_line.splitlines(keepends=True)
        if len(lines) > 1 or pos == 0:
            # The last line in the file is lines[-1].
            # If it's just an empty line due to trailing newline, maybe it's lines[-2] if it split that way.
            # wait, splitlines(keepends=True) on b"foo\n" -> [b"foo\n"].
            # on b"foo\nbar\n" -> [b"foo\n", b"bar\n"].
            # So the last line is lines[-1].
            actual_last = lines[-1]
            return hashlib.sha256(actual_last).hexdigest()
    
    if last_line:
        return hashlib.sha256(last_line).hexdigest()
    return None

def append_entry(
    sealed_verdict: SealedVerdict,
    registry_path: Path,
    entry_id: Optional[str] = None,
) -> RegistryEntry:
    eid = entry_id if entry_id is not None else uuid.uuid4().hex
    
    mode = 'r+b' if registry_path.exists() else 'w+b'
    with open(registry_path, mode) as f:
        prev_hash = _get_last_line_hash(f)
        
        entry = RegistryEntry(
            entry_id=eid,
            previous_hash=prev_hash,
            schema_version=1,
            sealed_verdict=sealed_verdict,
        )
        
        v = sealed_verdict.verdict
        c = v.composite
        
        # Strict schema dict ordering
        entry_dict = {
            "entry_id": eid,
            "previous_hash": prev_hash,
            "schema_version": 1,
            "sealed_verdict": {
                "verdict": {
                    "status": v.status.value,
                    "asset_class": v.asset_class,
                    "pass_threshold": _encode_float(v.pass_threshold),
                    "fail_threshold": _encode_float(v.fail_threshold),
                    "reason": v.reason,
                    "composite": {
                        "score": _encode_float(c.score),
                        "geo_subscore": _encode_float(c.geo_subscore),
                        "vis_subscore": _encode_float(c.vis_subscore),
                        "top_subscore": _encode_float(c.top_subscore),
                        "weights": [_encode_float(w) for w in c.weights],
                        "asset_class": c.asset_class,
                        "chamfer": _encode_float(c.chamfer),
                        "ssim": _encode_float(c.ssim),
                        "lpips": _encode_float(c.lpips),
                        "quad_ratio_delta": _encode_float(c.quad_ratio_delta),
                        "nm_edges_match": c.nm_edges_match,
                        "edge_flow_regularity": _encode_float(c.edge_flow_regularity),
                        "warnings": list(c.warnings),
                    }
                },
                "reference_hash": sealed_verdict.reference_hash,
                "candidate_hash": sealed_verdict.candidate_hash,
                "seal": sealed_verdict.seal,
                "seal_schema_version": sealed_verdict.seal_schema_version
            }
        }
        
        line_str = json.dumps(entry_dict, sort_keys=False, separators=(",", ":")) + "\n"
        line_bytes = line_str.encode('utf-8')
        
        # Write at the very end
        f.seek(0, os.SEEK_END)
        f.write(line_bytes)
        f.flush()
        os.fsync(f.fileno())
        
    return entry

def _decode_float(val):
    if isinstance(val, str):
        if val == "NaN":
            return float('nan')
        if val == "Infinity":
            return float('inf')
        if val == "-Infinity":
            return float('-inf')
    return val

def _build_hash_map(directory: Path) -> dict[str, Path]:
    hash_map = {}
    if directory.exists():
        for p in directory.iterdir():
            if p.is_file():
                # Avoid circular import, use local compute
                h = hashlib.sha256()
                with open(p, 'rb') as f:
                    for chunk in iter(lambda: f.read(4096), b""):
                        h.update(chunk)
                hash_map[h.hexdigest()] = p
    return hash_map

def verify_registry(
    registry_path: Path,
    reference_dir: Path,
    candidate_dir: Path,
) -> List[Tuple[str, bool, Optional[str]]]:
    from fidelity_gate.canary import verify_seal
    results = []
    if not registry_path.exists():
        return results
        
    ref_map = _build_hash_map(reference_dir)
    cand_map = _build_hash_map(candidate_dir)
    entries = replay_registry(registry_path)
    
    with open(registry_path, 'rb') as f:
        raw_lines = [line for line in f if line.strip()]
        
    expected_prev_hash = None
    for i, entry in enumerate(entries):
        eid = entry.entry_id
        if entry.previous_hash != expected_prev_hash:
            results.append((eid, False, f"Registry chain mismatch: expected {expected_prev_hash}, got {entry.previous_hash}"))
            expected_prev_hash = hashlib.sha256(raw_lines[i]).hexdigest()
            continue
            
        expected_prev_hash = hashlib.sha256(raw_lines[i]).hexdigest()
        
        sv = entry.sealed_verdict
        ref_path = ref_map.get(sv.reference_hash)
        cand_path = cand_map.get(sv.candidate_hash)
        
        if not ref_path:
            results.append((eid, False, f"Canary seal mismatch: reference_hash {sv.reference_hash} not found"))
            continue
        if not cand_path:
            results.append((eid, False, f"Canary seal mismatch: candidate_hash {sv.candidate_hash} not found"))
            continue
            
        ok, reason = verify_seal(sv, ref_path, cand_path)
        results.append((eid, ok, reason))
        
    return results

def replay_registry(
    registry_path: Path,
) -> List[RegistryEntry]:
    entries = []
    if not registry_path.exists():
        return entries
    
    with open(registry_path, 'r', encoding='utf-8') as f:
        for line in f:
            if not line.strip():
                continue
            d = json.loads(line)
            sv_data = d['sealed_verdict']
            v_data = sv_data['verdict']
            c_data = v_data['composite']
            
            c = CompositeScore(
                score=_decode_float(c_data['score']),
                geo_subscore=_decode_float(c_data['geo_subscore']),
                vis_subscore=_decode_float(c_data['vis_subscore']),
                top_subscore=_decode_float(c_data['top_subscore']),
                weights=tuple(_decode_float(w) for w in c_data['weights']),
                asset_class=c_data['asset_class'],
                chamfer=_decode_float(c_data['chamfer']),
                ssim=_decode_float(c_data['ssim']),
                lpips=_decode_float(c_data['lpips']),
                quad_ratio_delta=_decode_float(c_data['quad_ratio_delta']),
                nm_edges_match=c_data['nm_edges_match'],
                edge_flow_regularity=_decode_float(c_data['edge_flow_regularity']),
                warnings=tuple(c_data['warnings'])
            )
            v = Verdict(
                composite=c,
                status=VerdictStatus(v_data['status']),
                asset_class=v_data['asset_class'],
                pass_threshold=_decode_float(v_data['pass_threshold']),
                fail_threshold=_decode_float(v_data['fail_threshold']),
                reason=v_data['reason']
            )
            sv = SealedVerdict(
                verdict=v,
                reference_hash=sv_data['reference_hash'],
                candidate_hash=sv_data['candidate_hash'],
                seal=sv_data['seal'],
                seal_schema_version=sv_data['seal_schema_version']
            )
            entry = RegistryEntry(
                entry_id=d['entry_id'],
                previous_hash=d['previous_hash'],
                schema_version=d['schema_version'],
                sealed_verdict=sv
            )
            entries.append(entry)
    return entries
