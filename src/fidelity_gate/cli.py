"""
fidelity_gate.cli — Command-line interface for single-asset evaluation.

Entry point: ``python -m fidelity_gate.cli evaluate``
Installed script: ``fidelity-gate evaluate`` (via pyproject.toml)

Subcommands:
    evaluate   Run the full gate pipeline on one asset.

Gate semantics: every invocation produces exactly one JSONL record.
Sealed-asset re-evaluation requires --new-evidence-token.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def _build_parser() -> argparse.ArgumentParser:
    """Build and return the top-level argument parser."""
    parser = argparse.ArgumentParser(
        prog="fidelity_gate.cli",
        description=(
            "ZKAEDI Fidelity Gate — per-asset 3D evaluation with JSONL evidence trail.\n"
            "Issues PASS / FAIL / UNVERIFIED verdicts. Never batched."
        ),
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # ── evaluate subcommand ─────────────────────────────────────────────────
    ev = subparsers.add_parser(
        "evaluate",
        help="Evaluate a single 3D asset against a ground-truth reference.",
    )
    ev.add_argument(
        "--asset",
        required=True,
        type=Path,
        metavar="PATH",
        help="Path to the candidate 3D asset (GLB/OBJ/PLY).",
    )
    ev.add_argument(
        "--ground-truth",
        required=False,
        default=None,
        type=Path,
        metavar="PATH",
        help=(
            "Path to the ground-truth reference mesh. "
            "If omitted, verdict is UNVERIFIED."
        ),
    )
    ev.add_argument(
        "--asset-class",
        required=True,
        choices=["character", "vehicle", "organic", "hard_surface", "environment"],
        metavar="CLASS",
        help=(
            "Asset class for composite weight selection. "
            "One of: character, vehicle, organic, hard_surface, environment."
        ),
    )
    ev.add_argument(
        "--output",
        required=True,
        type=Path,
        metavar="PATH",
        help="Output JSONL file. One record is appended per invocation.",
    )
    ev.add_argument(
        "--seal",
        action="store_true",
        default=False,
        help=(
            "Check sealed-canary registry before evaluating. "
            "If a sealed PASS exists, raises SealedRecordError unless "
            "--new-evidence-token is supplied."
        ),
    )
    ev.add_argument(
        "--new-evidence-token",
        default=None,
        metavar="TOKEN",
        help=(
            "Human-authored justification string to authorize re-evaluation "
            "of a sealed asset (e.g. 'RE-EVAL-2026-001')."
        ),
    )
    return parser


def _cmd_evaluate(args: argparse.Namespace) -> int:
    """
    Execute the evaluate subcommand.

    Returns
    -------
    int
        Exit code: 0 = PASS, 1 = FAIL, 2 = UNVERIFIED, 3 = error.
    """
    # Phase 6 implements this body. Stub raises NotImplementedError.
    raise NotImplementedError("Phase 6: implement _cmd_evaluate")


def main(argv: list[str] | None = None) -> None:
    """
    CLI entry point.

    Parameters
    ----------
    argv : list[str] or None
        Argument list. If None, reads from ``sys.argv[1:]``.
    """
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "evaluate":
        exit_code = _cmd_evaluate(args)
        sys.exit(exit_code)
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
