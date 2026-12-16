"""Insert the session-7 cross-model review notes into CLAIMS.md (C27, C31, C32, C33, C34, C35), each just
before that claim's "What it changes" line. Run once; refuses to run twice."""
import re, sys
P = r"C:\Users\eljay\Music\Chess Positions\CLAIMS.md"
s = open(P, encoding="utf-8").read()
if "Cross-model reviewed** (session 7 review" in s:
    sys.exit("already inserted")

NOTES = {
"C27": """- **Cross-model reviewed** (session 7 review, Claude, 2026-12-07, `experiments/037-review-c27-c35/` §C27): **CONFIRMED**.
  Proofs of N1-N4 read in full; the code paths the proofs rely on (`hasAnySimpleLastMove`, `ruleN4_EnhancedRetro`,
  N3 option builders and both DFS solvers) read; no unsound step found. Own adversarial search (own generator, 6,000
  biased legal games, seeds 20261207-20261210): **0 rejections on 791,413 distinct legal positions** (57% with ≤ 4
  captures). Not re-measured: rejection shares and CPU savings.
""",
"C31": """- **Cross-model reviewed** (session 7 review, Claude, 2026-12-07, `experiments/037-review-c27-c35/` §C31-C32): **CONFIRMED**.
  `033/soundness_proof.md` read line by line: every exclusion is a contact check on the king of the side not to move
  (impossible in any legal WTM position and, via `flip`, any BTM one); non-checking placements are kept. The same
  local space is re-implemented in my own C35 counter, whose U_fail/S1_fail/S2_fail/B2_fail values match 036's logs
  exactly (see C35). Not recomputed: 033's full per-square totals and the 17 castling/e.p. slices.
""",
"C32": """- **Cross-model reviewed** (session 7 review, Claude, 2026-12-07, `experiments/037-review-c27-c35/` §C31-C32): **CONFIRMED**.
  Bonferroni direction checked: U − S1 + S2 = Σ (K−1)(K−2)/2 ≥ [K = 0] ≥ 0 per urposition, so the bound is valid;
  event decomposition (unique first man per ray, disjoint rays, no factor for identical checkers) correct. Integer
  re-added exactly. Own counter reproduces 036's S1/S2 values on the slices compared (see C35).
""",
"C33": """- **Cross-model reviewed** (session 7 review, Claude, 2026-12-07, `experiments/037-review-c27-c35/` §C33): **CONFIRMED**.
  Own full BFS (`c33_pawns_home/bfs_full.cpp`, own model from the rules) reproduces **12,727,457 WTM + 12,724,717 BTM
  = 25,452,174**, 25,452,225 candidates, 51 unreached (24 + 27), and the **identical set of 51 traps**; 4 traps
  (incl. the unique KQkq one) checked by hand.
""",
"C34": """- **Cross-model reviewed** (session 7 review, Claude, 2026-12-07, `experiments/037-review-c27-c35/` §C34): **CONFIRMED
  for everything checked** (38/38 integers match, own code): e.p. slice (87,572 / 2,840 / 84,732), castling slice
  (226,316 static, 58,140 STM theorem, 8,382 one-ply, 159,794 reachable), all ten pawnless one-piece-each families in
  both colour directions (static and 1-ply-unreachable counts exact; depth 2: none except the same 40 KRvKB
  positions), the Ψ-asymmetry example and the depth-3 class by hand. For the other 20 families, a per-position check
  of the saved 1-ply-unreachable list (FAMILY_RESULT). Only differences found are labels, not counts: C1-descendants
  in KBPvK (agree once Theorem C1 is applied to predecessors, as C34 does) and 4 KBPvK positions listed as 1-ply that
  are unreachable at depth 2 (forced e.p. pre-push step). Not checked: exhaustive counts of the 20 other families
  (their static and deeper-unreachable totals) and the reachable side beyond REPLAY_RESULT.
""",
"C35": """- **Cross-model reviewed** (session 7 review, Claude, 2026-12-07, `experiments/037-review-c27-c35/` §C35): **CONFIRMED**.
  `soundness_proof_5b.md` read line by line; the Mode B column algebra and every case of Theorem 3.1 re-derived
  independently (no gap); my own Mode B predicate passes all positions of 6,000 biased legal games (MODEB_RESULT).
  Own counter (own automata, board-side pawn DP, generic placement DP) reproduces 036's logged per-square values
  exactly: COMPARE_RESULT. Headline integers re-added exactly. Minor documentation point: rule B2 (survey) is argued in
  `survey_report.md`, not in `soundness_proof_5b.md` as the statement says; it is not used in the bound.
""",
}

def insert_before_what_changes(s, cid, note):
    m = re.search(r"^## " + cid + r"\. ", s, flags=re.M)
    assert m, cid
    nxt = re.search(r"^## C\d+\. ", s[m.end():], flags=re.M)
    end = m.end() + nxt.start() if nxt else len(s)
    block = s[m.start():end]
    i = block.find("- **What it changes**")
    assert i >= 0, cid
    block = block[:i] + note + block[i:]
    return s[:m.start()] + block + s[end:]

def main(replay, modeb, compare, family):
    global s
    for cid, note in NOTES.items():
        note = note.replace("REPLAY_RESULT", replay).replace("MODEB_RESULT", modeb).replace("COMPARE_RESULT", compare)
        note = note.replace("FAMILY_RESULT", family)
        s = insert_before_what_changes(s, cid, note)
    open(P, "w", encoding="utf-8", newline=chr(10)).write(s)
    print("inserted", list(NOTES))

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4])
