"""
forge_registry — The audit-chain integration spine for Zkaedi Fidelity Forge.

This module consumes artifacts from Module 2 (multiview_synth) and Module 3 
(forge_ensemble), applies the Module 1 (fidelity_gate) verification mechanics,
and commits them to an append-only, tamper-evident JSONL registry.
"""

from forge_registry.chain import ChainEntry
from forge_registry.exceptions import RegistryError, ChainBrokenError, ArtifactMissingError
from forge_registry.ingestor import register_multiview, register_forge
from forge_registry.verifier import verify_chain, ChainVerification

__all__ = [
    "ChainEntry",
    "register_multiview",
    "register_forge",
    "verify_chain",
    "ChainVerification",
    "RegistryError",
    "ChainBrokenError",
    "ArtifactMissingError",
]
