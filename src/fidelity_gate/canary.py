"""
fidelity_gate.canary — Sealed canary registry (Ouroboros Protocol).

Ports the Ouroboros sealed-canary pattern from Solidity to Python 3D-asset
evaluation. Each reference asset gets a SHA-256 content hash stored in an
append-only JSONL seal log. Once an asset is sealed with PASS, it cannot be
re-evaluated without a human-supplied new_evidence_token.

Seal log location:
    Default: canaries/seal_log.jsonl
    Override: FIDELITY_SEAL_LOG environment variable

Seal log record schema (one JSON line per seal event):
    {
        "asset_id":            str,
        "gt_sha256":           str,
        "verdict":             "PASS|FAIL|UNVERIFIED",
        "sealed_at":           ISO-8601 UTC,
        "evaluator_version":   "0.1.0",
        "new_evidence_token":  null | str
    }
"""

from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fidelity_gate.exceptions import SealedRecordError

_EVALUATOR_VERSION: str = "0.1.0"

_DEFAULT_SEAL_LOG: Path = Path("canaries") / "seal_log.jsonl"


def _seal_log_path() -> Path:
    """Resolve seal log path from env var or default."""
    return Path(os.environ.get("FIDELITY_SEAL_LOG", str(_DEFAULT_SEAL_LOG)))


def _sha256_file(path: Path) -> str:
    """Compute SHA-256 hex digest of a file's contents."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


class CanaryRegistry:
    """
    Sealed canary registry backed by an append-only JSONL log.

    Usage::

        canary = CanaryRegistry()
        canary.seal("my_asset", gt_path, "PASS")
        assert canary.is_sealed("my_asset")
        canary.verify_hash("my_asset", gt_path)  # raises if mismatch

    Invariants
    ----------
    - ``seal()`` is append-only. It never modifies existing records.
    - Re-sealing an already-sealed PASS raises ``SealedRecordError``.
    - ``verify_hash()`` recomputes SHA-256 and compares to the sealed hash.
      If they differ, the record is considered stale → UNVERIFIED.
    - A stale evaluator version (version in seal != current) → UNVERIFIED.
    """

    def __init__(self, log_path: Optional[Path] = None) -> None:
        self._log_path: Path = log_path or _seal_log_path()
        self._cache: dict[str, dict] = {}
        self._load()

    def _load(self) -> None:
        """Load all existing seal records into the in-memory cache."""
        if not self._log_path.exists():
            return
        with open(self._log_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    record = json.loads(line)
                    # Cache by asset_id; last record wins if duplicates exist.
                    self._cache[record["asset_id"]] = record

    def _append(self, record: dict) -> None:
        """Append one seal record to the JSONL log."""
        self._log_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self._log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record) + "\n")
        self._cache[record["asset_id"]] = record

    def seal(
        self,
        asset_id: str,
        gt_path: Path,
        verdict: str,
        new_evidence_token: Optional[str] = None,
    ) -> dict:
        """
        Seal an asset's evaluation result in the canary registry.

        Parameters
        ----------
        asset_id : str
            Unique identifier for this asset (e.g. file stem or UUID).
        gt_path : Path
            Path to the ground-truth file; its SHA-256 is stored.
        verdict : str
            "PASS", "FAIL", or "UNVERIFIED".
        new_evidence_token : str or None
            Required to re-seal an already-sealed PASS.

        Returns
        -------
        dict
            The seal record written to the log.

        Raises
        ------
        SealedRecordError
            If ``asset_id`` already has a sealed PASS and
            ``new_evidence_token`` is None or empty.
        """
        existing = self._cache.get(asset_id)
        if existing and existing["verdict"] == "PASS" and not new_evidence_token:
            raise SealedRecordError(asset_id, existing["sealed_at"])

        record = {
            "asset_id": asset_id,
            "gt_sha256": _sha256_file(gt_path),
            "verdict": verdict,
            "sealed_at": datetime.now(timezone.utc).isoformat(),
            "evaluator_version": _EVALUATOR_VERSION,
            "new_evidence_token": new_evidence_token,
        }
        self._append(record)
        return record

    def is_sealed(self, asset_id: str) -> bool:
        """Return True if ``asset_id`` has any seal record (any verdict)."""
        return asset_id in self._cache

    def has_sealed_pass(self, asset_id: str) -> bool:
        """Return True if ``asset_id`` has a sealed PASS record."""
        rec = self._cache.get(asset_id)
        return rec is not None and rec["verdict"] == "PASS"

    def verify_hash(self, asset_id: str, gt_path: Path) -> bool:
        """
        Verify that the GT file still matches the sealed SHA-256.

        Returns
        -------
        bool
            True if the hash matches. False if mismatched (stale) or if
            the asset has no seal record.
        """
        rec = self._cache.get(asset_id)
        if rec is None:
            return False
        current_hash = _sha256_file(gt_path)
        return current_hash == rec["gt_sha256"]

    def is_version_current(self, asset_id: str) -> bool:
        """
        Return True if the evaluator version in the seal matches current.

        A version mismatch → UNVERIFIED.
        """
        rec = self._cache.get(asset_id)
        if rec is None:
            return False
        return rec["evaluator_version"] == _EVALUATOR_VERSION


def seal_canary(
    asset_id: str,
    gt_path: Path,
    verdict: str,
    new_evidence_token: Optional[str] = None,
    log_path: Optional[Path] = None,
) -> dict:
    """
    Module-level convenience wrapper for ``CanaryRegistry.seal()``.

    Parameters
    ----------
    asset_id : str
    gt_path : Path
    verdict : str
    new_evidence_token : str or None
    log_path : Path or None
        If None, uses ``FIDELITY_SEAL_LOG`` env var or default.

    Returns
    -------
    dict
        The seal record.
    """
    return CanaryRegistry(log_path).seal(asset_id, gt_path, verdict, new_evidence_token)


def is_sealed(
    asset_id: str,
    log_path: Optional[Path] = None,
) -> bool:
    """
    Module-level convenience wrapper for ``CanaryRegistry.is_sealed()``.

    Returns True if ``asset_id`` has any seal record.
    """
    return CanaryRegistry(log_path).is_sealed(asset_id)
