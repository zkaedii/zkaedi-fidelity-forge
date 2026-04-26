"""
fidelity_gate.registry — Append-only JSONL audit log.

Every evaluate() call produces exactly one JSONL record before returning.
No evaluation that mutates state may complete without writing its evidence trail.

Audit log location:
    Default: runs/audit.jsonl
    Override: FIDELITY_AUDIT_LOG environment variable

Record schema (one JSON line per evaluation):
    {
        "trace_id":           str (UUID4),
        "timestamp":          str (ISO-8601 UTC),
        "evaluator_version":  str,
        "asset_path":         str,
        "input_sha256":       str,
        "gt_path":            str | null,
        "gt_sha256":          str | null,
        "asset_class":        str,
        "metrics": {
            "geometry": {
                "chamfer": float,
                "f001": float, "f005": float, "f01": float,
                "watertight": bool, "manifold": bool,
                "normal_consistency": float
            },
            "visual":   {"lpips": float, "ssim": float, "dists": float},
            "topology": {
                "quad_ratio": float,
                "edge_flow_regularity": float,
                "non_manifold_edges": int,
                "tri_quad_mix": {"tri": int, "quad": int, "other": int}
            }
        },
        "composite_score":    float,
        "verdict":            str,
        "sealed":             bool
    }
"""

from __future__ import annotations

import hashlib
import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

_EVALUATOR_VERSION: str = "0.1.0"
_DEFAULT_AUDIT_LOG: Path = Path("runs") / "audit.jsonl"


def _audit_log_path() -> Path:
    """Resolve audit log path from env var or default."""
    return Path(os.environ.get("FIDELITY_AUDIT_LOG", str(_DEFAULT_AUDIT_LOG)))


def _sha256_file(path: Path) -> str:
    """Compute SHA-256 hex digest of file contents."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


class AuditRegistry:
    """
    Append-only JSONL audit log for all fidelity_gate evaluations.

    Each ``write_record()`` call appends one JSON line to the log file.
    The log is never read back or modified by this class — it is write-only
    during a run. Downstream forensic tools read it separately.

    Usage::

        registry = AuditRegistry()
        registry.write_record(record_dict)
    """

    def __init__(self, log_path: Optional[Path] = None) -> None:
        self._log_path: Path = log_path or _audit_log_path()

    def write_record(self, record: dict) -> None:
        """
        Append one evaluation record to the audit log.

        The record is expected to match the schema documented in the module
        docstring. ``trace_id`` and ``timestamp`` are injected here if absent.

        Parameters
        ----------
        record : dict
            The evaluation record to append. Must include at minimum
            ``asset_path``, ``verdict``, and ``metrics``.
        """
        self._log_path.parent.mkdir(parents=True, exist_ok=True)
        if "trace_id" not in record:
            record = {**record, "trace_id": str(uuid.uuid4())}
        if "timestamp" not in record:
            record = {**record, "timestamp": datetime.now(timezone.utc).isoformat()}
        if "evaluator_version" not in record:
            record = {**record, "evaluator_version": _EVALUATOR_VERSION}
        with open(self._log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record) + "\n")

    def build_record(
        self,
        asset_path: Path,
        gt_path: Optional[Path],
        asset_class: str,
        metrics: dict,
        composite_score: float,
        verdict: str,
        sealed: bool,
    ) -> dict:
        """
        Build a well-formed audit record dict from evaluation outputs.

        Computes SHA-256 hashes for asset and GT files. Does NOT write to
        disk — call ``write_record()`` afterwards.

        Parameters
        ----------
        asset_path : Path
        gt_path : Path or None
        asset_class : str
        metrics : dict
            Combined geometry/visual/topology metric dict.
        composite_score : float
        verdict : str
        sealed : bool

        Returns
        -------
        dict
            Complete record ready for ``write_record()``.
        """
        return {
            "trace_id": str(uuid.uuid4()),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "evaluator_version": _EVALUATOR_VERSION,
            "asset_path": str(asset_path),
            "input_sha256": _sha256_file(asset_path) if asset_path.exists() else None,
            "gt_path": str(gt_path) if gt_path else None,
            "gt_sha256": _sha256_file(gt_path) if gt_path and gt_path.exists() else None,
            "asset_class": asset_class,
            "metrics": metrics,
            "composite_score": composite_score,
            "verdict": verdict,
            "sealed": sealed,
        }


def write_record(
    record: dict,
    log_path: Optional[Path] = None,
) -> None:
    """
    Module-level convenience wrapper for ``AuditRegistry.write_record()``.

    Parameters
    ----------
    record : dict
        The evaluation record to append.
    log_path : Path or None
        If None, uses ``FIDELITY_AUDIT_LOG`` env var or default.
    """
    AuditRegistry(log_path).write_record(record)
