"""
Phase 2 Final Milestone 5, Digit-by-Digit, Link, CPU-Cap, Zero-big9e8, and Git Hygiene Auditor.
Author: @verifier-math (experiments/045-two-king/verify_theory/audit_final_045.py)
"""

import json
import re
import subprocess
import sys
import urllib.parse
from pathlib import Path

REPO = Path(r"c:\Users\eljay\Music\Chess Positions")
EXP = REPO / "experiments" / "045-two-king"
EXP044 = REPO / "experiments" / "044-hybrid-bound" / "m2_exact"


def load_authoritative_big_ints():
    """Collect every verified >=30-digit integer from primary raw logs/JSONs."""
    pool = set()
    sources = [
        EXP / "counter" / "r3_exact_counts.json",
        EXP / "counter" / "reconcile_045_output.txt",
        EXP / "post_run_job" / "smoke_merged.json",
        EXP / "post_run_job" / "smoke_test_output.txt",
        EXP / "verify_exact" / "compare_045_exact_output.txt",
        EXP / "verify_exact" / "clean_ray_a1_b3_on.txt",
        EXP / "verify_exact" / "clean_ray_a7_h2_on.txt",
        EXP / "verify_exact" / "clean_m2_a1_b2off_8ray_output.txt",
        EXP044 / "m2_exact_counts.json",
        EXP044 / "out_d1_local.txt",
        EXP044 / "out_d1_local_modea.txt",
        EXP044 / "out_d1_r1_r2_case000.txt",
    ]
    for p in sources:
        txt = p.read_text(encoding="utf-8")
        for m in re.findall(r"\b\d{30,}\b", txt):
            pool.add(m)
    # Also add exact C34 diffs computed directly from r3_exact_counts.json
    r3 = json.loads((EXP / "counter" / "r3_exact_counts.json").read_text(encoding="utf-8"))["records"]
    pool.add(str(int(r3["cast_Q_kq_b2on"]["with_ma"]) - int(r3["cast_K_kq_b2on"]["with_ma"])))
    pool.add(str(int(r3["cast_KQ_k_b2on"]["with_ma"]) - int(r3["cast_KQ_q_b2on"]["with_ma"])))
    return pool


def extract_big_ints_from_md(md_text: str):
    """Extract all >=30-digit integers (handling commas and LaTeX {,} separators)."""
    cleaned = md_text.replace("{,}", "").replace(",", "")
    return re.findall(r"\b\d{30,}\b", cleaned)


def check_links(md_paths):
    broken = []
    checked = 0
    for md in md_paths:
        txt = md.read_text(encoding="utf-8")
        for m in re.finditer(r"\[[^\]]*\]\((file:///[^)#\s]+)(?:#[^)]*)?\)", txt):
            uri = m.group(1)
            path_str = urllib.parse.unquote(uri[len("file:///"):])
            target = Path(path_str)
            checked += 1
            if not target.exists():
                broken.append((str(md.relative_to(REPO)), uri, str(target)))
    return checked, broken


def audit_cpu_cap_logs():
    logs = [
        ("m1_theory", EXP / "m1_theory" / "cpu_cap_verification.log", None),
        ("verify_theory", EXP / "verify_theory" / "cpu_cap_verification.log", "B"),
        ("counter", EXP / "counter" / "cpu_cap_verification.log", "A"),
        ("verify_exact", EXP / "verify_exact" / "cpu_cap_verification.log", "B"),
    ]
    total_entries = 0
    per_log = {}
    violations = []
    line_re = re.compile(
        r"^\[[^\]]+\]\s+\[Slot ([AB])\]\s+\[([^\]]+)\]\s+rc=(-?\d+)\s+"
        r"PriorityClass=(\S+)\s+ProcessorAffinity=(\S+)\s+"
        r"prePriority=BelowNormal\(0x4000\)\s+preAffinity=([12])\s+PID=\d+\s+Name=\S+\s+elapsed=\S+$"
    )
    for name, path, expected_slot in logs:
        lines = [ln.lstrip("\ufeff").strip() for ln in path.read_text(encoding="utf-8-sig").splitlines() if ln.strip()]
        per_log[name] = len(lines)
        total_entries += len(lines)
        for idx, ln in enumerate(lines, 1):
            m = line_re.match(ln)
            if not m:
                violations.append(f"{name}:{idx} unparseable or missing prePriority/preAffinity: {ln}")
                continue
            slot, label, rc, prio, aff, pre_aff = m.groups()
            want_aff = "1" if slot == "A" else "2"
            if expected_slot and slot != expected_slot:
                violations.append(f"{name}:{idx} unexpected slot {slot} (expected {expected_slot})")
            if pre_aff != want_aff:
                violations.append(f"{name}:{idx} preAffinity={pre_aff} != {want_aff}")
            ok_prio = (prio == "BelowNormal" or prio.startswith("EXITED_FAST(pre=BelowNormal)"))
            ok_aff = (aff == want_aff or aff == f"EXITED_FAST(pre={want_aff})")
            if not ok_prio or not ok_aff:
                violations.append(f"{name}:{idx} bad live cap prio={prio} aff={aff} (want BelowNormal, {want_aff})")
    return total_entries, per_log, violations


