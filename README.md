# fidelity_gate

**Tamper-evident 3D asset fidelity scoring with per-asset-class verdicts.**

## What it does

The `fidelity_gate` module provides a rigorous evaluation boundary by comparing a candidate 3D asset against a ground-truth reference asset. It produces multi-domain fidelity scores across geometry (Chamfer, F-Score), visual presentation (SSIM, LPIPS), and topology (quad ratios, non-manifold edges, edge flow). The pipeline classifies the output as `PASS`, `FAIL`, or `UNVERIFIED` using strictly calibrated, per-asset-class thresholds. Finally, it cryptographically seals every verdict and appends it to a sequence-chained JSONL audit log, guaranteeing end-to-end tamper evidence.

## Quick start

```bash
# Install (uv required for dependency override; pip stock will fail)
uv pip install -e .

# Evaluate (JSON output)
fidelity-gate evaluate \
    --reference tests/fixtures/sphere_reference.glb \
    --candidate tests/fixtures/sphere_perturbed.glb \
    --asset-class default \
    --output json

# Evaluate with audit log
mkdir -p runs
fidelity-gate evaluate \
    --reference tests/fixtures/sphere_reference.glb \
    --candidate tests/fixtures/sphere_perturbed.glb \
    --asset-class default \
    --registry runs/audit.jsonl

# Verify the audit log
fidelity-gate verify \
    --registry runs/audit.jsonl \
    --reference-dir tests/fixtures \
    --candidate-dir tests/fixtures
```

## The pipeline

1. **reference + candidate fixtures**
   ↓
2. **metrics**: chamfer, fscore, SSIM, LPIPS, quad_ratio, edge_flow, non_manifold_edges
   ↓
3. **CompositeScore** (PRIME-weighted across 6 asset classes)
   ↓
4. **Verdict** (`PASS` / `FAIL` / `UNVERIFIED`)
   ↓
5. **SealedVerdict** (SHA-256 of 16-field canonical bytestring)
   ↓
6. **RegistryEntry** (chained JSONL audit log)

## Asset classes

| Class | Geometry | Visual | Topology | Use case |
|---|---|---|---|---|
| default | 0.5 | 0.3 | 0.2 | General purpose |
| vessel | 0.4 | 0.4 | 0.2 | Game vessels (need rendering quality) |
| character | 0.3 | 0.3 | 0.4 | Rigging-grade topology |
| artifact | 0.5 | 0.4 | 0.1 | Decorative items |
| environment | 0.4 | 0.5 | 0.1 | Visual fidelity dominates |
| creature | 0.3 | 0.3 | 0.4 | Character-grade rigging |

## Threshold tables

| asset_class | PASS_THR | FAIL_THR | BAND_WIDTH |
|---|---|---|---|
| default | 0.7044 | 0.5076 | 0.197 |
| vessel | 0.7524 | 0.4985 | 0.254 |
| character | 0.8055 | 0.6108 | 0.195 |
| artifact | 0.7018 | 0.4469 | 0.255 |
| environment | 0.7498 | 0.4377 | 0.312 |
| creature | 0.8055 | 0.6108 | 0.195 |

> **Note:** These bounds are empirically derived and structurally locked to the v0.1 sphere fixture set. Re-tuning the perturbation magnitude or deformation strength requires Phase 5.2 threshold re-derivation via explicitly re-running the underlying seal scripts.

## CLI usage

### Evaluate
Evaluates a single asset pair and produces a cryptographic verdict.
```bash
fidelity-gate evaluate --reference <path> --candidate <path> --asset-class <class> [--registry <path>] [--output {json|table}] [--debug]
```
- **Exit codes**:
  - `0`: SealedVerdict produced successfully (regardless of PASS/FAIL/UNVERIFIED status).
  - `1`: Pipeline/IO error (e.g., file not found).
  - `2`: Argument error.

### Verify
Reads a registry JSONL file, independently hashes the local files, validates all payload seals, and confirms the `previous_hash` chain sequence.
```bash
fidelity-gate verify --registry <path> --reference-dir <path> --candidate-dir <path> [--output {json|table}] [--debug]
```
- **Exit codes**:
  - `0`: All entries verified successfully.
  - `1`: One or more entries failed validation (seal mismatch, chain mismatch, or missing file).
  - `2`: Argument error.

> **STDOUT/STDERR Discipline:** Standard output receives solely the clean requested payload (`JSON` or `table`). All CLI runtime warnings, pipeline errors, and missing file states strictly pipe to `stderr`, enabling safe `jq` pipeline composition.

## Tamper-evidence model

The system defends against post-evaluation tampering via a robust 3-layer architecture:
1. **Content seal**: `verify_seal` reconstructs the SHA-256 seal from a 16-field deterministic canonical bytestring, identifying any mutations directly applied to scores, thresholds, or status logic.
2. **Sequence chain**: Each entry's `previous_hash` points exactly to the computed line-bytes (including trailing `\n`) of its immediate predecessor, mathematically preventing unauthorized deletion or reordering of the audit sequence.
3. **Source-of-truth hash**: The verification pipeline inherently operates on Option B directory scanning, regenerating file hashes from disk dynamically at verify-time to defeat candidate/reference file-swapping.

## Reference

- **Module structure**: `src/fidelity_gate/`
- **Public API**: `composite_score`, `classify`, `seal_verdict`, `verify_seal`, `append_entry`, `verify_registry`, `replay_registry`, `Verdict`, `VerdictStatus`, `CompositeScore`, `SealedVerdict`, `RegistryEntry`, `SealedRecordError`, `main`
- **Known Limitations**: [docs/known_limitations_v0_1.md](docs/known_limitations_v0_1.md)

## Status

**v0.1** — Module 1 of 6. Feature-complete for single-asset, single-class evaluate and cryptographic audit verification. Multi-asset batch processing, dynamic/user-defined asset classes, and DISTS metric activation are deferred to v0.2+. See `known_limitations_v0_1.md` for full enumeration.
