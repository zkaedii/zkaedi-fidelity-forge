"""
multiview_synth — Public API surface for novel-view synthesis.

Public surface (v0.1):
    MultiviewProvider, MockProvider, LocalProvider,
    MultiviewResult, MultiviewConfig, ViewMeta

Version: 0.1.0
"""

from multiview_synth.provider import (
    CANONICAL_AZIMUTHS,
    CANONICAL_ELEVATIONS,
    MultiviewConfig,
    MultiviewProvider,
    MultiviewResult,
    NUM_VIEWS,
    ViewMeta,
)
from multiview_synth.mock_provider import MockProvider


# ── Lazy LocalProvider ──────────────────────────────────────────────────────
# LocalProvider requires torch + diffusers which are heavy deps. We expose
# the class name at the package level so hasattr() works and isinstance()
# is usable, but defer the actual import until the class is accessed.
#
# If local_provider.py doesn't exist yet (Phase 2 not landed) or torch is
# missing, accessing LocalProvider raises AttributeError — which is what
# hasattr() expects for a "not present" answer.

_LAZY_PROVIDERS = {"LocalProvider": "multiview_synth.local_provider"}


def __getattr__(name: str):
    if name in _LAZY_PROVIDERS:
        try:
            import importlib
            mod = importlib.import_module(_LAZY_PROVIDERS[name])
            return getattr(mod, name)
        except (ImportError, ModuleNotFoundError):
            raise AttributeError(
                f"multiview_synth.{name} requires additional dependencies. "
                f"Install with: uv pip install -e '.[multiview-local]'"
            )
    raise AttributeError(f"module 'multiview_synth' has no attribute {name!r}")


__version__: str = "0.1.0"

__all__: list[str] = [
    "MultiviewProvider",
    "MockProvider",
    "LocalProvider",
    "MultiviewResult",
    "MultiviewConfig",
    "ViewMeta",
    "CANONICAL_AZIMUTHS",
    "CANONICAL_ELEVATIONS",
    "NUM_VIEWS",
    "__version__",
]
