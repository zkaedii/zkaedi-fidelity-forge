from dataclasses import dataclass
from enum import Enum
from types import MappingProxyType
from fidelity_gate.composite import CompositeScore

class SealedRecordError(Exception):
    """Raised when sealed-record integrity guarantees are violated."""
    pass

class VerdictStatus(Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    UNVERIFIED = "UNVERIFIED"

@dataclass(frozen=True)
class Verdict:
    status: VerdictStatus
    composite: CompositeScore
    asset_class: str
    pass_threshold: float
    fail_threshold: float
    reason: str

PASS_THRESHOLDS = MappingProxyType({
    "default": 0.7044,
    "vessel": 0.7524,
    "character": 0.8055,
    "artifact": 0.7018,
    "environment": 0.7498,
    "creature": 0.8055,
})

FAIL_THRESHOLDS = MappingProxyType({
    "default": 0.5076,
    "vessel": 0.4985,
    "character": 0.6108,
    "artifact": 0.4469,
    "environment": 0.4377,
    "creature": 0.6108,
})

def classify(composite: CompositeScore, asset_class: str = "default") -> Verdict:
    if asset_class not in PASS_THRESHOLDS:
        raise SealedRecordError(f"Invalid asset class: {asset_class}")
    
    if composite.asset_class != asset_class:
        raise SealedRecordError(
            f"Asset class mismatch: classify requested '{asset_class}' but "
            f"CompositeScore was computed for '{composite.asset_class}'."
        )
        
    if "Canary seal mismatch" in composite.warnings:
        raise SealedRecordError("Canary seal mismatch detected in warnings.")
        
    pass_thr = PASS_THRESHOLDS[asset_class]
    fail_thr = FAIL_THRESHOLDS[asset_class]
    score = composite.score
    
    if len(composite.warnings) > 0:
        return Verdict(
            status=VerdictStatus.UNVERIFIED,
            composite=composite,
            asset_class=asset_class,
            pass_threshold=pass_thr,
            fail_threshold=fail_thr,
            reason=f"warnings present: {composite.warnings}"
        )
        
    if score >= pass_thr:
        return Verdict(
            status=VerdictStatus.PASS,
            composite=composite,
            asset_class=asset_class,
            pass_threshold=pass_thr,
            fail_threshold=fail_thr,
            reason=f"score {score:.4f} >= PASS_THRESHOLD {pass_thr:.4f} ({asset_class})"
        )
        
    if score < fail_thr:
        return Verdict(
            status=VerdictStatus.FAIL,
            composite=composite,
            asset_class=asset_class,
            pass_threshold=pass_thr,
            fail_threshold=fail_thr,
            reason=f"score {score:.4f} < FAIL_THRESHOLD {fail_thr:.4f} ({asset_class})"
        )
        
    return Verdict(
        status=VerdictStatus.UNVERIFIED,
        composite=composite,
        asset_class=asset_class,
        pass_threshold=pass_thr,
        fail_threshold=fail_thr,
        reason=f"score {score:.4f} in [{fail_thr:.4f}, {pass_thr:.4f}] uncertain band ({asset_class})"
    )
