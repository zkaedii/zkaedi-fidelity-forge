from .provider import ForgeProvider, ForgeResult, ForgeConfig
from .mock_provider import MockProvider

__all__ = [
    "ForgeProvider",
    "ForgeResult",
    "ForgeConfig",
    "MockProvider"
]

def __getattr__(name):
    if name == "FalProvider":
        from .fal_provider import FalProvider
        return FalProvider
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
