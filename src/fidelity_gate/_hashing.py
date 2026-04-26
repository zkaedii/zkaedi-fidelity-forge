"""
fidelity_gate._hashing — Internal SHA-256 content hash utility.

Private module. Not exported from fidelity_gate.__init__.

Consumed by:
    fidelity_gate.metrics_geometry  — short-circuit identical-file check
    fidelity_gate.canary            — GT file identity in seal records
    fidelity_gate.registry          — input/GT SHA in audit records

Keeping this in one place ensures the hash algorithm is consistent
across all three call sites.
"""

from __future__ import annotations

import hashlib
from pathlib import Path


def sha256_file(path: Path) -> str:
    """
    Compute SHA-256 hex digest of a file's raw bytes.

    Parameters
    ----------
    path : Path
        File to hash. Opened in binary mode, read in 64 KiB chunks.

    Returns
    -------
    str
        64-character lowercase hex string.
    """
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()
