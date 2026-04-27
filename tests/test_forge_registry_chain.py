import pytest
import datetime
from forge_registry.chain import (
    ChainEntry,
    compute_seal_sha256,
    create_entry,
    validate_chain_link,
    CHAIN_GENESIS_PREV
)

def _mock_entry_kwargs():
    return {
        "chain_index": 1,
        "chain_prev_sha256": "a" * 64,
        "module_source": "mock_source",
        "artifact_manifest_path": "/tmp/manifest.json",
        "artifact_sha256": "b" * 64,
        "module_manifest_version": "0.1",
        "fidelity_gate_verdict": {"status": "PASS"},
        "registered_at": "2026-04-26T12:00:00Z"
    }

def test_chain_genesis_prev_sentinel():
    """Verify genesis prev hash sentinel is exactly 64 zeros."""
    assert CHAIN_GENESIS_PREV == "0" * 64
    assert len(CHAIN_GENESIS_PREV) == 64

def test_compute_seal_sha256_determinism():
    """Verify dict key ordering doesn't break determinism."""
    dict1 = {"a": 1, "b": 2, "c": 3}
    dict2 = {"c": 3, "a": 1, "b": 2}
    
    assert compute_seal_sha256(dict1) == compute_seal_sha256(dict2)

def test_compute_seal_sha256_ignores_existing_seal():
    """Verify the compute algorithm safely ignores pre-existing seal_sha256 key."""
    dict_base = {"a": 1, "b": 2}
    dict_with_seal = {"a": 1, "b": 2, "seal_sha256": "evil_hash"}
    
    assert compute_seal_sha256(dict_base) == compute_seal_sha256(dict_with_seal)

def test_create_entry_computes_valid_seal():
    """Verify create_entry automatically computes mathematical seal."""
    entry = create_entry(**_mock_entry_kwargs())
    
    # Manually recompute
    entry_dict = entry.to_dict()
    recomputed = compute_seal_sha256(entry_dict)
    
    assert entry.seal_sha256 == recomputed

def test_validate_chain_link_genesis_valid():
    """Verify a proper genesis entry validates."""
    kwargs = _mock_entry_kwargs()
    kwargs["chain_index"] = 0
    kwargs["chain_prev_sha256"] = CHAIN_GENESIS_PREV
    genesis = create_entry(**kwargs)
    
    assert validate_chain_link(None, genesis)

def test_validate_chain_link_genesis_invalid_index():
    """Verify genesis entry fails if index != 0."""
    kwargs = _mock_entry_kwargs()
    kwargs["chain_index"] = 1 # Invalid for genesis
    kwargs["chain_prev_sha256"] = CHAIN_GENESIS_PREV
    genesis = create_entry(**kwargs)
    
    assert not validate_chain_link(None, genesis)

def test_validate_chain_link_genesis_invalid_prev():
    """Verify genesis entry fails if prev_sha is not sentinel."""
    kwargs = _mock_entry_kwargs()
    kwargs["chain_index"] = 0
    kwargs["chain_prev_sha256"] = "c" * 64 # Invalid for genesis
    genesis = create_entry(**kwargs)
    
    assert not validate_chain_link(None, genesis)

def test_validate_chain_link_subsequent_valid():
    """Verify linking n to n+1 works."""
    kwargs1 = _mock_entry_kwargs()
    kwargs1["chain_index"] = 0
    kwargs1["chain_prev_sha256"] = CHAIN_GENESIS_PREV
    entry1 = create_entry(**kwargs1)
    
    kwargs2 = _mock_entry_kwargs()
    kwargs2["chain_index"] = 1
    kwargs2["chain_prev_sha256"] = entry1.seal_sha256
    entry2 = create_entry(**kwargs2)
    
    assert validate_chain_link(entry1, entry2)

def test_validate_chain_link_subsequent_invalid_index():
    """Verify linking n to n+2 fails."""
    kwargs1 = _mock_entry_kwargs()
    kwargs1["chain_index"] = 0
    kwargs1["chain_prev_sha256"] = CHAIN_GENESIS_PREV
    entry1 = create_entry(**kwargs1)
    
    kwargs2 = _mock_entry_kwargs()
    kwargs2["chain_index"] = 2 # Skipped index 1
    kwargs2["chain_prev_sha256"] = entry1.seal_sha256
    entry2 = create_entry(**kwargs2)
    
    assert not validate_chain_link(entry1, entry2)

def test_validate_chain_link_subsequent_invalid_prev():
    """Verify linking n to n+1 fails if prev_hash mismatch."""
    kwargs1 = _mock_entry_kwargs()
    kwargs1["chain_index"] = 0
    kwargs1["chain_prev_sha256"] = CHAIN_GENESIS_PREV
    entry1 = create_entry(**kwargs1)
    
    kwargs2 = _mock_entry_kwargs()
    kwargs2["chain_index"] = 1
    kwargs2["chain_prev_sha256"] = "evil_hash" # Tampered prev hash
    entry2 = create_entry(**kwargs2)
    
    assert not validate_chain_link(entry1, entry2)

def test_validate_chain_link_tampered_internal_seal():
    """Verify current entry fails if its own internal seal is mathematically corrupted."""
    kwargs = _mock_entry_kwargs()
    kwargs["chain_index"] = 0
    kwargs["chain_prev_sha256"] = CHAIN_GENESIS_PREV
    genesis = create_entry(**kwargs)
    
    # Tamper with the dataclass explicitly bypassing constructor
    tampered_dict = genesis.to_dict()
    tampered_dict["seal_sha256"] = "deadbeef"
    tampered_genesis = ChainEntry(**tampered_dict)
    
    assert not validate_chain_link(None, tampered_genesis)
