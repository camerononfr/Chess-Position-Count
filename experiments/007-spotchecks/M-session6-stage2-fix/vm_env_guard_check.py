"""V-M (session 6 review): environment and config-guard checks of experiments/018-big-run/pipeline.py.

Uses the real Ctx class with scratch outdirs under D:/tools/tmp/vm/guard (never the run dirs).
1. Environment: the OS environment is polluted with every TEXEL_PATCH_* switch (lower/mixed case too); the env dicts
   Ctx builds for stage 1 (ctx.env) and stage 2 (ctx.env_s2) are printed, and each is passed through ctx.run() to a real
   child process (`cmd /c set`) whose output is captured, so we see what a texel child would actually inherit.
2. Config guard: no texel_env_s2 -> refused; texel_env_s2 with TEXEL_PATCH_NFI -> refused; pre-session-6 outdir
   (config.json without texel_env_s2) -> refused; pinned keys (fb_timeout, fb_max_preds, texel_env_s2, s2_pi) changed
   on resume -> refused; code hash change -> allowed and flagged (code_changed).
Usage: python -I vm_env_guard_check.py   (output: vm_env_guard_check_output.txt, written by the caller via Tee)
"""
import os, sys, json, shutil, copy
BIG = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), '018-big-run')
sys.path.insert(0, BIG)
import pipeline as P  # noqa: E402

ROOT = 'D:/tools/tmp/vm/guard'
BASE = json.load(open(os.path.join(BIG, 'big_run.json'), encoding='utf-8'))


def make_cfg(name, **over):
    c = copy.deepcopy(BASE)
    c['outdir'] = f'{ROOT}/{name}'
    for k, v in over.items():
        if v is None:
            c.pop(k, None)
        else:
            c[k] = v
    p = f'{ROOT}/{name}.json'
    json.dump(c, open(p, 'w', encoding='utf-8'))
    return p


def try_ctx(label, path, read_only=False):
    try:
        ctx = P.Ctx(path, read_only=read_only)
        print(f'[{label}] ACCEPTED (code_changed={ctx.code_changed})')
        return ctx
    except SystemExit as e:
        print(f'[{label}] REFUSED: {str(e)[:150]}')
        return None


def child_env(ctx, env, tag):
    out = f'{ROOT}/set_{tag}.txt'
    rc = ctx.run(['cmd', '/c', 'set'], stdout_path=out, env=env)
    lines = [l for l in open(out, encoding='utf-8', errors='replace').read().splitlines()]
    tex = sorted(l for l in lines if l.upper().startswith('TEXEL'))
    path = [l for l in lines if l.upper().startswith('PATH=')]
    return rc, tex, path[0][:80] if path else None


def main():
    shutil.rmtree(ROOT, ignore_errors=True)
    os.makedirs(ROOT)
    fails = []
    # ---- 1. environment with a polluted parent environment
    os.environ['TEXEL_PATCH_NFI'] = '1'
    os.environ['texel_patch_prom'] = '1'          # Windows env names are case-insensitive
    os.environ['Texel_Patch_Prom_Stats'] = '1'
    os.environ['TEXEL_PATCH_EP'] = '0'
    ctx = try_ctx('normal config, polluted OS env', make_cfg('env'))
    s1 = {k: v for k, v in ctx.env.items() if k.upper().startswith('TEXEL')}
    s2 = {k: v for k, v in ctx.env_s2.items() if k.upper().startswith('TEXEL')}
    print('ctx.env    TEXEL*:', s1)
    print('ctx.env_s2 TEXEL*:', s2)
    if s1 != {'TEXEL_PATCH_EP': '1', 'TEXEL_PATCH_NFI': '1'}:
        fails.append('stage-1 env wrong')
    if s2 != {'TEXEL_PATCH_EP': '1'}:
        fails.append('stage-2 env wrong')
    for tag, env in (('stage1', ctx.env), ('stage2', ctx.env_s2), ('default_None', None)):
        rc, tex, path = child_env(ctx, env, tag)
        print(f'child process ({tag}) rc={rc}: TEXEL* = {tex}; {path}')
        want = ['TEXEL_PATCH_EP=1'] + (['TEXEL_PATCH_NFI=1'] if tag != 'stage2' else [])
        if tex != want:
            fails.append(f'child env {tag}: {tex}')
        if not path or 'mingw64' not in path.lower():
            fails.append(f'child PATH {tag} lacks mingw')
    # which calls use which env (static check of the source)
    src = open(os.path.join(BIG, 'pipeline.py'), encoding='utf-8').read()
    print('ctx.run calls:', src.count('ctx.run('), '; with env=ctx.env_s2:', src.count('env=ctx.env_s2'))
    for k in list(os.environ):
        if k.upper().startswith('TEXEL'):
            del os.environ[k]

    # ---- 2. config guard
    if try_ctx('no texel_env_s2', make_cfg('g1', texel_env_s2=None)) is not None:
        fails.append('missing texel_env_s2 accepted')
    if try_ctx('no texel_env_s2, read-only status', make_cfg('g1b', texel_env_s2=None), read_only=True) is None:
        fails.append('status refused on old config')
    if try_ctx('texel_env_s2 with NFI', make_cfg('g2', texel_env_s2={'TEXEL_PATCH_EP': '1', 'TEXEL_PATCH_NFI': '1'})) is not None:
        fails.append('NFI in texel_env_s2 accepted')
    # pre-session-6 outdir: config.json written by the old pipeline (no texel_env_s2)
    p = make_cfg('g3')
    os.makedirs(f'{ROOT}/g3', exist_ok=True)
    old = json.load(open('D:/tools/runs/pilot1e7/config.json', encoding='utf-8'))
    old['outdir'] = f'{ROOT}/g3'
    json.dump(old, open(f'{ROOT}/g3/config.json', 'w', encoding='utf-8'))
    if try_ctx('resume of a pre-session-6 outdir', p) is not None:
        fails.append('pre-session-6 outdir accepted')
    # pinned keys
    p = make_cfg('g4')
    try_ctx('fresh g4', p)
    for k, v in (('fb_timeout', 301), ('fb_max_preds', 47), ('texel_env_s2', {'TEXEL_PATCH_EP': '1', 'X': '1'}),
                 ('s2_pi', 0.002), ('retry_seeds', [1, 2])):
        p2 = make_cfg('g4', **{k: v})
        if try_ctx(f'resume g4 with {k} changed', p2) is not None:
            fails.append(f'{k} change accepted')
    p = make_cfg('g4')
    if try_ctx('resume g4 unchanged', p) is None:
        fails.append('unchanged resume refused')
    # code hash change: falsify the stored hash, resume -> accepted with code_changed True
    cj = json.load(open(f'{ROOT}/g4/config.json', encoding='utf-8'))
    cj['_code_sha256']['retro.py'] = '0' * 64
    json.dump(cj, open(f'{ROOT}/g4/config.json', 'w', encoding='utf-8'))
    ctx = try_ctx('resume g4 after a code change', p)
    if ctx is None or not ctx.code_changed:
        fails.append('code change not flagged')
    print('RESULT:', 'PASS' if not fails else 'FAIL ' + '; '.join(fails))


if __name__ == '__main__':
    main()
