import argparse
import sys
import json
import traceback
from typing import Optional, List
from pathlib import Path

from fidelity_gate import composite_score, classify, seal_verdict
from fidelity_gate.registry import append_entry, verify_registry
from fidelity_gate.registry import _encode_float

def _build_sealed_verdict_dict(sv):
    v = sv.verdict
    c = v.composite
    return {
        "verdict": {
            "status": v.status.value,
            "asset_class": v.asset_class,
            "pass_threshold": _encode_float(v.pass_threshold),
            "fail_threshold": _encode_float(v.fail_threshold),
            "reason": v.reason,
            "composite": {
                "score": _encode_float(c.score),
                "geo_subscore": _encode_float(c.geo_subscore),
                "vis_subscore": _encode_float(c.vis_subscore),
                "top_subscore": _encode_float(c.top_subscore),
                "weights": [_encode_float(w) for w in c.weights],
                "asset_class": c.asset_class,
                "chamfer": _encode_float(c.chamfer),
                "ssim": _encode_float(c.ssim),
                "lpips": _encode_float(c.lpips),
                "quad_ratio_delta": _encode_float(c.quad_ratio_delta),
                "nm_edges_match": c.nm_edges_match,
                "edge_flow_regularity": _encode_float(c.edge_flow_regularity),
                "warnings": list(c.warnings),
            }
        },
        "reference_hash": sv.reference_hash,
        "candidate_hash": sv.candidate_hash,
        "seal": sv.seal,
        "seal_schema_version": sv.seal_schema_version
    }

def cmd_evaluate(args: argparse.Namespace) -> int:
    try:
        ref_path = Path(args.reference).resolve()
        cand_path = Path(args.candidate).resolve()
        
        if not ref_path.exists():
            print(f"Error: Reference file not found: {ref_path}", file=sys.stderr)
            return 1
        if not cand_path.exists():
            print(f"Error: Candidate file not found: {cand_path}", file=sys.stderr)
            return 1
            
        cs = composite_score(ref_path, cand_path, args.asset_class)
        v = classify(cs, args.asset_class)
        sv = seal_verdict(v, ref_path, cand_path)
        
        reg_path = None
        if args.registry:
            reg_path = Path(args.registry).resolve()
            append_entry(sv, reg_path)
            
        if args.output == 'json':
            print(json.dumps({"sealed_verdict": _build_sealed_verdict_dict(sv)}, indent=2))
        else:
            reg_display = str(reg_path) if reg_path else "(not appended)"
            print(f"Asset class:        {args.asset_class}")
            print(f"Reference:          {args.reference}")
            print(f"Candidate:          {args.candidate}")
            print(f"Status:             {v.status.value}")
            print(f"Score:              {c.score if 'c' in locals() else sv.verdict.composite.score:.4f}")
            print(f"PASS threshold:     {v.pass_threshold:.4f}")
            print(f"FAIL threshold:     {v.fail_threshold:.4f}")
            print(f"Reason:             {v.reason}")
            print(f"Seal:               {sv.seal}")
            print(f"Registry:           {reg_display}")
            
        return 0
    except Exception as e:
        if getattr(args, 'debug', False):
            traceback.print_exc(file=sys.stderr)
        else:
            print(f"Error during evaluation: {e}", file=sys.stderr)
        return 1

def cmd_verify(args: argparse.Namespace) -> int:
    try:
        reg_path = Path(args.registry).resolve()
        ref_dir = Path(args.reference_dir).resolve()
        cand_dir = Path(args.candidate_dir).resolve()
        
        if not reg_path.exists():
            print(f"Error: Registry file not found: {reg_path}", file=sys.stderr)
            return 1
        if not ref_dir.exists() or not ref_dir.is_dir():
            print(f"Error: Reference dir not found: {ref_dir}", file=sys.stderr)
            return 1
        if not cand_dir.exists() or not cand_dir.is_dir():
            print(f"Error: Candidate dir not found: {cand_dir}", file=sys.stderr)
            return 1
            
        results = verify_registry(reg_path, ref_dir, cand_dir)
        
        if args.output == 'json':
            out = []
            for r in results:
                out.append({
                    "entry_id": r[0],
                    "status": "OK" if r[1] else "FAILED",
                    "reason": r[2] if r[2] else "(clean)"
                })
            print(json.dumps(out, indent=2))
        else:
            print(f"{'entry_id':<35} {'status':<10} {'reason'}")
            print(f"{'-'*35} {'-'*10} {'-'*32}")
            for r in results:
                eid = r[0]
                status = "OK" if r[1] else "FAILED"
                reason = r[2] if r[2] else "(clean)"
                print(f"{eid:<35} {status:<10} {reason}")
                
        all_ok = all(r[1] for r in results)
        return 0 if all_ok else 1
    except Exception as e:
        if getattr(args, 'debug', False):
            traceback.print_exc(file=sys.stderr)
        else:
            print(f"Error during verification: {e}", file=sys.stderr)
        return 1

def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="ZKAEDI Fidelity Forge CLI")
    parser.add_argument('--debug', action='store_true', help="Enable debug tracebacks")
    subparsers = parser.add_subparsers(dest="command", required=True)
    
    parser_eval = subparsers.add_parser('evaluate')
    parser_eval.add_argument('--reference', required=True)
    parser_eval.add_argument('--candidate', required=True)
    parser_eval.add_argument('--asset-class', required=True, 
                             choices=['default', 'vessel', 'character', 'artifact', 'environment', 'creature'])
    parser_eval.add_argument('--registry', required=False)
    parser_eval.add_argument('--output', choices=['json', 'table'], default='json')
    parser_eval.set_defaults(func=cmd_evaluate)
    
    parser_verify = subparsers.add_parser('verify')
    parser_verify.add_argument('--registry', required=True)
    parser_verify.add_argument('--reference-dir', required=True)
    parser_verify.add_argument('--candidate-dir', required=True)
    parser_verify.add_argument('--output', choices=['json', 'table'], default='table')
    parser_verify.set_defaults(func=cmd_verify)
    
    try:
        args = parser.parse_args(argv)
    except SystemExit as e:
        # argparse calls sys.exit(2) on error, catch and return instead
        return e.code
        
    return args.func(args)

if __name__ == "__main__":
    sys.exit(main())

