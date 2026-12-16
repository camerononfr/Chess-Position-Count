"""Deterministically build the settled_unknowns.json manifest for D:\\tools\\runs\\pilot1e7
from saved Session-4/5 artifacts:
  - experiments/017-pilot-1e7/results/estimate.json (24 unknown metadata rows)
  - experiments/022-pilot-unknowns/pass1_summary.txt (23 verified proof games)
  - experiments/022-pilot-unknowns/pos13_illegality_proof.md (proven illegal #13)
  - experiments/007-spotchecks/K-session5-unknowns/REPORT.md (independent verifier V-K1)

Outputs:
  - pilot1e7_settled_unknowns.json (all 24 settled: 23 legal, 1 verified illegal)
  - pilot1e7_settled_23legal_1unk.json (partial: 23 legal, #13 kept unknown -> C23 auto-only check)
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fen4(line: str) -> str:
    return " ".join(line.split()[:4])


def main() -> None:
    est017 = json.loads((REPO / "experiments/017-pilot-1e7/results/estimate.json").read_text(encoding="utf-8"))
    unknowns_by_fen = {u["fen"]: u for u in est017["unknowns"]}
    assert len(unknowns_by_fen) == 24

    # Map m_full from D:\tools\runs\pilot1e7\s2\selected.tsv (read-only)
    m_full_by_fen: dict[str, int] = {}
    sel_path = Path(r"D:\tools\runs\pilot1e7\s2\selected.tsv")
    for raw in sel_path.read_text(encoding="utf-8").splitlines():
        if not raw.strip():
            continue
        c_s, idx_s, mf_s, mc_s, line = raw.split("\t", 4)
        f4 = fen4(line)
        if f4 in unknowns_by_fen:
            m_full_by_fen[f4] = int(mf_s)
            assert int(mc_s) == unknowns_by_fen[f4]["m_cpr"]
            assert int(c_s) == unknowns_by_fen[f4]["chunk"]
            assert int(idx_s) == unknowns_by_fen[f4]["draw"]

    pass1_path = REPO / "experiments/022-pilot-unknowns/pass1_summary.txt"
    pos13_proof_rel = "experiments/022-pilot-unknowns/pos13_illegality_proof.md"
    vk1_report_rel = "experiments/007-spotchecks/K-session5-unknowns/REPORT.md"
    pos13_sha = sha256_file(REPO / pos13_proof_rel)
    vk1_sha = sha256_file(REPO / vk1_report_rel)

    legal_entries: dict[str, dict] = {}
    for line_no, raw in enumerate(pass1_path.read_text(encoding="utf-8").splitlines(), start=1):
        raw = raw.strip()
        if not raw:
            continue
        _, rhs = raw.split(" | ", 1)
        f4 = fen4(rhs)
        if " legal: " in rhs:
            pidx = rhs.find("proof:")
            proof_san = rhs[pidx + 6:].strip()
            u = unknowns_by_fen[f4]
            legal_entries[f4] = {
                "fen": f4,
                "chunk": u["chunk"],
                "draw": u["draw"],
                "m_cpr": u["m_cpr"],
                "m_full": m_full_by_fen[f4],
                "verdict": "legal",
                "method": "stage2-no-nfi-default",
                "proof_san": proof_san,
                "proof_source": f"experiments/022-pilot-unknowns/pass1_summary.txt#L{line_no}",
                "prover": "session-5-lead",
                "verified": True,
                "verifier": "V-K1",
                "verifier_verdict": "PASS",
                "verifier_report_path": vk1_report_rel,
                "verifier_report_sha256": vk1_sha,
            }

    assert len(legal_entries) == 23
    pos13_fen = "4R1b1/p1Npb2k/3Bqp2/Q2R1PP1/Pr2B1pn/N2NpQQb/K5Pq/8 w - -"
    u13 = unknowns_by_fen[pos13_fen]

    pos13_illegal = {
        "fen": pos13_fen,
        "chunk": u13["chunk"],
        "draw": u13["draw"],
        "m_cpr": u13["m_cpr"],
        "m_full": m_full_by_fen[pos13_fen],
        "verdict": "illegal",
        "method": "manual-proof+exact-enumeration",
        "certificate_path": pos13_proof_rel,
        "certificate_sha256": pos13_sha,
        "summary": "bh3 trapped behind unmoved Pg2 and pg4 forcing temporal cycle t_g4 < t_h2 < t_h3->h2 < t_B < t_g4 (0/42 pawn histories; V-K1 clean-room DFS 0/40,553).",
        "prover": "session-5-lead",
        "verified": True,
        "verifier": "V-K1",
        "verifier_verdict": "PROVEN ILLEGAL",
        "verifier_report_path": vk1_report_rel,
        "verifier_report_sha256": vk1_sha,
    }

    pos13_unknown = {
        "fen": pos13_fen,
        "chunk": u13["chunk"],
        "draw": u13["draw"],
        "m_cpr": u13["m_cpr"],
        "m_full": m_full_by_fen[pos13_fen],
        "verdict": "unknown",
        "method": "unsettled-auto-only",
        "summary": "Position #13 left unresolved to reproduce C23 automatic-only interval.",
    }

    # Preserve exact chunk/draw order of estimate.json unknowns
    ordered_fens = [u["fen"] for u in est017["unknowns"]]
    full_entries = [pos13_illegal if f == pos13_fen else legal_entries[f] for f in ordered_fens]
    partial_entries = [pos13_unknown if f == pos13_fen else legal_entries[f] for f in ordered_fens]

    base_meta = {
        "schema_version": "1.0",
        "run_name": "pilot-1e7 (session 4)",
        "run_seed": 20261204,
        "run_n_chunks": 100,
        "run_s2_seed": 1,
        "run_s2_pi": 0.005,
        "created_utc": "2026-12-07T00:00:00Z",
    }

    full_doc = {
        **base_meta,
        "notes": "Complete C23 settlement of all 24 pilot1e7 Stage-2 unknowns (23 legal proofs from experiments/022-pilot-unknowns/pass1_summary.txt + 1 verified illegality proof #13, verified PASS by V-K1).",
        "entries": full_entries,
    }
    partial_doc = {
        **base_meta,
        "notes": "Partial C23 settlement (23 NFI-artifact legal proofs applied, #13 kept unknown) to verify exact reproduction of C23 automatic-only interval.",
        "entries": partial_entries,
    }

    (HERE / "pilot1e7_settled_unknowns.json").write_text(json.dumps(full_doc, indent=2) + "\n", encoding="utf-8", newline="\n")
    (HERE / "pilot1e7_settled_23legal_1unk.json").write_text(json.dumps(partial_doc, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"Wrote pilot1e7_settled_unknowns.json ({len(full_entries)} entries) and pilot1e7_settled_23legal_1unk.json ({len(partial_entries)} entries).")


if __name__ == "__main__":
    main()