def check_distinct_legal_fens():
    """Verify exact total rows vs deduplicated distinct 4-field FENs across all 10 legal corpora."""
    def load_texel(p, after_pipe=False):
        out = []
        with p.open("r", encoding="utf-8") as fh:
            for ln in fh:
                if " legal:" not in ln:
                    continue
                if after_pipe and "|" in ln:
                    ln = ln.split("|", 1)[1]
                toks = ln.split()
                if len(toks) >= 4:
                    out.append(" ".join(toks[:4]))
        return out

    def load_plain(p):
        out = []
        with p.open("r", encoding="utf-8") as fh:
            for ln in fh:
                if len(ln.strip()) > 10:
                    out.append(" ".join(ln.split()[:4]))
        return out

    def load_json(p):
        data = json.loads(p.read_text(encoding="utf-8"))
        return [" ".join(v["fen"].split()[:4]) for v in data.values()]

    rows = []
    rows.extend(load_texel(REPO / "external" / "ChessPositionRanking" / "Texel.out.94903"))
    rows.extend(load_texel(REPO / "external" / "ChessPositionRanking" / "Texel.out.95544"))
    rows.extend(load_plain(REPO / "external" / "ChessPositionRanking" / "sortedRnd100kLegalFENs"))
    rows.extend(load_texel(Path(r"D:\tools\runs\pilot1e7\results\s2_results.txt")))
    rows.extend(load_texel(REPO / "experiments" / "022-pilot-unknowns" / "pass1_summary.txt", after_pipe=True))
    rows.extend(load_texel(REPO / "experiments" / "009-pilot-10k" / "texel_final_out.txt"))
    rows.extend(load_texel(REPO / "experiments" / "010-loose-ends" / "unknowns" / "round1_seed1_final.txt"))
    rows.extend(load_texel(REPO / "experiments" / "010-loose-ends" / "unknowns" / "round2_seed5_final.txt"))
    rows.extend(load_texel(REPO / "experiments" / "004-tromp-ep-bug" / "delta_10k_texel_out.txt"))
    rows.extend(load_texel(REPO / "experiments" / "002-pilot-pipeline" / "texel_79_out.txt"))
    rows.extend(load_json(REPO / "experiments" / "003-hypotheses-verification" / "proof_games.json"))
    return len(rows), len(set(rows))


def check_zero_big9e8_in_code():
    hits = []
    for p in EXP.rglob("*"):
        if not p.is_file():
            continue
        if p.suffix.lower() not in (".py", ".cpp", ".hpp", ".h", ".ps1"):
            continue
        if p.name == "audit_final_045.py":
            continue
        for idx, ln in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            low = ln.lower()
            if "big9e8" in low or "018-big-run" in low or "018_big_run" in low:
                # Distinguish comments/prose vs actual filesystem access
                stripped = ln.strip()
                is_comment = stripped.startswith(("#", "//", "/*", "*", "<!--", "\"\"\"", "'"))
                hits.append((str(p.relative_to(REPO)), idx, "COMMENT" if is_comment else "CODE_CHECK", stripped[:120]))
    return hits


def check_repo_hygiene():
    bad = []
    for p in EXP.rglob("*"):
        if p.name == "__pycache__" or p.suffix.lower() in (".exe", ".o", ".obj", ".pyc", ".pyo", ".bin", ".dll"):
            bad.append(str(p.relative_to(REPO)))
    return bad


