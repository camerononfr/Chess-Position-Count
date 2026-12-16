"""V-S (verifier-cert): Independent extraction of target illegal & known-legal corpora from primary sources.

Extracts directly from primary files (NEVER from @certifier's files and NEVER touching big9e8):
  1. Target 18 illegal FENs: Pos #13 + 17 FENs from external/texel/doc/17_illegal.txt
  2. Pilot 1e7 2,850 legals: D:/tools/runs/pilot1e7/results/s2_results.txt (2,827) + 022/pass1_no_nfi (23)
  3. 10k pilot legals: 009/texel_final_out.txt (569) + 010/unknowns (4) = 573
  4. Delta-U legals: 004/delta_10k_texel_out.txt (89)
  5. Tromp proven-legal corpus: external/ChessPositionRanking/Texel.out.{94903,95544} (112,754) -> scratch dir
"""
import json
import random
from pathlib import Path

ROOT = Path(r"C:\Users\eljay\Music\Chess Positions")
OUT_DIR = Path(__file__).resolve().parent
SCRATCH = Path(r"D:\tools\tmp\vs_cert")
SCRATCH.mkdir(parents=True, exist_ok=True)


def extract_legal_fens(path: Path) -> list[str]:
    fens = []
    with path.open("r", encoding="utf-8", errors="replace") as f:
        for line in f:
            if " legal: " in line:
                parts = line.split()
                if len(parts) >= 4 and parts[1] in ("w", "b") and parts[0].count("/") == 7:
                    fens.append(" ".join(parts[:4]))
    return fens


def main():
    # 1. Target 18 illegals
    pos13 = "4R1b1/p1Npb2k/3Bqp2/Q2R1PP1/Pr2B1pn/N2NpQQb/K5Pq/8 w - -"
    p17 = ROOT / "external" / "texel" / "doc" / "17_illegal.txt"
    fens17 = []
    for line in p17.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        assert " illegal: " in line
        fens17.append(" ".join(line.split()[:4]))
    assert len(fens17) == 17, f"Expected 17 lines in 17_illegal.txt, got {len(fens17)}"
    target18 = [pos13] + fens17
    (OUT_DIR / "target_18_illegal.fen").write_text("\n".join(target18) + "\n", encoding="utf-8")

    # 2. Pilot 1e7 2,850 legals
    p_s2 = Path(r"D:\tools\runs\pilot1e7\results\s2_results.txt")
    leg_s2 = extract_legal_fens(p_s2)
    assert len(leg_s2) == 2827, f"Expected 2827 in pilot1e7 s2_results, got {len(leg_s2)}"

    p_022 = ROOT / "experiments" / "022-pilot-unknowns" / "pass1_no_nfi"
    leg_23_set = []
    seen23 = set()
    for of in sorted(p_022.rglob("*")):
        if of.is_file():
            for fen4 in extract_legal_fens(of):
                if fen4 not in seen23:
                    seen23.add(fen4)
                    leg_23_set.append(fen4)
    assert len(leg_23_set) == 23, f"Expected 23 settled legals in 022/pass1_no_nfi, got {len(leg_23_set)}"
    pilot_2850 = list(dict.fromkeys(leg_s2 + leg_23_set))
    assert len(pilot_2850) == 2850, f"Expected 2850 unique pilot1e7 legals, got {len(pilot_2850)}"
    (SCRATCH / "corpus_pilot1e7_2850.fen").write_text("\n".join(pilot_2850) + "\n", encoding="utf-8")

    # 3. 10k pilot legals (569 + 4 = 573)
    leg_009 = extract_legal_fens(ROOT / "experiments" / "009-pilot-10k" / "texel_final_out.txt")
    assert len(leg_009) == 569, f"Expected 569 in 009, got {len(leg_009)}"
    leg_010 = []
    seen010 = set()
    for fname in ("round1_seed1_final.txt", "round2_seed5_final.txt"):
        for fen4 in extract_legal_fens(ROOT / "experiments" / "010-loose-ends" / "unknowns" / fname):
            if fen4 not in seen010:
                seen010.add(fen4)
                leg_010.append(fen4)
    assert len(leg_010) == 4, f"Expected 4 newly settled legals in 010, got {len(leg_010)}"
    pilot10k_573 = list(dict.fromkeys(leg_009 + leg_010))
    assert len(pilot10k_573) == 573, f"Expected 573 total 10k legals, got {len(pilot10k_573)}"
    (SCRATCH / "corpus_pilot10k_573.fen").write_text("\n".join(pilot10k_573) + "\n", encoding="utf-8")

    # 4. Delta-U 89 legals
    leg_004 = extract_legal_fens(ROOT / "experiments" / "004-tromp-ep-bug" / "delta_10k_texel_out.txt")
    assert len(leg_004) == 89, f"Expected 89 in 004, got {len(leg_004)}"
    (SCRATCH / "corpus_deltaU_89.fen").write_text("\n".join(leg_004) + "\n", encoding="utf-8")

    # 5. Tromp 112,754 legals
    t1 = extract_legal_fens(ROOT / "external" / "ChessPositionRanking" / "Texel.out.94903")
    t2 = extract_legal_fens(ROOT / "external" / "ChessPositionRanking" / "Texel.out.95544")
    assert len(t1) == 56011 and len(t2) == 56743, f"Unexpected Tromp counts: {len(t1)}, {len(t2)}"
    tromp_all = t1 + t2
    (SCRATCH / "corpus_tromp_112754.fen").write_text("\n".join(tromp_all) + "\n", encoding="utf-8")

    # Also build a 10,000 uniform random sample (seed 20261207) of Tromp legals in case full 112k is slow
    rng = random.Random(20261207)
    idx = sorted(rng.sample(range(len(tromp_all)), 10000))
    (SCRATCH / "corpus_tromp_sample10k.fen").write_text("\n".join(tromp_all[i] for i in idx) + "\n", encoding="utf-8")

    summary = {
        "target_18_illegal": len(target18),
        "pilot1e7_legals": len(pilot_2850),
        "pilot10k_legals": len(pilot10k_573),
        "pilot10k_010_added": len(leg_010),
        "deltaU_legals": len(leg_004),
        "tromp_94903_legals": len(t1),
        "tromp_95544_legals": len(t2),
        "tromp_total_legals": len(tromp_all),
        "tromp_sample10k": 10000,
    }
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
