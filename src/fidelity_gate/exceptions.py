"""
fidelity_gate.exceptions — Custom exception hierarchy.

All exceptions raised by fidelity_gate are defined here so downstream
modules can catch them without importing implementation details.
"""


class SealedRecordError(Exception):
    """Raised when sealed-record integrity guarantees are violated.

    Three trigger conditions (per Phase 5.2 verdict.classify and
    Phase 5.3 canary.verify_seal contract):

      1. Invalid asset_class (programmer error in classify call)
      2. asset_class mismatch between classify() arg and composite.asset_class
         (programmer error: caller requested verdict against weights that
         don't match the score's calibration)
      3. composite.warnings contains the literal exact-substring
         "Canary seal mismatch" — surfaced when a verify_seal() result
         flowed into composite.warnings, indicating cryptographic
         integrity failure (Phase 5.3 contract)

    Single-argument message-based constructor; details encoded in the
    exception message.
    """
    pass