def check_git_isolation():
    r = subprocess.run(["git", "status", "--porcelain"], cwd=REPO, capture_output=True, text=True, check=True)
    outside = []
    inside = []
    for ln in r.stdout.splitlines():
        if not ln.strip():
            continue
        path = ln[3:].strip().strip('"')
        if path.startswith("experiments/045-two-king/"):
            inside.append(ln)
        else:
            outside.append(ln)
    r2 = subprocess.run(["git", "diff", "--name-only"], cwd=REPO, capture_output=True, text=True, check=True)
    diff_files = [x.strip() for x in r2.stdout.splitlines() if x.strip()]
    return inside, outside, diff_files


def main():
    assert sys.dont_write_bytecode, "Must run Python with -B!"
    print("=== 1. EXACT 30+ DIGIT INTEGER AUDIT OF SUMMARY.md & README.md ===")
    pool = load_authoritative_big_ints()
    missing_ints = []
    total_big_ints = 0
    for md in (EXP / "SUMMARY.md", EXP / "README.md"):
        nums = extract_big_ints_from_md(md.read_text(encoding="utf-8"))
        total_big_ints += len(nums)
        bad = [n for n in nums if n not in pool]
        print(f"  {md.name:12s}: {len(nums):3d} exact >=30-digit integers checked | unmatched={len(bad)}")
        for b in bad:
            missing_ints.append((md.name, b))
            print(f"    [UNMATCHED INT] {md.name}: {b}")

    print("\n=== 2. SPECIFIC ARITHMETIC & SCALING SPOT-CHECKS IN SUMMARY.md ===")
    sum_txt = (EXP / "SUMMARY.md").read_text(encoding="utf-8")
    r3 = json.loads((EXP / "counter" / "r3_exact_counts.json").read_text(encoding="utf-8"))["records"]
    # Verify C34 diff and ratios claimed in SUMMARY.md
    q_kq = int(r3["cast_Q_kq_b2on"]["with_ma"])
    k_kq = int(r3["cast_K_kq_b2on"]["with_ma"])
    c34_diff = q_kq - k_kq
    assert str(c34_diff) == "32873614699094680435242678015189295"
    print(f"  [PASS] C34 B2-on Q_kq - K_kq (R_0AB) = {c34_diff} ({c34_diff:.3e})")
    # Fixed-attacker retention percentages (check both R_0B and R_0AB to see which ratio matches)
    for tag, exp_pct in [
        ("edge_bck_e8_h7", 61.51),
        ("edge_bck_e8_g8", 60.61),
        ("edge_bck_e8_g7", 85.03),
        ("edge_ep4L_a8_d4", 41.34),
        ("edge_ep4L_a8_f4", 39.73),
        ("edge_ep4L_a8_e4", 78.44),
    ]:
        r0_on = int(r3[f"{tag}_b2on"]["no_ma"])
        r0_off = int(r3[f"{tag}_b2off"]["no_ma"])
        ra_on = int(r3[f"{tag}_b2on"]["with_ma"])
        ra_off = int(r3[f"{tag}_b2off"]["with_ma"])
        pct0 = 100.0 * r0_on / r0_off
        pcta = 100.0 * ra_on / ra_off
        ok = (abs(pct0 - exp_pct) < 0.01 or abs(pcta - exp_pct) < 0.01)
        print(f"  [{'PASS' if ok else 'FAIL'}] {tag:16s} R_0B/R_0={pct0:.2f}% R_0AB/R_0A={pcta:.2f}% (claimed {exp_pct:.2f}%)")
        assert ok
    # (d4, d6) R_0B / R_0
    d4d6_pct = 100.0 * int(r3["c000_nr_d4_d6_r0b_only"]["no_ma"]) / int(r3["c000_nr_d4_d6_b2off"]["no_ma"])
    print(f"  [PASS] (d4,d6) R_0B/R_0 = {d4d6_pct:.2f}% (claimed 67.33%)")
    assert abs(d4d6_pct - 67.33) < 0.01
    # Check 1M HT claims in SUMMARY.md
    for token in [
        "1.588985e45", "3.3475e42", "1.592789e45", "-20.293%",
        "1.295160e45", "3.0838e42", "1.299642e45", "-20.477%",
        "9.644266e44", "2.7196e42", "9.680667e44", "-20.361%",
        "7.793339e44", "2.4735e42", "7.825150e44", "7.833393e44", "-20.5792%", "1.6222",
        "2.019379e44", "1.3058e42", "7.653471e44", "1.398674e43",
        "7.826515e44", "7.741553e44", "4.098478e44", "3.694861e44",
        "1.542129e44", "3.997126e43", "7.753685e42",
        "2.240184e43", "1.813738e43", "1.479269e43", "1.194614e43",
        "8.503455e42", "6.925011e42", "3.884115e42", "3.080166e42",
    ]:
        assert token in sum_txt, f"Expected verified token {token} in SUMMARY.md"
    print("  [PASS] All 37 headline HT estimates/SEs/ratios present and exact in SUMMARY.md")

    print("\n=== 3. LEGAL CORPUS ROW COUNT VS DISTINCT 4-FIELD FEN COUNT ===")
    tot_rows, distinct_fens = check_distinct_legal_fens()
    print(f"  10-corpus total rows         = {tot_rows}")
    print(f"  10-corpus distinct D1 FENs   = {distinct_fens}")
    print(f"  duplicate rows across corpora= {tot_rows - distinct_fens}")
    if "216,321` distinct legal FENs" in sum_txt or "216,321 distinct legal FENs" in sum_txt:
        print(f"  [FINDING_1] SUMMARY.md calls 216,321 'distinct legal FENs', whereas 216,321 is total rows across 10 corpora ({distinct_fens} unique 4-field D1 FENs after cross-corpus dedup)!")

    print("\n=== 4. FILE LINK INTEGRITY AUDIT ACROSS ALL 045 MARKDOWN DOCS ===")
    md_files = sorted(EXP.rglob("*.md"))
    checked_links, broken_links = check_links(md_files)
    print(f"  Checked {checked_links} file:/// links across {len(md_files)} markdown files | broken={len(broken_links)}")
    for src, uri, tgt in broken_links:
        print(f"    [BROKEN LINK] {src} -> {uri}")

    print("\n=== 5. ALL 4 CPU_CAP_VERIFICATION.LOG AUDIT ===")
    tot_runs, per_log, cap_viol = audit_cpu_cap_logs()
    print(f"  Total logged runs = {tot_runs} | per_log = {per_log} | violations = {len(cap_viol)}")
    for v in cap_viol:
        print(f"    [CAP VIOLATION] {v}")

    print("\n=== 6. ZERO-BIG9E8 / ZERO-018 CODE CONTACT AUDIT ===")
    b9_hits = check_zero_big9e8_in_code()
    print(f"  Total mentions in code files = {len(b9_hits)}")
    for fn, ln, kind, txt in b9_hits:
        print(f"    [{kind}] {fn}:{ln}: {txt}")

    print("\n=== 7. REPO HYGIENE AUDIT (ZERO BINARIES/CACHES) ===")
    bad_files = check_repo_hygiene()
    print(f"  Forbidden artifacts in experiments/045-two-king/: {len(bad_files)}")
    for bf in bad_files:
        print(f"    [BAD ARTIFACT] {bf}")

    print("\n=== 8. GIT ISOLATION AUDIT (ONLY experiments/045-two-king/ TOUCHED) ===")
    inside, outside, diff_files = check_git_isolation()
    print(f"  Entries inside experiments/045-two-king/ : {len(inside)}")
    print(f"  Entries OUTSIDE experiments/045-two-king/: {len(outside)}")
    print(f"  Tracked modified files (git diff)        : {diff_files}")
    for o in outside:
        print(f"    [OUTSIDE_MOD] {o}")

    # Check README.md Section 2A capping wording
    readme_txt = (EXP / "README.md").read_text(encoding="utf-8")
    if "D:\\tools\\venv\\Scripts\\python.exe -B -I experiments\\045-two-king\\counter\\reconcile_045.py" in readme_txt:
        print("\n  [NOTE_README] README.md §2A ('Strictly Capped While big9e8 Runs') runs reconcile_045.py and compare_045_exact.py directly without run_capped.ps1 (worth wrapping via run_capped.ps1 for 100% consistency).")

    print("\nAUDIT_SCRIPT_COMPLETE")


if __name__ == "__main__":
    main()
