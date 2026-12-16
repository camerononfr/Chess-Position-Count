r"""Independent Verifier V-K1: Item 4 — Check D:\tools\src\texel-patched unchanged & verify C10 witness fallback replay."""
import hashlib
import os
import subprocess
import chess

ROOT = r"c:\Users\eljay\Music\Chess Positions"
EXT_TEXEL = os.path.join(ROOT, "external", "texel")
PATCHED_TEXEL = r"D:\tools\src\texel-patched"
PATCHED_EXE = r"D:\tools\builds\texel-patched\texelutil.exe"
PATCH_V3 = os.path.join(ROOT, "experiments", "008-texel-false-rejections", "texel_session2b_v3.patch")
WITNESS_DIR = os.path.join(ROOT, "experiments", "022-pilot-unknowns", "pos13_and_witnesses")
MINGW_BIN = r"D:\tools\winlibs\mingw64\bin"

C10_EXPECTED_FEN4 = "r1NqkbNr/R1pppPpp/1p3PP1/5P2/8/8/3P2RP/4K2b b kq -"


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    print("=== 4A. CHECK D:\\tools\\src\\texel-patched & D:\\tools\\builds\\texel-patched\\texelutil.exe ===")
    # 1. File timestamps & SHA256 of exe
    st_exe = os.stat(PATCHED_EXE)
    print(f"texelutil.exe: size={st_exe.st_size}, mtime={st_exe.st_mtime} ({os.path.getmtime(PATCHED_EXE)})")
    print(f"texelutil.exe SHA-256: {sha256_file(PATCHED_EXE)}")

    # 2. Check all files differing between external/texel and D:\tools\src\texel-patched
    # (excluding .git directories)
    diffs = []
    only_patched = []
    only_ext = []
    newest_src_mtime = 0
    newest_src_file = ""

    ext_files = {}
    for dp, dns, fns in os.walk(EXT_TEXEL):
        dns[:] = [d for d in dns if d != ".git"]
        for fn in fns:
            full = os.path.join(dp, fn)
            rel = os.path.relpath(full, EXT_TEXEL)
            ext_files[rel] = full

    pat_files = {}
    for dp, dns, fns in os.walk(PATCHED_TEXEL):
        dns[:] = [d for d in dns if d != ".git"]
        for fn in fns:
            full = os.path.join(dp, fn)
            rel = os.path.relpath(full, PATCHED_TEXEL)
            pat_files[rel] = full
            mt = os.path.getmtime(full)
            if mt > newest_src_mtime:
                newest_src_mtime = mt
                newest_src_file = rel

    for rel, full in sorted(pat_files.items()):
        if rel not in ext_files:
            only_patched.append(rel)
        else:
            if sha256_file(full) != sha256_file(ext_files[rel]):
                diffs.append(rel)
    for rel in sorted(ext_files):
        if rel not in pat_files:
            only_ext.append(rel)

    import datetime
    print(f"Newest file in D:\\tools\\src\\texel-patched: {newest_src_file} "
          f"mtime={datetime.datetime.fromtimestamp(newest_src_mtime).isoformat()}")
    print(f"texelutil.exe mtime: {datetime.datetime.fromtimestamp(st_exe.st_mtime).isoformat()}")
    print(f"Files only in patched ({len(only_patched)}): {only_patched}")
    print(f"Files only in external ({len(only_ext)}): {only_ext}")
    print(f"Files modified relative to external/texel ({len(diffs)}): {diffs}")

    # Run git status / git diff inside D:\tools\src\texel-patched if it is a git repo, or diff against patch v3
    if os.path.exists(os.path.join(PATCHED_TEXEL, ".git")):
        p = subprocess.run(["git", "-C", PATCHED_TEXEL, "status", "--short"], capture_output=True, text=True)
        print("git status in texel-patched:\n" + p.stdout)
        p2 = subprocess.run(["git", "-C", PATCHED_TEXEL, "diff"], capture_output=True, text=True)
        diff_text = p2.stdout
    else:
        # Use git diff --no-index between each differing file
        parts = []
        for rel in diffs:
            p = subprocess.run(
                ["git", "diff", "--no-index", os.path.join(EXT_TEXEL, rel), os.path.join(PATCHED_TEXEL, rel)],
                capture_output=True, text=True
            )
            parts.append(p.stdout)
        diff_text = "\n".join(parts)

    # Compare actual diff against texel_session2b_v3.patch (normalize line endings and path headers)
    v3_text = open(PATCH_V3, encoding="utf-8").read()
    # Extract +/- content lines (excluding ---/+++ header lines) to compare exact code changes!
    def code_diff_lines(txt):
        out = []
        for ln in txt.splitlines():
            if ln.startswith(("---", "+++", "diff ", "index ", "@@")):
                continue
            if ln.startswith(("+", "-")):
                out.append(ln)
        return out

    actual_code = code_diff_lines(diff_text)
    v3_code = code_diff_lines(v3_text)
    print(f"Diff +/- lines: actual={len(actual_code)}, texel_session2b_v3.patch={len(v3_code)}, exact_match={actual_code == v3_code}")
    if actual_code != v3_code:
        print("WARNING: Diff differs from texel_session2b_v3.patch!")
        # Show first mismatch
        for i, (a, b) in enumerate(zip(actual_code, v3_code)):
            if a != b:
                print(f"  First diff at idx {i}: actual={a!r} vs v3={b!r}")
                break

    print("\n=== 4B. VERIFY C10 WITNESS FALLBACK REPLAY ===")
    c10_in = open(os.path.join(WITNESS_DIR, "c10_witness_direct_in.txt"), encoding="utf-8").read().strip()
    c10_direct = open(os.path.join(WITNESS_DIR, "c10_witness_direct_iter01"), encoding="utf-8").read().strip()
    c10_rev03_in = open(os.path.join(WITNESS_DIR, "c10_witness_rev03_in.txt"), encoding="utf-8").read().strip()
    c10_rev03_out = open(os.path.join(WITNESS_DIR, "c10_witness_rev03_iter02"), encoding="utf-8").read().strip()

    f4_target = " ".join(c10_in.split()[:4])
    assert f4_target == C10_EXPECTED_FEN4, f"C10 target FEN mismatch: {f4_target} != {C10_EXPECTED_FEN4}"
    print(f"C10 witness target FEN4: {f4_target}")
    print(f"C10 direct (EP=1, NFI=unset) output: {c10_direct}")
    assert " illegal: " in c10_direct

    f4_pred = " ".join(c10_rev03_in.split()[:4])
    print(f"C10 rev03 predecessor FEN4: {f4_pred}")
    assert " legal: " in c10_rev03_out and " proof: " in c10_rev03_out
    sans_pred = c10_rev03_out.split(" proof: ", 1)[1].strip().split()
    print(f"C10 rev03 proof length: {len(sans_pred)} plies")

    # Replay predecessor proof game from standard start
    b = chess.Board()
    for i, san in enumerate(sans_pred, 1):
        mv = b.parse_san(san)
        assert mv in b.legal_moves, f"Illegal move at ply {i}: {san}"
        b.push(mv)
    got_pred = " ".join(b.fen(en_passant="legal").split()[:4])
    assert got_pred == f4_pred, f"Predecessor FEN mismatch: {got_pred} != {f4_pred}"
    print(f"Predecessor replay: PASS ({len(sans_pred)} plies -> {got_pred})")

    # Apply final move exf7# (e6xf7)
    last_mv = b.parse_san("exf7#")
    assert last_mv in b.legal_moves
    san_check = b.san(last_mv)
    captured_piece = b.piece_at(last_mv.to_square)
    b.push(last_mv)
    got_final = " ".join(b.fen(en_passant="legal").split()[:4])
    assert got_final == C10_EXPECTED_FEN4, f"Final FEN mismatch: {got_final} != {C10_EXPECTED_FEN4}"
    print(f"Appended final move: {san_check} (captured={captured_piece}, is_checkmate={b.is_checkmate()})")
    print(f"Full 103-ply C10 fallback proof replay: PASS ({len(sans_pred)+1} plies -> {got_final})")

    # Also independently run texelutil revmoves on C10 witness to verify rev[03] is indeed e6f7 capt=N!
    env = os.environ.copy()
    env["PATH"] = MINGW_BIN + os.pathsep + env.get("PATH", "")
    p_rev = subprocess.run([PATCHED_EXE, "revmoves", c10_in], capture_output=True, text=True, env=env, timeout=30)
    rev_lines = [l.strip() for l in p_rev.stdout.splitlines() if l.strip()]
    print(f"Independent texelutil revmoves on C10 witness ({len(rev_lines)} moves):")
    for idx, rl in enumerate(rev_lines):
        print(f"  [{idx:02d}] {rl}")


if __name__ == "__main__":
    main()
