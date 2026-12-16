# Milestone 3: Hybrid Estimator Design & Pre-Registration Blueprint

- **Experiment**: `experiments/044-hybrid-bound/m3_estimator/`
- **Role**: `@estimator` (Milestone 3 — **DESIGN ONLY, NO BIG RUN**)
- **Target Specification**: Locked to Milestone 2's [`SPEC_R.md`](../m2_exact/SPEC_R.md) and exact 46-digit integer counts ([`m2_exact_counts.json`](../m2_exact/m2_exact_counts.json)) for the explicit multiplicity-1 D1 supersets $R_{\text{BC}} \supseteq R_0 \supseteq R_{0A} \supseteq R_2$ and $R_0 \supseteq R_1 \supseteq R_2 \supseteq \mathcal{L}$ (`R_BC`, `R_0`, `R_0A` double-blind 46-digit verified by `@verifier-exact`; `R_1`, `R_2` from `@builder-exact` with `@verifier-exact` 8-ray audit in progress).
- **Scope & Integrity**: Zero reads or contact with `D:\tools\runs\big9e8`. All empirical inputs loaded strictly read-only from `D:\tools\runs\pilot1e7`, `experiments/013-illegality-causes/`, `experiments/029-sound-prefilters/`, `experiments/030-sampling-design/`, and `experiments/044-hybrid-bound/m2_exact/m2_exact_counts.json`. Every Python execution ran single-threaded at `PriorityClass = BelowNormal`, `ProcessorAffinity = 2` (logical CPU 1), live-verified via `Get-Process` in [`cpu_cap_verification.log`](cpu_cap_verification.log).
- **Epistemic convention**: Every theorem and derivation is labeled `PROVEN`; all measurements from saved datasets, exact counts, and verification tests are labeled `COMPUTED`; all future CPU/precision projections are labeled `ESTIMATED`; unverified design hypotheses are labeled `CONJECTURED`.

---

## Executive Summary

