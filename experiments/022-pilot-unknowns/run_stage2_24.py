"""Session 5, experiment 022: Test solving the 24 pilot unknowns with TEXEL_PATCH_NFI disabled for Stage 2.

Runs D:\\tools\\builds\\texel-patched\\texelutil.exe -j 1 proofgame -f -o <outbase>
with TEXEL_PATCH_EP=1 (and TEXEL_PATCH_NFI unset!) on each of the 24 positions from
experiments/017-pilot-1e7/results/unknown24.txt, max 8 concurrent texel processes.
Every proof game found is replayed and verified in python-chess 1.11.2.
"""
import concurrent.futures
import glob
import os
import subprocess
import time
import chess

TEXEL = r"D:\tools\builds\texel-patched\texelutil.exe"
FENS_FILE = "experiments/022-pilot-unknowns/fens24.txt"
OUT_DIR = "experiments/022-pilot-unknowns/pass1_no_nfi"
os.makedirs(OUT_DIR, exist_ok=True)


def verify_proof(fen: str, moves_str: str) -> tuple[bool, str]:
    b = chess.Board()
    moves = moves_str.split()
    try:
        for idx, san in enumerate(moves):
            m = b.parse_san(san)
            b.push(m)
    except Exception as e:
        return False, f"parse/push failed at ply {idx}: {e}"
    # Compare 4-field FEN (D1)
    got = " ".join(b.fen().split()[:4])
    want = " ".join(fen.split()[:4])
    if got != want:
        return False, f"FEN mismatch: got {got} != want {want}"
    return True, f"OK ({len(moves)} plies)"


def solve_one(idx: int, fen: str, timeout_s: int = 300, seed: int | None = None, rndkernel: bool = False):
    tag = f"pos{idx:02d}" + (f"_s{seed}" if seed is not None else "")
    outbase = os.path.join(OUT_DIR, tag + "_iter")
    in_path = os.path.join(OUT_DIR, tag + "_in.txt")
    err_path = os.path.join(OUT_DIR, tag + "_stderr.txt")
    with open(in_path, "w") as f:
        f.write(fen + "\n")

    env = os.environ.copy()
    env["PATH"] = r"D:\tools\winlibs\mingw64\bin;" + env.get("PATH", "")
    env["TEXEL_PATCH_EP"] = "1"
    env.pop("TEXEL_PATCH_NFI", None)

    cmd = [TEXEL, "-j", "1", "proofgame", "-f", "-o", outbase]
    if seed is not None:
        cmd += ["-retry", "-rnd", str(seed)]
    if rndkernel:
        cmd += ["-rndkernel"]

    t0 = time.time()
    timed_out = False
    with open(in_path, "r") as fin, open(err_path, "w") as ferr:
        try:
            proc = subprocess.run(cmd, stdin=fin, stdout=subprocess.PIPE, stderr=ferr,
                                  env=env, timeout=timeout_s, text=True)
            rc = proc.returncode
        except subprocess.TimeoutExpired:
            timed_out = True
            rc = -1
    dt = time.time() - t0

    # Read latest iteration output file
    iters = sorted(glob.glob(outbase + "[0-9]*"))
    final_line = ""
    for p in reversed(iters):
        with open(p, "r") as f:
            txt = f.read().strip()
        if txt:
            final_line = txt
            break

    status = "unknown"
    replay = ""
    if " legal: " in final_line:
        status = "legal"
        pidx = final_line.find("proof:")
        moves_str = final_line[pidx + 6:].strip() if pidx >= 0 else ""
        ok, msg = verify_proof(fen, moves_str)
        replay = msg if ok else f"REPLAY_FAIL: {msg}"
    elif " illegal: " in final_line:
        status = "illegal"
    elif timed_out:
        status = "timeout"

    return {
        "idx": idx, "fen": fen, "status": status, "replay": replay,
        "dt": dt, "rc": rc, "n_iters": len(iters), "final_line": final_line
    }


def main():
    with open(FENS_FILE) as f:
        fens = [ln.strip() for ln in f if ln.strip()]
    t0 = time.time()
    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        futs = [ex.submit(solve_one, i, fen, 300) for i, fen in enumerate(fens, 1)]
        for fut in concurrent.futures.as_completed(futs):
            r = fut.result()
            results.append(r)
            info = ""
            if r["status"] != "legal":
                ii = r["final_line"].find("info:")
                info = r["final_line"][ii:ii+120] if ii >= 0 else r["final_line"][-120:]
            print(f"[{r['idx']:2d}] {r['status']:7s} {r['dt']:6.1f}s  {r['replay']}  {info}", flush=True)

    results.sort(key=lambda x: x["idx"])
    n_leg = sum(1 for r in results if r["status"] == "legal" and r["replay"].startswith("OK"))
    n_ill = sum(1 for r in results if r["status"] == "illegal")
    n_unk = len(results) - n_leg - n_ill
    print(f"\nSUMMARY pass1 (no NFI, default seed, 300s cap): "
          f"legal_verified={n_leg}, illegal={n_ill}, unresolved={n_unk}, wall={time.time()-t0:.1f}s")
    with open("experiments/022-pilot-unknowns/pass1_summary.txt", "w") as out:
        for r in results:
            out.write(f"[{r['idx']:2d}] {r['status']} {r['dt']:.2f}s {r['replay']} | {r['final_line']}\n")


if __name__ == "__main__":
    main()
