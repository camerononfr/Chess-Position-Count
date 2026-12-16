# Experiment 030: Mathematical & Empirical Sampling Design for the Next Run

**Task**: Side-session Task 2(b) — rigorous mathematical & empirical evaluation of sampling designs for estimating the number of legal chess positions $L$ from saved pilot (`pilot1e7`), dry-run (`s6_dryrun`), and Tromp 1M/2M + Österlund datasets.  
**Full algebraic proofs**: [`math.md`](math.md) (every theorem proved from first principles).  
**Epistemic labels**: Every claim below is explicitly labeled `PROVEN` / `COMPUTED` / `ESTIMATED` / `CONJECTURED`.

---

## Executive Summary (Headline Findings)

1. **Current 2-phase allocation ($\pi = 0.001$) is nearly minimax-optimal** (`PROVEN` formula + `COMPUTED`/`ESTIMATED` values):
   - For post-manual-settlement MSE/CI, the exact Lagrange/Cauchy–Schwarz optimum is $\pi^*_{\text{settled}}(q) = \sqrt{\frac{V_b(q) c_1}{V_a(q) c_2}}$, where Stage-2 CPU share equals Stage-2 variance share.
   - Across the entire $9\times$ plausible range $q \in [0.00017, 0.0015]$, the **minimax-optimal** $\pi_{\text{mm}}$ is **$0.001016$** (Central regime: $40\text{ ms S1}, 33.3\text{ s S2}$) and **$0.001238$** (Dry-run idle: $32.0\text{ ms S1}, 18.4\text{ s S2}$), with worst-case CPU penalty $\le +6.5\%$ vs oracle $\pi^*(q)$. Thus `big_run.json`'s $\pi = 0.001$ is nearly optimal (`+0.01%` to `+0.93%` penalty at $q = 1/2851$), whereas $\pi = 0.0005$ suffers up to `+41.5%`–`+56.6%` penalty if $q = 0.0015$.
   - For the **automatic-only** interval (unknowns bounded both ways), the unique optimal $\pi^*_{\text{auto}}$ is strictly smaller ($\pi^*_{\text{auto}} < \pi^*_{\text{settled}} / \sqrt{2}$, numerically $0.61\text{–}0.68\times$), and the width hits an irreducible floor $\frac{q}{1-q}$: without manual settlement, reaching $3\times$ narrower than Österlund at $q = 1/2851$ takes **42.7 wall-days** (vs **6.2 days** with manual settlement), and at $q = 0.0015$ even $2\times$ narrower is **mathematically infeasible** (`PROVEN`).
2. **The #1 high-value discovery — Three-Phase Sampling (`cprgen` Phase 0 $\to$ `texel` Stage 1 Phase 1 $\to$ `texel` Stage 2 Phase 2)** (`PROVEN` + `ESTIMATED`):
   - **65.1%** of current Phase-1 variance ($v_0 = (1-p_s)/p_s = 11.0235$ out of $v_1 = 16.9234$) comes purely from whether a `cpr` draw passes `cprgen`'s dirt-cheap $9.5\text{ }\mu\text{s}$ static rules; only **34.9%** ($v_{\text{cond},1} = 5.900$) comes from whether a static survivor passes expensive $32\text{–}40\text{ ms}$ `texel` Stage 1!
   - Decoupling Phase 0 ($n_0$ `cprgen` draws estimating $\hat{p}_s$) from Phase 1 ($\pi_1^* \approx 3.9\%\text{–}4.4\%$ of static survivors sent to `texel` Stage 1) yields an **exact finite-sample unbiased** estimator $\hat{L}_{\text{3p}} = N \hat{p}_s \hat{\tilde{\theta}}$ that cuts Phase-0+1 CPU by **$2.46\times\text{–}2.50\times$** and **total** (Phase 0+1+2) CPU by **$1.79\times\text{–}1.97\times$** (capturing $\sim 93\%$ of the theoretical impossible-to-count "all static rules exact count" speedup of C17 — with $\sim 40$ lines of pipeline code and zero changes to `cprgen` or `texel`!).
   - **Multiplicative synergy with survivor stratification**: While Phase-1 stratification inside 2-phase sampling only saves $2.8\%\text{–}5.5\%$ (due to a proved cost–variance cancellation effect where $c_{1,h} \propto p_{s,h}$ cancels $\sqrt{p_{s,h}}$), conditioning on static survivors $\mathcal{S}$ inside 3-phase **breaks that cancellation**: stratifying Phase-1 survivors by `caps_pawns` (39 strata) or `tot_proms_pawns` (90 strata) cuts Phase-1 variance by another **$27.5\%\text{–}29.1\%$** (`COMPUTED`, out-of-sample verified on Pilot 5M$\to$5M!), pushing combined Phase-0+1 speedup to **$3.34\times\text{–}3.40\times$** and total CPU speedup to **$2.10\times\text{–}2.19\times$**.
   - **Multiplicative synergy with fast sound prefilters**: In 3-phase, Phase-1 CPU scales with $p_{\text{ill},1}/p_c$ (only Stage-1-illegal survivors) rather than $p_s/p_c$: a fast prefilter removing $30\%$ ($50\%$) of Stage-1-illegal survivors yields only $1.07\times$ ($1.13\times$) total speedup in 2-phase, but **$2.13\times\text{–}2.22\times$** (**$2.48\times\text{–}2.61\times$**) total speedup inside 3-phase!
