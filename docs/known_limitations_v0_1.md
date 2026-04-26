# fidelity_gate v0.1 Known Limitations

This document serves as the formal boundary contract for the `fidelity_gate` v0.1 release. Every limitation listed here is an explicit architectural decision, not an oversight.

---

## 1. Single-writer registry
**Status**: ACTIVE
**Description**: The JSONL registry append operation (`append_entry`) assumes a single-writer environment and does not implement `fcntl` locks or multi-process synchronization.
**Rationale**: Multi-writer locking is OS-specific and adds significant complexity that is out of scope for the v0.1 module closure.
**Detection / Workaround**: Concurrent CLI writes to the same registry file may result in interleaved lines or corrupted JSONL boundaries. Use sequence batching externally to avoid parallel writes to the same audit log.
**Planned resolution**: Deferred indefinitely (or v0.2+ if a relational database backend replaces the flat JSONL).
**Established by**: `30a7f9b` (Phase 5.4 sealed: append-only JSONL audit registry)

---

## 2. Flat-directory verify_registry
**Status**: ACTIVE
**Description**: The `--reference-dir` and `--candidate-dir` arguments in the `verify` CLI only scan flat directories; they do not perform recursive subdirectory scanning.
**Rationale**: Flat scanning guarantees `O(N)` deterministic file lookups without risking unbounded symlink recursion attacks during audit validation.
**Detection / Workaround**: If assets are nested inside subfolders, the verification script will emit `Canary seal mismatch: reference_hash <hash> not found`. Move all required `.glb` files into a flattened validation folder prior to invoking `verify`.
**Planned resolution**: Phase 6 CLI v0.2 extension.
**Established by**: `30a7f9b` (Phase 5.4 sealed: append-only JSONL audit registry)

---

## 3. DISTS metric is UNVERIFIED
**Status**: DEFERRED
**Description**: The visual `DISTS` metric is currently stubbed and silently contributes `weight=0.0` to the `CompositeScore`.
**Rationale**: The upstream `piq` dependency integration was not approved for Phase 3 closure due to tensor lifecycle issues.
**Detection / Workaround**: The metric natively emits a Python `UserWarning` during execution and correctly outputs `UNVERIFIED` within its isolated internal data structure, preventing `NaN` contamination of the overarching composite logic.
**Planned resolution**: Module 2 (Visuals expansion).
**Established by**: `d6110aa` (Phase 3 sealed: SSIM + LPIPS + DISTS-stub visual metrics)

---

## 4. Composite formula and threshold tables are LOCKED
**Status**: ACTIVE
**Description**: The composite fusion weights and the `PASS`/`FAIL` threshold tables are strictly hardcoded in `composite.py` and `verdict.py`. They are not user-tunable via the CLI.
**Rationale**: Cryptographic tamper-evidence requires the underlying evaluation matrix to be immutable. User-tuned thresholds would completely sever the definition of a baseline "PASS".
**Detection / Workaround**: Users attempting to adjust bounds must directly modify the source code, which will explicitly invalidate any pre-computed audit seals.
**Planned resolution**: Deferred indefinitely.
**Established by**: `2c0d0e5` (Phase 5.1 sealed) and `e9cb5ca` (Phase 5.2 sealed)

---

## 5. Six asset classes only
**Status**: ACTIVE
**Description**: The system only supports `default`, `vessel`, `character`, `artifact`, `environment`, and `creature`.
**Rationale**: Weight tables are empirically tied to these specific domain categories. Supporting arbitrary strings would leave the weighting vector undefined.
**Detection / Workaround**: The CLI strictly rejects invalid `--asset-class` arguments with exit code `2`.
**Planned resolution**: v0.2+ configuration file support.
**Established by**: `2c0d0e5` (Phase 5.1 sealed: composite scorer)

---

## 6. Single asset pair per CLI call
**Status**: ACTIVE
**Description**: The `fidelity-gate evaluate` subcommand processes exactly one reference/candidate pair per execution.
**Rationale**: Single-asset evaluation restricts the failure domain of the orchestration layer. Batch processing loops should occur at the system caller level (e.g., bash).
**Detection / Workaround**: Wrap the CLI in a bash `for` loop to batch-evaluate directories.
**Planned resolution**: v0.2 batch orchestrator update.
**Established by**: `279582e` (Phase 6 sealed: CLI orchestrator)

