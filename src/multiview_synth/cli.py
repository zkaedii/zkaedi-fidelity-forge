"""
multiview_synth.cli — Command-line interface for novel-view synthesis.

Usage:
    python -m multiview_synth synth \
        --provider {mock,local} \
        --input PATH \
        --out DIR \
        [--seed N] \
        [--image-size N]

Output:
    OUT/view_0.png ... OUT/view_5.png  — 6 synthesized views
    OUT/manifest.json                  — MultiviewResult.to_dict() + schema version

Exit codes:
    0 — success
    1 — user error (bad input, provider unavailable)
    2 — synthesis error (runtime failure)

Dependencies: argparse (stdlib), json (stdlib), pathlib (stdlib), PIL (project dep).
No new top-level dependencies.

Note: smoke test fixture `tests/fixtures/synth_smoke_input.png` was generated via:
    numpy.random.default_rng(42).integers(0, 255, (128, 128, 3), dtype=uint8)
    Same seed as MultiviewConfig default for forensic reproducibility.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from PIL import Image

from multiview_synth.provider import MultiviewConfig


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="multiview_synth",
        description="ZKAEDI Fidelity Forge — novel-view synthesis CLI",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    synth = subparsers.add_parser(
        "synth",
        help="Synthesize 6 novel views from a single reference image.",
    )
    synth.add_argument(
        "--provider",
        choices=["mock", "local"],
        required=True,
        help="Provider to use. 'mock' is CPU-only and deterministic. "
             "'local' requires CUDA + Zero123++ model (~4 GB download on first run).",
    )
    synth.add_argument(
        "--input",
        required=True,
        metavar="PATH",
        help="Path to the input reference image (PNG, JPG, or any PIL-readable format).",
    )
    synth.add_argument(
        "--out",
        required=True,
        metavar="DIR",
        help="Output directory. Created if it does not exist.",
    )
    synth.add_argument(
        "--seed",
        type=int,
        default=42,
        metavar="N",
        help="Reproducibility seed (default: 42).",
    )
    synth.add_argument(
        "--image-size",
        type=int,
        default=320,
        metavar="N",
        help="Output image size in pixels (square, default: 320).",
    )
    return parser


def _load_provider(provider_name: str):
    """Resolve and validate the requested provider.

    Returns a ready provider instance or exits with code 1 on failure.
    """
    from multiview_synth.mock_provider import MockProvider

    if provider_name == "mock":
        return MockProvider()

    if provider_name == "local":
        try:
            from multiview_synth.local_provider import LocalProvider
        except ImportError as e:
            print(
                f"ERROR: LocalProvider import failed — {e}\n"
                f"Install with: uv pip install -e '.[multiview-local]'",
                file=sys.stderr,
            )
            sys.exit(1)

        provider = LocalProvider()
        if not provider.is_available():
            print(
                "ERROR: LocalProvider is not available.\n"
                "Check that CUDA is functional and at least 6 GB VRAM is free.\n"
                "On this machine LocalProvider.is_available() returned False.",
                file=sys.stderr,
            )
            sys.exit(1)
        return provider

    # argparse choices= guard makes this unreachable, but be explicit
    print(f"ERROR: Unknown provider '{provider_name}'", file=sys.stderr)
    sys.exit(1)


def cmd_synth(args: argparse.Namespace) -> None:
    """Execute the synth subcommand."""
    # ── Load input image ───────────────────────────────────────────────────
    input_path = Path(args.input)
    if not input_path.exists():
        print(f"ERROR: Input file not found: {input_path}", file=sys.stderr)
        sys.exit(1)

    try:
        image = Image.open(input_path).convert("RGB")
    except Exception as e:
        print(f"ERROR: Failed to load image '{input_path}': {e}", file=sys.stderr)
        sys.exit(1)

    # ── Validate config ────────────────────────────────────────────────────
    try:
        config = MultiviewConfig(seed=args.seed, image_size=args.image_size)
    except ValueError as e:
        print(f"ERROR: Invalid config: {e}", file=sys.stderr)
        sys.exit(1)

    # ── Resolve provider ───────────────────────────────────────────────────
    provider = _load_provider(args.provider)

    # ── Prepare output directory ───────────────────────────────────────────
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    # ── Run synthesis ──────────────────────────────────────────────────────
    try:
        result = provider.synthesize(image, config)
    except Exception as e:
        print(f"ERROR: Synthesis failed: {e}", file=sys.stderr)
        sys.exit(2)

    # ── Write view images ──────────────────────────────────────────────────
    for i, img in enumerate(result.images):
        view_path = out_dir / f"view_{i}.png"
        img.save(str(view_path))

    # ── Write manifest ─────────────────────────────────────────────────────
    manifest = {
        "manifest_schema_version": "0.1",
        "result": result.to_dict(),
    }
    manifest_path = out_dir / "manifest.json"
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2)

    # ── Report ─────────────────────────────────────────────────────────────
    print(f"provider:  {result.provider_id}")
    print(f"seed:      {result.seed}")
    print(f"views:     {len(result.images)}")
    print(f"out:       {out_dir.resolve()}")
    for i in range(len(result.images)):
        print(f"  view_{i}.png  az={result.views[i].azimuth_deg}° el={result.views[i].elevation_deg}°")
    print(f"manifest:  {manifest_path.resolve()}")


def main() -> None:
    parser = _build_parser()
    args = parser.parse_args()

    if args.command == "synth":
        cmd_synth(args)
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
