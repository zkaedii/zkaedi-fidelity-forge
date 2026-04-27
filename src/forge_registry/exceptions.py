class RegistryError(Exception):
    """Base exception for all forge_registry errors."""

class ChainBrokenError(RegistryError):
    """Raised when the cryptographic hash chain is broken."""

class ArtifactMissingError(RegistryError):
    """Raised when a registered artifact is missing from disk."""
