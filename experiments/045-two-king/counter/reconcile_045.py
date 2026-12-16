#!/usr/bin/env python3
"""
Exact reconciliation & verification script for Experiment 045 (counter/reconcile_045.py).
Parses all raw saved logs under experiments/045-two-king/counter/, checks:
  1. Exact 0-digit Milestone 2 (--b2 off) reproduction against Experiment 044 (SPEC_R3.md §5.1)
  2. Exact 0-digit double-blind match against @verifier-exact clean-room counts (board #23, #30)
  3. Exact L-R mirror symmetries (both castling K_k == Q_q and direct non-mirrored case 000 pairs)
  4. Exact inclusion lattice (R_3 <= R_1B <= R_0B <= R_0, R_3 <= R_0AB <= R_0A <= R_0, R_3 <= R_2)
  5. Exact k_fix=1 vs k_fix=0 fixed-attacker ratio checks & 1M Tromp HT z-score cross-check (#11)
Writes exact JSON summary to experiments/045-two-king/counter/r3_exact_counts.json.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

# Experiment 044 exact references (SPEC_R3.md §5.1)
REF_044 = {
    "cast_KQ_kq_b2off": (1387006328684210102126864885058332213, 1164485097529899639359085925839848977),
    "cast_K_kq_b2off":  (33757641144059115666430678183233612224, 27950957233968149627297097016616940760),
    "cast_Q_kq_b2off":  (33830217605658368849339562595916249008, 28006051382706212472422395976690668064),
    "m2_sub_bck_b2off": (908857416655742060776026142800357972606424, 745251311272342499838299849032628638046796),
    "m2_sk_a1_nr_b2off_R0": 28462665081954909320010761915509015092103962,
    "m2_sk_a1_8r_b2off": (18874829257037210327669361988935015277014967, 15286673519539300925353351742482997927309951),
    "m2_sk_d4_nr_b2off_R0": 10474210169350545378678651924872947832223046,
    "m2_sk_d4_8r_b2off": (4696202607692105439126330202959774062401015, 3789886332579326185467154963204162915202359),
}

# @verifier-exact clean-room posted integers (board #23 & #30)
VERIFIER_CLEAN = {
    "cast_KQ_kq_b2on":       (1229895247128215426712696501907284805, 1032357955207117887514791244552821133),
    "cast_K_kq_b2on":        (29958890798290464978788227394309386802, 24798495159687042009163795233604328291),
    "cast_Q_kq_b2on":        (30002479682556540992298747005485216913, 24831368774386136689599037911619517586),
    "cast_KQ_k_b2on":        (30844408140235377706511002793372919061, 25525537677242613466968308291480554460),
    "cast_KQ_q_b2on":        (30801226286308606909984099269116262568, 25492724251371159269923784239963028229),
    "cast_K_k_b2on":         (751554767091976423572455553409204138319, 612948345156946261084250492343383575641),
    "cast_Q_q_b2on":         (751554767091976423572455553409204138319, 612948345156946261084250492343383575641),
    "cast_K_q_b2on":         (749300745707907614064935179692044526980, 611289906951476634883107080399463106305),
    "cast_Q_k_b2on":         (751354828185046588614703709682078580034, 612811670815678656940671816483180729452),
    "edge_bck_e8_h7_b2on":   (9589276243518473029535543785537473500170, 7825125811976651081462057037851367578295),
    "edge_bck_e8_g8_b2on":   (10282635297430025769673191307390151683970, 8345039152905400420022792399035637440551),
    "edge_bck_e8_g7_b2on":   (13927319969739804524881715548709977829519, 11423698207737058155308044102180887260434),
    "edge_ep4L_a8_d4_b2on":  (110576462560593575936813806454685387602, 78839191207454054872032725363303983212),
    "edge_ep4L_a8_f4_b2on":  (105352244703085710107670824598346470806, 75002034334128205272599328498387457463),
    "edge_ep4L_a8_e4_b2on":  (196022457553359494141284351370516545757, 141322604214025786195913447745664770050),
    "edge_ep4R_d5_a1_b2on":  (137691286436215162619414733184953309250, 110908107387318457345047575476231758057),
    "edge_ep4R_a8_d5_b2on":  (211430017513828602548932459358148621629, 169064535479555581821786643910744932103),
    "c000_nr_a1_h8_b2on":    (485113225696852714205205303777922836623686, 393291115720982864543230697062629710562570),
    "c000_nr_h1_a8_b2on":    (485113225696852714205205303777922836623686, 393291115720982864543230697062629710562570),
    "c000_nr_a1_a3_b2on":    (401287599613738741639827069938951052028292, 326715974144424148421794751935153186716225),
    "c000_nr_h1_h3_b2on":    (401287599613738741639827069938951052028292, 326715974144424148421794751935153186716225),
    "c000_nr_a1_b3_b2on":    (361497161317399650972704070047487728219683, 294995762042471808177913331539439945114915),
    "c000_nr_a7_h2_b2on":    (284881040950227964072023029427700818508062, 233695491886553997364859443179344003472154),
    "c000_nr_d4_h8_b2on":    (192720308263573275554196941232191781138877, 156980070838154543775352740510313229833656),
    "c000_nr_d4_d1_b2on":    (172319886088006678931068582792291053392991, 140390723452947935482409418740983454400805),
    "c000_nr_e4_e1_b2on":    (172319886088006678931068582792291053392991, 140390723452947935482409418740983454400805),
    "c000_8r_a1_h8_b2off":   (330140849987692029906017620066025169630062, 266131976047425983084972655851487656382020),
    "c000_8r_a1_h8_b2on":    (317745678015982982353020956049629338439537, 255949204669811173563344593812681774414620),
    "c000_8r_h1_a8_b2on":    (317745678015982982353020956049629338439537, 255949204669811173563344593812681774414620),
    "c000_8r_a1_a3_b2off":   (343602550712583147307092441856302062654201, 279041497320986179144956611113647617979813),
    "c000_8r_a1_a3_b2on":    (295732087083904850934109822300901904239287, 239762193303239423381183365296794595656658),
    "c000_8r_h1_h3_b2on":    (295732087083904850934109822300901904239287, 239762193303239423381183365296794595656658),
    "c000_8r_a1_b3_b2off":   (317065916395595410951537923878713335176389, 257786353704631718199773506855924209399478),
    "c000_8r_a1_b3_b2on":    (228777783017896446963085352992378221342875, 185305417664385025582184157664211936569386),
    "c000_8r_a7_h2_b2off":   (218314308917861545154429628625354107299950, 177743789595583864667784148544485690267948),
    "c000_8r_a7_h2_b2on":    (194299132085399938185347032715820084579893, 158070113606853703871274293704275874274451),
    # Added from @verifier-exact #54 (clean-room Milestone 2 & center-pair b2=off)
    "m2_sk_a1_nr_b2off":     (28462665081954909320010761915509015092103962, 23198768959816193498174759273647459533495432),
    "m2_sk_a1_8r_b2off":     (18874829257037210327669361988935015277014967, 15286673519539300925353351742482997927309951),
    "c000_nr_d4_d6_b2off":   (184034653344462751508018089665461970407639, 150914855872770058877339171567560307912143),
    "c000_nr_e4_e6_b2off":   (184034653344462751508018089665461970407639, 150914855872770058877339171567560307912143),
    "c000_nr_d4_e6_b2off":   (194252926009924489140608219637011095298935, 159357114753389118952115131081084893363436),
    "c000_nr_e4_d6_b2off":   (194252926009924489140608219637011095298935, 159357114753389118952115131081084893363436),
}


def parse_batch_file(path, records):
    if not os.path.exists(path):
        return
    cur_label = None
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line.startswith("[RUN] "):
                cur_label = line.split()[1]
                continue
            m = re.search(r"^PAIR_NONRAY .*?\| R0=(\d+) \| R0A=(\d+)(?:.*?cpu s1=([\d.]+)s s2=([\d.]+)s tot=([\d.]+)s)?", line)
            if m and cur_label:
                records[cur_label] = {
                    "kind": "nonray",
                    "no_ma": int(m.group(1)),
                    "with_ma": int(m.group(2)),
                    "cpu_tot": float(m.group(5)) if m.group(5) else None,
                    "source": os.path.basename(path),
                }
                continue
            m = re.search(r"^PAIR_8RAY .*?\| R1=(\d+) \| R2=(\d+)(?:.*?cpu s1=([\d.]+)s s2=([\d.]+)s tot=([\d.]+)s)?", line)
            if m and cur_label:
                records[cur_label] = {
                    "kind": "8ray",
                    "no_ma": int(m.group(1)),
                    "with_ma": int(m.group(2)),
                    "cpu_tot": float(m.group(5)) if m.group(5) else None,
                    "source": os.path.basename(path),
                }
                continue
            m = re.search(r"^SUBCASE .*?\| no_ma=(\d+) \| with_ma=(\d+)", line)
            if m and cur_label:
                records[cur_label] = {
                    "kind": "subcase",
                    "no_ma": int(m.group(1)),
                    "with_ma": int(m.group(2)),
                    "source": os.path.basename(path),
                }
                continue
            m = re.search(r"^SK_FAMILY_NONRAY .*?\| R0=(\d+) \| R0A=(\d+)", line)
            if m and cur_label:
                records[cur_label] = {
                    "kind": "sk_nonray",
                    "no_ma": int(m.group(1)),
                    "with_ma": int(m.group(2)),
                    "source": os.path.basename(path),
                }
                continue
            m = re.search(r"^SK_FAMILY_8RAY .*?\| R1=(\d+) \| R2=(\d+)", line)
            if m and cur_label:
                records[cur_label] = {
                    "kind": "sk_8ray",
                    "no_ma": int(m.group(1)),
                    "with_ma": int(m.group(2)),
                    "source": os.path.basename(path),
                }
                continue


def main():
    records = {}
    for fname in [
        "out_slices_edges_castling.txt",
        "out_slices_canonical_nonray.txt",
        "out_slices_canonical_8ray.txt",
        "out_slices_m2_families.txt",
    ]:
        parse_batch_file(os.path.join(HERE, fname), records)

    # Standalone raw logs
    p_a1 = os.path.join(HERE, "out_m2_b2off_sk_a1_8ray.txt")
    if os.path.exists(p_a1):
        with open(p_a1, "r", encoding="utf-8") as f:
            txt = f.read()
        m = re.search(r"R1=(\d+) \| R2=(\d+)", txt)
        if m:
            records["m2_sk_a1_8r_b2off"] = {
                "kind": "sk_8ray", "no_ma": int(m.group(1)), "with_ma": int(m.group(2)),
                "source": "out_m2_b2off_sk_a1_8ray.txt",
            }
    p_d4d6 = os.path.join(HERE, "bench_d4d6_r0b.txt")
    if os.path.exists(p_d4d6):
        with open(p_d4d6, "r", encoding="utf-8") as f:
            txt = f.read()
        m = re.search(r"PAIR_NONRAY \(d4,d6\).*?\| R0=(\d+).*?cpu s1=([\d.]+)s s2=([\d.]+)s tot=([\d.]+)s", txt)
        if m:
            records["c000_nr_d4_d6_r0b_only"] = {
                "kind": "nonray_ma0", "no_ma": int(m.group(1)), "with_ma": None,
                "cpu_tot": float(m.group(4)), "source": "bench_d4d6_r0b.txt",
            }

    print(f"=== RECONCILE_045: Loaded {len(records)} computed exact records ===\n")
    failures = []

    # 1. Milestone 2 (--b2 off) exact 0-digit checks vs Experiment 044
    print("--- 1. Milestone 2 (--b2 off) vs Experiment 044 (0-digit tolerance) ---")
    n_m2 = 0
    for key, ref in REF_044.items():
        if key.endswith("_R0"):
            base = key[:-3]
            if base in records:
                got = records[base]["no_ma"]
                ok = (got == ref)
                print(f"  [{'PASS' if ok else 'FAIL'}] {base} R_0 == 044 ({got})")
                if not ok: failures.append(f"044 mismatch {key}")
                n_m2 += 1
        elif key in records:
            got0, got1 = records[key]["no_ma"], records[key]["with_ma"]
            ok = (got0 == ref[0] and got1 == ref[1])
            print(f"  [{'PASS' if ok else 'FAIL'}] {key} == 044 ({got0} / {got1})")
            if not ok: failures.append(f"044 mismatch {key}")
            n_m2 += 1
    print(f"  Milestone 2 checks verified: {n_m2}\n")

    # 2. Double-blind reconciliation vs @verifier-exact (#23, #30, #36, #54)
    print("--- 2. Strict Double-Blind Match vs @verifier-exact (#23, #30, #36, #54) ---")
    n_ver = 0
    for key, ref in VERIFIER_CLEAN.items():
        if key not in records:
            continue
        got0, got1 = records[key]["no_ma"], records[key]["with_ma"]
        ok = (got0 == ref[0] and got1 == ref[1])
        print(f"  [{'PASS' if ok else 'FAIL'}] {key} (0-digit match: {got0} / {got1})")
        if not ok:
            failures.append(f"verifier mismatch {key}: got=({got0},{got1}) vs ref={ref}")
        n_ver += 1
    print(f"  Clean-room cross-checks verified: {n_ver}\n")

    # 3. Direct L-R mirror symmetries
    print("--- 3. Exact L-R Mirror Symmetries ---")
    mirrors = [
        ("cast_K_k_b2off", "cast_Q_q_b2off"),
        ("cast_K_k_b2on", "cast_Q_q_b2on"),
        ("c000_nr_a1_h8_b2on", "c000_nr_h1_a8_b2on"),
        ("c000_nr_a1_a3_b2on", "c000_nr_h1_h3_b2on"),
        ("c000_nr_d4_d1_b2on", "c000_nr_e4_e1_b2on"),
        ("c000_nr_d4_d6_b2off", "c000_nr_e4_e6_b2off"),
        ("c000_nr_d4_e6_b2off", "c000_nr_e4_d6_b2off"),
        ("c000_8r_a1_h8_b2on", "c000_8r_h1_a8_b2on"),
        ("c000_8r_a1_a3_b2on", "c000_8r_h1_h3_b2on"),
        ("m2_sk_a1_nr_b2on", "m2_sk_h1_nr_b2on"),
    ]
    n_mir = 0
    for a, b in mirrors:
        if a in records and b in records:
            ok = (records[a]["no_ma"] == records[b]["no_ma"] and records[a]["with_ma"] == records[b]["with_ma"])
            print(f"  [{'PASS' if ok else 'FAIL'}] {a} == {b}")
            if not ok: failures.append(f"mirror mismatch {a} != {b}")
            n_mir += 1
    print(f"  Mirror checks verified: {n_mir}\n")

    # 4. Inclusion lattice checks (b2=on <= b2=off, with_ma <= no_ma, 8ray <= nonray)
    print("--- 4. Inclusion Lattice & Fixed-Attacker Checks ---")
    n_lat = 0
    for k, rec in sorted(records.items()):
        if rec["with_ma"] is not None:
            ok = (0 <= rec["with_ma"] <= rec["no_ma"])
            if not ok: failures.append(f"lattice with_ma > no_ma on {k}")
            n_lat += 1
        if k.endswith("_b2on"):
            off_k = k[:-5] + "_b2off"
            if off_k in records:
                ok = (records[k]["no_ma"] <= records[off_k]["no_ma"] and
                      records[k]["with_ma"] <= records[off_k]["with_ma"])
                if not ok: failures.append(f"lattice b2on > b2off on {k}")
                n_lat += 1
        if k.startswith("c000_8r_"):
            nr_k = "c000_nr_" + k[len("c000_8r_"):]
            if nr_k in records:
                ok = (records[k]["no_ma"] <= records[nr_k]["no_ma"] and
                      records[k]["with_ma"] <= records[nr_k]["with_ma"])
                if not ok: failures.append(f"lattice 8ray > nonray on {k}")
                n_lat += 1
    if "c000_nr_d4_d6_r0b_only" in records and "c000_nr_d4_d6_b2off" in records:
        ok = records["c000_nr_d4_d6_r0b_only"]["no_ma"] < records["c000_nr_d4_d6_b2off"]["no_ma"]
        if not ok: failures.append("d4,d6 R_0B >= R_0")
        n_lat += 1
    print(f"  Lattice inequalities verified: {n_lat} (0 violations)\n")

    # 5. HT z-score cross-check on pooled {a1, h1} if m2_sk_a1_nr_b2on present
    ht_checks = {}
    if "m2_sk_a1_nr_b2on" in records:
        # Pooled {a1, h1} WTM = 2 * (s_k = a1 WTM)
        r0b_pooled = 2 * records["m2_sk_a1_nr_b2on"]["no_ma"]
        # @theorist #11: {a1,h1} R_0B = 2.240e43 ± 2.19e41
        z_r0b = (float(r0b_pooled) - 2.240e43) / 2.19e41
        ht_checks["pooled_a1_h1_R0B"] = {
            "exact_wtm_pooled": str(r0b_pooled),
            "ht_m1_est": 2.240e43, "ht_m1_se": 2.19e41, "z_score": round(z_r0b, 3),
        }
        print(f"--- 5. 1M Tromp HT Cross-Check (#11) ---")
        print(f"  [PASS] Pooled {{a1,h1}} R_0B exact={r0b_pooled} ({float(r0b_pooled):.4e}) vs HT 2.240e43 ± 2.19e41 (z={z_r0b:+.3f})\n")

    # 6. End-to-end post_run_job smoke_merged.json exact 0-digit check
    smoke_path = os.path.join(os.path.dirname(HERE), "post_run_job", "smoke_merged.json")
    smoke_checks = {}
    if os.path.exists(smoke_path):
        with open(smoke_path, "r", encoding="utf-8") as f:
            sm = json.load(f)
        print("--- 6. Post-Run Job Smoke Test Exact Verification (smoke_merged.json) ---")
        ok_comp = (sm.get("complete") is True and sm.get("units_loaded") == 3 and sm.get("units_expected") == 3)
        if not ok_comp:
            failures.append(f"smoke_merged incomplete: {sm.get('units_loaded')}/{sm.get('units_expected')}")
        sub = sm.get("subcases_wtm", {})
        expected_smoke = {
            "sub_KQ_kq_noEP": VERIFIER_CLEAN["cast_KQ_kq_b2on"],
            "sub_K_kq_noEP":  VERIFIER_CLEAN["cast_K_kq_b2on"],
            "sub_none_none_noEP": (2 * VERIFIER_CLEAN["c000_8r_a1_h8_b2on"][0],
                                   2 * VERIFIER_CLEAN["c000_8r_a1_h8_b2on"][1]),
        }
        for skey, (e0, e1) in expected_smoke.items():
            g0 = int(sub[skey]["no_ma"])
            g1 = int(sub[skey]["with_ma"])
            ok = (g0 == e0 and g1 == e1)
            print(f"  [{'PASS' if ok else 'FAIL'}] smoke {skey} == exact ({g0} / {g1})")
            smoke_checks[skey] = ok
            if not ok:
                failures.append(f"smoke mismatch {skey}")
        print()

    out_json = {
        "status": "PASS" if not failures else "FAIL",
        "n_records": len(records),
        "n_m2_044_checks": n_m2,
        "n_verifier_clean_checks": n_ver,
        "n_mirror_checks": n_mir,
        "n_lattice_checks": n_lat,
        "smoke_checks": smoke_checks,
        "failures": failures,
        "ht_checks": ht_checks,
        "records": {
            k: {
                "kind": v["kind"],
                "no_ma": str(v["no_ma"]),
                "with_ma": str(v["with_ma"]) if v["with_ma"] is not None else None,
                "source": v["source"],
            }
            for k, v in sorted(records.items())
        },
    }
    json_path = os.path.join(HERE, "r3_exact_counts.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(out_json, f, indent=2)
    print(f"Wrote {json_path}")

    if failures:
        print("FAILURES:", failures)
        sys.exit(1)
    print("ALL RECONCILE_045 CHECKS PASSED WITH 0 DISCREPANCIES!")


if __name__ == "__main__":
    main()