3. **Stage-2 Stratification by Total Pawn Count (`pawns = wP + bP`) cuts Stage-2 CPU by $\sim 23\%\text{–}32\%$** (`COMPUTED` + `PROVEN` trade-off):
   - Across **all 41** real Stage-1-surviving illegal positions (23 Tromp manual + 1 Pilot #13 + 17 Österlund), total pawn count is dramatically enriched ($5.59$ vs $3.59$ baseline over 564,026 pilot candidates, $z = +7.34$, consistent across BOTH independent corpora: `cpr24` $5.71$, `ost17` $5.41$!). Candidates with $\le 3$ pawns (51% of all candidates!) hold only 2/41 illegals ($\text{RR} = 0.10$), while $\ge 6$ pawns (14% of candidates) hold 20/41 ($\text{RR} = 3.3\text{–}5.1$). Meanwhile Stage-2 batch runtime ($n_b = 670 + 69$) shows **zero** significant correlation with board features ($|r| \le 0.05$).
   - Independent out-of-sample cross-validation (`ost17` $\leftrightarrow$ `cpr24`, including exact per-bin $\mu_{2,h} = \mathbb{E}[1/m^2 \mid \mathcal{C}, h]$ via $\pi_h \propto \sqrt{\hat{q}_h \mu_{2,h}}$ per Prop. 2.3) yields Stage-2 CPU ratio **$0.676\text{–}0.772$** (`EB-all41 = 0.701`, i.e. $23\%\text{–}32\%$ Stage-2 CPU saving!). Combining **3-Phase + Phase-1 Survivor Stratification + Stage-2 Pawn Stratification** achieves **$2.41\times\text{–}2.45\times$ total CPU speedup** ($\pm 0.018\%\text{–}0.022\%$ in 4 wall-days, **$3.71\times\text{–}4.45\times$ narrower than Österlund**!) with zero new legality rules or unrankers.
   - **Caveat (`PROVEN`)**: Oversampling high-$q_h$ Stage-2 strata ($\pi_h \propto \sqrt{q_h \mu_{2,h}}$) increases expected manual-settlement count $\mathbb{E}[\text{hard}]$ at fixed variance by $1.07\times\text{–}1.25\times$!
4. **Skip a Bishop-Colour Unranker; Use `h_BC` Control Variate or 3-Phase Instead** (`PROVEN` + `COMPUTED`):
   - Computing exact $m_{\text{BC}}$ on all 1,000,000 Tromp draws (0 mismatches on 56,011 legals; reproduces `mc_check_output.txt` digit-for-digit), direct sampling in the $5.2769 \times 10^{45}$ bishop-colour space (with exact survivor-weighted $\mathbb{E}[m_{\text{BC,cpr}}/m \mid \mathcal{S}] = 0.99517$) saves only **$4.30\%\text{–}4.32\%$** Phase-1 CPU and **$2.96\%\text{–}3.15\%$** total 2-phase CPU even if as fast as `cprgen` ($9.5\text{ }\mu\text{s}$), dropping to $+0.12\%\text{–}0.67\%$ at $200\text{ }\mu\text{s}$! Using $h_{\text{BC}} = m_{\text{BC,cpr}}/m_{\text{cpr}}$ as a control variate (known exact mean $N_{\text{BC}}(\text{cpr})/N_{\text{cpr}}$) captures **$3.84\%$** Phase-1 saving with zero new unranker (and warns that naive rejection using $N_{\text{BC}}$ without $m_{\text{BC}}/m_{\text{cpr}}$ reweighting has a **$-0.324\%$ bias**!).
5. **Multiplicity Thinning Before Stage 1 Beats Horvitz–Thompson in CPU by $+1.16\%$** (`PROVEN` + `COMPUTED`):
   - Although HT $1/m$ is the exact Rao–Blackwellization of multiplicity thinning (lower per-draw variance by $1.00\%$), thinning survivors with probability $1/m$ **before** expensive Stage 1 cuts Stage-1 calls by $2.18\%$ (`E[1/m | surv] = 0.97819`), yielding a net **$+1.20\%$** Phase-1 CPU saving and **$+1.08\%$** Stage-2 CPU saving (**$+1.16\%$** total) — and is within $0.003\%$ of the globally optimal importance-thinning rule $\alpha^*(m) \propto \sqrt{\theta_m}/m$!
6. **Inverse-Variance Pooling with Österlund** (`PROVEN` + `COMPUTED`):
   - Combining an independent run that is $K\times$ narrower than Österlund ($\sigma_{\text{Ost}} = 1.9743 \times 10^{41}$) gives $\sigma_{\text{pool}} = \sigma_{\text{Ost}}/\sqrt{K^2+1}$ (saving $w_{\text{Ost}} = 1/(K^2+1)$ equivalent CPU: $13.3\%$ at $K=2.55$, $8.8\%$ at $K=3.22$, $3.7\%$ at $K=5.09$). However, pooling **does not attenuate** any shared `texel` Stage-1 false-rejection bias; at $K \ge 4$, the C11/C12 empirical 95% bias bound ($1.65 \times 10^{40}$) reaches $34\%\text{–}43\%$ of $\sigma_{\text{pool}}$.

---

## Verified Measured Inputs (`COMPUTED`)

All inputs were loaded directly from raw saved outputs (`part1_optimal_pi.py` $\to$ `part1_optimal_pi_output.txt`):

| Quantity | Value | Source |
|---|---|---|
| Österlund benchmark | $\hat{L}_{\text{Ost}} = 4.823692 \times 10^{44}$, $\text{SD} = 1.974300 \times 10^{41}$ ($\pm 0.08022\%$, full $0.16044\%$, $a/(a+b)=0.98985$) | `external/texel/doc/numlegal.md` (recomputed from exact $N, N_1, N_{\text{cand}}, N_2, N_{s2,\text{legal}}$) |
| Tromp `cpr` space size $N$ | $8726713169886222032347729969256422370854716254$ (exact match + all 18 WTM cases) | `cpr_tables.py` $\to$ `cpr_tables_output.txt` |
| Pilot $10^7$ rates & moments | $p_s = 0.0831706$, $p_c = 0.0564026$, $\theta = 0.678155$, $\mu_{1,c} = 0.979973$, $\mu_{2,c} = 0.970843$, $\kappa_m = 1.010929$, $\mu_{1,s} = 0.978191$ | `D:\tools\runs\pilot1e7` (`s1/c*.done.json`, `gen/c*.surv.tsv`) |
| `B_omit` correction SE | $B_{\text{omit}} = 6.64 \times 10^{39}$, $\text{SE} = 8.8 \times 10^{38}$ ($r_B = 1.824 \times 10^{-6}$, $r_B^2 = 3.33 \times 10^{-12}$) | C7 (negligible until $n \gtrsim 10^{12}$) |
| **Regime A: Dry-run idle (fixed S2)** | $c_{\text{gen}} = 9.47\text{ }\mu\text{s}$, $c_{s1} = 31.97\text{ ms}$, $c_{s2} = 18.37\text{ s}$ (276 pos, 0 retries) $\implies c_1 = 2.668\text{ ms}$, $c_2 = 1.036\text{ s}$ | `D:\tools\runs\s6_dryrun` |
| **Regime B: Central (clean pilot S2)** | $c_{\text{gen}} = 9.47\text{ }\mu\text{s}$, $c_{s1} = 40.00\text{ ms}$, $c_{s2} = 33.31\text{ s}$ (2,679 pos in 670 clean batches) $\implies c_1 = 3.336\text{ ms}$, $c_2 = 1.879\text{ s}$ | `s6_dryrun` + `pilot1e7/s2/batches` + `timing.json` |
| **Regime C: Pilot overall (loaded)** | $c_{\text{gen}} = 20.87\text{ }\mu\text{s}$, $c_{s1} = 40.00\text{ ms}$, $c_{s2,\text{eff}} = 40.13 + 2.69 = 42.81\text{ s}$ $\implies c_1 = 3.348\text{ ms}$, $c_2 = 2.415\text{ s}$ | `D:\tools\runs\pilot1e7` + `timing.json` |

---

## 1. Two-Phase Optimal Allocation of $\pi$ (`PROVEN` + `COMPUTED`/`ESTIMATED`)

From `part1_optimal_pi_output.txt` (formulas proved in [`math.md`](math.md) §1):

### Optimal $\pi^*$ Across $q \in [0.00017, 0.00152]$ and Sensitivity Penalties

| Regime | $q$ Scenario | $q$ | $\pi^*_{\text{settled}}$ | Opt S2 CPU% ($\alpha^*$) | $\pi^*_{\text{auto}}$ | $\pi^*_{\text{auto}}/\pi^*_{\text{settled}}$ | Settled CPU pen @ $5\times 10^{-4}$ | Settled CPU pen @ $10^{-3}$ |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| **Dry-run** ($\pi_{\text{mm}} = 0.001238$, max $+6.09\%$) | Österlund $17/100\text{k}$ | $0.00017$ | $0.000681$ | $20.9\%$ | $0.000461$ | $0.677$ | $+1.59\%$ | $+2.47\%$ |
| | Pooled $1/3127$ | $0.00032$ | $0.000934$ | $26.6\%$ | $0.000624$ | $0.668$ | $+7.89\%$ | $+0.09\%$ |
| | Pilot $1/2851$ | $0.00035$ | $0.000978$ | $27.5\%$ | $0.000652$ | $0.666$ | $+9.34\%$ | **$+0.01\%$** |
| | Upper $0.0015$ | $0.00150$ | $0.002026$ | $44.0\%$ | $0.001281$ | $0.632$ | $+56.64\%$ | $+12.80\%$ |
| **Central** ($\pi_{\text{mm}} = 0.001016$, max $+6.48\%$) | Österlund $17/100\text{k}$ | $0.00017$ | $0.000566$ | $24.2\%$ | $0.000380$ | $0.672$ | $+0.28\%$ | $+6.12\%$ |
| | Pooled $1/3127$ | $0.00032$ | $0.000776$ | $30.4\%$ | $0.000513$ | $0.661$ | $+4.15\%$ | $+1.37\%$ |
| | Pilot $1/2851$ | $0.00035$ | $0.000812$ | $31.4\%$ | $0.000535$ | $0.659$ | $+5.18\%$ | **$+0.93\%$** |
| | Upper $0.0015$ | $0.00150$ | $0.001682$ | $48.6\%$ | $0.001045$ | $0.621$ | $+41.50\%$ | $+6.91\%$ |
| **Pilot-loaded** ($\pi_{\text{mm}} = 0.000891$, max $+6.69\%$) | Österlund $17/100\text{k}$ | $0.00017$ | $0.000500$ | $26.5\%$ | $0.000334$ | $0.668$ | $+0.00\%$ | $+9.76\%$ |
| | Pilot $1/2851$ | $0.00035$ | $0.000718$ | $34.1\%$ | $0.000469$ | $0.654$ | $+2.97\%$ | $+2.49\%$ |
| | Upper $0.0015$ | $0.00150$ | $0.001486$ | $51.7\%$ | $0.000911$ | $0.613$ | $+32.68\%$ | $+3.97\%$ |

### Fixed CPU Budgets (1, 4, 10 Wall-Days on 12 Threads, Central Regime, `ESTIMATED`)

| Budget | $q$ | $\pi = 0.0005$ (Settled / Auto vs Ost) | $\pi = 0.001$ (Settled / Auto vs Ost) | $\pi^*_{\text{settled}}$ (Settled / Auto vs Ost) | $\pi^*_{\text{auto}}$ (Settled / Auto vs Ost) |
|---:|---:|---|---|---|---|
| **1 day** | $0.00017$ | $\pm 0.0604\%$ (`1.33x`) / `1.24x` | $\pm 0.0621\%$ (`1.29x`) / `1.18x` | $\pm 0.0603\%$ (`1.33x`) / `1.24x` | $\pm 0.0612\%$ (`1.31x`) / `1.25x` |
| | $0.00035$ | $\pm 0.0684\%$ (`1.17x`) / `1.03x` | $\pm 0.0670\%$ (`1.20x`) / `1.01x` | $\pm 0.0667\%$ (`1.20x`) / `1.02x` | $\pm 0.0679\%$ (`1.18x`) / `1.03x` |
| | $0.00150$ | $\pm 0.1059\%$ (`0.76x`) / `0.52x` | $\pm 0.0921\%$ (`0.87x`) / `0.54x` | $\pm 0.0891\%$ (`0.90x`) / `0.53x` | $\pm 0.0916\%$ (`0.88x`) / `0.54x` |
| **4 days** | $0.00017$ | $\pm 0.0302\%$ (`2.66x`) / `2.19x` | $\pm 0.0311\%$ (`2.58x`) / `2.09x` | $\pm 0.0302\%$ (`2.66x`) / `2.19x` | $\pm 0.0306\%$ (`2.62x`) / `2.20x` |
| | $0.00035$ | $\pm 0.0342\%$ (`2.35x`) / `1.69x` | $\pm 0.0335\%$ (`2.40x`) / `1.65x` | $\pm 0.0333\%$ (`2.41x`) / `1.67x` | $\pm 0.0340\%$ (`2.36x`) / `1.69x` |
| | $0.00150$ | $\pm 0.0530\%$ (`1.51x`) / `0.70x` | $\pm 0.0460\%$ (`1.74x`) / `0.71x` | $\pm 0.0445\%$ (`1.80x`) / `0.71x` | $\pm 0.0458\%$ (`1.75x`) / `0.71x` |
| **10 days** | $0.00017$ | $\pm 0.0191\%$ (`4.20x`) / `3.06x` | $\pm 0.0196\%$ (`4.08x`) / `2.93x` | $\pm 0.0191\%$ (`4.21x`) / `3.04x` | $\pm 0.0194\%$ (`4.15x`) / `3.07x` |
| | $0.00035$ | $\pm 0.0216\%$ (`3.71x`) / `2.19x` | $\pm 0.0212\%$ (`3.79x`) / `2.16x` | $\pm 0.0211\%$ (`3.80x`) / `2.18x` | $\pm 0.0215\%$ (`3.73x`) / `2.20x` |
| | $0.00150$ | $\pm 0.0335\%$ (`2.39x`) / `0.80x` | $\pm 0.0291\%$ (`2.75x`) / `0.81x` | $\pm 0.0282\%$ (`2.85x`) / `0.81x` | $\pm 0.0290\%$ (`2.77x`) / `0.81x` |

*(Dry-run idle regime & fixed-target CPU-day tables for $1\times, 2\times, 3\times, 5\times$ Österlund — both settled and automatic-only — are in `part1_optimal_pi_output.txt` lines 47–166.)*

---

## 2. Stratified Sampling: Phase 1 & Phase 2 (`COMPUTED` + `PROVEN`)

### 2A. Exact `cpr` Stratum Sizes & Phase-1 Stratification (`cpr_tables.py`, `part2_stratification.py`)
`cpr_tables.py` computes exact integer $N_h$ for 17 a-priori partitions of `cpr` space (matching Tromp's $N$ and all 18 WTM case values digit-for-digit; empirical 1M $\chi^2$ cross-check passes across all 8 tested 1D partitions with $\max |z| \le 2.72$).

Key Phase-1 CPU ratios vs SRS (Central regime $c_{\text{gen}}=9.5\text{ }\mu\text{s}, c_{s1}=40.0\text{ ms}$; min stratum $W_h \ge 10^{-4}$ collapsed to `__tail__`; `COMPUTED` from `part2a_stratification_output.txt`):

| Partition | $H$ | 10M Prop | 10M Cost-Blind Neyman | 10M Cost-Weighted Opt | OOS `1M->10M` | OOS `5M->5M` | Notes |
|---|---:|---:|---:|---:|---:|---:|---|
| `case18` (castling/EP) | 5 | $0.9997$ | $0.9995$ | $0.9990$ | $0.9991$ | $0.9990$ | `000` is 98.94% of `cpr` space |
| `bishops` (`wB+bB`) | 14 | $0.9970$ | **$1.0062$** | $0.9969$ | $0.9969$ | $0.9969$ | Cost-blind Neyman is **WORSE** than SRS! (Prop 2.2) |
| `queens` (`wQ+bQ`) | 14 | $0.9987$ | **$1.0093$** | $0.9962$ | $1.0711^\dagger$ | $0.9961$ | Cost-blind Neyman **WORSE**; $^\dagger$tail zero-count blowup! |
| `sliders` (`Q+R+B`) | 16 | $0.9999$ | $0.9997$ | $0.9956$ | $0.9956$ | $0.9956$ | Almost exact $p_{s,h}$ cancellation |
| `minOpp` | 6 | $0.9973$ | $0.9846$ | $0.9844$ | $1.0409^\dagger$ | $1.0941^\dagger$ | $^\dagger$Tail stratum ($W=10^{-5}$) had 0 legals in train! |
| `proms` | 13 | $0.9986$ | $0.9833$ | $0.9803$ | $0.9803$ | $0.9804$ | Stable 2.0% saving |
| `pawns` | 14 | $0.9976$ | $0.9755$ | $0.9732$ | $0.9763$ | $0.9734$ | Stable 2.7% saving |
| `caps` (`32 - men`) | 7 | $0.9870$ | $0.9842$ | $0.9721$ | **$0.9721$** | **$0.9718$** | Driven by $\theta_h \in [0.15, 0.99]$! |
| `caps_proms` | 46 | $0.9854$ | $0.9651$ | $0.9483$ | $0.9977^\dagger$ | **$0.9482$** | 5.2% Phase-1 saving |
| `caps_pawns` | 47 | $0.9858$ | $0.9649$ | $0.9492$ | **$0.9493$** | **$0.9492$** | **5.1% Phase-1 saving**, rock-solid OOS |
| `tot_proms_pawns` | 110 | $0.9839$ | $0.9634$ | $0.9449$ | $0.9737^\dagger$ | **$0.9450$** | **5.5% Phase-1 saving** |
| *Oracle* `m_cpr` (1M) | 6 | $0.9998$ | $0.9879$ | $0.9871$ | — | — | **Infeasible a priori** ($N_h$ unknown); max 1.3% even as oracle |
| *Oracle* `budColour` (1M) | 2 | $0.9620$ | $0.9609$ | $0.9609$ | — | — | Matches C16/Part 3A (~3.9% max) |

- **Why gains in 2-phase are only 2%–5.5%** (`PROVEN`, [`math.md`](math.md) Prop. 2.2): Because $c_{1,h} \approx p_{s,h} c_{s1}$, $\sigma_h \sqrt{c_{1,h}} \approx p_{s,h}\sqrt{\theta_h(1-\theta_h p_{s,h}) c_{s1}}$, canceling $\sqrt{p_{s,h}}$. Only $\theta_h = P(\mathcal{C}\mid \mathcal{S}, h)$ variation (strongest in `caps`: $0.152$ at `caps=2`, $0.232$ at `caps=3`, $0.619$ at `caps=4`, $0.858$ at `caps=5`, $0.965$ at `caps=6`, $0.992$ at `caps=7`) survives.
- **Stage-1 heterogeneous-cost sensitivity**: If stage-1-illegal survivors cost $2\times$ legal survivors, `caps_proms` and `tot_proms_pawns` improve from `0.945–0.948` to `0.910–0.914` (`8.6%–9.0%` saving); if $0.5\times$, they shrink to `0.965–0.968`.
- **Practical tail-allocation lesson ($^\dagger$)**: Never let a pilot zero-count tail stratum receive near-zero allocation ($10^{-4} W_h$): always enforce a floor $f_h \ge 0.2 W_h$ or merge strata with $W_h < 10^{-3}$.

### 2B. Stage-2 (Phase-2) Unequal-$\pi_h$ Stratification (`part2b_stage2_strat.py`, `part5_crossval_and_summary.py`)
Analyzing all **41 real Stage-1-surviving illegals** (23 Tromp manual + 1 Pilot #13 = `cpr24`, plus 17 Österlund = `ost17`) against all **564,026 pilot candidates** and **739 clean Stage-2 batches** (`COMPUTED`):
- **Multiplicity $m_{\text{cpr}}$ alone** ($\pi_m \propto 1/m$, assuming uniform $q$): exact Stage-2 CPU ratio $= 1/\kappa_m = \mathbf{0.98919}$ (`1.08%` saving).
- **Stage-2 runtime heterogeneity**: Across 670 clean pilot batches (mean $33.34\text{ s/pos}$) and 69 dry-run batches (mean $18.37\text{ s/pos}$), batch-averaged runtime has **zero statistically significant correlation** ($|r| \le 0.05$, $|t| \le 1.33$) with `caps`, `pawns`, `bishops`, `proms`, `checks`, `n_kernel`, `n_ext`, `has_pcap`, or `m`. Thus $c_{s2,h} \approx c_{s2}$ is flat across strata.
- **Strong Stage-2 illegal-rate enrichment by pawn count & promotion count**:
  - **Total pawns (`wP + bP`)**: base mean $3.591$ ($\text{sd}=1.739$) vs illegals $5.585$ (**$z = +7.34$**; `cpr24` $= 5.708$, `ost17` $= 5.412$). Binned relative risks (`all41`): `<=3` pawns (51% of candidates): $2/41$ ($\text{RR}=0.10$); `4-5` (35%): $19/41$ ($\text{RR}=1.31$); `6-7` (12%): $16/41$ ($\text{RR}=3.29$); `>=8` (2%): $4/41$ ($\text{RR}=5.10$).
  - **Independent cross-validation (`ost17` $\leftrightarrow$ `cpr24`, including exact per-bin $\mu_{2,h} = \mathbb{E}[1/m^2 \mid \mathcal{C}, h]$ via $\pi_h \propto \sqrt{\hat{q}_h \mu_{2,h}}$)**:
    - `pawns` (EB-smoothed $\pi_h / \bar{\pi}$: `<=3`: $0.45\times$, `4-5`: $1.38\times$, `6-7`: $2.03\times$, `>=8`: $2.13\times$; note $\mu_{2,h}$ drops from $1.000$ at `<=3` to $0.619$ at `>=8`): **OOS `ost17->cpr24` Stage-2 CPU $= 0.772$**, **OOS `cpr24->ost17` $= 0.676$**, EB-all41 $= 0.701$ (**23%–32% Stage-2 CPU reduction!**).
    - `proms` (anticorrelated with `pawns`, $z = -6.07$): OOS Stage-2 CPU $= 0.714\text{–}0.746$ (`EB-all41 = 0.726`).
    - `caps`, `minOpp`, `rim_b`, `bishops`, `checks`: weak or unstable OOS ($0.87\text{–}1.28$).
  - **Caveat (`PROVEN`, Prop. 2.3)**: Oversampling high-pawn Stage-2 candidates cuts Stage-2 CPU by $\sim 23\%\text{–}32\%$ at fixed Phase-2 variance, but increases expected manual-settlement count $\mathbb{E}[\text{hard}]$ by **$1.07\times\text{–}1.25\times$** (and sample size is $k = 41$, so conservative EB shrinkage toward uniform $\pi$ is recommended!).

---

## 3. Bishop-Colour Space, Multiplicity Thinning & Importance Sampling (`PROVEN` + `COMPUTED`)

From `part3_4_output.txt` (proofs in [`math.md`](math.md) §3):
- **3A. Bishop-colour space ($N_{\text{BC}}(\text{cpr}) = 5.276902 \times 10^{45}$, C16+C19) vs `cpr` space under REAL timings**:
  - Exact $m_{\text{BC}}$ computed on all 1,000,000 Tromp draws (0 mismatches on 56,011 legals; exact match to `mc_check_output.txt`: $393,349$ zero, $1,507$ higher, $8,053$ lower, mean $m_{\text{BC,full}}/m = 0.603854$, mean $m_{\text{BC,cpr}}/m = 0.603832$, survivor-weighted $\mathbb{E}[m_{\text{BC,cpr}}/m \mid \mathcal{S}] = 0.99517$).
  - Exact relative variance per draw: $v_{1,\text{BC}} = 9.9240$ vs $v_{1,\text{cpr}} = 17.0473$ ($\text{VR}_{\text{direct}} = 0.58215$; approximation $m_{\text{BC}} \approx m_{\text{cpr}}$ gave $9.9129$).
  - Because `budColour` is already rejected in $0.65\text{ }\mu\text{s}$ inside `cprgen`, the exact survivor rate rises to $p_{s,\text{BC}} = p_s \cdot 0.99517 / 0.604684 = 1.6458 \, p_s$, driving the zero-generator-cost Phase-1 CPU ratio limit to **$0.9581$** (max $4.19\%$ saving; $0.9627$ / $3.73\%$ under the $p_s/\gamma$ approximation) and leaving Stage-2 CPU **completely invariant**!
  - Under real timings (`q = 1/2851`, exact survivor-weighted $p_{s,\text{BC}}$):
    - At $c_{\text{gen,BC}} = 9.5\text{ }\mu\text{s}$ (optimistic): Phase-1 saving $+4.30\%\text{–}4.32\%$, **Total 2-phase saving only $+2.96\%\text{–}3.15\%$** (less than C17's 5% because `cprgen` eliminated generator overhead and Stage 2 is invariant).
    - At $c_{\text{gen,BC}} = 50\text{ }\mu\text{s}$: Total 2-phase saving $+2.47\%\text{–}2.50\%$.
    - At $c_{\text{gen,BC}} = 200\text{ }\mu\text{s}$: only $+0.12\%$ (Dry-run) to $+0.67\%$ (Central).
  - **Bias warning (`PROVEN` + `COMPUTED`)**: Naively conditioning `cpr` draws on `budColour == 0` (1M share $0.606651$) and multiplying by $N_{\text{BC}}/N = 0.604684$ without $m_{\text{BC}}/m_{\text{cpr}}$ reweighting introduces a **$-0.324\%$ bias** (underestimate, 10× larger than our target CI!).
- **3B. Multiplicity Thinning vs Horvitz–Thompson $1/m$ vs Importance Sampling**:
  - **Per-draw variance (`PROVEN`)**: HT $1/m$ is the Rao–Blackwellization of multiplicity thinning ($\alpha(m)=1/m$), so thinning increases per-draw variance by **$+0.996\%$** (`1.00996`).
  - **Total CPU (`PROVEN` + `COMPUTED`)**: Thinning static survivors **before** Stage 1 cuts Stage-1 calls by **$2.181\%$** (`E[1/m | surv] = 0.97819`, even stronger than `E[1/m | cand] = 0.9800` because high-$m$ survivors fail Stage 1 more often: $\theta(3)=0.513$ vs $\theta(1)=0.680$!). Net Phase-1 CPU ratio $= \mathbf{0.9880}$ (**$+1.20\%$ saving**), Stage-2 CPU ratio $= 1/\kappa_m = \mathbf{0.9892}$ (**$+1.08\%$ saving**), Total 2-phase CPU ratio $= \mathbf{0.9884}$ (**$+1.16\%$ saving**)! Globally optimal importance thinning $\alpha^*(m) = \sqrt{\theta_m/\theta_1}/m$ achieves $+1.203\%$ (within $0.003\%$ of plain $1/m$ thinning).
  - **Stratified vs Importance Sampling (`PROVEN` + `COMPUTED`)**: Stratified sampling strictly dominates IS at identical stratum allocation (`caps`, Central: Stratified $0.9721$ vs optimal IS $0.9792$, $+0.71\%$ higher variance for IS).

---

## 4. Control Variates, Three-Phase Design & Inverse-Variance Pooling (`PROVEN` + `COMPUTED`/`ESTIMATED`)

- **4A(i). Control Variates on `cpr` Draws (`COMPUTED`, Tromp 1M)**:
  - Using exact $h_{\text{BC}} = m_{\text{BC}}/m_{\text{cpr}}$ (known exact mean $N_{\text{BC}}(\text{cpr})/N_{\text{cpr}}$) gives $R^2 = \mathbf{0.03842}$ (**$3.84\%$ Phase-1 saving** — matching a full bishop-colour unranker with zero new unranker!).
  - Joint OLS over 6 exact `cpr` army invariants (`caps, proms, pawns, bishops, queens, sliders`) gives $R^2 = 0.01699$ ($1.70\%$); all 7 incl. $h_{\text{BC}}$ gives $R^2 = \mathbf{0.04528}$ (**$4.53\%$ Phase-1 saving**).
- **4A(ii). Three-Phase Design (`Phase 0: cprgen` $\to$ `Phase 1: texel S1` $\to$ `Phase 2: texel S2`) (`PROVEN` + `ESTIMATED`)**:
  - Exact variance split: $v_0 = (1-p_s)/p_s = 11.0235$ (65.1% of Phase-1 variance) + $v_{\text{cond},1} = 5.900$ (34.9%) $= v_1 = 16.9234$.
  - Optimal subsampling rates (unbiased unweighted Phase 0, $q = 1/2851$):
    - **Central**: $\pi_1^* = 0.0390$, $\pi_2^* = 0.00137$, CPU split $3.9\% / 54.1\% / 42.0\%$ (Phase 0 / 1 / 2) $\implies$ **$2.50\times$ Phase-0+1 speedup**, **$1.79\times$ total speedup** ($1.92\times$ at $q = 0.00017$)!
    - **Dry-run**: $\pi_1^* = 0.0437$, $\pi_2^* = 0.00165$, CPU split $4.7\% / 57.9\% / 37.3\%$ $\implies$ **$2.46\times$ Phase-0+1 speedup**, **$1.84\times$ total speedup** ($1.97\times$ at $q = 0.00017$)!
    - **1/m-weighted Phase-0 ratio variant** (exact delta-method $v_{\text{ratio},1} = 5.7446$): adds another $+2.5\%$ on Phase 0+1 ($2.562\times$ Central / $2.522\times$ Dry-run).
  - **3-Phase + Phase-1 Survivor Stratification (Pilot 10M, OOS `5M->5M` verified, exact $v_{0,\text{strat}}$ transfer)**:
    - `caps` ($H=6$): Phase-1 survivor VR $= 0.8562$ $\implies$ **$2.87\times$ P0+1 / $1.94\times$ total** (Central).
    - `caps_pawns` ($H=39$): Phase-1 survivor VR $= 0.7246$ $\implies$ **$3.34\times$ P0+1 / $2.10\times$ total** (Central).
    - `tot_proms_pawns` ($H=90$): Phase-1 survivor VR $= 0.7090$ $\implies$ **$3.40\times$ P0+1 / $2.13\times$ total** (Central).
  - **3-Phase + Fast Sound Prefilter Synergy (`PROVEN` identity + `ESTIMATED`)**:
    - Removing $30\%$ of Stage-1-illegal survivors: 2-phase total speedup $= 1.07\times$, **3-phase total speedup $= 2.13\times$** (P0+1 $= 3.42\times$)!
    - Removing $50\%$ of Stage-1-illegal survivors: 2-phase total speedup $= 1.13\times$, **3-phase total speedup $= 2.48\times$** (P0+1 $= 4.55\times$)!
    - Removing $75\%$ of Stage-1-illegal survivors: 2-phase total speedup $= 1.20\times$, **3-phase total speedup $= 3.22\times$** (P0+1 $= 7.96\times$)!
- **4B. Inverse-Variance Pooling with Österlund & Shared-Bias Caveat (`PROVEN` + `ESTIMATED`)**:
  - Current 9e8 big run settled ($K = 2.55\text{–}2.75\times$): pooling gives $\pm 0.0293\%\text{–}0.0274\%$ (**$2.74\times\text{–}2.93\times$ narrower than Österlund**, saving $11.7\%\text{–}13.3\%$ equivalent CPU).
  - 4-day 3-phase run ($K = 3.22\times$, Central, $q=1/2851$): pooling gives $\pm 0.0238\%$ (**$3.37\times$**, saving $8.8\%$ CPU); with P1+S2 stratification ($K = 3.71\times$ Central / $4.45\times$ Dry-run), pooling gives **$\pm 0.0209\%$ ($3.85\times$ Central, $w_{\text{Ost}} = 6.76\%$ eq CPU, $+3.56\%$ CI gain) / $\pm 0.0176\%$ ($4.56\times$ Dry-run, $w_{\text{Ost}} = 4.81\%$ eq CPU, $+2.49\%$ CI gain)**.
  - **Shared-bias caveat (C11/C12)**: Both runs rely on `texelutil proofgame -f` Stage 1. While our patched build turns off C9/C10 (reducing Österlund's unpatched C9/C10 bias by $w_{\text{Ost}}$), any undiscovered shared Stage-1 bug is **unattenuated** by pooling. At $K = 3.22$ ($5.09$), the empirical C11/C12 95% bias bound ($1.65 \times 10^{40}$) already equals $28\%$ ($43\%$) of $\sigma_{\text{pool}}$!

---

## 5. Master Quantitative Comparison Table (`COMPUTED`/`ESTIMATED`)

Unified basis: **Central regime** ($c_{\text{gen}} = 9.47\text{ }\mu\text{s}$, $c_{s1} = 40.0\text{ ms}$, $c_{s2} = 33.31\text{ s}$) and **[Dry-run idle]** ($9.47\text{ }\mu\text{s}$, $31.97\text{ ms}$, $18.37\text{ s}$), **$q = 1/2851$ ($0.0351\%$)**, settled CI, **4 wall-days on 12 threads** (`part5_summary_output.txt`):

| Candidate Design | Key Formula / Mechanism | Assumptions | CPU Speedup vs Baseline ($\pi=0.001$) | CI Gain @ Same CPU | 4-Day Settled $\pm 95\%$ (vs Ost) | Effort | Recommendation |
|---|---|---|---:|---:|---|---|---|
| **Baseline: 2P SRS ($\pi=0.001$)** | Two-phase HT (`big_run.json`) | $q = 1/2851$, settled | $1.000\times$ [$1.000\times$] | $1.000\times$ | $\pm 0.0335\%$ (`2.40x`) [$\pm 0.0282\%$, `2.84x`] | None | Solid current baseline ($\approx \pi_{\text{mm}}$) |
| **2P SRS ($\pi=0.0005$)** | Two-phase HT | $q = 1/2851$, settled | $0.960\times$ [$0.915\times$] | $0.980\times$ [$0.956\times$] | $\pm 0.0342\%$ (`2.35x`) [$\pm 0.0295\%$, `2.72x`] | Config | Avoid (poor if $q \ge 0.0003$) |
| **2P SRS (optimal $\pi^*$)** | $\pi^* = \sqrt{V_b c_1 / (V_a c_2)}$ | Known $q$ | $1.009\times$ [$1.000\times$] | $1.005\times$ [$1.000\times$] | $\pm 0.0333\%$ (`2.41x`) [$\pm 0.0282\%$, `2.84x`] | Config | Use $\pi_{\text{mm}} \approx 0.001$ |
| **2P + Multiplicity thinning ($1/m$)** | Thin survivors $\alpha(m)=1/m$ pre-S1 | Pilot $m$ hist | $1.021\times$ [$1.012\times$] | $1.011\times$ [$1.006\times$] | $\pm 0.0331\%$ (`2.42x`) [$\pm 0.0281\%$, `2.86x`] | Low (~10 LOC) | Free $+1.2\%$ bonus |
| **2P + Control variates (`cpr`+$h_{\text{BC}}$)** | $\hat{L} - N\beta^\top(\bar{h}-\bar{\eta})$ | Exact $N_{\text{BC}}$ & `cpr` means | $1.042\times$ [$1.034\times$] | $1.021\times$ [$1.017\times$] | $\pm 0.0328\%$ (`2.44x`) [$\pm 0.0278\%$, `2.89x`] | Low (~30 LOC) | Beats BC unranker w/o building it |
| **2P + Bishop-colour space ($10\text{–}50\text{ }\mu\text{s}$)** | Direct unrank of $N_{\text{BC}}$ (C16+C19) | Exact surv-weighted $p_{s,\text{BC}}$ | $1.035\text{–}1.040\times$ [$1.026\text{–}1.033\times$] | $1.017\text{–}1.020\times$ [$1.013\text{–}1.016\times$] | $\pm 0.0328\%$ (`2.44x`) [$\pm 0.0278\%$, `2.89x`] | **High** | **SKIP** (only $+2.5\text{–}3.2\%$ vs 2P*) |
| **2P + P1 Strat (`caps_pawns`, OOS)** | $n_h \propto W_h \sigma_h / \sqrt{c_{1,h}}$ | Exact `cpr` $N_h$, OOS | $1.046\times$ [$1.038\times$] | $1.023\times$ [$1.019\times$] | $\pm 0.0327\%$ (`2.45x`) [$\pm 0.0277\%$, `2.90x`] | Med | Modest alone (+3.7%); do inside 3P! |
| **2P + S2 Strat (`pawns`, OOS)** | $\pi_h \propto \sqrt{\hat{q}_h \mu_{2,h}}$ (EB-shrunk) | OOS `ost17->cpr24` (0.772) | $1.091\times$ [$1.070\times$] | $1.044\times$ [$1.035\times$] | $\pm 0.0321\%$ (`2.50x`) [$\pm 0.0273\%$, `2.94x`] | Low (~25 LOC) | **YES** (+23% S2 saving; check $\mathbb{E}[\text{hard}]$) |
| **2P + 30% S1-ill prefilter** | New fast rules in `cprgen` | Zero extra gen cost | $1.081\times$ [$1.076\times$] | $1.040\times$ [$1.037\times$] | $\pm 0.0322\%$ (`2.49x`) [$\pm 0.0272\%$, `2.95x`] | Med | Modest in 2P (+7–8%); huge in 3P! |
| **3-Phase (`cprgen` P0 $\to$ S1 $\to$ S2)** | $\hat{L}=N\hat{p}_s\hat{\tilde{\theta}}$, $\pi_1^* \approx 4\%$ | Unbiased P0, same tools | **$1.804\times$** [**$1.840\times$**] | **$1.343\times$** [**$1.356\times$**] | $\pm 0.0249\%$ (**`3.22x`**) [$\pm 0.0208\%$, **`3.85x`**] | **Low (~40 LOC)** | **#1 TOP PRIORITY LEVER** |
| **3-Phase + P1 Surv Strat (`caps_pawns`)** | $\hat{L}=N\sum \hat{p}_{s,h}\hat{\tilde{\theta}}_h$, OOS | Exact $v_{0,\text{strat}}$, OOS 5M$\to$5M | **$2.123\times$** [**$2.190\times$**] | **$1.457\times$** [**$1.480\times$**] | $\pm 0.0230\%$ (**`3.49x`**) [$\pm 0.0191\%$, **`4.21x`**] | Low-Med (~80 LOC) | **STRONG** (breaks Prop. 2.2) |
| **3-Phase + P1 Strat + S2 Pawns** | Combine 3P + `tot_proms_pawns` + S2 `pawns` | OOS-verified ($\mu_{2,h}$ incl.) | **$2.406\times$** [**$2.453\times$**] | **$1.551\times$** [**$1.566\times$**] | $\pm 0.0216\%$ (**`3.71x`**) [$\pm 0.0180\%$, **`4.45x`**] | Low-Med (~100 LOC) | **BEST PURE-SAMPLING DESIGN** |
| **3-Phase + 30% S1-ill prefilter** | 3-Phase + `@prefilters` rules | Prefilter removes 30% S1-ill | **$2.150\times$** [**$2.220\times$**] | **$1.466\times$** [**$1.490\times$**] | $\pm 0.0228\%$ (**`3.51x`**) [$\pm 0.0189\%$, **`4.23x`**] | Med | **HIGHEST SYNERGY** (add S2+strat for $\sim 3\times$!) |
| **3-Phase + 50% S1-ill prefilter** | 3-Phase + stronger fast rules | Prefilter removes 50% S1-ill | **$2.499\times$** [**$2.610\times$**] | **$1.581\times$** [**$1.616\times$**] | $\pm 0.0212\%$ (**`3.79x`**) [$\pm 0.0175\%$, **`4.59x`**] | Med-High | Stage 2 becomes $>55\%$ of CPU! |
| **+ Inverse-variance pool w/ Österlund** | On top of 4-day `3P+P1+S2` | Shared Stage-1 bias caveat! | $+6.76\%$ eq CPU [$+4.81\%$] | $+3.56\%$ [$+2.49\%$] | $\pm 0.0209\%$ (**`3.85x`**) [$\pm 0.0176\%$, **`4.56x`**] | Trivial | Optional; watch C11/C12 shared bias |

### Concrete Recommendation for the Next Run
1. **Do NOT build a bishop-colour unranker** (high effort, $\le 3.2\%$ total gain).
2. **Switch the pipeline from 2-phase to 3-phase** (`cprgen` count-only Phase 0 at $\pi_1 \approx 0.04$ + `texel` Stage 1 Phase 1 + `texel` Stage 2 Phase 2 at $\pi_2 \approx 0.0014\text{–}0.0017$): $\sim 40$ lines of pipeline code for an immediate **$1.8\times$ total CPU speedup**!
3. **Layer Phase-1 survivor stratification (`caps_pawns`, 39 strata, allocation floor $f_h \ge 0.2 W_{\mathcal{S},h}$), Stage-2 pawn-count stratification (`pawns`, EB-shrunk with $\pi_h \propto \sqrt{\hat{q}_h \mu_{2,h}}$), multiplicity thinning ($1/m$ pre-S1), and any verified sound prefilters from `@prefilters`**: together these yield **$2.4\times\text{–}3.0\times$ total CPU speedup** ($\sim 3.7\times\text{–}4.8\times$ narrower than Österlund in 4 wall-days — or $\sim 6\times$ in 10 days, at which point auditing remaining Stage-1 soundness caveats becomes the true scientific bottleneck!).

---

## Reproducibility: Exact Commands, Environment & Saved Files

- **Environment**: Windows 11, CPython 3.12.16 (`D:\tools\venv\Scripts\python.exe`), `python-chess 1.11.2`. Every script ran single-threaded at `BELOW_NORMAL_PRIORITY_CLASS` (`0x00004000`), zero `texelutil` invocations, zero edits outside `experiments/030-sampling-design/`.
- **Commands (from repo root)**:
  ```powershell
  D:\tools\venv\Scripts\python.exe -I experiments\030-sampling-design\cpr_tables.py | Tee-Object -FilePath experiments\030-sampling-design\cpr_tables_output.txt
  D:\tools\venv\Scripts\python.exe -I experiments\030-sampling-design\part1_optimal_pi.py | Tee-Object -FilePath experiments\030-sampling-design\part1_optimal_pi_output.txt
  D:\tools\venv\Scripts\python.exe -I experiments\030-sampling-design\part2_stratification.py | Tee-Object -FilePath experiments\030-sampling-design\part2a_stratification_output.txt
  D:\tools\venv\Scripts\python.exe -I experiments\030-sampling-design\part2b_stage2_strat.py | Tee-Object -FilePath experiments\030-sampling-design\part2b_stage2_strat_output.txt
  D:\tools\venv\Scripts\python.exe -I experiments\030-sampling-design\part3_4_advanced_designs.py | Tee-Object -FilePath experiments\030-sampling-design\part3_4_output.txt
  D:\tools\venv\Scripts\python.exe -I experiments\030-sampling-design\part5_crossval_and_summary.py | Tee-Object -FilePath experiments\030-sampling-design\part5_summary_output.txt
  ```
- **Saved artifacts in `experiments/030-sampling-design/`**:
  - `math.md`, `README.md`
  - `cpr_tables.py`, `cpr_tables_output.txt`, `cpr_exact_strata.json`
  - `part1_optimal_pi.py`, `part1_optimal_pi_output.txt`, `part1_summary.json`
  - `part2_stratification.py`, `part2a_stratification_output.txt`, `part2a_summary.json`
  - `part2b_stage2_strat.py`, `part2b_stage2_strat_output.txt`, `part2b_summary.json`
  - `part3_4_advanced_designs.py`, `part3_4_output.txt`, `part3_4_summary.json`
  - `part5_crossval_and_summary.py`, `part5_summary_output.txt`
