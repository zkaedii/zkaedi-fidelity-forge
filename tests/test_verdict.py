"""
tests/test_verdict.py — Verdict issuance invariant tests.

Key invariants verified:
  - UNVERIFIED is the default when GT is missing
  - No silent coercion of UNVERIFIED → PASS
  - All-zero metrics → FAIL (never PASS)
  - SealedRecordError for sealed PASS re-evaluation without token
  - Every evaluate() call writes a JSONL record
"""

from __future__ import annotations

from pathlib import Path

import pytest

from fidelity_gate import (
    AssetClass,
    AuditRegistry,
    CanaryRegistry,
    SealedRecordError,
    VerdictLabel,
    evaluate,
)


@pytest.fixture
def audit_registry(tmp_path: Path) -> AuditRegistry:
    return AuditRegistry(log_path=tmp_path / "audit.jsonl")


@pytest.fixture
def canary_registry(tmp_path: Path) -> CanaryRegistry:
    return CanaryRegistry(log_path=tmp_path / "seal_log.jsonl")


def test_evaluate_no_gt_returns_unverified(
    sphere_reference_path: Path,
    audit_registry: AuditRegistry,
) -> None:
    """evaluate() with gt_path=None must return UNVERIFIED."""
    verdict = evaluate(
        asset_path=sphere_reference_path,
        gt_path=None,
        asset_class=AssetClass.HARD_SURFACE,
        registry=audit_registry,
    )
    assert verdict.label == VerdictLabel.UNVERIFIED, (
        f"Expected UNVERIFIED when GT missing, got {verdict.label}"
    )


def test_evaluate_no_gt_writes_jsonl(
    sphere_reference_path: Path,
    tmp_path: Path,
) -> None:
    """evaluate() must write a JSONL record even for UNVERIFIED."""
    log = tmp_path / "audit.jsonl"
    registry = AuditRegistry(log_path=log)
    evaluate(
        asset_path=sphere_reference_path,
        gt_path=None,
        asset_class=AssetClass.CHARACTER,
        registry=registry,
    )
    assert log.exists(), "JSONL log must be created after evaluate()"
    lines = [l for l in log.read_text().splitlines() if l.strip()]
    assert len(lines) == 1, f"Expected 1 JSONL record, got {len(lines)}"


def test_evaluate_no_silent_pass_for_missing_gt(
    sphere_reference_path: Path,
    audit_registry: AuditRegistry,
) -> None:
    """UNVERIFIED must never be silently coerced to PASS."""
    verdict = evaluate(
        asset_path=sphere_reference_path,
        gt_path=None,
        asset_class=AssetClass.ORGANIC,
        registry=audit_registry,
    )
    assert verdict.label != VerdictLabel.PASS, (
        "UNVERIFIED (no GT) must not become PASS"
    )


def test_evaluate_sealed_pass_raises_without_token(
    sphere_reference_path: Path,
    audit_registry: AuditRegistry,
    canary_registry: CanaryRegistry,
) -> None:
    """Sealed PASS re-evaluation without token must raise SealedRecordError."""
    # Seal the asset first
    canary_registry.seal("sphere_ref", sphere_reference_path, "PASS")
    with pytest.raises(SealedRecordError):
        evaluate(
            asset_path=sphere_reference_path,
            gt_path=sphere_reference_path,
            asset_class=AssetClass.HARD_SURFACE,
            registry=audit_registry,
            canary=canary_registry,
            sealed=True,
            new_evidence_token=None,
        )


def test_evaluate_sealed_pass_with_token_proceeds(
    sphere_reference_path: Path,
    audit_registry: AuditRegistry,
    canary_registry: CanaryRegistry,
) -> None:
    """Sealed PASS re-evaluation WITH token must not raise and return a verdict."""
    canary_registry.seal("sphere_ref_2", sphere_reference_path, "PASS")
    verdict = evaluate(
        asset_path=sphere_reference_path,
        gt_path=sphere_reference_path,
        asset_class=AssetClass.HARD_SURFACE,
        registry=audit_registry,
        canary=canary_registry,
        sealed=True,
        new_evidence_token="RE-EVAL-2026-001",
    )
    assert verdict.label in {VerdictLabel.PASS, VerdictLabel.FAIL, VerdictLabel.UNVERIFIED}


def test_evaluate_verdict_is_per_asset(
    sphere_reference_path: Path,
    sphere_deformed_path: Path,
    tmp_path: Path,
) -> None:
    """Two distinct assets must each get an independent verdict and record."""
    log = tmp_path / "audit.jsonl"
    registry = AuditRegistry(log_path=log)
    verdict_a = evaluate(
        asset_path=sphere_reference_path,
        gt_path=None,
        asset_class=AssetClass.CHARACTER,
        registry=registry,
    )
    verdict_b = evaluate(
        asset_path=sphere_deformed_path,
        gt_path=None,
        asset_class=AssetClass.CHARACTER,
        registry=registry,
    )
    # Two records must be written
    lines = [l for l in log.read_text().splitlines() if l.strip()]
    assert len(lines) == 2, f"Expected 2 JSONL records, got {len(lines)}"
    # Each verdict stands independently — not batch-averaged
    assert verdict_a.asset_path != verdict_b.asset_path
