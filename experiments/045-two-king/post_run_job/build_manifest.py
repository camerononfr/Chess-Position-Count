#!/usr/bin/env python3
"""
Builds the exact zero-gap, zero-overlap shard manifest for Experiment 045 (Milestone 4).
Covers ALL 32 (wc, bc, fixp) subcases per SPEC_R3.md §4.1 & §4.5:
  - case 000 (-, -, noEP): 1,806 canonical (s_k, s_K) pairs (fk in 0..3, weight 2) -> 64 strided shards
  - (-, -, EP): 7 canonical EP branches (bf in 0..3, weight 2) -> 64 strided shards
  - 6 one-side-castling EP subcases (weight 1) -> 4 strided shards each (24 shards)
  - 6 one-side-castling noEP subcases (weight 1) -> 1 shard each (6 shards)
  - 18 both-sides-castling subcases (9 noEP + 9 EP, weight 1) -> 1 shard each (18 shards)
Total balanced units: 64 (case000) + 112 (other31) = 176 shards.
"""
import json
import os

WC_NAMES = ["-", "K", "Q", "KQ"]
BC_NAMES = ["-", "k", "q", "kq"]

def sq_of(f, r0):
    return r0 * 8 + f

def get_all_ep_branches():
    out = [(0, 1, "R")]
    for bf in range(1, 7):
        out.append((bf, bf - 1, "L"))
        out.append((bf, bf + 1, "R"))
    out.append((7, 6, "L"))
    return out

def count_valid_subcase_pairs(wc, bc, fixp):
    """Exact mirror of SPEC_R3.md §4.1 Conditions 1-4 & §4.5 symmetry."""
    if wc == 0 and bc == 0 and fixp == 0:
        # 1,806 canonical pairs * weight 2 = 3,612
        cnt = 0
        for fk in range(4):
            for rk in range(8):
                for fK in range(8):
                    for rK in range(8):
                        if max(abs(fK - fk), abs(rK - rk)) >= 2:
                            cnt += 1
        assert cnt == 1806
        return cnt, 2, cnt * 2

    eps = get_all_ep_branches() if fixp == 1 else [(-1, -1, "-")]
    mult = 2 if (wc == 0 and bc == 0 and fixp == 1) else 1
    if mult == 2:
        eps = [e for e in eps if e[0] <= 3]

    cnt = 0
    for bf, wf, br in eps:
        f_fix = set()
        if wc & 1: f_fix.add(sq_of(7, 0))
        if wc & 2: f_fix.add(sq_of(0, 0))
        if bc & 1: f_fix.add(sq_of(7, 7))
        if bc & 2: f_fix.add(sq_of(0, 7))
        if fixp == 1:
            f_fix.add(sq_of(wf, 4))
            f_fix.add(sq_of(bf, 4))
            f_fix.add(sq_of(bf, 5))
            f_fix.add(sq_of(bf, 6))

        sk_range = [sq_of(4, 7)] if bc != 0 else range(64)
        sK_range = [sq_of(4, 0)] if wc != 0 else range(64)
        for sk in sk_range:
            if bc == 0:
                if sk in f_fix: continue
                if wc != 0 and sk == sq_of(4, 0): continue
            fk, rk = sk & 7, sk >> 3
            if (wc & 1) and sk in (sq_of(6, 0), sq_of(7, 1)): continue
            if (wc & 2) and sk in (sq_of(1, 0), sq_of(0, 1)): continue
            if fixp == 1 and rk == 5 and abs(fk - wf) == 1: continue
            for sK in sK_range:
                if wc == 0:
                    if sK in f_fix: continue
                    if bc != 0 and sK == sq_of(4, 7): continue
                fK, rK = sK & 7, sK >> 3
                if max(abs(fK - fk), abs(rK - rk)) < 2: continue
                cnt += 1
    return cnt, mult, cnt * mult

