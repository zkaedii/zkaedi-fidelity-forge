import struct
import json
import hashlib
from typing import Union
from pathlib import Path

from .provider import ForgeProvider, ForgeResult, ForgeConfig
from .manifest_loader import load_manifest

class MockProvider(ForgeProvider):
    @property
    def provider_id(self) -> str:
        return "mock_forge_v0.1"

    def is_available(self) -> bool:
        return True

    def reconstruct(self, manifest: Union[Path, dict], config: ForgeConfig) -> ForgeResult:
        loaded = load_manifest(manifest)
        
        # Mix the seed with the manifest hash for determinism
        manifest_str = json.dumps(loaded["raw_manifest"], sort_keys=True)
        m_hash = hashlib.sha256(manifest_str.encode()).hexdigest()
        
        # Build a minimal binary glTF (GLB)
        magic = b"glTF"
        version = 2
        
        gltf_json = {
            "asset": {"version": "2.0", "generator": f"mock_forge_{m_hash[:8]}_{config.seed}"},
            "scenes": [{"nodes": [0]}],
            "scene": 0,
            "nodes": [{"mesh": 0}],
            "meshes": [{"primitives": [{"attributes": {"POSITION": 0}}]}]
        }
        json_bytes = json.dumps(gltf_json).encode("utf-8")
        
        # Pad JSON to 4-byte boundary
        padding = (4 - (len(json_bytes) % 4)) % 4
        json_bytes += b" " * padding
        
        chunk0_type = b"JSON"
        chunk0_length = len(json_bytes)
        
        # Dummy binary buffer chunk to ensure output varies correctly with seed
        bin_data = b"MOCKDATA" + config.seed.to_bytes(4, 'little')
        padding_bin = (4 - (len(bin_data) % 4)) % 4
        bin_data += b"\x00" * padding_bin
        
        chunk1_type = b"BIN\x00"
        chunk1_length = len(bin_data)
        
        total_length = 12 + 8 + chunk0_length + 8 + chunk1_length
        
        glb = bytearray()
        glb.extend(magic)
        glb.extend(struct.pack("<II", version, total_length))
        glb.extend(struct.pack("<I", chunk0_length))
        glb.extend(chunk0_type)
        glb.extend(json_bytes)
        glb.extend(struct.pack("<I", chunk1_length))
        glb.extend(chunk1_type)
        glb.extend(bin_data)

        return ForgeResult(
            glb_bytes=bytes(glb),
            provider_id=self.provider_id,
            seed=config.seed,
            is_deterministic=True,
            extra={"mock_hash": m_hash[:8]}
        )
