"""End-to-end test suite and fault-injection battery for estimate_settled.py.

Tests:
  1. Exact C23 reproduction on unmodified D:\\tools\\runs\\pilot1e7 (23 legal + 1 verified illegal -> 0 unknown):
     - Verifies EVERY printed digit matches CLAIMS C23 / experiments/022-pilot-unknowns/reestimate_pilot_output.txt:
       L = 4.823004e+44, SE = 6.3016e+41 (p1=6.275e+41, p2=5.803e+40), CI95 = [4.810653e+44, 4.835355e+44],
       Tromp convention L = 4.822992e+44, iv = [4.810641e+44, 4.835342e+44].
     - Verifies automatic-only baseline matches C21:
       low = 4.784024e+44 (SE 1.0316e+42), high = 4.823586e+44 (SE 6.2749e+41), iv = [4.763805e+44, 4.835884e+44].
     - Tests --require-complete and --require-verified-legal flags.
  2. Exact C23 automatic-only (2,850 legal, 0 illegal, 1 unknown) via partial manifest:
     - Verifies iv = [4.810653e+44, 4.835884e+44], width = 0.5231%.
  3. Proof format coverage: UCI and PGN replay of a newly settled legal proof game.
  4. Fault-injection tests (ALL MUST BE REFUSED with non-zero exit / SettlementError):
     - Unverified illegal entry (verified=false, verified missing, missing verifier, self-verification, bad verdict,
       missing certificate_path, certificate inside raw run dir, SHA-256 mismatch, missing verifier_report_path).
     - Mocked null-move proofs: '--', 'Z0', '0000', '@@@@' in SAN, '0000' in UCI, '--' in PGN.
     - Wrong target FEN proof (valid legal game reaching a different position).
     - Custom [FEN] PGN cheat (PGN starting from target FEN instead of S_0).
     - Unknown FEN not in selected.tsv; already-automatic-legal FEN override; duplicate FEN.
     - Run metadata mismatch (wrong seed / wrong pi); output path inside raw run dir refused.
  5. Strict read-only check on D:\\tools\\runs\\pilot1e7 (exact file count & mtime snapshot unchanged).
"""
from __future__ import annotations

import copy
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import chess
import chess.pgn

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
SCRIPT = HERE / "estimate_settled.py"
PILOT_DIR = Path(r"D:\tools\runs\pilot1e7")
FULL_MANIFEST = HERE / "pilot1e7_settled_unknowns.json"
PARTIAL_MANIFEST = HERE / "pilot1e7_settled_23legal_1unk.json"
PY = sys.executable

sys.path.insert(0, str(HERE))
import estimate_settled as es  # noqa: E402


def snapshot_dir_state(root: Path) -> list[tuple[str, int, int]]:
    """Snapshot all directories and files touched by estimate_settled.py (fast, < 0.1s)."""
    items: list[tuple[str, int, int]] = []
    for sub in (root, root / "s1", root / "s2", root / "results"):
        st = sub.stat()
        items.append((str(sub.relative_to(root)) + "/", st.st_size, st.st_mtime_ns))
        for p in sorted(sub.iterdir()):
            pst = p.stat()
            items.append((str(p.relative_to(root)), pst.st_size, pst.st_mtime_ns))
    return items


def expect_failure(label: str, fn, must_contain: str) -> None:
    try:
        fn()
    except es.SettlementError as exc:
        msg = str(exc)
        assert must_contain.lower() in msg.lower(), (
            f"[{label}] raised SettlementError, but message {msg!r} did not contain {must_contain!r}"
        )
        print(f"  PASS fault-injection [{label}]: refused -> {msg}")
        return
    raise AssertionError(f"[{label}] EXPECTED SettlementError containing {must_contain!r}, but SUCCEEDED!")