Milestone 2 ([`SPEC_R.md`](../m2_exact/SPEC_R.md), [`m2_exact_counts.json`](../m2_exact/m2_exact_counts.json)) proves and computes exact 46-digit cardinalities for explicit, **zero-Bonferroni**, **multiplicity-1 (`m_R(x) = 1`)** D1-position supersets (`DECISIONS.md` D1) culminating in flagship **$R_2 = R_1 \cap R_{0A}$** (`|R_2| = 985,277,214,587,862,047,462,011,545,154,379,649,487,140,090 ≈ 9.8528×10^{44}`, strictly below both $10^{45}$ by `-1.472%` and C35's `1.003886e45` Bonferroni-2 bound by `-1.854%`), alongside its 100%-non-negative DP proposal superset **$R_{0A}$** (`|R_0A| = 1,634,300,578,981,094,429,826,791,054,758,765,077,875,748,618 ≈ 1.6343×10^{45}`, `local` + untruncated 7-role `Mode A` via a 45-state DFA) and **$R_1$** (`|R_1| = 1,215,562,875,469,655,780,634,318,851,823,800,906,663,725,238 ≈ 1.2156×10^{45}`, exact 8-ray $K_{\text{far}} = 0$ on `case 000` + 31 `local`). The **Hybrid Estimator** walks $R_{0A}$'s exact counting DP top-down to draw strictly uniform proposals, rejects `case 000` draws with $K_{\text{far}}(x) > 0$ to obtain **100% exact uniform draws from $R_2$** (`p_acc = |R_2|/|R_0A| = 0.60287393`, `1.658722` proposals/draw), filters residual illegals through a 3-phase pipeline (`Phase 0: DP-walk + cheap static + C27 N1–N4` $\to$ `Phase 1: Texel Stage 1` $\to$ `Phase 2: C25 bare-FEN Texel Stage 2 + C37 cert039`), and returns an exact finite-sample-unbiased estimate of $|\mathcal{L}|$.

**Core mathematical & quantitative findings (`PROVEN` / `COMPUTED` / `ESTIMATED`):**

1. **Distinct D1 positions ($m_R \equiv 1$) vs Urpositions ($m_R \ge 1$) (`PROVEN` + `COMPUTED`)**:
   - Defining $R = R^{\text{WTM}} \sqcup \mathrm{flip}(R^{\text{WTM}})$ (`|R| = 2|R^WTM|`) over a file-by-file pawn DP (with EP Branch L/R disjointness) eliminates Tromp's opposing-pair witness duplicates identically ($m_R(x) \equiv 1$) and eliminates C6's omitted en-passant slice ($B_{\text{omit}} \equiv 0$).
   - Under $m_R \equiv 1$, 1-phase relative variance per draw is $v_R = \frac{q_R}{1 - q_R} = \frac{|R|}{|\mathcal{L}|} - 1 = O(q_R)$, which **vanishes cleanly to $0$ as $R \to \mathcal{L}$**.
   - By contrast, raw Horvitz–Thompson $1/m_R$ estimation on an urposition multiset $\tilde{R}$ hits an irreducible **multiplicity variance floor** $v_{\tilde{R}} \ge \kappa_{m,L} - 1 > 0$ even when $q = 0$ (`COMPUTED` on Tromp 1M: `0.0108` at zero illegals — **$52\times$ larger** than the distinct-D1 variance `0.00021` at Stage-1 candidates!). That floor can be broken on an urposition space only if $|\pi(\tilde{R})|$ is known or estimated cheaply in Phase 0 via difference estimation (`Theorem 1.2`).
2. **Exact Uniform DP-Walk Sampler & Exact-Normalizing-Constant Dominance on $R_2 \subset R_{0A}$ (`PROVEN` + `COMPUTED`)**:
   - Integer-only 256-bit rejection sampling from `xoshiro256**` (`splitmix64` seeding, $2^{128}$-step `jump()` chunks, zero modulo bias, zero floating-point arithmetic; on exact $|R_{0A}|$: $b = 151$ bits, $w = 3$ 64-bit words, $M_{\text{top}} = \texttt{0x7fffff}$, $\mathbb{E}[\text{trials}] = 1.746616 < 2$) composed with a 5-layer top-down backward-DP walk and combinatorial number system multinomial unranking is an **exact bijection** $\{0, \dots, |R_{0A}|-1\} \leftrightarrow R_{0A}$ (`Theorem 2.2`). Rejecting `case 000` draws with $K_{\text{far}} > 0$ yields exact uniform draws on $R_2$.
   - **Theorem 2.3 (`PROVEN`)**: Even though $R_2$ is sampled via rejection from $R_{0A}$ (exact $p_{\text{acc}} = |R_2|/|R_{0A}| = 0.60287393$), using Milestone 2's exact known integer $|R_2|$ (**Option 1**) strictly dominates direct sampling on $R_{0A}$ (**Option 2**) at identical proposal CPU, cutting Phase-0 cost-variance by the exact DP-speed-invariant ratio $\frac{1 - |\mathcal{S}|/|R_2|}{1 - |\mathcal{S}|/|R_{0A}|} = \mathbf{0.7115}$ (**`-28.85%`** for every $c_{\text{DP}}(R_{0A}) \in [10, 1000]\text{ }\mu\text{s}$!) AND yielding a free high-precision Negative-Binomial score integrity gate ($z_{\text{acc}}$, exact mean $0$, exact variance $1$).
   - Exhaustively verified (`verify_dp_sampler_output.txt` + `verify_spec_r_slice_output.txt`): `0 / 68,160` roundtrip failures on a 5-layer chess-structured toy DP (`chi2_99 = 83.96, p = 0.860`), PLUS **real 8×8 `SPEC_R.md` Slice A1** (`|R_0A| = 5,666`, `|R_2| = 4,566`, `0` roundtrip fails, `R_2` rejection `chi2_49 = 40.42, p = 0.804`, Theorem 2.3 MC ratio `0.8424` vs theory `0.8374`) AND **real 8×8 EP Branch L/R Slice B** (`44 + 43 = 87` WTM $\times 2 = 174 == \text{BF}$, `m_R == 1`, `0` fails).
3. **3-Phase Nested Product Dominates Bernoulli-Difference & Has an Exact Unbiased Variance Estimator (`PROVEN` + `COMPUTED`)**:
   - Decoupling Phase 0 (`DP-walk + cheap static + C27 N1–N4` prefilters) from Phase 1 (`Texel S1` at $\pi_1^*$) and Phase 2 (`C25 S2 + C37 cert039` at $\pi_2^*$) via the **Nested Product Estimator** $\hat{L}_{\text{3p,nest}} = S \hat{p}_s \hat{\tilde{\theta}}$ is **100% finite-sample unbiased** (even at $M_0 = 0$) and **strictly dominates** Bernoulli-subsampling difference estimation by $\Delta\operatorname{RelVar} = \frac{1-\pi_1}{n_1}\frac{(1-\tilde{\theta})^2}{p_s\tilde{\theta}^2} \ge 0$ (`Theorem 3.2`).
   - Its exact finite-sample unbiased draw-level variance estimator (`Theorem 3.3`) collapses algebraically to $S^2 \hat{p}_L(1-\hat{p}_L)/(n_0-1)$ at $\pi_1 = \pi_2 = 1$ (verified in `mc_verify_estimator_output.txt`: `E[Var_hat]/Var_theory = 0.9995`, empirical 95% CI coverage `95.02%`, collapse error `4.6e-20`).
4. **Built-in Mode A Impact & Honest CPU Accounting (`COMPUTED` + `ESTIMATED`, consistent with C17 & C28)**:
   - Evaluated directly on `1,000,000` Tromp draws (`0 / 56,011` legal fails) and `pilot1e7` chunks `0..9` (`83,053` static survivors, `0 / 56,321` S1-cand fails; [`eval_spec_r_moments_output.txt`](eval_spec_r_moments_output.txt)): **`SPEC_R.md`'s untruncated `Mode A` ALREADY rejects `18.26%` (`15,166 / 83,053`) of `cprgen` static survivors = `56.73%` of ALL Texel Stage-1 illegals**, lifting pre-`N1–N4` distinct-D1 $\theta$ from `67.94%` to **`83.22%`**!
   - **1-phase hybrid** ($\pi_1 = \pi_2 = 1$) on exact $R_2$ (`9.8528e44`) is uncompetitive (`0.01×` vs `018`: 99.9% of CPU burns Stage 2 on legal draws); it becomes **provably optimal** ($\pi_2^* = 1$, $V_1 < 0$) ONLY in the near-exact `R + ProofKernel` limit ($q \approx 0.035\%\text{–}0.08\%$).
   - **Stage-2 Information Floor (`PROVEN`)**: For ANY superset $R \supseteq \mathcal{C}$, Stage-2 cost-variance satisfies $v_2 C_2 = \frac{q_2 c_{s2,\text{eff}}}{(1 - q_2)^2}$, completely independent of $|R|$. Once `3P + N1–N4` pushes $\theta \to 96.9\%$, **Stage 2 consumes 65%–76% of total optimal CPU**!
   - Under Central timings (`40.0 ms` S1, `33.31 s` S2, $q_2 = 1/2851$, 4 wall-days @ 12T, $c_{\text{DP}}(R_{0A}) = 50\text{ }\mu\text{s}$), locked to Milestone 2's exact 46-digit integers:
     - `018` `big9e8` baseline ($\pi=0.001$): `1.00×` (`±0.0335%`, `2.40×` Österlund)
     - `038` 4-feature CV (`C36`): `1.50×` (`±0.0274%`, `2.93×` Österlund)
     - `030` 3-phase + P1+S2 Strat (`C28`): `2.41×` (`±0.0216%`, `3.71×` Österlund)
     - `3-Phase cprgen + 029 N1–N4` in P0 (no new DP unranker): **`4.00×`** (`±0.0167%`, `4.79×` Österlund)
     - **3-Phase Hybrid on exact M2 $R_2$ WITHOUT `N1–N4` (built-in Mode A!)**: **`2.75×`** (`±0.0202%`, `3.97×` Österlund; `2.91×` / `±0.0165%` Dry-run)
     - **3-Phase Hybrid on exact M2 $R_2$ + `N1–N4` P0**: **`4.72×`** (`±0.0154%`, `5.20×` Österlund; **`5.22×` / `±0.0124%`** Dry-run) — beats `3P cprgen + N1–N4` by **`+18.0%`** (`+21.5%` at `10 µs`, breakeven at $c_{\text{DP}}(R_{0A}) \approx 425\text{ }\mu\text{s}$) and beats direct $R_{0A}$ (`4.56×`) and $R_1$ (`4.54×`)!
     - **3-Phase Hybrid on exact M2 $R_2$ + `N1–N4` + S2 Pawn Strat**: **`5.60×`** (`±0.0142%`, `5.67×` Österlund; **`6.11×` / `±0.0114%`** Dry-run)
     - **Projected `R_barePK` (`~5.33e44`)**: **`7.13×`** (`±0.0125%`, `6.40×` Österlund; `8.53×` Dry-run)
     - **Projected `R_PK_ideal` (`S = U`, pure 1-phase floor)**: **`10.36×`** (`±0.0104%`, `7.71×` Österlund; **`13.42×`** with 1-phase Neyman S2 Pawns; **`13.34×–17.28×`** in Dry-run idle!).
   - **C11 Systematic Floor**: At `±0.010%` 95% half-width ($\mathrm{SE} = 2.46 \times 10^{40}$), C11's Stage-1 false-rejection upper bound ($1.65 \times 10^{40}$) already reaches $0.67\,\mathrm{SE}$, so tightening Stage-1 soundness becomes essential before pushing sampling below `±0.015%`.

---

## 1. State-Space & Unbiasedness Theory (`PROVEN`)

Let $\mathcal{P}$ denote the finite set of all 4-field D1 chess positions (`DECISIONS.md` D1: piece placement on `a1..h8`, side to move $\text{stm} \in \{\text{w}, \text{b}\}$, 4-bit historical castling mask, and strictly legal en-passant square). Partition $\mathcal{P}$ disjointly by side to move:
$$\mathcal{P} = \mathcal{P}_{\text{WTM}} \sqcup \mathcal{P}_{\text{BTM}}, \qquad \mathcal{P}_{\text{WTM}} \cap \mathcal{P}_{\text{BTM}} = \emptyset.$$
Let $\Phi: \mathcal{P} \to \mathcal{P}$ be the colour-flip involution swapping piece colours, vertically reflecting ranks $r \leftrightarrow 9 - r$, swapping `KQ` $\leftrightarrow$ `kq`, reflecting en-passant rank $3 \leftrightarrow 6$, and flipping $\text{stm}: \text{w} \leftrightarrow \text{b}$. Clearly $\Phi^2 = \mathrm{id}$ and $\Phi$ maps $\mathcal{P}_{\text{WTM}}$ bijectively onto $\mathcal{P}_{\text{BTM}}$. Let $\mathcal{L} = \mathcal{L}_{\text{WTM}} \sqcup \mathcal{L}_{\text{BTM}} \subset \mathcal{P}$ be the exact set of D1-reachable legal positions, with $L := |\mathcal{L}|$.

### 1.1 Case (a): Distinct D1-Position Set $R \subset \mathcal{P}$ with Multiplicity $m_R(x) \equiv 1$ (`PROVEN`)

#### Theorem 1.1 (Disjoint `WTM u flip(WTM)` Construction, Unbiasedness & Vanishing Variance)
Let $R_{\text{WTM}} \subseteq \mathcal{P}_{\text{WTM}}$ be an explicit set of White-to-move D1 positions satisfying the colour-symmetric coverage condition:
$$\mathcal{L}_{\text{WTM}} \subseteq R_{\text{WTM}} \quad \text{and} \quad \Phi(\mathcal{L}_{\text{BTM}}) \subseteq R_{\text{WTM}}. \tag{1.1}$$
Define $R := R_{\text{WTM}} \cup \Phi(R_{\text{WTM}}) \subseteq \mathcal{P}$. Then:
1. **Strict Disjointness & Multiplicity $1$**: Every $x \in R_{\text{WTM}}$ has $\text{stm}(x) = \text{w}$, while every $y \in \Phi(R_{\text{WTM}})$ has $\text{stm}(y) = \text{b} \ne \text{w}$. Hence $R_{\text{WTM}} \cap \Phi(R_{\text{WTM}}) = \emptyset$, the bijection $\Phi$ yields $|\Phi(R_{\text{WTM}})| = |R_{\text{WTM}}|$, exact cardinality is
   $$S := |R| = 2 |R_{\text{WTM}}|,$$
   and every element $x \in R$ has multiplicity $m_R(x) \equiv 1$.
2. **Complete Coverage (Zero $B_{\text{omit}}$)**: Since $\mathcal{L}_{\text{BTM}} = \Phi(\Phi(\mathcal{L}_{\text{BTM}})) \subseteq \Phi(R_{\text{WTM}})$, we have $\mathcal{L} = \mathcal{L}_{\text{WTM}} \sqcup \mathcal{L}_{\text{BTM}} \subseteq R$, so $B_{\text{omit}} \equiv 0$ identically (with complete `head`/`e7882b7` EP coverage, C6/C19).
3. **Exact Finite-Sample Unbiasedness & Vanishing $O(q_R)$ Variance**: Let $X_1, \dots, X_n \stackrel{\text{i.i.d.}}{\sim} \mathrm{Unif}(R)$, and define $Q_i := \mathbf{1}[X_i \notin \mathcal{L}] \sim \mathrm{Bernoulli}(q_R)$ with $q_R := |R \setminus \mathcal{L}| / S = 1 - L/S$ and $\hat{q}_R := \frac{1}{n}\sum_{i=1}^n Q_i$. Then the 1-phase hybrid estimator
   $$\hat{L} := S (1 - \hat{q}_R)$$
   satisfies:
   $$\mathbb{E}[\hat{L}] = L, \qquad \operatorname{Var}(\hat{L}) = \frac{S^2 q_R (1 - q_R)}{n}, \qquad \operatorname{RelVar}(\hat{L}) := \frac{\operatorname{Var}(\hat{L})}{L^2} = \frac{1}{n}\frac{q_R}{1 - q_R} = \frac{1}{n}\!\left(\frac{S}{L} - 1\right),$$
   with exact finite-sample unbiased variance estimator $\widehat{\operatorname{Var}}(\hat{L}) = \frac{S^2 \hat{q}_R (1 - \hat{q}_R)}{n - 1}$ ($n \ge 2$). In particular, $\operatorname{RelVar}(\hat{L}) = O(q_R) \to 0$ as $R \to \mathcal{L}$.

*Proof.*
(1) Immediate from $\text{stm}(R_{\text{WTM}}) = \{\text{w}\}$, $\text{stm}(\Phi(R_{\text{WTM}})) = \{\text{b}\}$, and bijectivity of $\Phi$.
(2) Immediate from (1.1) and $\Phi^2 = \mathrm{id}$.
(3) Because $X_i \sim \mathrm{Unif}(R)$ and $\mathcal{L} \subseteq R$, $\mathbb{P}(Q_i = 0) = \mathbb{P}(X_i \in \mathcal{L}) = |\mathcal{L}|/|R| = L/S = 1 - q_R$. Thus $\mathbb{E}[\hat{L}] = S(1 - \mathbb{E}[\hat{q}_R]) = S(L/S) = L$. Since $Q_1, \dots, Q_n$ are i.i.d. $\mathrm{Bernoulli}(q_R)$, $\operatorname{Var}(\hat{q}_R) = q_R(1 - q_R)/n$, giving $\operatorname{Var}(\hat{L}) = S^2 q_R(1 - q_R)/n$; dividing by $L^2 = S^2(1 - q_R)^2$ yields $\frac{q_R}{n(1 - q_R)} = \frac{S/L - 1}{n}$. Finally, $\mathbb{E}[\hat{q}_R(1-\hat{q}_R)] = q_R(1-q_R) - \operatorname{Var}(\hat{q}_R) = \frac{n-1}{n} q_R(1-q_R)$, proving $\mathbb{E}[\widehat{\operatorname{Var}}(\hat{L})] = \operatorname{Var}(\hat{L})$. $\square$

> **Remark 1.1 (Tempo-Asymmetry Caution — Do Not Classify WTM Only and Double, `PROVEN`):**
> Because White moves first from $S_0$, $\Phi(\mathcal{L}_{\text{BTM}}) \neq \mathcal{L}_{\text{WTM}}$ in general (e.g., `C33` proved `D1_home(32)` has $12{,}727{,}457$ WTM vs $12{,}724{,}717$ BTM, $\Delta = +2{,}740$; and $S_0 \in \mathcal{L}_{\text{WTM}}$ whereas $\Phi(S_0) \notin \mathcal{L}_{\text{BTM}}$). Condition (1.1) still holds for every colour-symmetric static/combinatorial rule (material, promotions, bishop colours, C19 opposing pairs, non-adjacent kings, NTM checks, Mode B). Crucially, however, uniform sampling from $R$ MUST draw both WTM and BTM positions (via $r \in \{0, \dots, 2|R_{\text{WTM}}|-1\}$, applying $\Phi$ when $r \ge |R_{\text{WTM}}|$ — or via exact 50/50 STM stratification: $n/2$ independent WTM draws + $n/2$ independent BTM draws) and classify each draw **with its actual `stm`**. Classifying only WTM draws and multiplying by $2$ estimates $2|\mathcal{L}_{\text{WTM}}|$ rather than $|\mathcal{L}_{\text{WTM}}| + |\mathcal{L}_{\text{BTM}}|$, introducing tempo bias $|\mathcal{L}_{\text{WTM}}| - |\mathcal{L}_{\text{BTM}}|$. Conversely, pairing $(X_0, \Phi(X_0))$ on the same sample nearly doubles variance due to strong positive correlation; always draw WTM and BTM independently.

### 1.2 Case (b): Urposition Multiset $\tilde{R}$ (`head` Tables, $m_R(x) \ge 1$) (`PROVEN`)

Suppose instead that a counting DP counts an **urposition multiset** $\tilde{R}$ of exact size $\tilde{S} = |\tilde{R}|$ (such as Tromp's `CountChess.hs` / `033` `local` where each board can arise from multiple opposing-pair witness selections), equipped with a projection $\pi: \tilde{R} \to \mathcal{P}$ and fiber size (multiplicity) $m_R(x) := |\pi^{-1}(x)| \in \mathbb{Z}_{\ge 0}$. Assume complete `head` (`e7882b7`) coverage: $m_R(x) \ge 1$ for every $x \in \mathcal{L}$ (zero C6 $B_{\text{omit}}$ bias!).

#### Theorem 1.2 (HT Unbiasedness, Irreducible Multiplicity Variance Floor & Difference-Estimation Cure)
Let $U_1, \dots, U_n \stackrel{\text{i.i.d.}}{\sim} \mathrm{Unif}(\tilde{R})$ with $X_i := \pi(U_i)$, and let $Z_i := \frac{\mathbf{1}[X_i \in \mathcal{L}]}{m_R(X_i)}$. Define the legal urposition share $p_{\tilde{R}} := \mathbb{P}(X_1 \in \mathcal{L}) = \frac{1}{\tilde{S}}\sum_{x \in \mathcal{L}} m_R(x)$, conditional moments $\mu_{1,L} := \mathbb{E}[m_R(X_1)^{-1} \mid X_1 \in \mathcal{L}] = 1/\bar{m}_L$, $\mu_{2,L} := \mathbb{E}[m_R(X_1)^{-2} \mid X_1 \in \mathcal{L}] = \overline{m^{-1}}_L / \bar{m}_L$, and multiplicity dispersion factor:
$$\kappa_{m,L} := \frac{\mu_{2,L}}{\mu_{1,L}^2} = \bar{m}_L \cdot \overline{m^{-1}}_L = 1 + \frac{\operatorname{Var}_{\text{urpos}}(m_R^{-1} \mid \mathcal{L})}{\mu_{1,L}^2} \ge 1,$$
where $\bar{m}_L := \frac{1}{L}\sum_{x \in \mathcal{L}} m_R(x)$ and $\overline{m^{-1}}_L := \frac{1}{L}\sum_{x \in \mathcal{L}} m_R(x)^{-1}$. Then:
1. **Exact Finite-Sample Unbiasedness (Zero C6 Bias)**: $\hat{L}_{\text{HT}} := \frac{\tilde{S}}{n}\sum_{i=1}^n Z_i$ satisfies
   $$\mathbb{E}[\hat{L}_{\text{HT}}] = \tilde{S} \cdot \frac{1}{\tilde{S}}\sum_{u \in \tilde{R}} \frac{\mathbf{1}[\pi(u) \in \mathcal{L}]}{m_R(\pi(u))} = \sum_{x \in \mathcal{L}} \sum_{u \in \pi^{-1}(x)} \frac{1}{m_R(x)} = \sum_{x \in \mathcal{L}} \frac{m_R(x)}{m_R(x)} = L.$$
2. **Exact Variance & Irreducible Residual Floor**: Since $\mathbb{E}[Z_1] = L/\tilde{S} = p_{\tilde{R}}\mu_{1,L}$ and $\mathbb{E}[Z_1^2] = \frac{1}{\tilde{S}}\sum_{x \in \mathcal{L}} m_R(x)^{-1} = p_{\tilde{R}}\mu_{2,L}$,
   $$\operatorname{RelVar}(\hat{L}_{\text{HT}}) = \frac{1}{n}\!\left(\frac{\kappa_{m,L}}{p_{\tilde{R}}} - 1\right) = \frac{1}{n}\!\left(\underbrace{\frac{1 - p_{\tilde{R}}}{p_{\tilde{R}}}}_{\text{illegal-share term}} + \underbrace{\frac{\kappa_{m,L} - 1}{p_{\tilde{R}}}}_{\text{multiplicity variance floor}}\right). \tag{1.2}$$
   By Cauchy–Schwarz, $\kappa_{m,L} = \bar{m}_L \overline{m^{-1}}_L > 1$ strictly whenever $m_R$ is non-constant on $\mathcal{L}$. Consequently, **even in the exact zero-illegal limit $\pi(\tilde{R}) = \mathcal{L}$ ($p_{\tilde{R}} = 1$)**, $\hat{L}_{\text{HT}}$ retains a strictly positive variance floor $\operatorname{RelVar}(\hat{L}_{\text{HT}}) = \frac{\kappa_{m,L} - 1}{n} > 0$.
3. **Breaking the Multiplicity Floor via Difference Estimation**: Write $W_R := \sum_{u \in \tilde{R}} m_R(\pi(u))^{-1} = |\pi(\tilde{R})|$ (the exact number of distinct D1 positions covered by $\tilde{R}$), $A_i := m_R(X_i)^{-1}$ (computable at Phase 0 in microseconds without Texel), and $D_i := \mathbf{1}[X_i \notin \mathcal{L}] / m_R(X_i)$, so $Z_i = A_i - D_i$.
   - *(a) Known $W_R$*: The difference estimator $\hat{L}_{\text{diff}} := W_R - \frac{\tilde{S}}{n}\sum_{i=1}^n D_i$ satisfies $\mathbb{E}[\hat{L}_{\text{diff}}] = W_R - |\pi(\tilde{R}) \setminus \mathcal{L}| = L$, with exact relative variance
     $$\operatorname{RelVar}(\hat{L}_{\text{diff}}) = \frac{\tilde{S}^2 \operatorname{Var}(D_1)}{n L^2} = \frac{1}{n}\!\left(\frac{\tilde{S}}{L^2}\sum_{x \in \pi(\tilde{R})\setminus \mathcal{L}} \frac{1}{m_R(x)} - \left(\frac{W_R - L}{L}\right)^2\right) = O(q_R) \to 0 \text{ as } \pi(\tilde{R}) \to \mathcal{L}.$$
   - *(b) Unknown $W_R$ (Cheap Phase-0 Difference Estimation)*: Draw $n_0$ i.i.d. uniform urpositions in cheap Phase 0 to evaluate $A_i = m_R(X_i)^{-1}$ (zero Texel cost), and classify a Bernoulli($\pi_1$) subsample ($\delta_{1,i} \sim \mathrm{Bernoulli}(\pi_1)$, $n_1 = n_0 \pi_1$) to observe $D_i$:
     $$\hat{L}_{\text{diff,2P}} := \frac{\tilde{S}}{n_0}\sum_{i=1}^{n_0}\!\left(A_i - \frac{\delta_{1,i}}{\pi_1} D_i\right).$$
     Then $\mathbb{E}[\hat{L}_{\text{diff,2P}}] = L$, and by the Law of Total Variance (conditioning on $U_1$):
     $$\operatorname{Var}(\hat{L}_{\text{diff,2P}}) = \frac{\tilde{S}^2}{n_0}\operatorname{Var}(Z_1) + \frac{\tilde{S}^2}{n_0}\frac{1 - \pi_1}{\pi_1}\mathbb{E}[D_1^2] = \frac{\tilde{S}^2}{n_0}\big(\operatorname{Var}(Z_1) - \mathbb{E}[D_1^2]\big) + \frac{\tilde{S}^2}{n_1}\mathbb{E}[D_1^2].$$
     The multiplicity floor $\operatorname{Var}(A_1) \sim \kappa_{m,L} - 1$ is quarantined entirely inside the dirt-cheap $O(1/n_0)$ Phase-0 term, while the expensive $O(1/n_1)$ classification variance is proportional to $\mathbb{E}[D_1^2] = O(q_R) \to 0$! $\square$

| Property | Distinct D1 Set $R$ ($m_R \equiv 1$, `head`) | Urposition Multiset $\tilde{R}$ ($m_R \ge 1$, `head`) | Tromp `cpr` Space (`018`, C6) |
|---|---|---|---|
| Exact multiplicity $m(x)$ | Identically $1$ on all $x \in R$ | $m_R(x) \ge 1$ ($\bar{m} \approx 1.020\text{–}1.023$, $\kappa_m \approx 1.011$) | $m_{\text{cpr}}(x) \ge 1$ except C6 slice |
| C6 omitted EP bias $B_{\text{omit}}$ | **$0$** (`PROVEN`) | **$0$** (`PROVEN`) | $6.64 \pm 0.88 \times 10^{39}$ (`C7`) |
| 1-phase variance at $q \to 0$ | **$0$** (vanishes cleanly) | Floor $\kappa_{m,L}-1 \approx 0.0108$ (`52×` larger at `S7`!) | Floor $\approx 0.0108$ (+ C7 SE) |
| Post-`N1–N4` Phase-1 variance penalty | **$0\%$** | $+\frac{\kappa_m - 1}{1/\theta - 1} \approx +34\%$ higher Phase-1 variance! | $+34\%$ higher Phase-1 variance |
| Stage-2 variance penalty | **$0\%$** | $+\kappa_m - 1 \approx +1.09\%$ | $+1.09\%$ |
| Needs runtime `calc_mult(x)`? | **No** | Yes (exact $m_R(x)$ evaluator needed) | Yes (`m_cpr`) |

*Monte Carlo confirmation (`COMPUTED`, `mc_verify_estimator_output.txt`):* On a 1,000-position finite universe ($\kappa_L = 1.03001$, $R = 10{,}000$ replicates), at $q = 0$, D1 ($m=1$) achieves $v_{\text{emp}} = 0.000000$, raw urposition HT hits the exact floor $v_{\text{emp}} = 0.030182$ (theory $0.030010$), and urposition difference estimation breaks the floor back to $v_{\text{emp}} = 0.000000$.

---

## 2. Exact Uniform DP-Walk Sampler Specification & Bijection Proof (`PROVEN` + `COMPUTED`)

### 2.1 Exact 256-Bit Zero-Modulo-Bias Rejection Sampler (`PROVEN`)

To draw $r \sim \mathrm{Unif}(\{0, \dots, S - 1\})$ for an arbitrary exact integer $S = |R| < 2^{256}$ (real chess counts satisfy $4.8 \times 10^{44} \le S \le 8.7 \times 10^{45} < 2^{153}$):

1. **PRNG & Chunk Disjointness**: Use `xoshiro256**` (`rotl64(s[1]*5, 7)*9`) seeded from a 64-bit pre-registered master seed via 4 steps of `splitmix64`, identical bit-for-bit to `experiments/016-native-generator/cprgen.cpp:1143-1183` (`C18`, `V-J` matrix-power verified). Chunk $c \in \{0, \dots, K-1\}$ initializes from the master seed and calls `jump()` exactly $c$ times, advancing the generator by $c \cdot 2^{128}$ steps (disjoint non-overlapping streams for up to $2^{128}$ chunks of $2^{128}$ calls each).
2. **Zero-Modulo-Bias Integer Rejection Loop**:
   - Precompute exact bit length $b := \lceil \log_2 S \rceil = (S - 1).\text{bit\_length}()$ (for $S = 1$, return $0$; note for non-powers of 2, $b = S.\text{bit\_length}()$, while for $S = 2^k$, $(S-1).\text{bit\_length}() = k$ achieves zero rejections).
   - Set word count $w := \lceil b / 64 \rceil$ ($w = 3$ for all $2^{128} < S \le 2^{192}$, covering every chess count!) and top-word mask $M_{\text{top}} := 2^{b - 64(w-1)} - 1$.
   - Repeat: draw $u_0, \dots, u_{w-1} \leftarrow \text{next\_u64}()$, form $r := \sum_{j=0}^{w-2} u_j 2^{64j} + (u_{w-1} \ \& \ M_{\text{top}}) 2^{64(w-1)}$ in exact multi-word unsigned integer arithmetic (`U192`/`U256`, zero floating-point operations). If $r < S$, return $r$; else increment `rank_rejections` and repeat.

#### Theorem 2.1 (Exact Uniformity & Expected Efficiency of Rejection Sampler, `PROVEN`)
Assuming ideal uniform 64-bit words, the output $R$ satisfies $\mathbb{P}(R = x) = 1/S$ identically for all $x \in \{0, \dots, S-1\}$ (zero modulo bias), and the number of candidates drawn per accepted rank is $\mathrm{Geometric}(S/2^b)$ with expectation $2^b / S \in [1, 2)$.

*Proof.* Each candidate $C$ is uniform on $\{0, \dots, 2^b - 1\}$ with $2^{b-1} < S \le 2^b$ ($S \ge 2$). By conditioning on the acceptance event $\{C < S\}$ across independent trials, $\mathbb{P}(R = x) = \frac{\mathbb{P}(C = x)}{\mathbb{P}(C < S)} = \frac{1/2^b}{S/2^b} = \frac{1}{S}$, and $\mathbb{E}[\text{trials}] = 2^b / S < 2^b / 2^{b-1} = 2$. $\square$

### 2.2 Exact 5-Layer Top-Down DP-Walk Unranking Algorithm `unrank_R(r)` (`PROVEN`)

Every exact counting DP for chess supersets $R = R_{\text{WTM}} \sqcup \Phi(R_{\text{WTM}})$ decomposes $R$ into a finite deterministic rooted DAG/tree of exact integer counts. Let every internal node $v$ have ordered children $u_1, \dots, u_d$ with strictly positive subtree counts $C(u_j) \in \mathbb{Z}_{> 0}$ satisfying the additive conservation law $C(v) = \sum_{j=1}^d C(u_j)$, and let every Cartesian product node $v = (v_A, v_B)$ satisfy $C(v) = C(v_A) \cdot C(v_B)$.

**Exact 5-Layer Unranking Walk `unrank_R(r)`** (input $r \in \{0, \dots, S-1\}$, integer arithmetic only):

- **Layer 0 — Side to Move (`stm`)**:
  - If $r < |R_{\text{WTM}}|$, set `flip_btm = false`; else set `flip_btm = true` and $r \leftarrow r - |R_{\text{WTM}}|$.
- **Layer 1 — Subcase `(wc, bc, ep)` & King Geometry $g$ (`s_k` or `(s_k, s_K)`)**:
  - Binary-search exact integer prefix sums $P_{c,g} = \sum_{(c',g') < (c,g)} N_{c',g'}$ to find the unique $(c, g)$ with $P_{c,g} \le r < P_{c,g} + N_{c,g}$; set $r \leftarrow r - P_{c,g}$.
  - *(Left-Right Mirror Halving)*: Where symmetry $f \leftrightarrow 7 - f$ maps a left-half king square $f(s_k) \in \{0..3\}$ bijectively to a disjoint right-half square $7 - f(s_k) \in \{4..7\}$, split $N_{c,g}$ into $2 \cdot N_{c,g,\text{left}}$ (flip `lr_mirror = (r >= N_{c,g,left})` and subtract if so, applying $f \leftrightarrow 7-f$ at the end). Disjointness of $\{0..3\}$ and $\{4..7\}$ preserves $m_R = 1$.
- **Layer 2 — Backward-Weighted File-by-File Pawn-Column DP ($f = 0, \dots, 7$)**:
  - Let $\mathcal{A}_f(c, g)$ be the canonical ordered list of valid single-file pawn patterns on file $f$ (obeying fixed castling/EP squares and forbidding local pawn checks on $s_k$), and let $\delta_f(s, p_f)$ be the deterministic transition updating the pawn DP state $s$ (tracking $(w_P, b_P)$, exact opposing-file count $O$ [so each 8-file pawn board is counted **once**, $m_R = 1$!], capture/promotion DFA state $q_{\text{DFA}}$ [e.g., Mode B / sealed bishops], and per-zone pawn-occupied counts).
  - Precompute (or load from Milestone 2's DP tables) the **backward suffix table** $B[f][s]$:
    $$B[8][\sigma] := W_{\text{nonpawn}}(c, g, \sigma), \qquad B[f][s] := \sum_{p_f \in \mathcal{A}_f(c, g)} B[f+1][\delta_f(s, p_f)] \quad (f = 7, \dots, 0), \tag{2.1}$$
    where $W_{\text{nonpawn}}(c, g, \sigma)$ is the exact number of valid non-pawn army + piece placements compatible with terminal pawn state $\sigma$. Check $B[0][s_{\text{init}}] == N_{c,g}$.
  - Walk top-down from $s \leftarrow s_{\text{init}}$: for $f = 0, \dots, 7$, iterate $p_f \in \mathcal{A}_f(c, g)$ in canonical order; let $w = B[f+1][\delta_f(s, p_f)]$; if $r < w$, pick $p_f$, update $s \leftarrow \delta_f(s, p_f)$, and proceed to $f+1$; else $r \leftarrow r - w$.
  - *(Architecture Note — Order A vs Order B)*: If Milestone 2's pawn-column DFA transition $\delta_f$ is parametrized by missing-piece counts $(w_M, b_M)$ (as in `036` Mode B), place $(w_M, b_M)$ (or army $\alpha$) directly above Layer 2 (**Order A**: Layer 1 $\to$ $(w_M, b_M)$ $\to$ backward pawn DP $B_{w_M,b_M}[f][s]$ $\to$ army/zone placement), or if the DFA is army-independent, walk the single backward table $B[f][s]$ first (**Order B**). Both obey the exact same prefix-sum conservation law. In **Order A** when the pawn count and placement count factor as $N_{\text{pawns}}(\sigma) \cdot M_{\text{place}}(\sigma)$, exact integer division `(r_pawn, r_place) = divmod(r, M_place)` decouples the pawn walk (`r_pawn`) from the placement unranker (`r_place`) directly!
- **Layer 3 — Compatible Army $\alpha$ & Zone-Split Selection**:
  - From terminal pawn state $\sigma$ with residual rank $r \in \{0, \dots, W_{\text{nonpawn}}(c, g, \sigma) - 1\}$, scan compatible armies $\alpha = (w_Q, w_R, w_{LB}, w_{DB}, w_N, b_Q, b_R, b_{LB}, b_{DB}, b_N)$ satisfying promotion, bishop-colour, capture, and $O \ge \text{minopp}$ (or DFA acceptance) bounds, subtracting each army's exact placement count until $r < W_{\text{army}}(\alpha)$.
  - Inside $\alpha$, scan valid zone-allocation tuples $\mathbf{k} = (k_{p,z})$ (numbers of each piece type $p$ placed in each disjoint empty-square zone $z \in \{0, \dots, Z-1\}$, e.g., the 5 local-check zones `Z_AO, Z_AD, Z_KN, Z_FL, Z_FD` plus any ray/sealed zones), subtracting $\prod_z \binom{m_z}{k_{1,z}, \dots, k_{t,z}}$ until $r$ selects the unique split $\mathbf{k}$.
- **Layer 4 — Exact Zone Multinomial Unranking (Combinatorial Number System)**:
  - For each zone $z = 0, \dots, Z-1$ in order, peel off zone rank $r_z$ via `divmod(r, suffix_prod[z+1])`.
  - Within zone $z$ of $m_z$ empty squares (in canonical ascending square order), peel off each piece type $j$ via `divmod` against remaining binomial products, and unrank the $k_{j,z}$-subset of the remaining $m'$ squares in $O(m')$ integer comparisons using Pascal's table: iterate square index $i = 0, \dots, m'-1$; if $r_{j,z} < \binom{m'-1-i}{k'-1}$, place piece $j$ on square $i$ and decrement $k'$; else subtract $\binom{m'-1-i}{k'-1}$.
- **Final Symmetry Application**: Apply `lr_mirror` (if active), then apply $\Phi$ if `flip_btm == true`. Output the exact 4-field D1 FEN.

#### Theorem 2.2 (Exact Bijection & Uniformity of `unrank_R`, `PROVEN`)
Let $\mathcal{T}$ be the finite derivation tree of Layers 0–4 where every leaf corresponds to a unique element of $R$ (or a unique urposition $u \in \tilde{R}$ with fiber size $m_R(x)$), and every internal node satisfies additive sum conservation $C(v) = \sum_j C(u_j)$ or Cartesian product conservation $C(v) = \prod_z C(v_z)$. Then:
1. `unrank_R` is a **bijection** from $\{0, \dots, S-1\}$ onto $R$, with exact inverse `rank_R(x)` obtained by summing skipped sibling counts at every additive step and applying mixed-radix accumulation at every Cartesian step.
2. Composed with Theorem 2.1's zero-modulo-bias draw $R \sim \mathrm{Unif}(\{0, \dots, S-1\})$, $X := \mathrm{unrank}_R(R)$ is **strictly uniform** on $R$: $\mathbb{P}(X = x) = 1/S$ for every $x \in R$ (or $\mathbb{P}(\pi(U) = x) = m_R(x)/\tilde{S}$ on an urposition multiset $\tilde{R}$).

*Proof.* By structural induction on tree height $h$. Base case ($h = 0$, leaf): $C(\text{leaf}) = 1$, unique rank $r = 0$ maps bijectively to the unique configuration, and `rank_R` returns $0$. Inductive step:
- *Additive node* $v$ with disjoint child sets $R_1 \sqcup \dots \sqcup R_d$ ($|R_j| = C(u_j)$, $C(v) = \sum_{j=1}^d C(u_j)$): the half-open intervals $[P_j, P_j + C(u_j))$ with $P_j = \sum_{i < j} C(u_i)$ partition $\{0, \dots, C(v)-1\}$ disjointly. Selecting unique $j$ with $r \in [P_j, P_j + C(u_j))$ and passing $r - P_j \in \{0, \dots, C(u_j)-1\}$ to child $u_j$ is bijective by induction, with exact inverse $P_j + \text{rank}(u_j, x)$.
- *Product node* $v = v_1 \times \dots \times v_Z$ ($C(v) = \prod_{z=1}^Z C(v_z)$): exact Euclidean division (`divmod`) by suffix products $\prod_{t > z} C(v_t)$ is the standard mixed-radix bijection $\{0, \dots, C(v)-1\} \leftrightarrow \prod_{z=1}^Z \{0, \dots, C(v_z)-1\}$, and within each zone the combinatorial number system bijection $\{0, \dots, \binom{m}{k}-1\} \leftrightarrow \binom{\{0..m-1\}}{k}$ follows by induction on $m$ via Pascal's identity $\binom{m}{k} = \binom{m-1}{k-1} + \binom{m-1}{k}$.
- Since every distinct 4-field board uniquely determines `(stm, c, g, pawn_columns, army, zone_split, square_subsets)` (no duplicate witness choices when $O$ is tracked deterministically per file), the leaves are pairwise distinct elements of $R$, so `unrank_R` is a bijection onto $R$ and pushes $\mathrm{Unif}(\{0, \dots, S-1\})$ forward to $\mathrm{Unif}(R)$. $\square$

### 2.3 Computational Verification of the DP-Walk Sampler (`COMPUTED`)

Implemented and executed in [`verify_dp_sampler.py`](verify_dp_sampler.py) (raw log: [`verify_dp_sampler_output.txt`](verify_dp_sampler_output.txt); JSON: [`dp_sampler_results.json`](dp_sampler_results.json); capped at `BelowNormal`, affinity `2`):

| Test Suite | Target / Parameters | Result | Status |
|---|---|---|---|
| **1. Exhaustive 5-Layer Toy Chess DP Bijection** | $3\times 4$ board, 5 local-check zones (`AO/AD/KN/FL/FD`), bishop-colour promotions (`wLB=2`, `wDB`, `wN`), identical-piece $\binom{m}{2}$, castling (`K`/`k`), file-by-file $O \ge \text{minopp}$ & capture-DFA, $R = R_{\text{WTM}} \sqcup \Phi(R_{\text{WTM}})$ | `DP = 68,160` (`34,080` WTM + `34,080` BTM, disjoint), `BruteForce = 68,160`, `\|image\| = 68,160` ($m_R \equiv 1$), `image == BruteForce: True`, **`0 / 68,160` `rank(unrank(r)) != r` failures** | **PASS** |
| **2. Toy Uniformity $\chi^2$ (4 jumped chunks)** | $N = 20{,}000$ draws via `xoshiro256**` (`jump()` $\times 0..3$) | $\chi^2_{99} = 83.959$ ($p = 0.8601$); WTM `9,991` (`49.955%`), BTM `10,009` (`50.045%`); obs rej `0.92405` vs theory `0.92300` | **PASS** |
| **3. Adversarial Modulus ($S = 2^8 + 1 = 257$)** | $N = 51{,}400$ draws (worst-case 49.8% rejection) | $\chi^2_{256} = 260.980$ ($p = 0.4020$); obs rej `0.99665` vs theory `0.99222` | **PASS** |
| **4. 150-Bit Real Chess Scale ($S \approx 1.0039\times 10^{45}$)** | $N = 32{,}000$ draws, $b = 150$ bits | 64-bin $\chi^2_{63} = 90.516$ ($p = 0.0132$); obs rej `0.42137` vs theory `0.42172` (expected `1.4217 < 2` calls/draw) | **PASS** |

### 2.4 Specialization to Milestone 2's `SPEC_R.md` ($R_{0A}, R_1, R_2$) & Exact-Normalizing-Constant Dominance (`PROVEN` + `COMPUTED`)

Milestone 2 ([`SPEC_R.md`](../m2_exact/SPEC_R.md)) defines four nested explicit multiplicity-1 D1 supersets $R_{\text{BC}} \supseteq R_0 \supseteq R_{0A} \supseteq R_2 \supseteq \mathcal{L}$ (and $R_0 \supseteq R_1 \supseteq R_2$) with exact `WTM ⊔ flip(WTM)` doubling:
- **$R_{0A}$ (`local_modea`)**: `D1 local` + untruncated 7-role `Mode A` ($\mathrm{minK} \le c$ across ALL $c \in \{0..30\}$, since $\mathrm{minK} \le 6$ universally). Because all transitions are strictly non-negative across the **32 `(wc, bc, fixp)` subcases** (with EP $b_f \in \{1..6\}$ partitioned disjointly into **Branch L** `board[(b_f-1, 5)] = 'P'` vs **Branch R** `board[(b_f+1, 5)] = 'P' ∧ board[(b_f-1, 5)] ≠ 'P'` so two-capturer EP boards have exact multiplicity $m_R = 1$), the 45-state minimized Mode A DFA, and the 5 local-check zones (`AO, AD, KN, FL, FD`), $R_{0A}$ admits **direct zero-rejection `unrank_{R_0A}(r)`** via Section 2.2!
- **Flagship $R_2 = R_1 \cap R_{0A}$ (`exact_ntm_modea`)** and **$R_1$ (`exact_ntm`)**: On `case 000` (`wc=-, bc=-, ep=-`), Milestone 2 computes exact $|R_2|$ and $|R_1|$ via full 8-ray signed inclusion–exclusion ($S_0 - S_1 + S_2 - \dots + S_8$, zero Bonferroni). Because signed inclusion–exclusion mixes positive and negative subtree terms, one does **not** walk signed subtrees directly; instead:
  1. Draw an exact uniform proposal $X \sim \mathrm{Unif}(R_{0A})$ via `unrank_{R_0A}(r)` (or $X \sim \mathrm{Unif}(R_0)$ for $R_1$).
  2. Test the $O(1)$ bitboard predicate: if $X$ lies in `case 000` (or its `flip`) and $K_{\text{far}}(X) > 0$, **reject and redraw**; otherwise **accept** $X \in R_2$.
  - **Exact Uniformity (`PROVEN`)**: Conditioning $X \sim \mathrm{Unif}(R_{0A})$ on $\{X \in R_2\}$ gives $\mathbb{P}(X = x \mid X \in R_2) = \frac{1/|R_{0A}|}{|R_2|/|R_{0A}|} = \frac{1}{|R_2|}$ identically for every $x \in R_2$, with exact known acceptance probability $p_{\text{acc}} = |R_2|/|R_{0A}| = \mathbf{0.60287393}$ (`1.658722` proposals/accepted draw; for $R_1$ from $R_0$, exact $p_{\text{acc}} = |R_1|/|R_0| = \mathbf{0.60829799}$, `1.643931` proposals/draw).

A critical design question arises: *since generating one $R_2$ draw costs $1/p_{\text{acc}} = 1.658722$ walks of $R_{0A}$, is it better to use exact $|R_2|$ via rejection (**Option 1**), or skip rejection and estimate directly on $R_{0A}$ using exact $|R_{0A}|$ (**Option 2**, treating `case 000` $K_{\text{far}} > 0$ as static illegals inside $R_{0A}$)?* The next theorem proves **Option 1 strictly dominates Option 2 at EVERY DP speed**!

#### Theorem 2.3 (Exact-Normalizing-Constant Dominance of Rejection Sampling on $R_2 \subset R_{0A}$, `PROVEN`)
Let $R_2 \subset R_{0A}$ with exact known integers $|R_2|$ and $|R_{0A}|$, exact acceptance rate $p_{\text{acc}} := |R_2|/|R_{0A}| \in (0, 1)$, and Phase-0 survivor set $\mathcal{S} \subseteq R_2$ (`cprgen` static + `N1–N4`).
1. **1-Phase Dominance at Identical Proposal CPU ($N_{\text{prop}}$ walks of $R_{0A}$)**: Let Option 2 average $\mathbf{1}[X_i \in \mathcal{L}]$ over $N_{\text{prop}}$ i.i.d. draws from $R_{0A}$ scaled by $|R_{0A}|$, and let Option 1 average $\mathbf{1}[X_j^{(2)} \in \mathcal{L}]$ over $n_0 = N_{\text{prop}} p_{\text{acc}}$ accepted draws from $R_2$ (identical expected proposal count $N_{\text{prop}}$) scaled by exact $|R_2|$. Then:
   $$\operatorname{RelVar}(\hat{L}_{\text{Opt2}}) - \operatorname{RelVar}(\hat{L}_{\text{Opt1}}) = \frac{1}{N_{\text{prop}}}\!\left(\frac{|R_{0A}|}{L} - 1\right) - \frac{1}{N_{\text{prop}} p_{\text{acc}}}\!\left(\frac{|R_2|}{L} - 1\right) = \frac{1 - p_{\text{acc}}}{N_{\text{prop}} p_{\text{acc}}} > 0. \tag{2.2}$$
2. **DP-Speed-Invariant 3-Phase Phase-0 Dominance**: Let $c_{\text{prop}} := c_{\text{DP}}(R_{0A}) + c_{K_{\text{far}}}$ be the cost per $R_{0A}$ proposal + $K_{\text{far}}$ check, and $c_{\text{post}}$ be the expected remaining Phase-0 cost (cheap rules + `N1–N4`) per $R_2$ draw. Then $C_0^{(2)} = c_{\text{prop}} + p_{\text{acc}} c_{\text{post}}$ and $C_0^{(1)} = c_{\text{prop}}/p_{\text{acc}} + c_{\text{post}} = C_0^{(2)} / p_{\text{acc}}$ identically, while Phase 1 and Phase 2 depend only on $\mathcal{S} \subseteq R_2$ ($V_1 C_1$ and $v_2 C_2$ are 100% invariant). Therefore the Phase-0 cost-variance ratio satisfies:
   $$\frac{V_0^{(1)} C_0^{(1)}}{V_0^{(2)} C_0^{(2)}} = \frac{\frac{1 - p_s^{(1)}}{p_s^{(1)}} \cdot \frac{C_0^{(2)}}{p_{\text{acc}}}}{\frac{1 - p_{\text{acc}} p_s^{(1)}}{p_{\text{acc}} p_s^{(1)}} \cdot C_0^{(2)}} = \frac{1 - |\mathcal{S}|/|R_2|}{1 - |\mathcal{S}|/|R_{0A}|} < 1, \tag{2.3}$$
   **completely independent of $c_{\text{DP}}(R_{0A})$!** (Plugging empirical $|\mathcal{S}| \approx 4.978\times 10^{44}$ and exact $|R_2| = 9.852772\times 10^{44}$, $|R_{0A}| = 1.634301\times 10^{45}$ yields exact ratio $\mathbf{0.7115}$, a **`-28.85%` Phase-0 cost-variance reduction at EVERY DP speed**!)
3. **Free High-Precision Runtime Integrity Gate**: Under fixed accepted count $n_0$, the total number of proposals $N_{\text{prop}} \sim \mathrm{NegBin}(n_0, p_{\text{acc}})$ satisfies $\mathbb{E}[N_{\text{prop}}] = n_0 / p_{\text{acc}}$ and $\operatorname{Var}(N_{\text{prop}}) = n_0(1 - p_{\text{acc}})/p_{\text{acc}}^2$. Hence the exact score statistic
   $$z_{\text{acc}} := \frac{n_0 - p_{\text{acc}} N_{\text{prop}}}{\sqrt{n_0 (1 - p_{\text{acc}})}} \tag{2.4}$$
   has **exact mean $0$ and exact variance $1$** (testing $p_{\text{acc}} = |R_2|/|R_{0A}|$ to relative SE $\sqrt{(1-p_{\text{acc}})/n_0} \approx 2.0\times 10^{-5}$ at $n_0 = 10^9$), simultaneously cross-checking BOTH the non-negative $R_{0A}$ DP-walk unranker AND the signed-IE $|R_2|$ exact counter!

*Proof.* (1) Substitute $|R_2| = p_{\text{acc}}|R_{0A}|$: $\frac{1}{N_{\text{prop}} p_{\text{acc}}}(\frac{p_{\text{acc}}|R_{0A}|}{L} - 1) = \frac{|R_{0A}|}{N_{\text{prop}} L} - \frac{1}{N_{\text{prop}} p_{\text{acc}}}$; subtracting from $\frac{|R_{0A}|}{N_{\text{prop}} L} - \frac{1}{N_{\text{prop}}}$ leaves $\frac{1}{N_{\text{prop}}}(\frac{1}{p_{\text{acc}}} - 1) = \frac{1-p_{\text{acc}}}{N_{\text{prop}} p_{\text{acc}}} > 0$. (2) Immediate from $p_s^{(2)} = |\mathcal{S}|/|R_{0A}| = p_{\text{acc}} p_s^{(1)}$ and exact cancellation of $C_0^{(2)}$ and $p_{\text{acc}}$. (3) Since $N_{\text{prop}} = \sum_{j=1}^{n_0} G_j$ with $G_j \stackrel{\text{i.i.d.}}{\sim} \mathrm{Geom}(p_{\text{acc}})$ ($\mathbb{E}[G_1] = 1/p_{\text{acc}}$, $\operatorname{Var}(G_1) = (1-p_{\text{acc}})/p_{\text{acc}}^2$), $\mathbb{E}[n_0 - p_{\text{acc}} N_{\text{prop}}] = 0$ and $\operatorname{Var}(n_0 - p_{\text{acc}} N_{\text{prop}}) = p_{\text{acc}}^2 \cdot n_0(1-p_{\text{acc}})/p_{\text{acc}}^2 = n_0(1-p_{\text{acc}})$. $\square$

*(Practical chunking note: Because Option 1 uses fixed accepted count $n_{0,c}$ per chunk via rejection loop, $N_{\text{prop},c} \sim \mathrm{NegBin}(n_{0,c}, p_{\text{acc}})$ has $\mathbb{E}[N_{\text{prop},c}] = n_{0,c}/p_{\text{acc}}$ while $n_{0,c}$ stays strictly deterministic, keeping all Theorem 3.1–3.3 finite-sample formulas exact without conditional-denominator bias!)*

**Real 8×8 `SPEC_R.md` Slice Verification (`COMPUTED`, [`verify_spec_r_slice.py`](verify_spec_r_slice.py) $\to$ [`verify_spec_r_slice_output.txt`](verify_spec_r_slice_output.txt), [`spec_r_slice_results.json`](spec_r_slice_results.json)):**

| Real 8×8 `SPEC_R.md` Slice | Exact Structure Tested | Computed Result | Status |
|---|---|---|---|
| **Slice A1 (`R_0A` & `R_2` Rejection)** | Real 8×8 `case 000`, `s_k=a1, wK=h8, wP=1, bP=0, wR=1`, `WTM ⊔ flip`, exact Mode A + 8-ray $K_{\text{far}}$ (incl. pawn blocking on `a`-file!) | `\|R_0A_slice\| = 5,666` (`2,833` WTM $\times 2$), `\|R_2_slice\| = 4,566` (incl. `21` pawn-blocked `a`-file WTM boards), `0` roundtrip fails ($m_R \equiv 1$); `N=50,000` `R_2` rejection draws: `p_acc = 0.80600` vs exact `0.80586`, 50-bin $\chi^2_{49} = 40.420$ ($p = 0.8039$) | **PASS** |
| **Theorem 2.3 MC Dominance** | Slice A1 at identical proposal CPU $N_{\text{prop}} = 2{,}000$, $10{,}000$ replicates | Option 1 (`exact \|R_2\|`) `RelVar`: `6.221e-4` (theory `6.205e-4`) vs Option 2 (`\|R_0A\|`) `7.385e-4` (theory `7.409e-4`); ratio **`0.8424`** vs exact theory **`0.8374`** | **PASS** |
| **Slice B (EP Branch L/R $m_R = 1$)** | Real 8×8 `ep = d6`, `wP=2, bP=1`, Branch L (`c5='P'`) vs Branch R (`e5='P' ∧ c5≠'P'`), `WTM ⊔ flip` | Branch L (WTM) `= 44`, Branch R (WTM) `= 43`, Total `= 174 == BruteForce = 174` (`1` both-capturer `c5+e5` WTM board counted strictly once!), `m_R == 1`, `0` roundtrip fails | **PASS** |

---

## 3. Multi-Phase Pipeline, Exact Variance, Optimal $(\pi_1^*, \pi_2^*)$, and Unknowns Envelope (`PROVEN`)

### 3.1 Pipeline Architecture on Explicit Distinct-D1 Set $R$ ($m_R \equiv 1$, $S = |R|$)

Inside $R \supseteq \mathcal{L}$, sound deterministic filters induce the nested hierarchy:
$$\mathcal{L} \subseteq \mathcal{C} \subseteq \mathcal{S} \subseteq R,$$
where:
- **Phase 0 (Cheap Generation & Deterministic Prefiltering, $n_0$ i.i.d. uniform draws from $R$)**: Draw $X_i \sim \mathrm{Unif}(R)$ via `unrank_R`, apply remaining cheap static rules (`cprgen` rules not already enforced by $R$, cost $\le 0.65\text{ }\mu\text{s}$), and apply `C27` `N1–N4` sound prefilters (`251.7 µs` per static survivor, formally `PROVEN` sound with $0/216{,}173$ + $0/791{,}413$ legal false rejections). Let $S_i := \mathbf{1}[X_i \in \mathcal{S}]$, $M_0 := \sum_{i=1}^{n_0} S_i$, $p_s := |\mathcal{S}|/S$, and per-draw Phase-0 cost $c_0 := c_{\text{DP}} + c_{\text{cheap}} + p_{\text{static}|R} c_{\text{N1-N4}}$.
- **Phase 1 (Texel Stage 1 on Subsample of Phase-0 Survivors, fraction $\pi_1 \in (0, 1]$)**: Select $M_1$ Phase-0 survivors uniformly without replacement (deterministic rule $M_1(M_0) = \max(1, \operatorname{round}(\pi_1 M_0))$ when $M_0 \ge 1$, else $0$; define equivalent raw draws $n_1 := n_0 \pi_1$) and run `texelutil -j 1 proofgame -f` with `TEXEL_PATCH_EP=1, TEXEL_PATCH_NFI=1` (`C9`/`C10` fixed, cost $c_{s1,\text{pf}}$ per survivor). Let $C_j := \mathbf{1}[X_j \in \mathcal{C}]$ (Stage-1 `unknown:` or `legal:`), $C_1 := \sum_{j=1}^{M_1} C_j$, $\theta := |\mathcal{C}|/|\mathcal{S}|$, and $p_c := |\mathcal{C}|/S = p_s \theta$.
- **Phase 2 (C25 Bare-FEN Stage 2 + C37 `cert039` on Subsample of Stage-1 Candidates, fraction $\pi_2 \in (0, 1]$)**: Independently select each Stage-1 candidate $j$ with $\delta_{2,j} \sim \mathrm{Bernoulli}(\pi_2)$ (equivalent raw draws $n_2 := n_0 \pi_1 \pi_2$). Run `C25` bare-FEN `texelutil -j 1 proofgame -f -o` (`TEXEL_PATCH_EP=1`, `TEXEL_PATCH_NFI` unset) + retries + 1-ply `retro.py` fallback, replaying every proof game in `python-chess` (null-move-free, exact 4-field D1 FEN match). Stage-2 `illegal:` verdicts are **never** trusted (rewritten to `unknown:`). Any unresolved candidate enters dual-track settlement (`040` + `041` hardened): Track A extended proof-game search AND Track B `C37` `cert039` + clean-room `verify_cert.py` with independent verifier sign-off (HALT on any A/B conflict). Let $D_{2,j} := \mathbf{1}[X_j \in \mathcal{C} \setminus \mathcal{L}]$, $I_2 := \sum_{j=1}^{M_1} \delta_{2,j} D_{2,j}$, $q_2 := |\mathcal{C} \setminus \mathcal{L}|/|\mathcal{C}|$, and $\tilde{\theta} := |\mathcal{L}|/|\mathcal{S}| = \theta(1 - q_2)$.

*(Special cases: **1-Phase Hybrid** sets $\pi_1 = \pi_2 = 1$; **2-Phase Hybrid** sets $\pi_1 = 1, \pi_2 \in (0, 1]$.)*

### 3.2 Estimators, Exact Finite-Sample Unbiasedness & Variance Dominance (`PROVEN`)

Compare the two natural 3-phase estimators on $R$ ($m_R \equiv 1$):
1. **3-Phase Nested Product Estimator (Recommended Primary)**:
   $$\hat{p}_s := \frac{M_0}{n_0}, \qquad \hat{\tilde{\theta}} := \frac{1}{M_1}\sum_{j=1}^{M_1}\!\left(C_j - \frac{\delta_{2,j}}{\pi_2} D_{2,j}\right) = \frac{C_1}{M_1} - \frac{I_2}{\pi_2 M_1} \quad (\text{0 if } M_0 = 0), \qquad \hat{L}_{\text{3p,nest}} := S \cdot \hat{p}_s \cdot \hat{\tilde{\theta}}. \tag{3.1}$$
2. **3-Phase Bernoulli-Difference Estimator (Alternative)**: Independently draw $\delta_{1,i} \sim \mathrm{Bernoulli}(\pi_1)$ on each Phase-0 survivor and $\delta_{2,i} \sim \mathrm{Bernoulli}(\pi_2)$ on each Phase-1 candidate, forming:
   $$\hat{L}_{\text{3p,diff}} := \frac{S}{n_0}\sum_{i=1}^{n_0}\!\left(S_i - \frac{\delta_{1,i}}{\pi_1}(S_i - C_i) - \frac{\delta_{1,i}\delta_{2,i}}{\pi_1 \pi_2} D_{2,i}\right). \tag{3.2}$$

#### Theorem 3.1 (Exact Finite-Sample Unbiasedness of Both 3-Phase Estimators, `PROVEN`)
For every finite $n_0 \ge 1$ and $\pi_1, \pi_2 \in (0, 1]$, $\mathbb{E}[\hat{L}_{\text{3p,nest}}] = \mathbb{E}[\hat{L}_{\text{3p,diff}}] = L$ **identically** (even including the event $M_0 = 0$!).

*Proof.*
- For $\hat{L}_{\text{3p,nest}}$: Condition on $M_0 = k$. When $k = 0$, $\hat{p}_s = 0$ so $\hat{L}_{\text{3p,nest}} = 0$. For every $k \ge 1$, the $k$ Phase-0 survivors are i.i.d. $\mathrm{Unif}(\mathcal{S})$, so a uniform without-replacement subset of deterministic size $M_1(k) \in \{1, \dots, k\}$ is also i.i.d. $\mathrm{Unif}(\mathcal{S})$. For each selected survivor $j$, $\mathbb{E}[C_j - \frac{\delta_{2,j}}{\pi_2}D_{2,j} \mid M_0 = k] = \mathbb{P}(\mathcal{C}\mid\mathcal{S}) - \mathbb{P}(\mathcal{C}\setminus\mathcal{L}\mid\mathcal{S}) = \tilde{\theta}$. Hence:
  $$\mathbb{E}[\hat{L}_{\text{3p,nest}}] = \sum_{k=1}^{n_0} \mathbb{P}(M_0 = k) \cdot S \frac{k}{n_0} \tilde{\theta} = S \tilde{\theta} \sum_{k=0}^{n_0} \frac{k}{n_0}\mathbb{P}(M_0 = k) = S p_s \tilde{\theta} = L.$$
- For $\hat{L}_{\text{3p,diff}}$: Conditioned on $X_i$, $\mathbb{E}[S_i - \frac{\delta_{1,i}}{\pi_1}(S_i - C_i) - \frac{\delta_{1,i}\delta_{2,i}}{\pi_1\pi_2} D_{2,i} \mid X_i] = S_i - (S_i - C_i) - D_{2,i} = C_i - D_{2,i} = \mathbf{1}[X_i \in \mathcal{L}]$, whose expectation over $X_i \sim \mathrm{Unif}(R)$ is $L/S$. $\square$

#### Theorem 3.2 (Exact Variance Decomposition & Strict Dominance of Nested Product, `PROVEN`)
Define $n_1 := n_0 \pi_1$, $n_2 := n_0 \pi_1 \pi_2$, and the exact relative-variance constants (for $m_R \equiv 1$):
$$v_0 := \frac{1 - p_s}{p_s}, \qquad v_{\text{cond},1} := \frac{1 - \tilde{\theta}}{p_s \tilde{\theta}}, \qquad v_2 := \frac{q_2}{p_s \theta (1 - q_2)^2}, \qquad V_1 := v_{\text{cond},1} - v_2 = \frac{1 - 2q_2 - \theta(1 - q_2)^2}{p_s \theta (1 - q_2)^2}. \tag{3.3}$$
Then (up to $O(1/M_1)$ integer rounding of $M_1(M_0) = \pi_1 M_0$):
1. **Nested Product Exact Relative Variance**:
   $$\operatorname{RelVar}(\hat{L}_{\text{3p,nest}}) = \frac{v_0}{n_0} + \frac{V_1}{n_1} + \frac{v_2}{n_2}, \qquad \text{with } v_0 + V_1 + v_2 = \frac{1 - p_L}{p_L} = \frac{q_R}{1 - q_R}. \tag{3.4}$$
2. **Strict Variance Dominance over Bernoulli-Difference**: For ALL $p_s, \theta \in (0, 1]$, $q_2 \in [0, 1)$, and $\pi_1, \pi_2 \in (0, 1]$,
   $$\operatorname{RelVar}(\hat{L}_{\text{3p,diff}}) - \operatorname{RelVar}(\hat{L}_{\text{3p,nest}}) = \frac{1 - \pi_1}{n_1} \cdot \frac{(1 - \tilde{\theta})^2}{p_s \tilde{\theta}^2} \ge 0, \tag{3.5}$$
   with strict inequality whenever $\pi_1 < 1$ and $\tilde{\theta} < 1$.

*Proof.*
(1) By the Law of Total Variance conditioned on $M_0$:
$$\operatorname{Var}(\hat{L}_{\text{3p,nest}}) = S^2 \tilde{\theta}^2 \operatorname{Var}(\hat{p}_s) + S^2 \mathbb{E}\!\left[\mathbf{1}[M_0 \ge 1]\frac{M_0^2}{n_0^2 M_1(M_0)}\right]\operatorname{Var}\!\left(C_1 - \frac{\delta_{2,1}}{\pi_2} D_{2,1} \,\middle|\, X_1 \in \mathcal{S}\right).$$
Conditioning $C_1 - \frac{\delta_{2,1}}{\pi_2} D_{2,1} = Y_1 + (1 - \frac{\delta_{2,1}}{\pi_2})D_{2,1}$ on $X_1 \in \mathcal{S}$ gives $\tilde{\theta}(1 - \tilde{\theta}) + \frac{1-\pi_2}{\pi_2}\theta q_2$. With $M_1(M_0) = \pi_1 M_0$, $\mathbb{E}[M_0^2/(n_0^2 \pi_1 M_0)] = p_s / n_1$. Dividing by $L^2 = S^2 p_s^2 \tilde{\theta}^2$ yields (3.4), and $v_0 + v_{\text{cond},1} = \frac{1-p_s}{p_s} + \frac{1-\tilde{\theta}}{p_s\tilde{\theta}} = \frac{1}{p_s\tilde{\theta}} - 1 = \frac{1-p_L}{p_L}$.
(2) For $\hat{L}_{\text{3p,diff}}$, since $\{S_i - C_i = 1\}$ (`S1-illegal`, prob $p_{\mathcal{I}_1} = p_s(1-\theta)$) and $\{D_{2,i} = 1\}$ (`S2-illegal`, prob $p_{\mathcal{I}_2} = p_s \theta q_2$) are disjoint, conditioning on $X_i$ gives:
$$\operatorname{Var}(\tilde{Y}_i) = p_L(1 - p_L) + \frac{1 - \pi_1}{\pi_1} p_{\mathcal{I}_1} + \frac{1 - \pi_1 \pi_2}{\pi_1 \pi_2} p_{\mathcal{I}_2}.$$
Dividing by $n_0 p_L^2$ gives $\frac{1}{n_0}\frac{p_L(1-p_L) - p_{\mathcal{I}_1} - p_{\mathcal{I}_2}}{p_L^2} + \frac{1}{n_1}\frac{p_{\mathcal{I}_1}}{p_L^2} + \frac{1}{n_2}\frac{p_{\mathcal{I}_2}}{p_L^2}$. Notice the $1/n_2$ term $\frac{p_{\mathcal{I}_2}}{p_L^2} = v_2$ is identical to (3.4), while at $\pi_1 = 1$ both expressions equal $\frac{1-p_L}{p_L} - v_2 + \frac{v_2}{\pi_2}$. Therefore the difference equals $\left(\frac{1}{n_1} - \frac{1}{n_0}\right)\left(\frac{p_{\mathcal{I}_1}}{p_L^2} - V_1\right)$. Computing the bracket:
$$\frac{p_{\mathcal{I}_1}}{p_L^2} - V_1 = \frac{(1 - \theta) - \theta(1 - 2q_2 - \theta(1 - q_2)^2)}{p_s \theta^2 (1 - q_2)^2} = \frac{1 - 2\theta(1 - q_2) + \theta^2(1 - q_2)^2}{p_s \theta^2(1 - q_2)^2} = \frac{(1 - \tilde{\theta})^2}{p_s \tilde{\theta}^2}.$$
Since $\frac{1}{n_1} - \frac{1}{n_0} = \frac{1 - \pi_1}{n_1}$, identity (3.5) follows identically. $\square$

*(Remark on general urposition multiset $\tilde{R}$ with $m_R \ge 1$: Replacing $v_{\text{cond},1}$ by $\frac{\kappa_{m,c}/(\theta(1-q_2)) - 1}{p_s}$ and $v_2$ by $\frac{q_2 \kappa_{m,c}}{p_s \theta(1-q_2)^2}$ recovers C28 Theorem 4.2 directly, with the $1/m_R$-weighted Phase-0 ratio variant shifting $\kappa_{m,s} - 1$ into $v_0^{(w)} = \frac{\kappa_{m,s}}{p_s} - 1$.)*

### 3.3 Exact Draw-Level & Chunk-Level Variance Estimators (`PROVEN`)

#### Theorem 3.3 (Exact Finite-Sample Unbiased Draw-Level Variance Estimator & Collapse Identity, `PROVEN`)
For $\hat{L}_{\text{3p,nest}} = S \hat{p}_s \hat{\tilde{\theta}}$ on $R$ ($m_R \equiv 1$, $M_1 \ge 2, n_0 \ge 2$), define:
$$\widehat{\operatorname{Var}}(\hat{\tilde{\theta}} \mid M_0) := \frac{\hat{\tilde{\theta}}(1 - \hat{\tilde{\theta}})}{M_1 - 1} + \frac{1 - \pi_2}{\pi_2^2 M_1 (M_1 - 1)} I_2, \tag{3.6}$$
$$\widehat{\operatorname{Var}}(\hat{L}_{\text{3p,nest}}) := S^2 \left[\frac{\hat{p}_s(1 - \hat{p}_s)}{n_0 - 1}\!\left(\hat{\tilde{\theta}}^2 - \widehat{\operatorname{Var}}(\hat{\tilde{\theta}} \mid M_0)\right) + \hat{p}_s^2 \widehat{\operatorname{Var}}(\hat{\tilde{\theta}} \mid M_0)\right]. \tag{3.7}$$
Then:
1. **Exact Finite-Sample Unbiasedness**: Conditional on $M_0$ (with $M_1 \ge 2$), $\mathbb{E}[\widehat{\operatorname{Var}}(\hat{\tilde{\theta}} \mid M_0) \mid M_0] = \operatorname{Var}(\hat{\tilde{\theta}} \mid M_0)$ identically, and unconditionally $\mathbb{E}[\widehat{\operatorname{Var}}(\hat{L}_{\text{3p,nest}})] = \operatorname{Var}(\hat{L}_{\text{3p,nest}})$ (ignoring the astronomically rare event $M_1 < 2$, $\mathbb{P} < 10^{-10^4}$).
2. **Exact Collapse Identity**: At $\pi_1 = 1, \pi_2 = 1$ ($M_1 = M_0, I_2 = 0, \hat{p}_s \hat{\tilde{\theta}} = \hat{p}_L = C_1/n_0$), (3.7) simplifies **identically** to the 1-phase Bernoulli unbiased variance estimator $\frac{S^2 \hat{p}_L (1 - \hat{p}_L)}{n_0 - 1}$.

*Proof.*
(1) Given $M_0$, let $\sigma^2 := \operatorname{Var}(\hat{\tilde{\theta}} \mid M_0) = \frac{\tilde{\theta}(1-\tilde{\theta})}{M_1} + \frac{1-\pi_2}{\pi_2 M_1}\theta q_2$. Then $\mathbb{E}[\hat{\tilde{\theta}}(1-\hat{\tilde{\theta}}) \mid M_0] = \tilde{\theta}(1-\tilde{\theta}) - \sigma^2 = \frac{M_1-1}{M_1}\tilde{\theta}(1-\tilde{\theta}) - \frac{1-\pi_2}{\pi_2 M_1}\theta q_2$. Dividing by $M_1 - 1$ and adding $\frac{M_1}{M_1-1} \cdot \frac{1-\pi_2}{\pi_2^2 M_1^2} I_2$ (whose expectation is $\frac{M_1}{M_1-1}\frac{1-\pi_2}{\pi_2 M_1}\theta q_2$) yields $\frac{\tilde{\theta}(1-\tilde{\theta})}{M_1} + \frac{1-\pi_2}{\pi_2 M_1}\theta q_2 = \sigma^2$ identically. Consequently $\mathbb{E}[\hat{\tilde{\theta}}^2 - \widehat{\operatorname{Var}}(\hat{\tilde{\theta}} \mid M_0) \mid M_0] = (\tilde{\theta}^2 + \sigma^2) - \sigma^2 = \tilde{\theta}^2$, so the unconditional expectation of (3.7) equals $S^2 \tilde{\theta}^2 \mathbb{E}[\frac{\hat{p}_s(1-\hat{p}_s)}{n_0-1}] + S^2 \mathbb{E}[\hat{p}_s^2 \sigma^2] = \operatorname{Var}(\hat{L}_{\text{3p,nest}})$.
(2) At $M_1 = M_0 = n_0 \hat{p}_s$ and $\pi_2 = 1$, collecting the coefficient of $\hat{\tilde{\theta}}(1-\hat{\tilde{\theta}})/(M_0 - 1)$ inside (3.7) yields $\hat{p}_s^2 - \frac{\hat{p}_s(1-\hat{p}_s)}{n_0 - 1} = \frac{\hat{p}_s(n_0 \hat{p}_s - 1)}{n_0 - 1} = \frac{\hat{p}_s(M_0 - 1)}{n_0 - 1}$. Canceling $(M_0 - 1)$ gives $\frac{\hat{p}_s(1-\hat{p}_s)\hat{\tilde{\theta}}^2 + \hat{p}_s \hat{\tilde{\theta}}(1-\hat{\tilde{\theta}})}{n_0 - 1} = \frac{\hat{p}_L(1-\hat{p}_L)}{n_0 - 1}$. $\square$

**Model-Free $K$-Chunk Student-$t$ Cross-Check (`PROVEN`)**: Partitioning the run into $K$ independent jumped chunks ($n_{0,c} = n_0 / K$, per-chunk $M_{1,c} = \max(1, \operatorname{round}(\pi_1 M_{0,c}))$ and independent $\mathrm{Bernoulli}(\pi_2)$ Stage-2 selection) yields i.i.d. unbiased chunk estimates $\hat{L}_c := S \cdot \frac{M_{0,c}}{n_{0,c}} \cdot \hat{\tilde{\theta}}_c$ ($c = 0, \dots, K-1$) with mean $\bar{L} = \frac{1}{K}\sum_{c=0}^{K-1}\hat{L}_c$ and exact model-free unbiased variance estimator
$$\widehat{\operatorname{Var}}_{\text{chunk}}(\bar{L}) = \frac{1}{K(K-1)}\sum_{c=0}^{K-1}(\hat{L}_c - \bar{L})^2, \qquad \mathrm{CI}_{95,\text{chunk}} = \bar{L} \pm t_{K-1,\,0.975}\sqrt{\widehat{\operatorname{Var}}_{\text{chunk}}(\bar{L})}. \tag{3.8}$$

### 3.4 Closed-Form Optimal $(\pi_1^*, \pi_2^*)$, Boundary Collapse & Stage-2 Floor (`PROVEN`)

Let total expected thread-seconds be $C = n_0 C_0 + n_1 C_1 + n_2 C_2$, where $C_0 = c_0$, $C_1 = p_s c_{s1,\text{eff}}$, and $C_2 = p_c c_{s2,\text{eff}}$.

#### Theorem 3.4 (Closed-Form 3-Phase Optimum, Boundary Collapse at $R_{\text{PK}}$, and Stage-2 Information Floor, `PROVEN`)
1. **Interior 3-Phase Optimum ($V_0 > 0, V_1 > 0, v_2 > 0$)**: By 3-term Cauchy–Schwarz on $(\frac{V_0}{n_0} + \frac{V_1}{n_1} + \frac{v_2}{n_2})(n_0 C_0 + n_1 C_1 + n_2 C_2)$, the unique global minimizer of $\operatorname{RelVar} \cdot C$ is:
   $$\pi_1^* = \min\!\left(1,\; \sqrt{\frac{V_1 C_0}{V_0 C_1}}\right), \qquad \pi_2^* = \min\!\left(1,\; \sqrt{\frac{v_2 C_1}{V_1 C_2}}\right), \tag{3.9}$$
   achieving the interior optimum product $(\operatorname{RelVar} \cdot C)^* = \left(\sqrt{V_0 C_0} + \sqrt{V_1 C_1} + \sqrt{v_2 C_2}\right)^2$, where each phase's optimal CPU share equals its optimal variance share.
2. **Boundary Collapse Theorem ($V_1 \le 0 \implies \pi_2^* = 1$)**: Whenever $\theta \ge \frac{1 - 2q_2}{(1 - q_2)^2}$ (equivalently $1 - \theta \le \frac{q_2^2}{(1-q_2)^2}$), we have $V_1 \le 0$: Phase 1 contributes zero positive variance beyond Stage 2, so **$\pi_2^* = 1$** (no Stage-2 subsampling). In particular, for an ideal Stage-1-exact space $R_{\text{PK}}$ ($p_s = p_c = \theta = 1$, $V_0 = 0$, $V_1 = -q_2^2/(1-q_2)^2 < 0$), **pure 1-phase sampling ($\pi_1^* = \pi_2^* = 1$) is globally optimal**!
3. **Stage-2 Information Floor**: For ANY explicit superset $R \supseteq \mathcal{C}$ ($m_R \equiv 1$, unstratified Stage 2), the product $v_2 C_2$ satisfies:
   $$v_2 C_2 = \frac{q_2}{p_c (1 - q_2)^2} \cdot (p_c c_{s2,\text{eff}}) = \frac{q_2}{(1 - q_2)^2} c_{s2,\text{eff}}, \tag{3.10}$$
   which is **100% invariant to $|R|$**. At the ideal limit $R = \mathcal{C}$ ($p_c = 1, c_0 \to 0, \pi_1 = \pi_2 = 1$), $\operatorname{RelVar} \cdot C = \frac{q_2}{1 - q_2} c_{s2,\text{eff}}$, establishing an absolute floor that NO sharper outer superset $R \supseteq \mathcal{C}$ can beat without either (i) Stage-2 stratification (`C28`, `-23%` to `-30%`), (ii) faster Stage-2 proving/certification, or (iii) counting Stage-2 illegals directly! $\square$

### 3.5 Conservative Unknowns Envelope & C11 Systematic Bound (`PROVEN`)

Let $\mathcal{U}$ be the set of Stage-2 candidates still unresolved after `C25` retries/fallback and `C37` `cert039` certification, with cardinality $u := |\mathcal{U}|$. Because $m_R \equiv 1$, every hypothetical illegal subset $S \subseteq \mathcal{U}$ affects $\hat{L}_{\text{3p,nest}}$ and $\widehat{\operatorname{Var}}$ ONLY through $k := |S| \in \{0, \dots, u\}$! Denote the estimate and draw-level SE at $I_{\text{tot}}(k) = I_{2,\text{cert}} + k$ by $\hat{L}(k)$ and $\mathrm{SE}(k)$, where `low` is $k = u$ and `high` is $k = 0$.

#### Lemma 3.5 (Deterministic Unknowns Envelope & C11 One-Sided Shift, `PROVEN`)
Define the composite 95% sampling interval $\mathcal{I}_{95} := [\hat{L}(u) - Z_{95}\mathrm{SE}(u),\; \hat{L}(0) + Z_{95}\mathrm{SE}(0)]$, with per-unknown point decrement $\Delta L := \frac{S \hat{p}_s}{\pi_2 M_1}$ and weight factor $\alpha_0 := \hat{p}_s^2 - \frac{\hat{p}_s(1-\hat{p}_s)}{n_0 - 1} > 0$.
1. **Deterministic Subset Containment**: Let $\Delta \hat{\tilde{\theta}} := \frac{1}{\pi_2 M_1}$. Moving $k \to k+1$ changes $\widehat{\operatorname{Var}}(\hat{L})$ by
   $$\Delta V(k) = S^2 \alpha_0 \left[\frac{1 - \pi_2}{\pi_2^2 M_1(M_1 - 1)} + \frac{\Delta \hat{\tilde{\theta}} \big(2\hat{\tilde{\theta}}(k) - 1 - \Delta\hat{\tilde{\theta}}\big)}{M_1 - 1}\right] - S^2 \frac{\hat{p}_s(1-\hat{p}_s)}{n_0 - 1}\Delta\hat{\tilde{\theta}}\big(2\hat{\tilde{\theta}}(k) - \Delta\hat{\tilde{\theta}}\big).$$
   If for every $k \in \{0, \dots, u-1\}$: (i) $\Delta V(k) \ge 0$ (which holds whenever $\pi_2 \ll 1$ since $\frac{1-\pi_2}{\pi_2^2 M_1(M_1-1)}$ dominates the $O(\frac{1}{\pi_2 M_1^2})$ terms by a factor $\sim M_1 / \pi_2 \gg 10^4$), AND (ii) $\mathrm{SE}(0) \ge \frac{Z_{95}}{2\Delta L} \max_{0 \le k < u} \Delta V(k)$, then **deterministically for EVERY $k \in \{0, \dots, u\}$**:
   $$[\hat{L}(k) - Z_{95}\mathrm{SE}(k),\; \hat{L}(k) + Z_{95}\mathrm{SE}(k)] \subseteq \mathcal{I}_{95}.$$
   *Proof.* Condition (i) implies $\mathrm{SE}(k)$ is monotonically non-decreasing in $k$, while $\hat{L}(k)$ decreases strictly in $k$; hence $\hat{L}(u) - Z_{95}\mathrm{SE}(u) \le \hat{L}(k) - Z_{95}\mathrm{SE}(k)$ for all $k$. For the upper endpoint, concavity of $\sqrt{\cdot}$ gives $\mathrm{SE}(k+1) - \mathrm{SE}(k) \le \frac{\Delta V(k)}{2\,\mathrm{SE}(k)} \le \frac{\Delta V(k)}{2\,\mathrm{SE}(0)} \le \frac{\Delta L}{Z_{95}}$ by (ii), so $\hat{L}(k+1) + Z_{95}\mathrm{SE}(k+1) \le \hat{L}(k) + Z_{95}\mathrm{SE}(k)$ monotonically. $\square$
2. **C11/C12 Stage-1 False-Rejection Systematic Envelope**: Any false rejection by Texel Stage 1 (`C11`/`C12`: joint 95% upper bound $B_{\text{C11}} = 1.65 \times 10^{40}$, i.e. $0.00342\%$ of $L$) can ONLY classify a truly legal position as illegal (never vice versa, because Stage 2 accepts a candidate as legal ONLY via a replayed proof game). Thus Stage-1 bias $b_{\text{S1}} \in [0, B_{\text{C11}}]$ is strictly **one-sided downward** ($\mathbb{E}[\hat{L}] = L - b_{\text{S1}} \le L$). Reporting BOTH the pure sampling interval $\mathcal{I}_{95}$ AND the systematic-adjusted interval
   $$\mathcal{I}_{95}^{\text{sys}} := \left[\hat{L}(u) - Z_{95}\mathrm{SE}(u),\;\; \hat{L}(0) + Z_{95}\mathrm{SE}(0) + B_{\text{C11}}\right] \tag{3.11}$$
   accounts transparently for Stage-1 soundness (`N1–N4` add $0$ systematic bias since they are formally `PROVEN` sound with $0/1{,}007{,}586$ empirical false rejections).

*Monte Carlo confirmation (`COMPUTED`, `mc_verify_estimator_output.txt`):* Verified across $R = 20{,}000$ replicates (`Nested Product` bias `+0.0017%`, `Var_emp/Var_theory = 0.9760`, `E[Var_hat]/Var_theory = 0.9995`, empirical 95% CI coverage **`95.02%`**, `Var(Diff)/Var(Nest) = 1.3876` vs theory `1.3341`, collapse identity error `4.56e-20`, and unknowns envelope Condition (ii) safety margin `6.35x` across all $2^{12}$ subsets).

---

## 4. Empirical Moments & Side-by-Side Projections (`COMPUTED` + `ESTIMATED`)

### 4.1 Raw Saved Data Moments (`COMPUTED`, [`extract_moments_output.txt`](extract_moments_output.txt))

#### A. `pilot1e7` Exact Moments ($n = 10^7$ `cprgen` draws, settled C23)
- Survivors $831{,}706$ ($p_s = 0.0831706$, $\mu_{1,s} = 0.978191$, $\mu_{2,s} = 0.968436$, $\kappa_{m,s} = 1.012099$, mean multiplicity $\bar{m}_s = 1.022295$, distinct-D1 estimate $7.099770 \times 10^{44}$).
- Candidates $564{,}026$ ($p_c = 0.0564026$, $\theta_{\text{ur}} = 0.678156$, $\theta_{\text{D1}} = 0.679391$, $\mu_{1,c} = 0.979973$, $\mu_{2,c} = 0.970843$, $\kappa_{m,c} = 1.010929$, $\bar{m}_c = 1.020436$, distinct-D1 estimate $4.823519 \times 10^{44}$).
- Settled C23 check: $\hat{L} = 4.823004 \times 10^{44}$, $\mathrm{SE} = 6.3016 \times 10^{41}$ (P1 $6.2748 \times 10^{41}$, P2 $5.8032 \times 10^{40}$), $q_{2,\text{unw}} = 1/2851 = 0.0003508$.

#### B. Tromp 1M Nested Superset Ladder — Multiplicity Inflation & Residual Floor (`COMPUTED`)
Directly from `feat1m.tsv.gz` + `sortedRnd1mFENs` + `Texel.out.94903` ($1{,}000{,}000$ draws):

| Nested Superset | Raw 1M Count | $\sum 1/m$ | Urpos Est. | Distinct D1 Est. | $\bar{m}$ (Infl.%) | $\kappa_m$ | $p_L$ (D1) | $q_R$ (D1) | $v_R$ (D1, $m=1$) | $v_R$ (Urpos HT) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `S0_cpr_all` | 1,000,000 | 985,832.29 | 8.7267e45 | 8.6031e45 | 1.0144 (+1.44%) | 1.0078 | 0.05569 | 0.94431 | 16.9574 | 17.0473 |
| `S1_BC` | 606,651 | 594,870.51 | 5.2941e45 | 5.1913e45 | 1.0198 (+1.98%) | 1.0107 | 0.09229 | 0.90771 | 9.8359 | 9.9484 |
| `S2_BC_adjK` | 544,283 | 533,704.06 | 4.7498e45 | 4.6575e45 | 1.0198 (+1.98%) | 1.0107 | 0.10286 | 0.89714 | 8.7217 | 8.8228 |
| `S3_local_033` | 233,274 | 228,437.78 | 2.0357e45 | 1.9935e45 | 1.0212 (+2.12%) | 1.0115 | 0.24032 | 0.75968 | 3.1611 | 3.2100 |
| `S4_ntm_free` | 140,962 | 137,802.75 | 1.2301e45 | 1.2026e45 | 1.0229 (+2.29%) | 1.0125 | 0.39838 | 0.60162 | 1.5101 | 1.5440 |
| `S5_ntm_tm3_free` | 123,032 | 120,179.05 | 1.0737e45 | 1.0488e45 | 1.0237 (+2.37%) | 1.0129 | 0.45680 | 0.54320 | 1.1891 | 1.2204 |
| `S6_all_static` | 82,606 | 80,827.52 | 7.2088e44 | 7.0536e44 | 1.0220 (+2.20%) | 1.0119 | 0.67920 | 0.32080 | 0.4723 | 0.4908 |
| `S7_texel_S1_cand` | 56,023 | 54,909.82 | 4.8890e44 | 4.7918e44 | 1.0203 (+2.03%) | 1.0108 | 0.99979 | 0.00021 | **0.0002** | **0.0111** |
| `S8_legal` | 56,011 | 54,898.32 | 4.8879e44 | 4.7908e44 | 1.0203 (+2.03%) | 1.0108 | 1.00000 | 0.00000 | **0.0000** | **0.0108** |

*Static-survivor (`S6_all_static`) Texel Stage-1 outcome breakdown on 1M (`D1_Est`):* `legal` `4.7908e44` (`67.920%`), `No proof kernel` `1.7549e44` (`24.879%`), `No possible last` `4.5272e43` (`6.418%`), `No extended proof` `3.1496e42` (`0.447%`), `Other` `2.2697e42` (`0.322%`), `manual` `1.0036e41` (`0.014%`).

#### C. `029` `N1–N4` Prefilter & Complexity-Ladder Adjustment (`COMPUTED`)
From `eval_pilot_10chunks.txt` ($83{,}053$ survivors) and `bench_stage1_1500.tsv` ($n = 1{,}500$):
- Full `N1–N4` (`251.73 µs`/surv) rejects `30.00%` of static survivors (`93.21%` of Stage-1 illegals), raising Stage-1 pass rate from $\theta = 0.6781$ to **$\theta_{\text{pf}} = 0.9688$** (`0.9689` in D1 space), shrinking $1 - \theta$ by **`10.30×`**!
- **Honest Stage-1 cost adjustment**: Because `N1–N4` rejects faster-than-average illegals (`21.28 ms` mean vs `25.23 ms` overall), the surviving `70%` (`PASS`) have mean Texel Stage-1 time **`1.0655×`** higher (`26.89 ms` vs `25.23 ms`), scaling Central `40.0 ms` $\to$ **`42.62 ms`** and Dry-run `31.97 ms` $\to$ **`34.06 ms`** per post-prefilter survivor. All projections below apply this exact `1.0655×` adjustment.

#### D. `SPEC_R.md` Exact Predicate Moments & Built-in Mode A Overlap (`COMPUTED`, [`eval_spec_r_moments_output.txt`](eval_spec_r_moments_output.txt) & [`project_hybrid_output.txt`](project_hybrid_output.txt))

Implementing `SPEC_R.md`'s exact predicates (`R_BC`, `R_0`, `R_0A`, `R_1`, `R_2`) directly in [`eval_spec_r_moments.py`](eval_spec_r_moments.py) and evaluating across ALL `1,000,000` Tromp 1M draws (`56,011` proven legal), ALL `83,053` `pilot1e7` chunks `0..9` static survivors (`56,321` S1 candidates, `26,732` S1 illegals), and all `1,500` timed survivors in `029/bench_stage1_1500.tsv` yields:

| `SPEC_R.md` Set | Exact 46-Digit Integer (`COMPUTED`, [`m2_exact_counts.json`](../m2_exact/m2_exact_counts.json)) | Tromp 1M HT D1 Est. (`ESTIMATED`, SE) | Legal Fails (`/56,011`) | $p(\text{S6}_{\text{static}} \mid R)$ | Exact Acceptance $p_{\text{acc}}$ |
|---|---:|---:|---:|---:|---|
| **`R_BC`** (`--d1 --mode bc`) | `5199514917152395474130778019660126160708328314` (`5.199515e45`) | `5.19126e45 ± 4.237e42` | **`0`** | `0.13587` | — |
| **`R_0`** (`--d1 --mode local`) | `1998301650993032394156371050629626045833816398` (`1.998302e45`) | `1.99351e45 ± 3.641e42` | **`0`** | `0.35383` | `1.000` (direct non-neg DP) |
| **`R_0A`** (`--d1 --mode local_modea`) | `1634300578981094429826791054758765077875748618` (`1.634301e45`) | `1.62866e45 ± 3.379e42` | **`0`** | `0.35307` | `1.000` (direct 45-state DP) |
| **`R_1`** (`--d1 --mode exact_ntm`) | `1215562875469655780634318851823800906663725238` (`1.215563e45`) | `1.21097e45 ± 2.999e42` | **`0`** | `0.58247` | **`0.60829799`** from $R_0$ (`1.643931` walks/draw) |
| **`R_2`** (`--d1 --mode exact_ntm_modea`) | **`985277214587862047462011545154379649487140090`** (`9.852772e44`) | `9.81262e44 ± 2.740e42` | **`0`** | `0.58601` | **`0.60287393`** from $R_{0A}$ (`1.658722` walks/draw) |

**Three key empirical discoveries (`COMPUTED`):**
1. **Zero False Exclusions & 1M Consistency**: `R_2` (and Mode A) rejects **`0 / 56,011`** proven legal positions on Tromp 1M AND **`0 / 56,321`** Stage-1 candidates on `pilot1e7` chunks `0..9`. Every 1M HT D1 estimate sits within `[-1.95, -1.32]` SE of Milestone 2's exact 46-digit integer (consistent with Tromp 1M's known C18 `~-1.5 SE` baseline fluctuation).
2. **Built-in Untruncated `Mode A` Eliminates 56.7% of All Texel Stage-1 Illegals Before `N1–N4` Even Runs**: On `pilot1e7` chunks `0..9`, `Mode A` rejects **`15,166 / 83,053` (`18.26%`)** of `cprgen` static survivors = **`15,166 / 26,732` (`56.73%`)** of ALL Texel Stage-1 illegals (`13,543` `No proof kernel`, `1,489` `No possible last move,`, `97` `Other`, `32` `forced:`, `5` `No possible last move`). This reduces static survivors inside $R_2$ to `81.65%` of D1 `S6` and raises pre-`N1–N4` distinct-D1 $\theta$ from `67.94%` $\to$ **`83.22%`**!
3. **Mode A Overlap & Stage-1 Complexity-Ladder Cost (`029/bench_stage1_1500.tsv`)**: Mode A rejects `278 / 1,500` (`18.53%`), with **`0` rejections beyond `N1–N4`** (confirming $\text{Mode A} \subseteq \text{N3a} \subseteq \text{N1–N4}$) and **`0` unknowns** rejected. Because Mode-A rejects are fast Stage-1 illegals (`15.010 ms` mean vs `25.235 ms` overall), Mode-A survivors without `N1–N4` cost **`1.0922×`** mean Stage-1 time (`27.561 ms / 25.235 ms`), and mean `N1–N4` prefilter time on Mode-A survivors is `251.77 µs/surv` (virtually identical to `251.73 µs`).

---

### 4.2 Side-by-Side Comparison Tables (`ESTIMATED`, locked to exact M2 counts in [`project_hybrid_output.txt`](project_hybrid_output.txt))

All rows below are locked directly to Milestone 2's exact 46-digit integers ([`m2_exact_counts.json`](../m2_exact/m2_exact_counts.json): `|R_0A|`, `|R_1|`, and flagship `|R_2|`). Rows `5a–5c` reflect Milestone 1's `PROVEN` result ([`GAP_AND_PROOFKERNEL.md`](../m1_gap/GAP_AND_PROOFKERNEL.md) §2) that bare `ProofKernel` and `ExtProofKernel` are 100% invariant to non-pawn piece squares (modulo sealed back-rank bishops / `{d8,f8}` castling), making future `R_PK` exact counting theoretically well-posed.

#### Table 4.1: Central Regime (`40.0 ms` S1, `33.31 s` S2), Pilot $q_2 = 1/2851$ (`0.0351%`), 4 Wall-Days @ 12 Threads

| Design | CPU Spd vs `018` | 4d $\pm 95\%$ CI | vs Öst | CPU split (P0/P1/P2)% | $\pi_1^*$ | $\pi_2^*$ | $\mathbb{E}[\text{hard}]$ | Days @ $\pm 0.0802\%$ | Days @ $\pm 0.025\%$ | Days @ $\pm 0.010\%$* |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `1a.` `018` 2P `cprgen` (`big9e8`, $\pi=0.001$) | `1.00×` | `±0.0335%` | `2.40×` | `0.2 / 63.8 / 36.0` | `1.0000` | `0.00100` | `15.7` | `0.70` | `7.18` | `44.91` |
| `1b.` `018` 2P `cprgen` (optimal $\pi^*$) | `1.01×` | `±0.0333%` | `2.41×` | `0.2 / 68.4 / 31.4` | `1.0000` | `0.00081` | `13.7` | `0.69` | `7.11` | `44.50` |
| `2a.` `038` 4-feat CV (on `big9e8`, $\pi=0.001$) | `1.50×` | `±0.0274%` | `2.93×` | `0.7 / 63.5 / 35.8` | `1.0000` | `0.00100` | `15.7` | `0.47` | `4.79` | `29.96` |
| `3a.` `030` 3P `cprgen` (plain, C28) | `1.80×` | `±0.0249%` | `3.22×` | `3.9 / 54.1 / 42.0` | `0.0390` | `0.00137` | `18.3` | `0.39` | `3.98` | `24.89` |
| `3b.` `030` 3P `cprgen` + P1+S2 Strat (C28) | `2.41×` | `±0.0216%` | `3.71×` | `4.8 / 52.6 / 42.6` | `0.0309` | `0.00143` | `30.1` | `0.29` | `2.98` | `18.67` |
| `3c.` 3P `cprgen` + `029` `N1–N4` in P0 (no DP) | **`4.00×`** | `±0.0167%` | `4.79×` | `12.8 / 24.7 / 62.5` | `0.0238` | `0.00333` | `27.3` | `0.17` | `1.79` | `11.23` |
| `4-Opt2.` Hybrid 3P on `R_0A` direct ($c_{\text{DP}}=50\text{ }\mu\text{s}$) | `4.56×` | `±0.0157%` | `5.11×` | `11.0 / 22.7 / 66.4` | `0.0223` | `0.00386` | `29.0` | `0.15` | `1.57` | `9.84` |
| `4-R1.` Hybrid 3P on M2 `R_1` + `N1–N4` P0 | `4.54×` | `±0.0157%` | `5.10×` | `11.2 / 22.6 / 66.2` | `0.0268` | `0.00386` | `28.9` | `0.15` | `1.58` | `9.88` |
| `4a.` Hybrid 1P on M2 `R_2` (all draws $\to$ S2) | `0.01×` | `±0.3973%` | `0.20×` | `0.0 / 0.1 / 99.9` | `1.0000` | `1.00000` | `43.6` | `98.10` | `1010.06` | `6312.89` |
| `4b0.` Hybrid 2P on M2 `R_2` (NO `N1–N4`, built-in MA) | `1.64×` | `±0.0262%` | `3.06×` | `0.2 / 60.1 / 39.7` | `1.0000` | `0.00104` | `17.4` | `0.43` | `4.39` | `27.43` |
| `4b.` Hybrid 2P on M2 `R_2` + `N1–N4` | `1.81×` | `±0.0249%` | `3.22×` | `0.6 / 57.6 / 41.8` | `1.0000` | `0.00096` | `18.2` | `0.39` | `3.97` | `24.81` |
| `4c0.` Hybrid 3P on M2 `R_2` (NO `N1–N4`, built-in MA) | **`2.75×`** | `±0.0202%` | `3.97×` | `3.7 / 44.8 / 51.6` | `0.0400` | `0.00181` | `22.5` | `0.25` | `2.61` | `16.29` |
| **`4c.` Hybrid 3P on M2 `R_2` + `N1–N4` P0 ($c_{\text{DP}}=50\text{ }\mu\text{s}$)** | **`4.72×`** | **`±0.0154%`** | **`5.20×`** | `9.4 / 23.1 / 67.5` | `0.0264` | `0.00386` | `29.5` | **`0.15`** | **`1.52`** | **`9.50`** |
| **`4d.` Hybrid 3P on M2 `R_2` + `N1–N4` + S2 Pawns** | **`5.60×`** | **`±0.0142%`** | **`5.67×`** | `10.2 / 25.1 / 64.6` | `0.0264` | `0.00339` | `45.7` | **`0.12`** | **`1.28`** | **`8.01`** |
| `5a.` Proj Hybrid 3P on `R_barePK` (`~5.33e44`, `N4` P0) | `7.13×` | `±0.0125%` | `6.40×` | `2.4 / 14.6 / 83.0` | `0.0161` | `0.00736` | `36.2` | `0.10` | `1.01` | `6.29` |
| **`5b.` Proj Hybrid 1P on `R_PK_ideal` (Stage-2 floor)** | **`10.36×`** | **`±0.0104%`** | **`7.71×`** | `0.0 / 0.0 / 100.0` | `1.0000` | `1.00000` | `43.7` | **`0.07`** | **`0.69`** | **`4.33`** |
| `5c.` Proj Hybrid 1P on `R_PK_ideal` + S2 Pawns† | `13.42×` | `±0.0091%` | `8.77×` | `0.0 / 0.0 / 100.0` | `1.0000` | `1.00000` | `70.7` | `0.05` | `0.53` | `3.34` |

*\*Systematic caveat at $\pm 0.010\%$ ($\mathrm{SE} = 2.46\times 10^{40}$): C11's Stage-1 false-rejection upper bound ($1.65 \times 10^{40}$) equals $0.67\,\mathrm{SE}$; pushing sampling error below $\pm 0.015\%$ requires auditing/tightening Texel Stage-1 soundness or replacing Stage 1 with a proven-sound `R_PK` count.*  
*†Row `5c` stratification note: Because $\pi_2 = 1$ at the pure 1-phase `R_PK_ideal` optimum, Stage-2 pawn stratification is realized via **direct 1-phase Neyman allocation across the exact DP pawn-count strata $|R_{\text{PK},h}|$** ($n_h \propto |R_{\text{PK},h}|\sqrt{q_{2,h}(1-q_{2,h})}$, summing $\hat{L} = \sum_h |R_{\text{PK},h}|(1 - \hat{q}_{2,h})$), rather than $\pi_h > 1$ subsampling.*

#### Table 4.2: Sensitivity Across Timing Regimes & $q_2$ (4 Wall-Days @ 12 Threads, `ESTIMATED`)

| Design | Central $q_2 = 0.035\%$ | Central $q_2 = 0.080\%$ | Dry-run $q_2 = 0.035\%$ | Dry-run $q_2 = 0.080\%$ |
|---|---|---|---|---|
| `1a.` `018` `big9e8` ($\pi=0.001$) | `1.00×` (`±0.0335%`) | `1.00×` (`±0.0389%`) | `1.00×` (`±0.0282%`) | `1.00×` (`±0.0328%`) |
| `2a.` `038` 4-feat CV | `1.50×` (`±0.0274%`) | `1.33×` (`±0.0338%`) | `1.50×` (`±0.0231%`) | `1.32×` (`±0.0285%`) |
| `3b.` `030` 3P + P1+S2 Strat | `2.41×` (`±0.0216%`) | `2.19×` (`±0.0263%`) | `2.45×` (`±0.0180%`) | `2.32×` (`±0.0215%`) |
| `3c.` 3P `cprgen` + `N1–N4` P0 | `4.00×` (`±0.0167%`) | `3.10×` (`±0.0221%`) | `4.30×` (`±0.0136%`) | `3.47×` (`±0.0176%`) |
| `4-Opt2.` Hybrid 3P (`R_0A` direct) | `4.56×` (`±0.0157%`) | `3.43×` (`±0.0210%`) | `5.00×` (`±0.0126%`) | `3.91×` (`±0.0166%`) |
| `4-R1.` Hybrid 3P (M2 `R_1` + `N1–N4`) | `4.54×` (`±0.0157%`) | `3.42×` (`±0.0210%`) | `4.97×` (`±0.0127%`) | `3.89×` (`±0.0166%`) |
| `4c0.` Hybrid 3P (M2 `R_2`, NO `N1–N4`) | `2.75×` (`±0.0202%`) | `2.32×` (`±0.0255%`) | `2.91×` (`±0.0165%`) | `2.56×` (`±0.0205%`) |
| **`4c.` Hybrid 3P (M2 `R_2`) + `N1–N4` P0** | **`4.72×`** (`±0.0154%`) | **`3.52×`** (`±0.0207%`) | **`5.22×`** (`±0.0124%`) | **`4.04×`** (`±0.0163%`) |
| **`4d.` Hybrid 3P (M2 `R_2`) + `N1–N4` + S2 Pawns** | **`5.60×`** (`±0.0142%`) | **`4.27×`** (`±0.0188%`) | **`6.11×`** (`±0.0114%`) | **`4.84×`** (`±0.0149%`) |
| `5b.` Proj Hybrid 1P (`R_PK_ideal`) | **`10.36×`** (`±0.0104%`) | **`6.12×`** (`±0.0157%`) | **`13.34×`** (`±0.0077%`) | **`7.88×`** (`±0.0117%`) |

#### Table 4.3: DP-Walk Sampler Speed Sensitivity — Option 1 (`R_2` from `R_0A`) vs Option 2 (`R_0A` Direct) vs `3P cprgen + N1–N4` (Central, $q_2 = 1/2851$)

| $c_{\text{DP}}(R_{0A})$ ($\mu\text{s}$/walk) | `R_2` Spd vs `018` | `R_0A` Spd vs `018` | `P0_ratio(R2/R0A)` | `R_2` vs `3P cpr+N1N4` | `R_2` 4d $\pm 95\%$ CI | `R_2` CPU (P0/P1/P2)% |
|---:|---:|---:|---:|---:|---:|---:|
| `10 µs` | `4.86×` | `4.72×` | **`0.7115`** | **`1.215×`** (`+21.5%`) | `±0.0152%` (`5.28×` Öst) | `8.1 / 23.4 / 68.5` |
| `25 µs` | `4.80×` | `4.65×` | **`0.7115`** | **`1.201×`** (`+20.1%`) | `±0.0153%` (`5.25×` Öst) | `8.6 / 23.3 / 68.1` |
| `50 µs` | **`4.72×`** | `4.56×` | **`0.7115`** | **`1.180×`** (`+18.0%`) | **`±0.0154%`** (`5.20×` Öst) | `9.4 / 23.1 / 67.5` |
| `100 µs` | `4.58×` | `4.40×` | **`0.7115`** | **`1.144×`** (`+14.4%`) | `±0.0157%` (`5.12×` Öst) | `10.8 / 22.7 / 66.5` |
| `250 µs` | `4.26×` | `4.05×` | **`0.7115`** | `1.065×` (`+6.5%`) | `±0.0162%` (`4.94×` Öst) | `13.9 / 21.9 / 64.1` |
| `500 µs` | `3.91×` | `3.66×` | **`0.7115`** | `0.976×` (`-2.4%`) | `±0.0169%` (`4.73×` Öst) | `17.6 / 21.0 / 61.4` |
| `1000 µs` | `3.46×` | `3.18×` | **`0.7115`** | `0.864×` (`-13.6%`) | `±0.0180%` (`4.45×` Öst) | `22.5 / 19.7 / 57.8` |

**Honest engineering verdict (`ESTIMATED`):**
- Building a fast native C++ `R_0A` DP-walk sampler with `K_far == 0` rejection onto Milestone 2's flagship **`R_2`** ($c_{\text{DP}}(R_{0A}) \lesssim 100\text{ }\mu\text{s}$) delivers **`4.58×–4.86×`** total speedup over `018` `big9e8` (`5.60×` with S2 Pawn Strat; **`5.22×–6.11×`** in Dry-run idle), outperforming `3P cprgen + N1–N4` by **`+14.4%–+21.5%`** (eliminating $\kappa_m - 1$, $B_{\text{omit}}$, and cutting $v_0$ $16\times$) — provided the `R_0A` walk stays below **`~425 µs`/walk** (`~705 µs` per accepted `R_2` draw)!
- Even WITHOUT running `N1–N4` at all, `R_2`'s built-in untruncated `Mode A` already pushes 3-phase Hybrid to **`2.75×` (`±0.0202%`)**, beating `030` 3P + P1+S2 Strat (`2.41×`) cleanly!
- Because Stage 2 becomes **65%–76% of optimal CPU** once `3P + N1–N4` is active, the biggest remaining leaps toward `10×+` are: (1) Stage-2 pawn stratification (`+18.6%` total CPU immediately: `4.72×` $\to$ `5.60×`), (2) counting `ProofKernel` (`R_PK`, backed by Milestone 1's `PROVEN` non-pawn-square invariance $\implies 7\times\text{–}13\times$), and (3) faster Stage-2 proving + Stage-1 soundness auditing.

---

## 5. Pre-Registration Blueprint (Ready to Freeze Post-`big9e8`)

This section provides the self-contained, pre-registration-ready protocol for a future post-`big9e8` Hybrid Estimator run on Milestone 2's verified explicit set `R`. **No parameter below may be tuned after inspecting Phase-1 or Phase-2 run outputs.**

### 5.1 Frozen Configuration Schema (`hybrid_prereg.json`)
```json
{
  "schema_version": "1.2",
  "run_id": "hybrid_R2_v1",
  "target_space": {
    "spec_doc": "experiments/044-hybrid-bound/m2_exact/SPEC_R.md",
    "counts_json": "experiments/044-hybrid-bound/m2_exact/m2_exact_counts.json",
    "spec_sha256": "<FILL_AT_FREEZE>",
    "proposal_set": "R_0A (D1 local + untruncated 7-role Mode A, 45-state non-negative DP)",
    "target_set": "R_2 = R_1 cap R_0A (case 000 exact 8-ray K_far=0 + Mode A, zero Bonferroni)",
    "sampling_method": "exact_unrank_R0A + reject_case000_Kfar_gt_0 (Theorem 2.3 Option 1)",
    "multiplicity_mode": "distinct_D1_m1",
    "ep_tables": "head_e7882b7_branch_LR_disjoint",
    "S_R0A_exact_decimal": "1634300578981094429826791054758765077875748618",
    "S_R0A_wtm_exact_decimal": "817150289490547214913395527379382538937874309",
    "S_R2_exact_decimal": "985277214587862047462011545154379649487140090",
    "S_R2_wtm_exact_decimal": "492638607293931023731005772577189824743570045",
    "R0A_rejection_bits_b": 151,
    "R0A_rejection_u64_words_w": 3,
    "R0A_rejection_top_mask_hex": "0x7fffff",
    "p_acc_exact_decimal": "0.60287393"
  },
  "rng_and_chunks": {
    "prng": "xoshiro256**_splitmix64_jump2p128",
    "master_seed_p0": 2026121501,
    "p1_subsample_seed": 2026121502,
    "p2_bernoulli_seed": 2026121503,
    "n_chunks_K": 400,
    "accepted_R2_draws_per_chunk_n0c": 2500000,
    "total_accepted_R2_n0": 1000000000
  },
  "allocation": {
    "phase0_prefilter": "remaining_cheap_static + C27_N1_N4_full (Mode A already enforced by R_2)",
    "pi1": 0.0264,
    "pi1_rule": "per_chunk_uniform_without_replacement_M1c=max(1,round(pi1*M0c))",
    "pi2": 0.00386,
    "pi2_stratification": "none (primary); optional pre-registered EB-pawn S2 weights as secondary"
  },
  "binaries_sha256": {
    "dp_sampler_R0A_exe": "<FILL_AT_FREEZE>",
    "dp_tables_R0A_bin": "<FILL_AT_FREEZE>",
    "prefilters_029_exe": "<FILL_AT_FREEZE>",
    "texelutil_patched_exe": "<FILL_AT_FREEZE>",
    "cert039_engine_exe": "<FILL_AT_FREEZE>",
    "verify_cert_039_py": "<FILL_AT_FREEZE>"
  },
  "texel_env": {
    "stage1": {"TEXEL_PATCH_EP": "1", "TEXEL_PATCH_NFI": "1", "args": "-j 1 proofgame -f"},
    "stage2": {"TEXEL_PATCH_EP": "1", "TEXEL_PATCH_NFI": "UNSET", "args": "-j 1 proofgame -f -o"}
  }
}
```
*(Note: With $n_0 = 10^9$ accepted $R_2$ draws at exact $p_{\text{acc}} = 0.60287393$ [$\mathbb{E}[N_{\text{prop}}] = 1.6587\times 10^9$ $R_{0A}$ proposals], $p_s \approx 0.505$, $\pi_1 = 0.0264$, $\pi_2 = 0.00386$, expected workload is $M_1 \approx 1.33\times 10^7$ Stage-1 calls and $M_2 \approx 49{,}900$ Stage-2 calls $\approx 3.9\text{–}4.1$ wall-days on 12 threads, projecting $\pm 0.0154\%$ settled 95% CI, $5.20\times$ narrower than Österlund! Once `@verifier-exact` signs off on `R_1`/`R_2` and the native C++ `dp_sampler_R0A_exe` is compiled and timed, freeze all SHA-256 hashes before starting Phase 0.)*

### 5.2 Exact Pre-Registered Diagnostic Gates (Run Before Unblinding Point Estimate)
1. **Bit-exact DP & Sampler Verification Gate (Hard Fail)**: Verify `dp_tables_R0A_bin` SHA-256 matches Milestone 2's verified exact integer $|R_{0A}| = 2|R_{0A}^{\text{WTM}}|$; re-verify `rank_{R_0A}(unrank_{R_0A}(r)) == r` on `10,000` sampled ranks across chunks (`0` mismatches); verify `0` accepted outputs violate any defining predicate of `SPEC_R.md` for $R_2$ (including exact $K_{\text{far}} = 0$ on `case 000` and $\mathrm{minK} \le c$).
2. **Free `p_acc` Sampler-vs-Counter Consistency Gate (Theorem 2.3, Hard Fail)**: Across all chunks, let $N_{\text{prop}} = \sum_{c=0}^{K-1} N_{\text{prop},c}$ be total $R_{0A}$ proposals needed to reach fixed $n_0$ accepted $R_2$ draws, and evaluate the exact Negative-Binomial score statistic (Eq. 2.4) against Milestone 2's exact rational $p_{\text{acc}} = |R_2|/|R_{0A}|$: $z_{\text{acc}} = (n_0 - p_{\text{acc}} N_{\text{prop}}) / \sqrt{n_0 (1 - p_{\text{acc}})}$ (exact mean $0$, exact variance $1$). **`PASS`**: $|z_{\text{acc}}| \le 3.5$; **`FAIL`**: $|z_{\text{acc}}| > 4.5 \implies$ **HALT** (simultaneously guards against bugs in the $R_{0A}$ unranker OR the signed-IE $|R_2|$ counter!).
3. **Phase-0 Uniformity & Marginal Balance Gate**: Compare empirical chunk-pooled counts of $R_{0A}$ proposals against exact known $R_{0A}$ DP marginals (`stm` 50/50 $z$-test, 32 `(wc, bc, fixp)` subcases $\chi^2_{31}$, and 32 left-half `case 000` king squares $\chi^2_{31}$). **`PASS`**: $\max|z| \le 3.5$ and all $\chi^2$ $p \ge 10^{-3}$; **`FAIL`** ($\max|z| > 4.5$ or $p < 10^{-4}$): **HALT** and debug sampler before publishing!
4. **Chunk-Consistency Gate**: Check $K$-chunk Student-$t$ SE vs draw-level SE (expected ratio $\in [0.85, 1.15]$) and lag-1 chunk autocorrelation $|r_1| < 3/\sqrt{K}$.

### 5.3 Exact Estimator, Stopping & Dual-Track Settlement Protocol
1. **Stopping Rule**: The run terminates ONLY when all $K$ chunks complete Phase 0, Phase 1, and Phase 2 (no early stopping based on interim $\hat{L}$!).
2. **Primary Headline Estimator**: Compute exact-`Fraction` global pooled $\hat{L}_{\text{3p,nest}}$ (Eq. 3.1) and draw-level SE (Eq. 3.6–3.7), cross-checked against $K$-chunk mean $\bar{L}$ and Student-$t_{K-1}$ SE (Eq. 3.8).
3. **Strict C25 / C37 / `041` Settlement Rules**:
   - **Legal**: Accepted ONLY via a `python-chess`-replayed null-move-free proof game from $S_0$ to the exact 4-field D1 FEN.
   - **Stage-2 `illegal:`**: NEVER trusted; always rewritten to `unknown:`.
   - **Hard-Unknown Settlement**: For every automatic Stage-2 unknown, run **BOTH** Track A (extended proof-game search with explicit wall-time cap + predecessor fallback) **AND** Track B (`C37` `cert039` + clean-room `verify_cert.py` + independent verifier sign-off + positive near-miss controls per `experiments/041-review-c36-c37/checklist_notes.md`). **HARD HALT** on any A/B conflict!
   - **Reporting**: Report (a) Automatic interval $\mathcal{I}_{95}^{\text{auto}}$ (all automatic unknowns bounded both ways via Lemma 3.5, with runtime check of Conditions (i)–(ii)), (b) Verified Settled interval $\mathcal{I}_{95}^{\text{settled}}$, and (c) Systematic-adjusted interval $\mathcal{I}_{95}^{\text{sys}}$ adding $+B_{\text{C11}} = +1.65 \times 10^{40}$ to the upper bound (Eq. 3.11). In any short pilot or diagnostic run where the settled Stage-2 illegal count satisfies $I_2 \le 2$, apply an exact Clopper–Pearson (binomial/Poisson upper-tail) floor on the Stage-2 illegal-rate term in $\mathcal{I}_{95}^{\text{settled}}$ so discrete small-count discreteness never causes Wald under-coverage.

---

## 6. Artifact & Verification Log Inventory

All scripts ran via `D:\tools\venv\Scripts\python.exe -B -I`, capped at `PriorityClass = BelowNormal`, `ProcessorAffinity = 2` (logical CPU 1), with live `Get-Process` verification logged in [`cpu_cap_verification.log`](cpu_cap_verification.log). Zero `.exe` or `__pycache__` files exist in the repository; `D:\tools\runs\big9e8` was never touched.

- [`extract_moments.py`](extract_moments.py) $\to$ [`extract_moments_output.txt`](extract_moments_output.txt), [`empirical_moments.json`](empirical_moments.json)
- [`verify_dp_sampler.py`](verify_dp_sampler.py) $\to$ [`verify_dp_sampler_output.txt`](verify_dp_sampler_output.txt), [`dp_sampler_results.json`](dp_sampler_results.json)
- [`mc_verify_estimator.py`](mc_verify_estimator.py) $\to$ [`mc_verify_estimator_output.txt`](mc_verify_estimator_output.txt), [`mc_verify_results.json`](mc_verify_results.json)
- [`eval_spec_r_moments.py`](eval_spec_r_moments.py) $\to$ [`eval_spec_r_moments_output.txt`](eval_spec_r_moments_output.txt), [`spec_r_moments.json`](spec_r_moments.json)
- [`verify_spec_r_slice.py`](verify_spec_r_slice.py) $\to$ [`verify_spec_r_slice_output.txt`](verify_spec_r_slice_output.txt), [`spec_r_slice_results.json`](spec_r_slice_results.json)
- [`project_hybrid.py`](project_hybrid.py) $\to$ [`project_hybrid_output.txt`](project_hybrid_output.txt), [`hybrid_projections.json`](hybrid_projections.json)
- [`cpu_cap_verification.log`](cpu_cap_verification.log)
