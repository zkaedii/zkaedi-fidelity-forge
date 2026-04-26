"""Phase 3 visual metrics seal table."""
from pathlib import Path
from fidelity_gate.metrics_visual import (
    ssim_score, lpips_score, dists_score
)

REF      = Path('tests/fixtures/sphere_reference.glb')
REF_OBJ  = Path('tests/fixtures/sphere_reference.obj')
DEFORMED = Path('tests/fixtures/sphere_deformed.glb')

def _prewarm_lpips_weights():
    '''Force AlexNet weight download to complete before timed runs,
    so determinism diff isn't polluted by download progress chatter.'''
    import lpips, contextlib, io
    with contextlib.redirect_stderr(io.StringIO()):
        with contextlib.redirect_stdout(io.StringIO()):
            _ = lpips.LPIPS(net='alex', verbose=False)

def _fmt(v):
    if v is None:
        return 'UNVERIFIED'
    return f'{v:.8f}'

def main():
    ssim_id  = ssim_score(REF, REF)
    ssim_re  = ssim_score(REF, REF_OBJ)
    ssim_df  = ssim_score(REF, DEFORMED)

    lpips_id = lpips_score(REF, REF)
    lpips_re = lpips_score(REF, REF_OBJ)
    lpips_df = lpips_score(REF, DEFORMED)

    # DISTS stub returns (None, 'UNVERIFIED', reason); take element 0
    dists_id = dists_score(REF, REF)[0]
    dists_re = dists_score(REF, REF_OBJ)[0]
    dists_df = dists_score(REF, DEFORMED)[0]

    print(f'                   SSIM         LPIPS        DISTS')
    print(f'identical (hash):  {_fmt(ssim_id)}   {_fmt(lpips_id)}   {_fmt(dists_id)}')
    print(f'resaved (indep):   {_fmt(ssim_re)}   {_fmt(lpips_re)}   {_fmt(dists_re)}')
    print(f'deformed (indep):  {_fmt(ssim_df)}   {_fmt(lpips_df)}   {_fmt(dists_df)}')

if __name__ == '__main__':
    _prewarm_lpips_weights()
    main()
