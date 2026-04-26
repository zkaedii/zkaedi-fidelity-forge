"""
tests/test_canary_seal.py — Canary registry seal semantics tests.

Tests the Ouroboros Protocol invariants:
  - Sealing is idempotent for FAIL/UNVERIFIED (can re-seal with new evidence)
  - A sealed PASS cannot be re-evaluated without new_evidence_token
  - SealedRecordError is raised with correct asset_id
  - Version staleness detection
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pytest

from fidelity_gate import SealedRecordError, CanaryRegistry, seal_canary, is_sealed


@pytest.fixture
def temp_seal_log(tmp_path: Path) -> Path:
    """Return a temp path for a fresh seal log."""
    return tmp_path / "seal_log.jsonl"


@pytest.fixture
def fresh_canary(temp_seal_log: Path) -> CanaryRegistry:
    return CanaryRegistry(log_path=temp_seal_log)


def test_seal_writes_record(
    fresh_canary: CanaryRegistry,
    sphere_reference_path: Path,
) -> None:
    """seal() must write a record to the JSONL log."""
    record = fresh_canary.seal("asset_001", sphere_reference_path, "PASS")
    assert record["asset_id"] == "asset_001"
    assert record["verdict"] == "PASS"
    assert len(record["gt_sha256"]) == 64  # SHA-256 hex


def test_is_sealed_after_seal(
    fresh_canary: CanaryRegistry,
    sphere_reference_path: Path,
) -> None:
    """is_sealed() must return True after sealing."""
    assert not fresh_canary.is_sealed("asset_002")
    fresh_canary.seal("asset_002", sphere_reference_path, "PASS")
    assert fresh_canary.is_sealed("asset_002")


def test_sealed_pass_raises_without_token(
    fresh_canary: CanaryRegistry,
    sphere_reference_path: Path,
) -> None:
    """Re-sealing a PASS without token must raise SealedRecordError."""
    fresh_canary.seal("asset_003", sphere_reference_path, "PASS")
    with pytest.raises(SealedRecordError) as exc_info:
        fresh_canary.seal("asset_003", sphere_reference_path, "PASS")
    assert exc_info.value.asset_id == "asset_003"


def test_sealed_pass_succeeds_with_token(
    fresh_canary: CanaryRegistry,
    sphere_reference_path: Path,
) -> None:
    """Re-sealing a PASS WITH a new_evidence_token must succeed."""
    fresh_canary.seal("asset_004", sphere_reference_path, "PASS")
    record = fresh_canary.seal(
        "asset_004",
        sphere_reference_path,
        "FAIL",
        new_evidence_token="RE-EVAL-2026-001",
    )
    assert record["new_evidence_token"] == "RE-EVAL-2026-001"


def test_verify_hash_matches(
    fresh_canary: CanaryRegistry,
    sphere_reference_path: Path,
) -> None:
    """verify_hash must return True when GT file has not changed."""
    fresh_canary.seal("asset_005", sphere_reference_path, "PASS")
    assert fresh_canary.verify_hash("asset_005", sphere_reference_path) is True


def test_verify_hash_mismatch(
    fresh_canary: CanaryRegistry,
    sphere_reference_path: Path,
    sphere_deformed_path: Path,
) -> None:
    """verify_hash must return False when a different file is supplied."""
    fresh_canary.seal("asset_006", sphere_reference_path, "PASS")
    # Supplying the deformed mesh (different SHA) → mismatch → stale
    assert fresh_canary.verify_hash("asset_006", sphere_deformed_path) is False


def test_seal_log_is_append_only(
    temp_seal_log: Path,
    sphere_reference_path: Path,
) -> None:
    """Two seals must produce two JSONL lines in the log file."""
    c = CanaryRegistry(log_path=temp_seal_log)
    c.seal("asset_007", sphere_reference_path, "FAIL")
    c.seal("asset_008", sphere_reference_path, "UNVERIFIED")
    lines = [l for l in temp_seal_log.read_text().splitlines() if l.strip()]
    assert len(lines) == 2


def test_sealed_error_message_contains_asset_id(
    fresh_canary: CanaryRegistry,
    sphere_reference_path: Path,
) -> None:
    """SealedRecordError message must include the asset_id."""
    fresh_canary.seal("asset_009", sphere_reference_path, "PASS")
    with pytest.raises(SealedRecordError) as exc_info:
        fresh_canary.seal("asset_009", sphere_reference_path, "PASS")
    assert "asset_009" in str(exc_info.value)


def test_module_level_seal_canary(
    temp_seal_log: Path,
    sphere_reference_path: Path,
) -> None:
    """Module-level seal_canary() and is_sealed() wrappers must work."""
    import os
    os.environ["FIDELITY_SEAL_LOG"] = str(temp_seal_log)
    try:
        seal_canary("asset_010", sphere_reference_path, "PASS")
        assert is_sealed("asset_010")
    finally:
        del os.environ["FIDELITY_SEAL_LOG"]
