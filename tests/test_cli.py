"""
tests/test_cli.py — CLI integration tests.

Includes the Phase 6 determinism test (refinement #6 from approval):
  test_dryrun_deterministic — two back-to-back evaluate() calls must produce
  identical JSONL records modulo trace_id and timestamp fields.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from fidelity_gate.cli import _build_parser


def test_cli_evaluate_help() -> None:
    """'evaluate --help' must list all required flags without error."""
    parser = _build_parser()
    # Argparse raises SystemExit(0) on --help; catch it
    with pytest.raises(SystemExit) as exc_info:
        parser.parse_args(["evaluate", "--help"])
    assert exc_info.value.code == 0


def test_cli_evaluate_requires_asset() -> None:
    """Missing --asset must cause argparse error (exit code 2)."""
    parser = _build_parser()
    with pytest.raises(SystemExit) as exc_info:
        parser.parse_args([
            "evaluate",
            "--ground-truth", "x.glb",
            "--asset-class", "hard_surface",
            "--output", "out.jsonl",
        ])
    assert exc_info.value.code == 2


def test_cli_evaluate_requires_asset_class() -> None:
    """Missing --asset-class must cause argparse error (exit code 2)."""
    parser = _build_parser()
    with pytest.raises(SystemExit) as exc_info:
        parser.parse_args([
            "evaluate",
            "--asset", "x.glb",
            "--output", "out.jsonl",
        ])
    assert exc_info.value.code == 2


def test_cli_asset_class_choices() -> None:
    """--asset-class must accept all five valid classes."""
    parser = _build_parser()
    for cls in ["character", "vehicle", "organic", "hard_surface", "environment"]:
        args = parser.parse_args([
            "evaluate",
            "--asset", "x.glb",
            "--asset-class", cls,
            "--output", "out.jsonl",
        ])
        assert args.asset_class == cls


# ── Phase 6 determinism test (refinement #6) ────────────────────────────────

def test_dryrun_deterministic(
    sphere_reference_path: Path,
    sphere_deformed_path: Path,
    tmp_path: Path,
) -> None:
    """
    Two back-to-back evaluate() calls on the same inputs must produce
    identical JSONL records modulo trace_id and timestamp.

    This is the Phase 6 gate test (refinement #6 from approval).
    The test imports evaluate() directly (not the CLI) to avoid the
    NotImplementedError in _cmd_evaluate until Phase 6.
    Once Phase 6 is complete this test exercises the full pipeline.
    """
    from fidelity_gate import AssetClass, AuditRegistry, evaluate

    log_a = tmp_path / "run_a.jsonl"
    log_b = tmp_path / "run_b.jsonl"

    reg_a = AuditRegistry(log_path=log_a)
    reg_b = AuditRegistry(log_path=log_b)

    verdict_a = evaluate(
        asset_path=sphere_deformed_path,
        gt_path=sphere_reference_path,
        asset_class=AssetClass.HARD_SURFACE,
        registry=reg_a,
    )
    verdict_b = evaluate(
        asset_path=sphere_deformed_path,
        gt_path=sphere_reference_path,
        asset_class=AssetClass.HARD_SURFACE,
        registry=reg_b,
    )

    # Verdict labels must match
    assert verdict_a.label == verdict_b.label, (
        f"Verdicts differ: {verdict_a.label} != {verdict_b.label}"
    )

    # Composite scores must match exactly (deterministic PRIME)
    assert verdict_a.composite_score == verdict_b.composite_score, (
        f"Composite scores differ: {verdict_a.composite_score} != {verdict_b.composite_score}"
    )

    # JSONL records must match modulo trace_id and timestamp
    IGNORED_KEYS = {"trace_id", "timestamp"}
    rec_a = json.loads(log_a.read_text().strip().splitlines()[-1])
    rec_b = json.loads(log_b.read_text().strip().splitlines()[-1])
    for key in set(rec_a.keys()) - IGNORED_KEYS:
        assert rec_a.get(key) == rec_b.get(key), (
            f"JSONL record field '{key}' differs between runs: "
            f"{rec_a.get(key)} != {rec_b.get(key)}"
        )