def main():
    here = os.path.dirname(os.path.abspath(__file__))
    subcases = []
    other31_shards = []
    total_other31_eval_pairs = 0
    total_other31_full_pairs = 0

    for wc in range(4):
        fwr = 2 if wc == 3 else (1 if wc > 0 else 0)
        for bc in range(4):
            fbr = 2 if bc == 3 else (1 if bc > 0 else 0)
            for fp in range(2):
                n_eval, mult, n_full = count_valid_subcase_pairs(wc, bc, fp)
                sc_id = f"sub_{WC_NAMES[wc].replace('-','none')}_{BC_NAMES[bc].replace('-','none')}_{'EP' if fp else 'noEP'}"
                info = {
                    "subcase_id": sc_id,
                    "wc": WC_NAMES[wc],
                    "bc": BC_NAMES[bc],
                    "fixp": fp,
                    "case18": f"{fwr}{fbr}{fp}",
                    "eval_pairs": n_eval,
                    "symmetry_weight": mult,
                    "full_pairs": n_full,
                    "is_case000": (wc == 0 and bc == 0 and fp == 0),
                }
                subcases.append(info)
                if info["is_case000"]:
                    continue

                total_other31_eval_pairs += n_eval
                total_other31_full_pairs += n_full

                # Balanced sharding for other31
                if wc == 0 and bc == 0 and fp == 1:
                    n_sh = 64
                elif (wc == 0 or bc == 0) and fp == 1:
                    n_sh = 4
                else:
                    n_sh = 1
                for sid in range(n_sh):
                    other31_shards.append({
                        "unit_id": f"{sc_id}_s{sid:03d}of{n_sh:03d}",
                        "kind": "subcase_shard",
                        "subcase_id": sc_id,
                        "wc": WC_NAMES[wc],
                        "bc": BC_NAMES[bc],
                        "fixp": fp,
                        "case18": f"{fwr}{fbr}{fp}",
                        "shard_id": sid,
                        "total_shards": n_sh,
                        "symmetry_weight": mult,
                        "expected_pairs": (n_eval - sid + n_sh - 1) // n_sh if sid < n_eval else 0,
                    })

    # Verify other31 shard sum == exact eval_pairs for every subcase
    for info in subcases:
        if info["is_case000"]:
            continue
        shs = [s for s in other31_shards if s["subcase_id"] == info["subcase_id"]]
        assert sum(s["expected_pairs"] for s in shs) == info["eval_pairs"], f"mismatch on {info['subcase_id']}"

    # Case 000: 1,806 canonical pairs -> 64 strided shards (28-29 pairs/shard = ~14 same-color pairs pooled for Stage 2 amortization!)
    n_c000_shards = 64
    c000_shards = []
    for sid in range(n_c000_shards):
        exp_p = (1806 - sid + n_c000_shards - 1) // n_c000_shards
        c000_shards.append({
            "unit_id": f"case000_s{sid:03d}of{n_c000_shards:03d}",
            "kind": "case000_shard",
            "subcase_id": "sub_none_none_noEP",
            "wc": "-",
            "bc": "-",
            "fixp": 0,
            "case18": "000",
            "shard_id": sid,
            "total_shards": n_c000_shards,
            "symmetry_weight": 2,
            "expected_pairs": exp_p,
        })
    assert sum(s["expected_pairs"] for s in c000_shards) == 1806

    manifest = {
        "spec": "experiments/045-two-king/SPEC_R3.md",
        "total_subcases": len(subcases),
        "case000_canonical_pairs": 1806,
        "case000_full_pairs": 3612,
        "case000_shards_count": len(c000_shards),
        "other31_eval_pairs": total_other31_eval_pairs,
        "other31_full_pairs": total_other31_full_pairs,
        "other31_shards_count": len(other31_shards),
        "total_units": len(c000_shards) + len(other31_shards),
        "subcases": subcases,
        "case000_shards": c000_shards,
        "other31_shards": other31_shards,
    }
    out_path = os.path.join(here, "manifest.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    print(f"Wrote {out_path}")
    print(f"  subcases={len(subcases)}, case000_shards={len(c000_shards)} (1806 canon -> 3612 full)")
    print(f"  other31_shards={len(other31_shards)} ({total_other31_eval_pairs} eval -> {total_other31_full_pairs} full)")
    for s in subcases:
        if s["eval_pairs"] >= 100 or s["is_case000"]:
            print(f"    {s['subcase_id']:26s} eval={s['eval_pairs']:6d} mult={s['symmetry_weight']} full={s['full_pairs']:6d}")

if __name__ == "__main__":
    main()