def main() -> None:
    print("=== 1. Snapshot D:\\tools\\runs\\pilot1e7 before tests (read-only audit) ===")
    before_snap = snapshot_dir_state(PILOT_DIR)
    print(f"  pilot1e7 entries snapshotted: {len(before_snap)}")

    print("\n=== 2. End-to-end CLI run on pilot1e7 with full C23 settled manifest ===")
    out_txt = HERE / "test_pilot1e7_settled_output.txt"
    out_json = HERE / "test_pilot1e7_settled_output.json"
    proc = subprocess.run(
        [
            PY, "-I", str(SCRIPT),
            "--outdir", str(PILOT_DIR),
            "--settled", str(FULL_MANIFEST),
            "--out-txt", str(out_txt),
            "--out-json", str(out_json),
            "--require-complete",
            "--require-verified-legal",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        print("STDERR:", proc.stderr)
        raise AssertionError(f"CLI exited with rc={proc.returncode}")
    data = json.loads(out_json.read_text(encoding="utf-8"))

    # Verify automatic baseline reproduces C21 to every printed digit
    a_cpr = data["automatic"]["estimate_m_cpr_plus_B_omit"]
    a_full = data["automatic"]["estimate_tromp_convention_m_full_plus_B"]
    assert data["automatic"]["stage2_outcomes"] == {"legal": 2827, "illegal": 0, "unknown": 24}
    assert f"{a_cpr['low']['L']:.6e}" == "4.784024e+44", a_cpr["low"]["L"]
    assert f"{a_cpr['low']['SE']:.4e}" == "1.0316e+42", a_cpr["low"]["SE"]
    assert f"{a_cpr['high']['L']:.6e}" == "4.823586e+44", a_cpr["high"]["L"]
    assert f"{a_cpr['high']['SE']:.4e}" == "6.2749e+41", a_cpr["high"]["SE"]
    assert [f"{x:.6e}" for x in a_cpr["interval95"]] == ["4.763805e+44", "4.835884e+44"]
    assert [f"{x:.6e}" for x in a_full["interval95"]] == ["4.763792e+44", "4.835872e+44"]
    print("  PASS automatic baseline matches C21 digit-for-digit: [4.763805e+44, 4.835884e+44]")

    # Verify settled primary estimate reproduces C23 to every printed digit
    s_cpr = data["settled"]["estimate_m_cpr_plus_B_omit"]
    s_full = data["settled"]["estimate_tromp_convention_m_full_plus_B"]
    assert data["settled"]["stage2_outcomes"] == {"legal": 2850, "illegal": 1, "unknown": 0}
    assert f"{s_cpr['low']['L']:.6e}" == "4.823004e+44", s_cpr["low"]["L"]
    assert f"{s_cpr['high']['L']:.6e}" == "4.823004e+44", s_cpr["high"]["L"]
    assert f"{s_cpr['low']['SE']:.4e}" == "6.3016e+41", s_cpr["low"]["SE"]
    assert f"{s_cpr['low']['SE_phase1']:.3e}" == "6.275e+41", s_cpr["low"]["SE_phase1"]
    assert f"{s_cpr['low']['SE_phase2']:.3e}" == "5.803e+40", s_cpr["low"]["SE_phase2"]
    assert [f"{x:.6e}" for x in s_cpr["low"]["CI95"]] == ["4.810653e+44", "4.835355e+44"]
    assert [f"{x:.6e}" for x in s_cpr["interval95"]] == ["4.810653e+44", "4.835355e+44"]
    assert f"{s_cpr['full_width_pct']:.4f}" == "0.5122"
    assert f"{s_cpr['half_width_pct']:.4f}" == "0.2561"
    assert f"{s_full['low']['L']:.6e}" == "4.822992e+44"
    assert [f"{x:.6e}" for x in s_full["interval95"]] == ["4.810641e+44", "4.835342e+44"]
    # Exact rationals vs V-K1 REPORT.md:84
    assert s_cpr["exact_rationals"]["A1"] == "66327641/120"
    assert s_cpr["exact_rationals"]["A2"] == "7885162333/14400"
    assert s_full["exact_rationals"]["A1"] == "22109087/40"
    assert s_full["exact_rationals"]["A2"] == "7885095533/14400"
    assert s_cpr["exact_rationals"]["I1"] == "1/3"
    assert s_cpr["exact_rationals"]["I2"] == "1/9"
    print("  PASS settled primary matches C23 digit-for-digit: L=4.823004e+44, SE=6.3016e+41, CI=[4.810653e+44, 4.835355e+44]")
    print("  PASS exact rational sums A1, A2, I1, I2 match V-K1 REPORT.md identically")

    print("\n=== 3. Partial settlement check (23 legal + #13 kept unknown -> C23 auto-only) ===")
    part = es.reconcile(PILOT_DIR, PARTIAL_MANIFEST, repo_root=REPO)
    p_cpr = part["settled"]["estimate_m_cpr_plus_B_omit"]
    p_full = part["settled"]["estimate_tromp_convention_m_full_plus_B"]
    assert part["settled"]["stage2_outcomes"] == {"legal": 2850, "illegal": 0, "unknown": 1}
    assert f"{p_cpr['low']['L']:.6e}" == "4.823004e+44"
    assert f"{p_cpr['high']['L']:.6e}" == "4.823586e+44"
    assert [f"{x:.6e}" for x in p_cpr["interval95"]] == ["4.810653e+44", "4.835884e+44"]
    assert f"{p_cpr['full_width_pct']:.4f}" == "0.5231"
    assert [f"{x:.6e}" for x in p_full["interval95"]] == ["4.810641e+44", "4.835872e+44"]
    print("  PASS partial settlement matches C23 auto-only digit-for-digit: [4.810653e+44, 4.835884e+44]")

    print("\n=== 4. Proof format coverage (UCI & PGN replay) ===")
    base_manifest = json.loads(FULL_MANIFEST.read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        # Convert entry 0 (legal) to UCI and entry 1 (legal) to PGN
        m_fmt = copy.deepcopy(base_manifest)
        e0 = m_fmt["entries"][0]
        assert e0["verdict"] == "legal"
        uci_moves = es.replay_san_proof(e0["fen"], e0["proof_san"])
        e0["proof_uci"] = " ".join(uci_moves)
        del e0["proof_san"]

        e1 = m_fmt["entries"][1]
        assert e1["verdict"] == "legal"
        b = chess.Board()
        g = chess.pgn.Game()
        node = g
        for san in e1["proof_san"].split():
            mv = b.parse_san(san)
            b.push(mv)
            node = node.add_variation(mv)
        e1["proof_pgn"] = str(g)
        del e1["proof_san"]

        fmt_path = td_path / "fmt_manifest.json"
        fmt_path.write_text(json.dumps(m_fmt), encoding="utf-8")
        res_fmt = es.reconcile(PILOT_DIR, fmt_path, repo_root=REPO, require_complete=True)
        assert f"{res_fmt['settled']['estimate_m_cpr_plus_B_omit']['low']['L']:.6e}" == "4.823004e+44"
        print("  PASS UCI and PGN proof-game replay produce identical C23 estimate")

        print("\n=== 5. Fault-injection battery (all MUST be refused) ===")
        cached_run = es.load_run_readonly(PILOT_DIR, replay_all=False)
        def run_with_mutated(mut_fn):
            m = copy.deepcopy(base_manifest)
            mut_fn(m)
            mp = td_path / "mut.json"
            mp.write_text(json.dumps(m), encoding="utf-8")
            es.validate_and_apply_settled(cached_run, mp, PILOT_DIR.resolve(), REPO, require_verified_legal=False)

        pos13_idx = next(i for i, e in enumerate(base_manifest["entries"]) if e["verdict"] == "illegal")
        legal0_idx = next(i for i, e in enumerate(base_manifest["entries"]) if e["verdict"] == "legal")

        # 5a. Unverified illegal entries
        expect_failure("illegal verified=false", lambda: run_with_mutated(lambda m: m["entries"][pos13_idx].__setitem__("verified", False)), "unverified illegal")
        expect_failure("illegal missing verified", lambda: run_with_mutated(lambda m: m["entries"][pos13_idx].pop("verified")), "unverified illegal")
        expect_failure("illegal missing verifier", lambda: run_with_mutated(lambda m: m["entries"][pos13_idx].__setitem__("verifier", "")), "missing non-empty 'verifier'")
        expect_failure("illegal self-verified", lambda: run_with_mutated(lambda m: m["entries"][pos13_idx].__setitem__("verifier", "session-5-lead")), "self-verification forbidden")
        expect_failure("illegal bad verifier_verdict", lambda: run_with_mutated(lambda m: m["entries"][pos13_idx].__setitem__("verifier_verdict", "UNKNOWN")), "verifier_verdict")
        expect_failure("illegal missing certificate file", lambda: run_with_mutated(lambda m: m["entries"][pos13_idx].__setitem__("certificate_path", "experiments/022-pilot-unknowns/DOES_NOT_EXIST.md")), "does not exist")
        expect_failure("illegal certificate sha256 mismatch", lambda: run_with_mutated(lambda m: m["entries"][pos13_idx].__setitem__("certificate_sha256", "0" * 64)), "sha-256 mismatch")
        expect_failure("illegal certificate inside raw run dir", lambda: run_with_mutated(lambda m: m["entries"][pos13_idx].__setitem__("certificate_path", str(PILOT_DIR / "results" / "s2_results.txt"))), "raw run directory")
        expect_failure("illegal missing verifier_report_path", lambda: run_with_mutated(lambda m: m["entries"][pos13_idx].__setitem__("verifier_report_path", "experiments/nonexistent_report.md")), "does not exist")

        ws_md_cert = td_path / "ws_cert.md"
        ws_md_cert.write_text("   \n\t  \n", encoding="utf-8")
        expect_failure(
            "illegal whitespace-only .md cert",
            lambda: run_with_mutated(lambda m: (m["entries"][pos13_idx].__setitem__("certificate_path", str(ws_md_cert)), m["entries"][pos13_idx].pop("certificate_sha256", None))),
            "whitespace-only",
        )
        ws_vrp = td_path / "ws_report.md"
        ws_vrp.write_text(" \r\n ", encoding="utf-8")
        expect_failure(
            "illegal whitespace-only verifier_report_path",
            lambda: run_with_mutated(lambda m: (m["entries"][pos13_idx].__setitem__("verifier_report_path", str(ws_vrp)), m["entries"][pos13_idx].pop("verifier_report_sha256", None))),
            "whitespace-only",
        )

        # 5b. Null-move proofs in SAN, UCI, and PGN
        for tok in ("--", "Z0", "0000", "@@@@"):
            expect_failure(
                f"SAN null move {tok}",
                lambda t=tok: run_with_mutated(lambda m: m["entries"][legal0_idx].__setitem__("proof_san", f"e4 {t} e5")),
                "null move",
            )
        expect_failure(
            "UCI null move 0000",
            lambda: run_with_mutated(lambda m: (m["entries"][legal0_idx].pop("proof_san"), m["entries"][legal0_idx].__setitem__("proof_uci", "e2e4 0000"))),
            "null move",
        )
        expect_failure(
            "PGN null move --",
            lambda: run_with_mutated(lambda m: (m["entries"][legal0_idx].pop("proof_san"), m["entries"][legal0_idx].__setitem__("proof_pgn", "1. e4 -- 2. d4 *"))),
            "null move",
        )

        # 5c. Wrong target FEN & custom [FEN] PGN cheat
        expect_failure(
            "wrong target FEN (valid legal game to another position)",
            lambda: run_with_mutated(lambda m: m["entries"][legal0_idx].__setitem__("proof_san", "e4 e5 Nf3 Nc6")),
            "target FEN mismatch",
        )
        target_f4 = base_manifest["entries"][legal0_idx]["fen"]
        cheat_pgn = f'[Event "Cheat"]\n[SetUp "1"]\n[FEN "{target_f4} 0 1"]\n\n*\n'
        expect_failure(
            "PGN custom [FEN]/[SetUp] cheat",
            lambda: run_with_mutated(lambda m: (m["entries"][legal0_idx].pop("proof_san"), m["entries"][legal0_idx].__setitem__("proof_pgn", cheat_pgn))),
            "standard initial position",
        )

        # 5d. Scope / metadata / structural errors
        expect_failure(
            "FEN not in Stage-2 unknowns",
            lambda: run_with_mutated(lambda m: m["entries"][legal0_idx].__setitem__("fen", "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq -")),
            "NOT among automatic Stage-2 unknowns",
        )
        expect_failure(
            "duplicate FEN in manifest",
            lambda: run_with_mutated(lambda m: m["entries"].append(copy.deepcopy(m["entries"][legal0_idx]))),
            "duplicate FEN",
        )
        expect_failure(
            "wrong run_seed in manifest",
            lambda: run_with_mutated(lambda m: m.__setitem__("run_seed", 99999999)),
            "mismatches run config",
        )
        expect_failure(
            "override already-legal Stage-2 position",
            lambda: run_with_mutated(lambda m: m["entries"].append({
                "fen": " ".join(Path(PILOT_DIR / "results" / "replay.tsv").read_text(encoding="utf-8").splitlines()[0].split("\t")[0].split()[:4]),
                "verdict": "unknown",
            })),
            "already automatically legal",
        )

        # 5e. JSON certificate validation (live cert039-v1 + synthetic ILLEGAL accepted; UNKNOWN/wrong-FEN/{}/[]/missing-FEN refused)
        pos13_fen = base_manifest["entries"][pos13_idx]["fen"]
        real_cert039 = REPO / "experiments/039-hard-pos-certifier/certificates_18.json"
        if real_cert039.is_file():
            m_c39 = copy.deepcopy(base_manifest)
            m_c39["entries"][pos13_idx]["certificate_path"] = "experiments/039-hard-pos-certifier/certificates_18.json"
            m_c39["entries"][pos13_idx].pop("certificate_sha256", None)
            c39_path = td_path / "m_c39.json"
            c39_path.write_text(json.dumps(m_c39), encoding="utf-8")
            res_c39 = es.reconcile(PILOT_DIR, c39_path, repo_root=REPO, require_complete=True)
            assert f"{res_c39['settled']['estimate_m_cpr_plus_B_omit']['low']['L']:.6e}" == "4.823004e+44"
            print("  PASS live cert039-v1 JSON certificate (experiments/039-hard-pos-certifier/certificates_18.json) accepted for #13")

        good_json_cert = td_path / "cert_ok.json"
        good_json_cert.write_text(json.dumps({"fen": pos13_fen, "verdict": "ILLEGAL", "reason": "temporal cycle"}), encoding="utf-8")
        m_jok = copy.deepcopy(base_manifest)
        m_jok["entries"][pos13_idx]["certificate_path"] = str(good_json_cert)
        m_jok["entries"][pos13_idx].pop("certificate_sha256", None)
        jok_path = td_path / "m_jok.json"
        jok_path.write_text(json.dumps(m_jok), encoding="utf-8")
        res_jok = es.reconcile(PILOT_DIR, jok_path, repo_root=REPO, require_complete=True)
        assert f"{res_jok['settled']['estimate_m_cpr_plus_B_omit']['low']['L']:.6e}" == "4.823004e+44"
        print("  PASS JSON certificate (verdict=ILLEGAL, matching FEN) accepted and verified")

        bad_json_unk = td_path / "cert_unk.json"
        bad_json_unk.write_text(json.dumps({"fen": pos13_fen, "verdict": "UNKNOWN"}), encoding="utf-8")
        expect_failure(
            "JSON certificate with verdict=UNKNOWN",
            lambda: run_with_mutated(lambda m: (m["entries"][pos13_idx].__setitem__("certificate_path", str(bad_json_unk)), m["entries"][pos13_idx].pop("certificate_sha256", None))),
            "expected 'ILLEGAL'",
        )

        bad_json_fen = td_path / "cert_wrongfen.json"
        bad_json_fen.write_text(json.dumps({"fen": "8/8/8/8/8/8/8/K6k w - -", "verdict": "ILLEGAL"}), encoding="utf-8")
        expect_failure(
            "JSON certificate with wrong FEN",
            lambda: run_with_mutated(lambda m: (m["entries"][pos13_idx].__setitem__("certificate_path", str(bad_json_fen)), m["entries"][pos13_idx].pop("certificate_sha256", None))),
            "FEN mismatch",
        )

        bad_json_empty_obj = td_path / "cert_empty_obj.json"
        bad_json_empty_obj.write_text("{}", encoding="utf-8")
        expect_failure(
            "JSON certificate empty object {}",
            lambda: run_with_mutated(lambda m: (m["entries"][pos13_idx].__setitem__("certificate_path", str(bad_json_empty_obj)), m["entries"][pos13_idx].pop("certificate_sha256", None))),
            "Unrecognized JSON certificate schema",
        )

        bad_json_empty_list = td_path / "cert_empty_list.json"
        bad_json_empty_list.write_text("[]", encoding="utf-8")
        expect_failure(
            "JSON certificate empty list []",
            lambda: run_with_mutated(lambda m: (m["entries"][pos13_idx].__setitem__("certificate_path", str(bad_json_empty_list)), m["entries"][pos13_idx].pop("certificate_sha256", None))),
            "contains no ILLEGAL entry",
        )

        bad_json_nofen = td_path / "cert_nofen.json"
        bad_json_nofen.write_text(json.dumps({"verdict": "ILLEGAL"}), encoding="utf-8")
        expect_failure(
            "JSON certificate missing FEN",
            lambda: run_with_mutated(lambda m: (m["entries"][pos13_idx].__setitem__("certificate_path", str(bad_json_nofen)), m["entries"][pos13_idx].pop("certificate_sha256", None))),
            "missing target FEN",
        )

        expect_failure(
            "self-referential manifest as certificate_path",
            lambda: run_with_mutated(lambda m: (m["entries"][pos13_idx].__setitem__("certificate_path", str(td_path / "mut.json")), m["entries"][pos13_idx].pop("certificate_sha256", None))),
            "cannot be the manifest itself",
        )

        expect_failure(
            "certificate_path == verifier_report_path",
            lambda: run_with_mutated(lambda m: (m["entries"][pos13_idx].__setitem__("verifier_report_path", m["entries"][pos13_idx]["certificate_path"]), m["entries"][pos13_idx].pop("verifier_report_sha256", None))),
            "same file as certificate_path",
        )

        # 5f. C25 untrusted Stage-2 illegal & --replay-all null-move rejection on a synthetic mini-run
        mini = td_path / "mini_run"
        (mini / "s1").mkdir(parents=True)
        (mini / "s2").mkdir(parents=True)
        (mini / "results").mkdir(parents=True)
        (mini / "config.json").write_text(json.dumps({
            "name": "mini-c25-test", "seed": 1, "n_chunks": 1, "draws_per_chunk": 1000, "s2_seed": 1, "s2_pi": 0.5
        }), encoding="utf-8")
        (mini / "s1" / "c000000.done.json").write_text(json.dumps({
            "chunk": 0, "draws": 1000, "survivors": 100, "candidates": 60,
            "m_cpr_hist": {"1": 60}, "m_full_hist": {"1": 60}
        }), encoding="utf-8")
        f_leg = "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq -"
        f_ill_fake = "rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq -"
        f_null_fake = "rnbqkbnr/pppp1ppp/8/4p3/8/8/PPPPPPPP/RNBQKBNR w KQkq -"
        (mini / "s2" / "selected.tsv").write_text(
            f"0\t1\t1\t1\t{f_leg} 0 1 unknown:\n"
            f"0\t2\t1\t1\t{f_ill_fake} 0 1 unknown:\n"
            f"0\t3\t1\t1\t{f_null_fake} 0 1 unknown:\n",
            encoding="utf-8",
        )
        (mini / "results" / "s2_results.txt").write_text(
            f"{f_leg} 0 1 legal: proof: e4\n"
            f"{f_ill_fake} 0 1 illegal: No proof kernel forced: wxLB\n"
            f"{f_null_fake} 0 1 legal: proof: -- e5\n",
            encoding="utf-8",
        )
        (mini / "results" / "replay.tsv").write_text(
            f"{f_leg}\tOK\t1 plies\n{f_null_fake}\tOK\t2 plies\n",
            encoding="utf-8",
        )
        mini_res = es.reconcile(mini, settled_path=None, replay_all=True)
        assert mini_res["run"]["raw_s2_illegal_count"] == 1
        assert len(mini_res["run"]["replay_failures"]) == 1
        assert mini_res["automatic"]["stage2_outcomes"] == {"legal": 1, "illegal": 0, "unknown": 2}
        print("  PASS synthetic C25 + --replay-all test: untrusted Stage-2 illegal ignored & null-move proof in s2_results.txt downgraded to unknown")

        # 5g. End-to-end CLI fault-injection checks (non-zero exit codes) + refuse write inside raw outdir
        for cli_label, mut_fn, exp_err in [
            ("CLI unverified illegal", lambda m: m["entries"][pos13_idx].__setitem__("verified", False), "unverified illegal"),
            ("CLI SAN null move --", lambda m: m["entries"][legal0_idx].__setitem__("proof_san", "e4 -- e5"), "null move"),
            ("CLI wrong target FEN", lambda m: m["entries"][legal0_idx].__setitem__("proof_san", "e4 e5 Nf3 Nc6"), "target fen mismatch"),
        ]:
            m_cli = copy.deepcopy(base_manifest)
            mut_fn(m_cli)
            cli_mp = td_path / "cli_mut.json"
            cli_mp.write_text(json.dumps(m_cli), encoding="utf-8")
            r_cli = subprocess.run(
                [PY, "-I", str(SCRIPT), "--outdir", str(PILOT_DIR), "--settled", str(cli_mp)],
                capture_output=True, text=True, check=False,
            )
            assert r_cli.returncode == 1 and exp_err in r_cli.stderr.lower(), (cli_label, r_cli.returncode, r_cli.stderr)
            print(f"  PASS fault-injection [{cli_label}]: CLI exited rc=1 -> {r_cli.stderr.strip()}")

        bad_out = subprocess.run(
            [PY, "-I", str(SCRIPT), "--outdir", str(PILOT_DIR), "--out-txt", str(PILOT_DIR / "should_not_exist.txt")],
            capture_output=True,
            text=True,
            check=False,
        )
        assert bad_out.returncode == 2 and "must NOT write inside raw run directory" in bad_out.stderr
        print(f"  PASS fault-injection [write inside raw outdir]: refused rc=2 -> {bad_out.stderr.strip()}")

    print("\n=== 6. Post-test read-only verification of D:\\tools\\runs\\pilot1e7 ===")
    after_snap = snapshot_dir_state(PILOT_DIR)
    assert before_snap == after_snap, "RAW RUN DIRECTORY WAS MODIFIED!"
    print(f"  PASS pilot1e7 100% untouched ({len(after_snap)} entries, identical sizes and mtimes).")
    print("\nALL TESTS PASSED.")


if __name__ == "__main__":
    main()
