# Experiment 036 (Task 5b Phase 1): Exact All-18 Bonferroni-2 (`A2`) and 7-Role Pawn-Column Chain DFA (`Mode B`) Upper Bounds on Legal Chess Positions

## 1. Executive Summary

This experiment surveys candidate exact exclusions beyond `experiments/033-local-bonf2-bound` (`survey_report.md`), formally proves soundness (`soundness_proof_5b.md`), and computes two new **exact** unscaled 256-bit integer combinatorial upper bounds on $|L|$, the number of D1-legal chess positions (`DECISIONS.md` D1), plus exact `cpr` constants for 4- and 5-feature zero-ranker control variates (`notes/overlooked-ideas.md` §1.1):

1. **Module 1 (`A2`, All-18 Bonferroni-2):** Extends `033`'s order-2 Bonferroni distant-ray slider check exclusion ($d \ge 2$ along all 8 compass rays from $s_k$) from `case 000` alone to **all 32 `(wc, bc, ep)` subcases** (all 18 aggregated Tromp WTM cases), properly handling fixed castling king/rook blockers, zero-decrement fixed-rook ray checkers (`Rh1`/`Ra1`), and EP fixed-pawn blockers / fixed-empty transparent squares (`bf6, bf7`), for BOTH `head` (`e7882b7`) and `cpr` tables (`PROVEN`, `soundness_proof_5b.md` §2).
2. **Module 2 (`Mode B`, 7-Role 8-File Pawn-Column Chain DFA for $w_M + b_M \le 4$ on `case 000`):** Exact exclusion of pawn configurations on `case 000` whose adjacent-file pawn-column capture/promotion chain requires strictly more White or Black missing men than $(w_M, b_M) = (16 - |W|, 16 - |B|)$, across all **14** non-trivial `(wM, bM)` slices with $1 \le w_M + b_M \le 4$ (`(0,0)` has provably `0` failures), intersected with full order-2 Bonferroni distant-ray exclusion via exact subtraction $B_2(\mathcal{U}'_{000}) = B_2(\mathcal{U}_{000}) - B_2(\mathcal{U}_{\text{fail}})$ (`PROVEN`, `soundness_proof_5b.md` §3).

### Proven Upper-Bound Ladder on $|L|$ (`head` e7882b7 tables)

| Bound | Epistemic Label | Exact Integer (`2 × WTM`) | Scientific | vs Tromp `head` | vs `033` | vs Österlund Est. (`4.8237e44`) |
|---|---|---:|---:|---:|---:|---:|
| Tromp (`head` e7882b7, C19) | `PROVEN` / `COMPUTED` | `8727878536878208144190883427864082859392620550` | `8.727879e45` | `1.0000×` (0.00%) | `—` | `18.094×` |
| C16 + C19 (`BC`, `head`) | `PROVEN` / `COMPUTED` | `5277601197936340248908216947114238374379880006` | `5.277601e45` | `1.6538×` (-39.53%) | `—` | `10.941×` |
| `033` Task 1 Milestone (`BC + adjK`) | `PROVEN` / `COMPUTED` | `4735430525600860361070962444772954321814133520` | `4.735431e45` | `1.8431×` (-45.74%) | `—` | `9.817×` |
| `033` Task 1 Main (`BC + adjK + local`) | `PROVEN` / `COMPUTED` | `2030499442804832780088023891810912606375283274` | `2.030499e45` | `4.2984×` (-76.74%) | `—` | `4.209×` |
| `033` Task 2 Main (`case 000` Bonf-2 + 17 `local`) | `PROVEN` / `COMPUTED` | `1253672175393175264176293409666205043346097466` | `1.253672e45` | `6.9619×` (-85.64%) | `1.0000×` (0.00%) | `2.599×` |
| `036` Module 1 (`A2`: All-18 Bonf-2) | `PROVEN` / `COMPUTED` | `1245133656569964110471638584159986359829383942` | `1.245134e45` | `7.0096×` (-85.73%) | `1.0069×` (-0.68%) | `2.581×` |
| `036` Module 2 (`Mode B` `case 000` + 17 `local`) | `PROVEN` / `COMPUTED` | `1012424193576941114250980468952963966000877082` | `1.012424e45` | `8.6208×` (-88.40%) | `1.2383×` (-19.24%) | `2.099×` |
| **`036` Combined (`Mode B` `000` + `A2` all-17)** | **`PROVEN` / `COMPUTED`** | **`1003885674753729960546325643446745282484163558`** | **`1.003886e45`** | **`8.6941×` (-88.50%)** | **`1.2488×` (-19.92%)** | **`2.081×`** |

*Note:* Österlund's legal count estimate (`ESTIMATED`) is `4.823692e44` (`95% CI [4.819822e44, 4.827561e44]`, `texel/doc/numlegal.md`). On the dominant `case 000` slice alone, `Mode B` (`wM+bM <= 4`) already crosses below $10^{45}$ to **`989510669007107329030444536626685504544429824`** (`9.895107e44`). Combining with all 17 castling/EP slices under `A2` brings the exact proven upper bound on all of chess to **`1.003886e45`**, slashing nearly **`2.50 × 10^{44}` (`-19.9244%`)** off `033` and bringing the rigorous upper bound to **`2.081×`** the estimated true count (and **`8.694×`** below Tromp `head`). Extending `Mode B` to $w_M + b_M = 5$ in a follow-up phase is projected (`ESTIMATED`, `survey_report.md`) to remove another `~1.5e44`, pushing the full proven bound cleanly below `~8.6e44`.

### Exact `cpr` Control-Variate Constants (`COMPUTED`, for `notes/overlooked-ideas.md` §1.1)

| Quantity (`2 × WTM`, `cpr` tables) | Exact Integer | Scientific | Log Source |
|---|---:|---:|---|
| `A2_other17_U(cpr)` | `22620175130165938473600846336267534689939218` | `2.262018e43` | `combine_and_verify_5b_output.txt` |
| `A2_other17_S1(cpr)` | `10218809185520461412133129056762033250489534` | `1.021881e43` | `combine_and_verify_5b_output.txt` |
| `A2_other17_S2(cpr)` | `1779183505174513075382209773758296701079130` | `1.779184e42` | `combine_and_verify_5b_output.txt` |
| `A2_other17_B2(cpr)` | `14180549449819990136849927053263798140528814` | `1.418055e43` | `combine_and_verify_5b_output.txt` |
| `A2_all18_B2(cpr)` | `1244939200273161469092607404393190380030179022` | `1.244939e45` | `combine_and_verify_5b_output.txt` |
| `ModeB_fail_U(000)` (`head == cpr`) | `380010235712555938141203240196297546243606840` | `3.800102e44` | `out_modeb_le3.txt` + `out_modeb_eq4.txt` |
| `ModeB_fail_S1(000)` (`head == cpr`) | `167366951205872134920172351539198551755458448` | `1.673670e44` | `out_modeb_le3.txt` + `out_modeb_eq4.txt` |
| `ModeB_fail_S2(000)` (`head == cpr`) | `28604697309550346704282052056142082857071992` | `2.860470e43` | `out_modeb_le3.txt` + `out_modeb_eq4.txt` |
| `ModeB_fail_B2(000)` (`head == cpr`) | `241247981816234149925312940713241077345220384` | `2.412480e44` | `out_modeb_le3.txt` + `out_modeb_eq4.txt` |
| `ModeB_pass_B2(000)` (`head == cpr`) | `989510669007107329030444536626685504544429824` | `9.895107e44` | `combine_and_verify_5b_output.txt` |
| **`N_036_comb(cpr)`** | **`1003691218456927319167294463679949302684958638`** | **`1.003691e45`** | `combine_and_verify_5b_output.txt` |

#### Zero-Ranker Control-Variate Variance Reduction (`ESTIMATED`, `mc_and_legal_5b_output.txt`)

Evaluated on all `1,000,000` uniform Tromp `cpr` urposition draws (`external/ChessPositionRanking/sortedRnd1mFENs`) with exact `56,011` `Texel.out.94903` legal indicators (Horvitz–Thompson target $Y = \mathbf{1}_{\text{legal}} / m_{\text{Tromp,cpr}}$):

| Control-Variate Feature Set | $R^2$ | Variance Reduction (`VR`) | SE Multiplier ($\sqrt{1-R^2}$) |
|---|---:|---:|---:|
| 1-feature (`033` `local` only: $Z_0$) | `0.1938` | `1.240×` | `0.8979` |
| 3-feature (`033` Bonf-2: $Z_0, S_{1,000}, S_{2,000}$) | `0.3530` | `1.546×` | `0.8044` |
| **4-feature (`036` `+Mode B`: $Z_0, S_{1,000}, S_{2,000}, B_{2,\text{fail}}$)** | **`0.4503`** | **`1.819×`** | **`0.7414`** |
| **5-feature (`036` `+Mode B + A2_o17`: $Z_0 \dots Z_4$)** | **`0.4546`** | **`1.834×`** | **`0.7385`** |

---

## 2. Module 1 (`A2`): Exact All-18 Bonferroni-2 Breakdown (`head`, `COMPUTED`)

### Mandatory `033` Baseline Reproduction
- `out_a2_case000_baseline.txt` (`368.337 s`) reproduces `033`'s `out_bonf2_case000.txt` `WTM_U`, `WTM_S1`, `WTM_S2`, `WTM_B2` **digit-for-digit**.
- `out_a2_castling15.txt` (15 `noEP` castling subcases) + `out_a2_ep16.txt` (16 `EP` subcases, `2832.828 s`) reproduce all **31** `033` local `U` counts **digit-for-digit** for both `head` and `cpr`, reconstructing:
  - `033 head = 1253672175393175264176293409666205043346097466` (EXACT)
  - `033 cpr  = 1253378825953507417429358323676194116579589426` (EXACT)

### Exact 18 Aggregated WTM Cases (`fixwr, fixbr, fixp`, `head`)

All 32 individual `(wc, bc, ep)` subcases (`head` & `cpr`) are saved verbatim in `out_a2_case000_baseline.txt`, `out_a2_castling15.txt`, and `out_a2_ep16.txt`.

| Case | `U` (WTM `local`, `head`) | `S_1` (WTM, `head`) | `S_2` (WTM, `head`) | `B_2 = U - S_1 + S_2` (WTM, `head`) | $\Delta$ vs `U` |
|---|---:|---:|---:|---:|---:|
| `000` | `1003792959117499497433743979742317072459418008` | `477885115284459879722079122721915610678258776` | `89471481578631121766213881649561829163665872` | `615379325411670739477878738669963290944825104` | `-38.69%` |
| `001` | `7940535107994485402042043141798771173633314` | `3381968554580765347450268118997554975233038` | `550918644291668295105393415528815669368792` | `5109485197705388349697168438330031867769068` | `-35.65%` |
| `010` | `1843581433634575110849379657251805380451012` | `955532039378499540547475451978258429470739` | `186126370234497383198853821931150239630474` | `1074175764490572953500758027204697190610747` | `-41.73%` |
| `011` | `16084236276395329439130274089368531143779` | `7528803392946379847046647450090453331577` | `1297259076813235370827738776169409585538` | `9852691960262184962911365415447487397740` | `-38.74%` |
| `020` | `35471934397464682658511441975604863174483` | `17811607905053066187163264199856793490403` | `3350772328744303490001884515997733139688` | `21011098821155919961350062291745802823768` | `-40.77%` |
| `021` | `298947932587753751093432161859125038205` | `134459524358979670718236783922058614650` | `22209515550247163793511629677034035511` | `186697923779021244168707007614100459066` | `-37.55%` |
| `100` | `1573862668489268742947412039436156113337044` | `781013043924864132001627404039688459720416` | `152095778591272547287220609381062125946674` | `944945403155677158233005244777529779563302` | `-39.96%` |
| `101` | `13191593885976851821055561093253291416013` | `5779473698088974894412166305915328551826` | `967477199500090863463142427125098169356` | `8379597387387967790106537214463061033543` | `-36.48%` |
| `110` | `3488629800093371440423533733504780301965` | `1744402248055874120168857176664874819652` | `325310021229197855713522384985502012575` | `2069537573266695175968198941825407494888` | `-40.68%` |
| `111` | `32361582836960688016943876776792614628` | `14465328154480926969213676969824424927` | `2353693115369577070250655211165341895` | `20249947797849338117980855018133531596` | `-37.43%` |
| `120` | `68557491085686241868276631682425655394` | `33209991217230151672674886046722342148` | `5968635032521138812045885767229394647` | `41316134900977229007647631402932707893` | `-39.74%` |
| `121` | `615290343383878790322535762730710073` | `264281471156000096338187838935300972` | `41100945323088816800694282133702904` | `392109817550967510785042205929112005` | `-36.27%` |
| `200` | `29832478053404862044311980363224570546527` | `15872843090168855013252535047591733377030` | `3183876139788203314991347565798915993531` | `17143511103024210346050792881431753163028` | `-42.53%` |
| `201` | `240130462783977836527682044197795048400` | `113049664140794832014340396461472571508` | `19521668791075673959973102054874125614` | `146602467434258678473314749791196602506` | `-38.95%` |
| `210` | `71534163009284755853982730585788508513` | `33952100742516917713813335410085421650` | `5944042374569120702426244071069342359` | `43526104641336958842595639246772429222` | `-39.15%` |
| `211` | `638395935080392653030406267472087541` | `267388659340992913905309297612036777` | `40154050565500000858830109161903113` | `411161326304899739983927079021953877` | `-35.59%` |
| `220` | `1404940234513616989619213818710335001` | `646592205140798957469370452204280648` | `108976356269700116525294387273386738` | `867324385642518148675137753779441091` | `-38.27%` |
| `221` | `12126411615863905243796591184221737` | `4885838551215989251107889596354247` | `699924311791309060293903165906037` | `7940497376439225052982604753773527` | `-34.52%` |
| **WTM Total** | `1015249721402416390044011945905456303187641637` | `483052696372435110083647582410165520237600984` | `90369803255000775275454928584702396964651318` | `622566828284982055235819292079993179914691971` | `-38.68%` |
| **Grand (`2×WTM`)** | `2030499442804832780088023891810912606375283274` | `966105392744870220167295164820331040475201968` | `180739606510001550550909857169404793929302636` | `1245133656569964110471638584159986359829383942` | `-38.68%` |

---

## 3. Module 2 (`Mode B`, $w_M + b_M \le 4$ on `case 000`): Exact 14-Pair Breakdown (`COMPUTED`)

All 14 `(wM, bM)` slices (`U_fail, S1_fail, S2_fail, B2_fail`), all 64 per-$s_k$ breakdowns, per-pair `a1` and `d4` breakdowns (`MODEB_SK_WB`), and inline direct right-half mirror checks (`MODEB_MIRROR_CHECK h1, e4`) are saved in `out_modeb_le3.txt` (`pi = 0..8`, `1945.236 s`) and `out_modeb_eq4.txt` (`pi = 9..13`, `2282.494 s`). Because `case 000` has `fixp = 0`, `head` and `cpr` are identically equal on every entry.

| `(wM, bM)` | `U_fail` (WTM) | `S1_fail` (WTM) | `S2_fail` (WTM) | `B2_fail` (WTM) |
|---|---:|---:|---:|---:|
| `(0, 1)` | `24337707099086057042870547203368096560` | `7018069619074163507650075108137387840` | `688567361802357049615285351735166820` | `18008204841814250584835757446965875540` |
| `(1, 0)` | `25876712510619430221346607571383054640` | `6639645282486043060559544479186118240` | `559500886430657501482646941955252920` | `19796568114564044662269710034152189320` |
| `(0, 2)` | `47788637482510251596813816254799152492800` | `17918055561712173277823552941395165746924` | `2462338148332376463858793674917944022388` | `32332920069130454782849056988321930768264` |
| `(1, 1)` | `65881286787961308090727237229013445489920` | `22368172610757154104581971536501284163552` | `2728012401141594777057841088670170578884` | `46241126578345748763203106781182331905252` |
| `(2, 0)` | `54227743309872604326779838277847090822760` | `16570131373851856081396662630894821476616` | `1771959869458707431241983177383543827584` | `39429571805479455676625158824335813173728` |
| `(0, 3)` | `6063856413065590183549554289085033125003404` | `2808719786841405889032513082135753219245920` | `498154712786976924945244231284313473413016` | `3753291339011161219462285438233593379170500` |
| `(1, 2)` | `9174525982658865470354521463331110046715104` | `3902528573127690486036867321946003521993784` | `628140781238147314361666644711497169364644` | `5900138190769322298679320786096603694085964` |
| `(2, 1)` | `9778487370364122662697024927836569901714088` | `3805293444736481024289515500221113800085684` | `551814103383405274989691736447574293323820` | `6525008029011046913397201164063030394952224` |
| `(3, 0)` | `7348454634658277422507580281166012169778368` | `2598155113904337683479393948246527873755112` | `335701085033459808882716378962832771584840` | `5086000605787399547910902711882317067608096` |
| *Subtotal $w_M+b_M \le 3$* | `32533272282746809608610266070335159683167644` | `13171566935871137826508660249277777009973672` | `2020774240929170234866028707279483056534916` | `21382479587804842016967634528336865729728888` |
| `(0, 4)` | `22598547153605553696542016175103568261327532` | `11894569198432224205186632012983327284500240` | `2448618159919007322189492892142924937577252` | `13152596115092336813544877054263165914404544` |
| `(1, 3)` | `31944767362270989019175705504741218584738020` | `15428096643435011233741298482531389720206984` | `2892190965159551912472956609520753597171000` | `19408861683995529697907363631730582461702036` |
| `(2, 2)` | `37996256784305131652716260534872042921683544` | `17114020624646142620734199691774840873734116` | `2968080219814122670758196535333284986806728` | `23850316379473111702740257378430487034756156` |
| `(3, 1)` | `35933425484457069914390712487671443174878920` | `15016147577282783056900739437262111521545060` | `2390794610094073043832672271410411629657988` | `23308072517268359901322645321819743282991848` |
| `(4, 0)` | `28998848788892415179166659325425340496007760` | `11059074623268768517014645895769829467769152` | `1581890458859248168021679012384183220788112` | `19521664624482894830173692442039694249026720` |
| *Subtotal $w_M+b_M = 4$* | `157471845573531159461991354027813613438635776` | `70511908667064929633577515520321498867755552` | `12281574413846003117274997320791558372001080` | `99241511320312232945688835828283672942881304` |
| **WTM Total (`14` pairs)** | `190005117856277969070601620098148773121803420` | `83683475602936067460086175769599275877729224` | `14302348654775173352141026028071041428535996` | `120623990908117074962656470356620538672610192` |
| **Grand (`2×WTM`)** | `380010235712555938141203240196297546243606840` | `167366951205872134920172351539198551755458448` | `28604697309550346704282052056142082857071992` | `241247981816234149925312940713241077345220384` |

---

## 4. Verification Summary (`COMPUTED`)

1. **6-Test Self-Verification Suite (`unit_tests_output.txt`, 6/6 PASS, `451.902 s`):**
   - Exact 2D `WhiteArmy`/`BlackCollapsed`/`TableV5_wb` `(wM, bM)` partition identities (`nf=4, dq=1`).
   - Exact 44-digit reproduction of `033` `case 000` `a1` `U/S1/S2/B2`.
   - Exact `Mode B` conservation `PASS + FAIL == ALL` on `a1` and `d4` for `(1,3)` and `(2,2)`.
   - Exact `Mode B` L–R mirror `a1 == h1` (exercising `R_PRE` $c_k=0 \leftrightarrow 1$ flip) for `(1,2)` and `(2,2)`.
   - Exact `EP` L–R mirror `(wf=0, bf=1, a1) == (wf=7, bf=6, h1)` for both `head` and `cpr`.
   - Exact 39-digit castling fixed-rook ray check on `(K, k, noEP) e8`.
   - *Optimization-provenance note:* After `unit_tests_output.txt` passed 6/6, two pure algorithmic optimizations were applied (`eval_subcase_a2` canonical Pawn-DP Trie + division-free `dot_fast_v5` for `out_a2_ep16.txt`; Global 2-Trie + frozen-zone CSR cache-resident DP + meta-free split-`dop` loop for `out_modeb_le3.txt` and `out_modeb_eq4.txt`). Both optimized codepaths were regression-verified digit-for-digit against the pre-optimization results (`(K, k, noEP)` all four 39-digit `U/S1/S2/B2` matched `out_a2_castling15.txt`; all 16 EP subcases' `U` matched `033` digit-for-digit for `head` & `cpr`; all 5 `(0,1)..(2,0)` Mode B pairs matched pre-optimization reference runs digit-for-digit; inline direct `h1 == a1` and `e4 == d4` right-half mirror `HARD_CHECK`s passed across all 14 `(wM, bM)` pairs).
2. **Exact Arbitrary-Precision Reconciliation (`combine_and_verify_5b_output.txt`):**
   - Verifies all `033` baseline identities, all 32 `A2` subcases (`head` & `cpr`), $\sum_{14} \text{MODEB\_WB} = \sum_{64} \text{MODEB\_SK} = \text{WTM\_*\_FAIL}$, $\sum_{14} \text{MODEB\_SK\_WB}(s) = \text{MODEB\_SK}(s)$ for $s \in \{\text{a1, d4}\}$, inline direct mirror checks (`e4, h1`), and per-square positivity $U_0 > U_{\text{fail}}, S_{1,0} > S_{1,\text{fail}}, S_{2,0} > S_{2,\text{fail}}, B_{2,0} > B_{2,\text{fail}}$ across all 64 squares.
3. **Full 1,000,000-Draw Horvitz–Thompson Monte Carlo Check (`mc_and_legal_5b_output.txt`):**
   - All **12 / 12** exact `cpr` metrics agree with empirical 1M HT means within `|z| <= 1.52` (`z` range `[-1.52, +1.16]`):
     - `a2_o17_U`: `+1.05`, `a2_o17_S1`: `+0.19`, `a2_o17_S2`: `-0.46`, `a2_o17_B2`: `+0.94`, `a2_all18_B2`: `-1.47`,
     - `mb_fail_U`: `+0.73`, `mb_fail_S1`: `+1.16`, `mb_fail_S2`: `-0.51`, `mb_fail_B2`: `-0.43`,
     - `mb_pass_000_B2`: `-1.52`, `comb_036_B2`: `-1.39`, `base_033_B2`: `-1.42`.
4. **Zero-False-Exclusion Legal Audit (`mc_and_legal_5b_output.txt`):**
   - **`0 / 216,173` false exclusions** across `A2` (`NTM`), `Mode B (wM+bM <= 4)`, and `Mode B (all wM+bM)`:
     - `116,173` D1 proven-legal (`56,011` Tromp 1M #1 + `56,743` Tromp 1M #2 + `2,827` Pilot 1e7 S2 + `23` Pilot 1e7 pass1 + `569` Pilot 10k),
     - `100,000` Tromp legal games (`sortedRnd100kLegalFENs`).

---

## 5. Environment, Build, and Exact Reproduction Commands

- **Compiler:** `D:\tools\winlibs\mingw64\bin\g++.exe` (GCC 16.2.0), `-O3 -std=c++17 -Wall -Wextra -static` (0 warnings).
- **Python:** `D:\tools\venv\Scripts\python.exe -I` (`python-chess 1.11.2`).
- **Out-of-tree binaries:** `D:\tools\builds\bounds036\` (**0 `.exe` files in the git repo**). All C++ binaries set `BELOW_NORMAL_PRIORITY_CLASS` (`SetPriorityClass`) and all Python scripts set `0x00004000` on startup.

```powershell
# Compile out-of-tree binaries
& 'D:\tools\winlibs\mingw64\bin\g++.exe' -O3 -std=c++17 -Wall -Wextra -static -o 'D:\tools\builds\bounds036\bounds5b_counter.exe' 'experiments\036-further-exclusions\bounds5b_counter.cpp'
& 'D:\tools\winlibs\mingw64\bin\g++.exe' -O3 -std=c++17 -Wall -Wextra -static -o 'D:\tools\builds\bounds036\mc_and_legal_5b.exe' 'experiments\036-further-exclusions\mc_and_legal_5b.cpp'

# Unit tests & A2 (all 32 subcases, head & cpr)
cmd /c '"D:\tools\builds\bounds036\bounds5b_counter.exe" --test-unit > "experiments\036-further-exclusions\unit_tests_output.txt" 2>&1'
cmd /c '"D:\tools\builds\bounds036\bounds5b_counter.exe" --mode a2 --scope case000 --tables head > "experiments\036-further-exclusions\out_a2_case000_baseline.txt" 2>&1'
cmd /c '"D:\tools\builds\bounds036\bounds5b_counter.exe" --mode a2 --scope castling15 --tables both > "experiments\036-further-exclusions\out_a2_castling15.txt" 2>&1'
cmd /c '"D:\tools\builds\bounds036\bounds5b_counter.exe" --mode a2 --scope ep16 --tables both > "experiments\036-further-exclusions\out_a2_ep16.txt" 2>&1'

# Mode B on case 000 (14 (wM, bM) pairs x 64 squares + inline direct h1/e4 mirror checks)
cmd /c '"D:\tools\builds\bounds036\bounds5b_counter.exe" --mode modeb --pi-lo 0 --pi-hi 8 > "experiments\036-further-exclusions\out_modeb_le3.txt" 2>&1'
cmd /c '"D:\tools\builds\bounds036\bounds5b_counter.exe" --mode modeb --pi-lo 9 --pi-hi 13 > "experiments\036-further-exclusions\out_modeb_eq4.txt" 2>&1'

# Exact arbitrary-precision Python reconciliation
cmd /c '"D:\tools\venv\Scripts\python.exe" -I -B "experiments\036-further-exclusions\combine_and_verify_5b.py" > "experiments\036-further-exclusions\combine_and_verify_5b_output.txt" 2>&1'

# 1M HT Monte Carlo check, 4/5-feature CV audit, and 216,173 legal audit
cmd /c '"D:\tools\builds\bounds036\mc_and_legal_5b.exe" --a2_o17_U 2.262017513016594e+43 --a2_o17_S1 1.021880918552046e+43 --a2_o17_S2 1.779183505174513e+42 --a2_o17_B2 1.418054944981999e+43 --a2_all18_B2 1.244939200273161e+45 --mb_fail_U 3.800102357125559e+44 --mb_fail_S1 1.673669512058721e+44 --mb_fail_S2 2.860469730955034e+43 --mb_fail_B2 2.412479818162341e+44 --mb_pass_000_B2 9.895106690071073e+44 --comb_036_B2 1.003691218456927e+45 --base_033_B2 1.253378825953507e+45 > "experiments\036-further-exclusions\mc_and_legal_5b_output.txt" 2>&1'
```

---

## 6. Artifact Manifest (`SHA-256`, 23 Files, Excluding `README.md`; 0 `.exe` in Repo)

```text
2e02da6e406520a48e019a95afd1dd8d79129b1f2f4a5d573847f1e76eccc39c    154014  bounds5b_counter.cpp
cecce5e5916130799d9a6610f3db9446c486ed8d05ae8b37d79729b3f07c758d     19569  combine_and_verify_5b.py
6f06006266cd56a639132fbd9ce407a3d085e687c4994592bc329927971b0967      3433  combine_and_verify_5b_output.txt
b78519f1acc1e2f53d8cbe34523febc112bb4b17585f2bf1da9a2b0a741c3223      7727  dfa_minimize.py
3000948415c681590515d63120ee07903fe231ddfd783437f55f19da05444ab9       548  dfa_minimize_output.txt
f3d020fb88d75ca80e53fe904fbf670529ac63b62df06ae384a1e48ad194699f     15894  diag_modeAB_audit.cpp
87afe0a7f60193558bf16993e90698770a15f4be478782f2691826cbd4d22d9f      1151  diag_modeAB_audit_output.txt
40a1e1e264beee1443417e480625311ddf35820d12c557a0e81033de35c1c5ff     19442  diag_n3_50k.cpp
a931073229cdd78656eaa4f9209fcf3e039d4c66d836334a30c317e7b57ef36b      1192  diag_n3_50k_output.txt
040086bbaa12ae1ec683efbea4fbceac25fc1c1e50d2a516df10d9e450dacb2a     13324  diag_stack_50k.cpp
c01024aa80bd3ab6837676858771802dd4dd4bb3a8a7aa6b968c7b06b14d5a19       785  diag_stack_50k_output.txt
1ee74e114e086f3dd1dfedf0e183052a9791c6a6f0c857e8e480717f8aea6200     22319  mc_and_legal_5b.cpp
cbf3bece87327d186cb7166ecce4bd7e9b7d32eff04c0a28e4778d41fdd58f2e      2311  mc_and_legal_5b_output.txt
e044c7ca457d060aa20290068e437911cee9d261b9e486cbbe85b21e038b88c0       934  out_a2_case000_baseline.txt
c7bea60ad224a8b0d49fb5ac32f4b2af3b364605aeeab90cfb5df57bbf0c5966      6089  out_a2_castling15.txt
cd471b2bda0aa52ee7f7f032424409fb4520f54d4049b47586310c4eb08d7488     10476  out_a2_ep16.txt
ca8a49ae91a83936097afd97418cec1aa1e3dc30397fcba12e593fb35938aad2     18692  out_modeb_eq4.txt
a9c42e23c527a754252b84c563359b1b065339ac6c735657f59d57d8c1de00f8     21124  out_modeb_le3.txt
00aadf6aa6988a8782868fcd14f621bc9f53e6e5567060fd28e97680f05e44f1     36414  soundness_proof_5b.md
305b836717819b2b8e5d185afe5e2ba0cd8394e66f04f8cd1026e8097de3a88b     48021  survey_1m.cpp
46e130180370b40273b6ccbb8216a60b662cb435fb190bea32e5478debafeb47      5985  survey_1m_output.txt
402ce5f8b8063ce01055a321b1672370b9dfb6287f74e626eb77a2cb0aff5d31     15522  survey_report.md
50f1d6c6836d6aba67063ef1a21f4c6ac27c524fdffab5ec007454fa5ad25b83       642  unit_tests_output.txt
```