---

## 7. No regenerate-fixtures CLI subcommand
**Status**: ACTIVE
**Description**: There is no CLI hook to rebuild the underlying test fixtures (e.g., `sphere_perturbed.glb`).
**Rationale**: Fixture generation relies on external geometry APIs (trimesh) that are inherently tied to the internal test suite, not the public distribution boundary.
**Detection / Workaround**: Fixtures must be regenerated manually by invoking `tests/fixtures/generate_*.py` via `python`.
**Planned resolution**: Out of scope for v0.x releases.
**Established by**: `279582e` (Phase 6 sealed: CLI orchestrator)

---

## 8. No interactive prompts
**Status**: ACTIVE
**Description**: The CLI is 100% headless and non-interactive. It will never pause to ask for confirmation.
**Rationale**: The system is designed for autonomous CI/CD pipelines.
**Detection / Workaround**: Passing invalid directories immediately terminates the process with `rc=1` instead of prompting for a correction.
**Planned resolution**: Deferred indefinitely by design.
**Established by**: `279582e` (Phase 6 sealed: CLI orchestrator)

---

## 9. Asset paths NOT stored in registry
**Status**: ACTIVE
**Description**: The JSONL registry exclusively stores SHA-256 hashes of the files evaluated, not the local file paths (e.g., `/home/user/assets/...`).
**Rationale**: Protecting path metadata prevents local host topologies from leaking into public audit trails (Option B path-leak-free design decision).
**Detection / Workaround**: The user must supply `--reference-dir` and `--candidate-dir` during verification so the CLI can reconstruct the hash-to-file mapping dynamically.
**Planned resolution**: Deferred indefinitely by design.
**Established by**: `30a7f9b` (Phase 5.4 sealed: append-only JSONL audit registry)

---

## 10. LPIPS metric saturates near 0.65
**Status**: ACTIVE
**Description**: LPIPS distance saturates near ~0.65 even for catastrophic structural deformations (e.g., `m>=0.05`).
**Rationale**: The metric is perceptually bounded. The Composite formula mathematically clamps LPIPS at `0.5` to normalize its vector weight, meaning LPIPS contributes exactly zero dynamic signal degradation once the asset is moderately deformed.
**Detection / Workaround**: Extreme topology collapse is caught entirely by `edge_flow_regularity` and `chamfer` distances.
**Planned resolution**: Module N (Perceptual bounds adjustment).
**Established by**: `2c0d0e5` (Phase 5.1 sealed: composite scorer)

---

## 11. Calibration margin is structural, not slack
**Status**: ACTIVE
**Description**: The threshold values are mathematically pinned. Every `perturbed` cell sits at exactly `+0.020` above PASS; every `deformed` cell at exactly `-0.020` below FAIL.
**Rationale**: The bounds strictly derive from the noise-floor and extreme-deformation limits of the v0.1 sphere fixtures.
**Detection / Workaround**: Future maintainers attempting to "improve" or tune the noise amplitude in the fixture generation scripts will immediately shatter the classification logic, causing perfectly valid perturbations to falsely classify as FAIL or UNVERIFIED. **Any change to fixture scripts REQUIRES a full Phase 5.2 threshold re-derivation execution.**
**Planned resolution**: Deferred indefinitely (Core constraint).
**Established by**: `e9cb5ca` (Phase 5.2 sealed: verdict engine)

---

## 12. Pre-existing upstream warnings
**Status**: ACTIVE
**Description**: Invoking the CLI surfaces two persistent upstream warnings:
1. `runpy`: Warning regarding executing `-m fidelity_gate.cli` alongside `sys.modules`.
2. `torchvision`: `AlexNet` weight-loading deprecation in the `LPIPS` visual pathway.
**Rationale**: These are standard Unix `stderr` broadcasts from third-party library internals.
**Detection / Workaround**: Warnings successfully bypass the `stdout` `jq` JSON payload. They are cosmetic and harmless.
**Planned resolution**: Track upstream PyTorch/Torchvision patches.
**Established by**: `279582e` (Phase 6 sealed: CLI orchestrator)

---

