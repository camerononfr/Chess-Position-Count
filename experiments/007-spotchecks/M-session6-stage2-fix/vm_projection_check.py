"""V-M (session 6 review): independent recomputation of the run-time / precision projection (projection_s6.py).

Own code; reads the raw run files. Checks:
  * stage-1 ms per survivor (dry run, pilot); stage-1 days for 9e8 draws;
  * stage-2 s per position: dry run; pilot split into batches that contain one of its 24 unknowns vs the rest
    (explains the pilot's 40.1 s vs the dry run's 18.4 s);
  * E[n_s2] and stage-2 days for pi = 0.0005 / 0.001;
  * interval widths with my own formulas: phase-1 rel. var v1/n; unknown width p; phase-2 rel. var (1-pi) p R / n_s2
    with R = E[1/m^2]/E[1/m]^2 over candidates;
  * worst-case tail for retries (6 seeds x retry_timeout, ceil(u/12) rounds each) and fallback (48 x fb_timeout per
    position, ceil(u/12) rounds), for u unresolved positions.
Usage: python -I vm_projection_check.py
"""
import json, glob, os, math

Z = 1.959964
NB = 900_000_000
TH = 12


def dones(d):
    return [json.load(open(p)) for p in glob.glob(f'{d}/s1/c*.done.json')]


def main():
    for name, d in (('dry run', 'D:/tools/runs/s6_dryrun'), ('pilot', 'D:/tools/runs/pilot1e7')):
        ds = dones(d)
        n = sum(x['draws'] for x in ds)
        s = sum(x['survivors'] for x in ds)
        c = sum(x['candidates'] for x in ds)
        t = sum(x['s1_thread_seconds'] for x in ds)
        w = sum(x['chunk_wall_seconds'] for x in ds)
        print(f'{name}: draws {n}, survivors/draw {s / n:.5f}, candidates/draw {c / n:.5f}, stage 1 {1000 * t / s:.1f} '
              f'thread-ms/survivor, sum of chunk wall {w:.0f} s -> {NB * s / n * t / s / TH / 86400:.2f} days for 9e8 '
              f'draws at 12 threads')
    # stage 2
    def s2(d):
        out = []
        for b in glob.glob(f'{d}/s2/batches/b*'):
            m = json.load(open(f'{b}/meta.json'))
            st = [l.split()[6].rstrip(':') for l in open(f'{b}/final.txt') if l.strip()]
            out.append((m['seconds'], len(st), sum(1 for x in st if x != 'legal')))
        return out
    dr = s2('D:/tools/runs/s6_dryrun')
    pl = s2('D:/tools/runs/pilot1e7')
    t_dry = sum(x[0] for x in dr) / sum(x[1] for x in dr)
    print(f'dry run stage 2: {sum(x[1] for x in dr)} positions, {t_dry:.1f} s/position')
    clean = [x for x in pl if x[2] == 0]
    dirty = [x for x in pl if x[2] > 0]
    t_pc = sum(x[0] for x in clean) / sum(x[1] for x in clean)
    print(f'pilot stage 2: all {sum(x[0] for x in pl) / sum(x[1] for x in pl):.1f} s/position; batches without an unknown '
          f'{t_pc:.1f} s/position ({len(clean)} batches); batches with an unknown: {len(dirty)}, '
          f'{sum(x[0] for x in dirty):.0f} thread-s = {100 * sum(x[0] for x in dirty) / sum(x[0] for x in pl):.0f}% of the total')
    # precision model
    pdn = dones('D:/tools/runs/pilot1e7')
    hist = {}
    for x in pdn:
        for m, k in x['m_cpr_hist'].items():
            hist[int(m)] = hist.get(int(m), 0) + k
    nc = sum(hist.values())
    e1 = sum(k / m for m, k in hist.items()) / nc
    e2 = sum(k / m / m for m, k in hist.items()) / nc
    R = e2 / e1 ** 2
    cand = nc / sum(x['draws'] for x in pdn)
    v1 = 16.9234
    ost = Z * 0.001974e44 / 4.823692e44
    print(f'R = E[1/m^2]/E[1/m]^2 = {R:.5f}; cand/draw {cand:.5f}; Osterlund half-width {100 * ost:.4f}%')
    print(f'phase-1 half-width for 9e8: {100 * Z * math.sqrt(v1 / NB):.4f}%')
    for pi in (0.0005, 0.001):
        ns2 = NB * cand * pi
        print(f'pi {pi}: E[n_s2] {ns2:,.0f}; stage 2 {ns2 * t_dry / TH / 86400:.2f} days at {t_dry:.1f} s, '
              f'{ns2 * t_pc / TH / 86400:.2f} days at the pilot\'s clean {t_pc:.1f} s')
        for lab, p in (('1/2851', 1 / 2851), ('1/3127', 1 / 3127), ('4.74/3127', 4.744 / 3127)):
            r1 = v1 / NB
            r2 = (1 - pi) * p * R / ns2
            full = p + Z * (math.sqrt(r1 + r2) + math.sqrt(r1))
            print(f'   p={lab:9s} u={ns2 * p:5.1f}: unknown-left full width {100 * full:.4f}%; settled half-width '
                  f'{100 * Z * math.sqrt(r1 + r2):.4f}%')
    # tail
    for u in (9, 18, 40, 77):
        rounds = math.ceil(u / TH)
        print(f'u = {u:3d} unresolved: worst-case retries 6 x {rounds} x 3600 s = {6 * rounds * 3600 / 3600:.0f} h; '
              f'fallback {rounds} x 48 x 300 s = {rounds * 48 * 300 / 3600:.0f} h; total {(6 * rounds * 3600 + rounds * 48 * 300) / 3600:.0f} h')
    rs = [json.load(open(p))['seconds'] for p in glob.glob('D:/tools/runs/pilot1e7/s2/retry_seed*/*/meta.json')]
    print(f'pilot retries (old method, 24 positions x 6 seeds): {len(rs)} tasks, mean {sum(rs) / len(rs):.0f} s, '
          f'max {max(rs):.0f} s')


if __name__ == '__main__':
    main()
