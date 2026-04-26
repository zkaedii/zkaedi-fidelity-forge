"""
fidelity_gate.exceptions — Custom exception hierarchy.

All exceptions raised by fidelity_gate are defined here so downstream
modules can catch them without importing implementation details.
"""


class SealedRecordError(Exception):
    """
    Raised when attempting to re-evaluate an asset whose verdict has already
    been sealed in the canary registry as PASS.

    Per the ZKAEDI Gate Discipline (Ouroboros Protocol):
      - A sealed PASS is immutable.
      - Re-evaluation is only permitted when a ``new_evidence_token`` is
        supplied — a human-authored string identifying the justification
        (e.g. "RE-EVAL-2026-001: new photogrammetry GT captured").

    Attributes
    ----------
    asset_id : str
        The asset identifier that is sealed.
    seal_timestamp : str
        ISO-8601 timestamp of the original seal.
    """

    def __init__(self, asset_id: str, seal_timestamp: str) -> None:
        self.asset_id = asset_id
        self.seal_timestamp = seal_timestamp
        super().__init__(
            f"Asset '{asset_id}' has a sealed PASS verdict (sealed at "
            f"{seal_timestamp}). Supply a non-null new_evidence_token to "
            f"authorize re-evaluation."
        )