## 13. composite_score(ref, ref) ceiling is 0.9974
**Status**: ACTIVE
**Description**: Evaluating an identical asset against itself yields a score of `0.9974`, not `1.0`.
**Rationale**: The canonical icosphere intrinsically has an `edge_flow_regularity` of `0.9350`. Because the `top_subscore` measures absolute topological regularity—not relative comparative distance—the identical reference baseline inherently caps below a perfect 1.0.
**Detection / Workaround**: This is correct behavior, but consumers expecting a pure identity function to return `1.000` will encounter assertion failures.
**Planned resolution**: Deferred indefinitely by mathematical design.
**Established by**: `2c0d0e5` (Phase 5.1 sealed: composite scorer)

---

## 14. NaN/Inf string literals in JSONL
**Status**: ACTIVE
**Description**: Non-finite floats (`NaN`, `Infinity`) serialize as unquoted string literals (`"NaN"`, etc.) in the JSONL registry, defying strict RFC 8259 compliance.
**Rationale**: Pragmatic interoperability. Standard Python `json.dumps` natively emits bare `NaN`, which breaks `jq`, Go, and Rust standard JSON parsers. Converting them to strings guarantees cross-platform audibility.
**Detection / Workaround**: During verification, the system implements a strict whitelist denormalization, converting the strings back to native Python `float('nan')` exclusively for designated float fields to prevent malicious type-injection attacks.
**Planned resolution**: Deferred indefinitely.
**Established by**: `30a7f9b` (Phase 5.4 sealed: append-only JSONL audit registry)

---

## 15. Canary seal mismatch exact string contract
**Status**: ACTIVE
**Description**: The literal substring `"Canary seal mismatch"` represents a hardcoded, case-sensitive API contract boundary bridging Phase 5.3 and Phase 5.2.
**Rationale**: It distinctly separates content tampering (seal mismatch) from sequence tampering (chain mismatch).
**Detection / Workaround**: If a developer alters the prefix wording (e.g., "Seal failed"), the Phase 5.2 `classify()` engine will silently fail to intercept the integrity error, completely breaking the `SealedRecordError` detection protocol. (Must use case-sensitive exact-substring match, NOT regex).
**Planned resolution**: Deferred indefinitely (Contractual constant).
**Established by**: `6351bd7` (Phase 5.3 sealed) and `e9cb5ca` (Phase 5.2 sealed)

---

## 16. Hash-to-File Opacity during Verification
**Status**: ACTIVE
**Description**: When `verify_registry` fails a payload, the CLI outputs the UUID `entry_id` but provides no indication of the physical file paths associated with the failure.
**Rationale**: Consequence of Limitation #9 (path-leak-free design).
**Detection / Workaround**: Users must manually hash the contents of their local `--reference-dir` to identify which file maps to the failed entry.
**Planned resolution**: v0.2 CLI extension (`--hydrate-paths` lookup flag).
**Established by**: `30a7f9b` (Phase 5.4 sealed: append-only JSONL audit registry)

---

## 17. Install requires uv for pyopengl override
**Status**: ACTIVE
**Description**: `pip install -e .` from a clean shell fails with a `ResolutionImpossible` error because `pyrender 0.1.45` pins `PyOpenGL==3.1.0`, while `fidelity_gate` requires `pyopengl>=3.1.5` for OSMesa headless rendering symbols. This constraint is natively bypassed via `[tool.uv.override-dependencies]` in `pyproject.toml`, which only `uv` honors.
**Rationale**: The `pyrender` pin is upstream and was never updated to track `pyopengl 3.1.10` (which contains `OSMesaCreateContextAttribs`, strictly required for Phase 3 visual metrics). Loosening the constraint reintroduces the catastrophic OSMesa rendering bug.
**Detection / Workaround**: Use `uv pip install -e .` instead of stock `pip`. Users without `uv` must manually pin the override sequence:
`pip install pyopengl==3.1.10 --no-deps && pip install -e .`
(The `--no-deps` flag suppresses `pyrender`'s reverse-conflict).
**Planned resolution**: When `pyrender` upstream relaxes its PyOpenGL pin, the override block becomes obsolete and stock `pip install -e .` will function organically. Track upstream: https://github.com/mmatl/pyrender (Deferred until upstream patch).
**Established by**: `d6110aa` (Phase 3 sealed: SSIM + LPIPS + DISTS-stub visual metrics)
