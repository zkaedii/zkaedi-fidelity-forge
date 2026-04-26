"""
fidelity_gate.verdict — Per-asset verdict issuance.

Issues PASS / FAIL / UNVERIFIED verdicts strictly per-asset. Never batched.

Invariants (ZKAEDI Gate Discipline):
  - UNVERIFIED is the default when GT is missing or canary is stale.
  - Never silently coerce UNVERIFIED → PASS.
  - Every evaluate() call writes a JSONL record before returning.
  - SealedRecordError is raised for sealed PASS re-evaluation without token.

PASS_THRESHOLD = 0.70 (placeholder pending canary calibration).
Non-manifold gate: topo.non_manifold_edges == 0 is required for PASS.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Optional


class VerdictLabel(str, Enum):
    """The three possible verdict outcomes — per-asset, never batched."""
    PASS        = "PASS"
    FAIL        = "FAIL"
    UNVERIFIED  = "UNVERIFIED"


@dataclass
class Verdict:
    """
    Single-asset verdict with evidence.

    Attributes
    ----------
    label : VerdictLabel
        The verdict: PASS, FAIL, or UNVERIFIED.
    composite_score : float
        The PRIME-weighted composite score. NaN when UNVERIFIED.
    evidence : dict
        Full metric snapshot included in the JSONL record.
    asset_path : Path
        The evaluated asset.
    gt_path : Path | None
        The ground-truth reference used, or None if absent.
    reason : str
        Human-readable reason for the verdict label.
    """
    label: VerdictLabel
    composite_score: float
    evidence: dict
    asset_path: Path
    gt_path: Optional[Path]
    reason: str = ""


# Pass threshold — placeholder pending canary calibration.
# TODO: recalibrate after canaries/sealed/ is populated.
PASS_THRESHOLD: float = 0.70


def evaluate(
    asset_path: Path,
    gt_path: Optional[Path],
    asset_class: "AssetClass",  # noqa: F821 — forward ref, imported at runtime
    registry: "AuditRegistry",  # noqa: F821
    canary: Optional["CanaryRegistry"] = None,  # noqa: F821
    sealed: bool = False,
    new_evidence_token: Optional[str] = None,
) -> Verdict:
    """
    Issue a per-asset PASS / FAIL / UNVERIFIED verdict.

    Decision tree
    -------------
    1. If ``gt_path is None`` → UNVERIFIED immediately; write record.
    2. If ``sealed=True`` and canary has sealed PASS and ``new_evidence_token``
       is None → raise ``SealedRecordError``.
    3. If canary SHA-256 mismatch or evaluator version mismatch → UNVERIFIED.
    4. Compute geometry, visual, topology metrics → compute composite score.
    5. If ``composite_score >= PASS_THRESHOLD`` AND ``non_manifold_edges == 0``
       → PASS, else FAIL.
    6. Write JSONL record via ``registry.write_record()``.
    7. Return ``Verdict``.

    Invariants
    ----------
    - Never batch. This function is called once per asset.
    - UNVERIFIED when GT missing or stale. No silent coercion to PASS.
    - Every call writes a record. No silent exits.

    Parameters
    ----------
    asset_path : Path
        Path to the candidate 3D asset.
    gt_path : Path or None
        Path to the ground-truth reference. None → UNVERIFIED.
    asset_class : AssetClass
        Asset class for composite weight selection.
    registry : AuditRegistry
        The audit registry to write the JSONL evidence record.
    canary : CanaryRegistry or None
        Optional canary registry to check seal status.
    sealed : bool
        If True, check whether a sealed PASS exists for this asset.
    new_evidence_token : str or None
        Human-supplied justification to authorize re-evaluation of a sealed asset.

    Returns
    -------
    Verdict
        The per-asset verdict with full evidence.

    Raises
    ------
    SealedRecordError
        If ``sealed=True`` and a sealed PASS exists and ``new_evidence_token``
        is None or empty.
    """
    raise NotImplementedError("Phase 5: implement evaluate")
