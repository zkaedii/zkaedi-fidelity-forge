import abc
import typing
from dataclasses import dataclass, field
from pathlib import Path

@dataclass(frozen=True)
class ForgeConfig:
    seed: int = 42
    texture_resolution: int = 1024
    mesh_simplify: float = 0.95

@dataclass(frozen=True)
class ForgeResult:
    glb_bytes: bytes
    provider_id: str
    seed: int
    is_deterministic: bool
    extra: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "provider_id": self.provider_id,
            "seed": self.seed,
            "is_deterministic": self.is_deterministic,
            "extra": self.extra,
        }

class ForgeProvider(abc.ABC):
    @property
    @abc.abstractmethod
    def provider_id(self) -> str:
        """Return the unique identifier for this provider."""
        pass

    @abc.abstractmethod
    def reconstruct(self, manifest: typing.Union[Path, dict], config: ForgeConfig) -> ForgeResult:
        """
        Reconstruct a 3D model from a Module 2 manifest.
        manifest can be a path to manifest.json or the loaded dictionary.
        """
        pass

    @abc.abstractmethod
    def is_available(self) -> bool:
        """Check if this provider's dependencies and capabilities are met."""
        pass
