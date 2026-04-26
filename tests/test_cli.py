import pytest
import json
import os
from pathlib import Path
from fidelity_gate.cli import main

FIXTURES_DIR = Path('tests/fixtures').resolve()
REF = str(FIXTURES_DIR / 'sphere_reference.glb')
PERT = str(FIXTURES_DIR / 'sphere_perturbed.glb')
DEF = str(FIXTURES_DIR / 'sphere_deformed.glb')

def test_cli_evaluate_json_output_happy_path(capsys):
    rc = main([
        'evaluate',
        '--reference', REF,
        '--candidate', PERT,
        '--asset-class', 'default',
        '--output', 'json',
    ])
    assert rc == 0
    out = capsys.readouterr().out
    parsed = json.loads(out)
    assert 'sealed_verdict' in parsed
    assert parsed['sealed_verdict']['verdict']['status'] == 'PASS'
    assert parsed['sealed_verdict']['seal'].startswith('eee41889')

def test_cli_evaluate_table_output_happy_path(capsys):
    rc = main([
        'evaluate',
        '--reference', REF,
        '--candidate', PERT,
        '--asset-class', 'default',
        '--output', 'table',
    ])
    assert rc == 0
    out = capsys.readouterr().out
    # Assert all 9 field labels appear
    labels = ["Asset class:", "Reference:", "Candidate:", "Status:", 
              "Score:", "PASS threshold:", "FAIL threshold:", "Reason:", 
              "Seal:", "Registry:"]
    for label in labels:
        assert label in out

def test_cli_evaluate_with_registry(capsys, tmp_path):
    reg = tmp_path / 'audit.jsonl'
    rc = main([
        'evaluate',
        '--reference', REF,
        '--candidate', PERT,
        '--asset-class', 'default',
        '--registry', str(reg),
        '--output', 'json',
    ])
    assert rc == 0
    assert reg.exists()
    lines = reg.read_text().strip().split('\n')
    assert len(lines) == 1

def test_cli_verify_clean_registry(capsys, tmp_path):
    reg = tmp_path / 'audit.jsonl'
    for cand in [REF, PERT, DEF]:
        main([
            'evaluate',
            '--reference', REF,
            '--candidate', cand,
            '--asset-class', 'default',
            '--registry', str(reg),
            '--output', 'json',
        ])
    
    capsys.readouterr()  # clear buffer
    rc = main([
        'verify',
        '--registry', str(reg),
        '--reference-dir', str(FIXTURES_DIR),
        '--candidate-dir', str(FIXTURES_DIR),
        '--output', 'table'
    ])
    assert rc == 0
    out = capsys.readouterr().out
    assert out.count('OK') == 3
    assert 'FAILED' not in out

def test_cli_verify_returns_1_on_failure(capsys, tmp_path):
    reg = tmp_path / 'audit.jsonl'
    for cand in [PERT, DEF, REF]:
        main([
            'evaluate',
            '--reference', REF,
            '--candidate', cand,
            '--asset-class', 'default',
            '--registry', str(reg),
            '--output', 'json',
        ])
    
    lines = reg.read_text().split('\n')
    # Tamper line 2 (which is index 1, DEF)
    # The deformed candidate normally fails, so its status is "FAIL".
    # Wait, the prompt says 'replace('"PASS"', '"FAIL"', 1)'.
    # If the first string is PASS, and second is FAIL, replacing PASS -> FAIL on a FAIL line does nothing.
    # The list is PERT (PASS), DEF (FAIL), REF (PASS).
    # Let's just make it unconditionally invalid by replacing the status to "TAMPERED" 
    # or replacing "FAIL" -> "PASS" for the DEF line.
    lines[1] = lines[1].replace('"FAIL"', '"PASS"')
    reg.write_text('\n'.join(lines))
    
    capsys.readouterr()  # clear buffer
    rc = main([
        'verify',
        '--registry', str(reg),
        '--reference-dir', str(FIXTURES_DIR),
        '--candidate-dir', str(FIXTURES_DIR),
        '--output', 'table'
    ])
    assert rc == 1
    out = capsys.readouterr().out
    assert 'FAILED' in out

def test_cli_evaluate_missing_file_returns_1(capsys):
    rc = main([
        'evaluate',
        '--reference', '/nonexistent/file.glb',
        '--candidate', PERT,
        '--asset-class', 'default',
    ])
    assert rc == 1
    err = capsys.readouterr().err
    assert "Error: Reference file not found" in err

def test_cli_evaluate_invalid_asset_class(capsys):
    rc = main([
        'evaluate',
        '--reference', REF,
        '--candidate', PERT,
        '--asset-class', 'invalid_class'
    ])
    assert rc == 2
