# Pre-Registered Secondary Control-Variate Analysis for `big9e8`

- **Experiment**: `experiments/038-cv-preregistration/`
- **Frozen Date**: `2026-12-07`
- **Model ID**: `C3_p0_3f_B2o17_4f` ($k = 4$ exact-mean `cpr` features)
- **Status**: **FROZEN & BLIND-PRE-REGISTERED** prior to any contact with `D:\tools\runs\big9e8`
- **Primary Reference**: `experiments/018-big-run/big_run.json` (v2, `C25`–`C26`), `experiments/018-big-run/estimate.py`, `experiments/040-post-run-checklist/estimate_settled.py`

> **Blinding & Integrity Declaration (`PROVEN` / operational invariant)**:
> All feature selection, mathematical proofs, parameter calibration, code freezing, SHA-256 hashing, and end-to-end validation in this document were completed with **ZERO** reads, directory listings, file stats, or contact of any kind with `D:\tools\runs\big9e8`. The frozen coefficient vector $\beta_0$ was fit exclusively on `D:\tools\runs\pilot1e7` (`C21`/`C23`, $10^7$ `cprgen` draws, seed `20261204`) and externally validated out-of-sample on Tromp's 1M dataset (`external/ChessPositionRanking/sortedRnd1mFENs` + `Texel.out.94903`). All exact feature means $\mu_Z$ come strictly from exact `cpr` integer counts (`C31`/`C32`/`C35` in `experiments/033-local-bonf2-bound/` and `experiments/036-further-exclusions/`), **never** from Tromp's `head` tables (`C6`).

---

## 1. Exact Mathematical Specification & Proofs (`PROVEN`)

### 1.1 Sampling Space and Exact Multiplicity Weighting

Let $\mathcal{U}_{\text{cpr}}$ denote Tromp's `cpr` urposition space (`C6`, `C14`, `C18`), with exact cardinality:
$$N_{\text{cpr}} := |\mathcal{U}_{\text{cpr}}| = 8726713169886222032347729969256422370854716254.$$
Each urposition $u \in \mathcal{U}_{\text{cpr}}$ maps via $\pi: \mathcal{U}_{\text{cpr}} \to \mathcal{P}$ to a 4-field D1 chess position $x = \pi(u)$ (piece placement, side to move, historical castling rights, strictly legal en passant square). For any position $x \in \mathcal{P}$:
- $m_{\text{cpr}}(x) := |\pi^{-1}(x)| \in \mathbb{Z}_{\ge 0}$ is its exact `cpr` multiplicity (computed by `calc_mult_wtm(colour_rule=false, head_tables=false)`).
- $m_{\text{BC,cpr}}(x) := |\pi_{\text{BC}}^{-1}(x)| \in \mathbb{Z}_{\ge 0}$ is its exact multiplicity in the bishop-square-colour-restricted space $\mathcal{U}_{\text{BC,cpr}}$ (`C16`, `C19`, `C31`, `C32`, `C35`; computed by `calc_mult_wtm(colour_rule=true, head_tables=false)`).

**Lemma 1 (Support Inclusion, `PROVEN`).** *For every 4-field position $x \in \mathcal{P}$, $m_{\text{BC,cpr}}(x) > 0 \implies m_{\text{cpr}}(x) \ge 1$.*

*Proof.* Let $lb, db \ge 0$ be the counts of light-squared and dark-squared bishops for a given side ($b = lb + db$). Then:
$$\max(0, lb - 1) + \max(0, db - 1) \ge \max(0, lb + db - 2),$$
checked exhaustively on the three mutually exclusive cases: (i) $lb \le 1, db \le 1 \implies 0 \ge 0$; (ii) one of $lb, db$ is $0$ and the other is $b \ge 2 \implies b - 1 > b - 2$; (iii) $lb \ge 1, db \ge 1 \implies (lb - 1) + (db - 1) = lb + db - 2$. Hence the bishop-colour minimum promotion counts satisfy $w_{\text{proms}}^{\text{BC}} \ge w_{\text{proms}}^{\text{T}}$ and $b_{\text{proms}}^{\text{BC}} \ge b_{\text{proms}}^{\text{T}}$. Consequently:
1. Every capacity feasibility check required for $m_{\text{BC,cpr}}(x) > 0$ — namely $w_P + w_{\text{proms}}^{\text{BC}} \le 8 - \text{fixp}$, $b_P + b_{\text{proms}}^{\text{BC}} \le 8 - \text{fixp}$ (where $w_P, b_P$ denote unfixed white/black pawns, i.e. total pawns minus $\text{fixp}$, matching `cprgen` and `calc_mult_wtm`), $\text{maxuwp}_{\text{BC}} \ge 0$, and $\text{maxubp}_{\text{BC}} \ge 0$ — implies the corresponding weaker Tromp inequality.
2. The minimum required opposing-pawn file pairs satisfy $\text{minOpp}_{\text{T}} = \max(0, \text{fixp} + w_P - \text{maxuwp}_{\text{T}}) \le \max(0, \text{fixp} + w_P - \text{maxuwp}_{\text{BC}}) = \text{minOpp}_{\text{BC}}$.
3. In both spaces, the multiplicity is a sum over valid EP-pair choices $e$ (one choice when $\text{fixp} = 0$, up to two adjacent-file capturing-pawn choices when $\text{fixp} = 1$) of elementary symmetric polynomials $e_k(c^{(e)}_0, \dots, c^{(e)}_7)$ evaluated at the same nonnegative integer per-file opposing-pair counts $c^{(e)}_f \in \mathbb{Z}_{\ge 0}$, with degree $k = \text{minOpp}_{\text{BC}}$ vs $k' = \text{minOpp}_{\text{T}} \le k$. Because $e_k(c) > 0 \implies |\{f : c_f > 0\}| \ge k \ge k' \implies e_{k'}(c) > 0$, positivity of $m_{\text{BC,cpr}}(x)$ forces positivity of $m_{\text{cpr}}(x)$. $\square$

*Remark.* The ratio $w_{\text{BC}}(x) := m_{\text{BC,cpr}}(x) / m_{\text{cpr}}(x)$ is well-defined on all of $\mathcal{U}_{\text{cpr}}$ (where $m_{\text{cpr}}(\pi(u)) \ge 1$) and can strictly exceed $1$ when $\text{minOpp}_{\text{BC}} > \text{minOpp}_{\text{T}}$ (observed on $38$ of $15{,}655$ positions in `verify_parity_output.txt`). Lemma 1 shows that support inclusion — not boundedness by $1$ — is all that is required for exact expectation identity.

**Lemma 2 (Exact Unbiasedness of Control-Variate Means, `PROVEN`).** *For any position-level function $f: \mathcal{P} \to \mathbb{R}$, define $Z_f: \mathcal{U}_{\text{cpr}} \to \mathbb{R}$ by*
$$Z_f(u) := \frac{m_{\text{BC,cpr}}(\pi(u))}{m_{\text{cpr}}(\pi(u))} \, f(\pi(u)).$$
*Then for $U \sim \mathrm{Unif}(\mathcal{U}_{\text{cpr}})$,*
$$\mathbb{E}[Z_f(U)] = \frac{1}{N_{\text{cpr}}} \sum_{u \in \mathcal{U}_{\text{cpr}}} \frac{m_{\text{BC,cpr}}(\pi(u))}{m_{\text{cpr}}(\pi(u))} f(\pi(u)) = \frac{1}{N_{\text{cpr}}} \sum_{x:\, m_{\text{cpr}}(x) \ge 1} m_{\text{cpr}}(x) \frac{m_{\text{BC,cpr}}(x)}{m_{\text{cpr}}(x)} f(x) = \frac{1}{N_{\text{cpr}}} \sum_{x \in \mathcal{P}} m_{\text{BC,cpr}}(x) f(x) = \frac{M_f}{N_{\text{cpr}}} =: \mu_f,$$
*where the third equality uses Lemma 1 ($m_{\text{cpr}}(x) = 0 \implies m_{\text{BC,cpr}}(x) = 0$), and $M_f := \sum_{u \in \mathcal{U}_{\text{BC,cpr}}} f(\pi_{\text{BC}}(u)) \in \mathbb{Z}$ is the exact integer count computed by `033`/`036` using `cpr` tables (`2 * WTM` by colour-reflection symmetry).* $\square$

### 1.2 Two-Phase Horvitz-Thompson Estimator and Control-Variate Augmentation

Let $U_1, \dots, U_n \stackrel{\text{i.i.d.}}{\sim} \mathrm{Unif}(\mathcal{U}_{\text{cpr}})$ be the $n$ Phase-1 draws partitioned into $C$ equal chunks of $m = n / C$ draws (for `big9e8`, $C = 900$, $m = 10^6$, $n = 9 \times 10^8$). Let $\mathcal{F}_1 := \sigma(U_1, \dots, U_n)$ be the Phase-1 $\sigma$-algebra. For each draw $i \in \{1, \dots, n\}$:
- $C_i \in \{0, 1\}$ indicates that $U_i$ survives the sound cheap rules and Texel Stage 1 (`unknown:` or `legal:` in `s1/cXXXXXX.s1.txt`), with Stage-1 candidate weight $w_{1,i} := C_i / m_{\text{cpr}}(\pi(U_i))$.
- $y_i \in \{0, 1\}$ indicates true FIDE reachability (conditional on Stage-1 soundness; `C11`/`C12` bias bound $\le 1.65 \times 10^{40}$ applies identically to both primary and CV). The true legal weight is $w_i := y_i w_{1,i} = w_{1,i} - d_i$, where $d_i := (1 - y_i) w_{1,i}$ is nonzero only on Stage-1-surviving illegals.
- In Phase 2, each Stage-1 candidate is selected independently with probability $\pi \in (0, 1]$ ($\delta_i \sim \mathrm{Bernoulli}(\pi)$, independent across $i$ and independent of $\mathcal{F}_1$; $\pi = 0.001$ in `big9e8`).
- The Horvitz-Thompson per-draw legal weight is
$$\tilde{w}_i := w_{1,i} - \frac{\delta_i}{\pi} d_i = w_i + \eta_i, \qquad \eta_i := \left(1 - \frac{\delta_i}{\pi}\right) d_i.$$
- The primary Horvitz-Thompson estimator (`estimate.py`, `estimate_settled.py`) is
$$\hat{L}_{\text{primary}} := \frac{N_{\text{cpr}}}{n} \sum_{i=1}^n \tilde{w}_i + B_{\text{omit}} = \frac{N_{\text{cpr}}}{n}\!\left(A_1 - \frac{R_1}{\pi}\right) + B_{\text{omit}},$$
where $A_1 = \sum_{i=1}^n w_{1,i}$, $R_1 = \sum_{i: \delta_i = 1} d_i$, and $B_{\text{omit}} = (6.64 \pm 0.88) \times 10^{39}$ (`C7`) corrects for reachable positions with $m_{\text{cpr}}(x) = 0$.

For the pre-registered $4$-dimensional feature vector $Z_i = Z(U_i) \in \mathbb{R}^4$ with exact mean $\mu_Z \in \mathbb{Q}^4$ and **frozen** coefficient vector $\beta_0 \in \mathbb{R}^4$ (fixed independently of `big9e8`), the secondary control-variate estimator is:
$$\hat{L}_{\text{CV}} := \hat{L}_{\text{primary}} - N_{\text{cpr}} \beta_0^\top (\bar{Z} - \mu_Z) = \frac{N_{\text{cpr}}}{n} \sum_{i=1}^n \tilde{w}_i^{\text{CV}} + B_{\text{omit}},$$
where $\bar{Z} := \frac{1}{n} \sum_{i=1}^n Z_i$ and
$$\tilde{w}_i^{\text{CV}} := \tilde{w}_i - \beta_0^\top (Z_i - \mu_Z) = \underbrace{\big[w_i - \beta_0^\top (Z_i - \mu_Z)\big]}_{\psi_i} + \underbrace{\left(1 - \frac{\delta_i}{\pi}\right) d_i}_{\eta_i}.$$

**Theorem 1 (Finite-Sample Unbiasedness & Two-Phase Orthogonality, `PROVEN`).** *For ANY deterministic vector $\beta_0 \in \mathbb{R}^4$ fixed independently of $(U_1, \dots, U_n, \delta_1, \dots, \delta_n)$:*
1. ***Exact finite-sample unbiasedness***: $\mathbb{E}[\hat{L}_{\text{CV}}] = \mathbb{E}[\hat{L}_{\text{primary}}] = L_{\text{cpr}} + \mathbb{E}[B_{\text{omit}}]$ (where $L_{\text{cpr}} := \sum_{x: m_{\text{cpr}}(x) \ge 1} y(x)$ is the exact count of Stage-1-passing legal positions in $\mathcal{U}_{\text{cpr}}$).
2. ***Phase-1 / Phase-2 exact orthogonality***: $\mathrm{Cov}(\psi_i, \eta_j) = 0$ and $\mathrm{Cov}(Z_i, \eta_j) = 0$ for all $i, j \in \{1, \dots, n\}$, and $\mathrm{Cov}(\eta_i, \eta_j) = 0$ for all $i \ne j$.
3. ***Exact variance decomposition***:
$$\mathrm{Var}(\hat{L}_{\text{CV}}) = \underbrace{\frac{N_{\text{cpr}}^2}{n} \mathrm{Var}(\psi_1)}_{V_{1,\text{CV}}} + \underbrace{\frac{N_{\text{cpr}}^2}{n} \frac{1-\pi}{\pi} \mathbb{E}[d_1^2]}_{V_2 \text{ (identical to primary)}} + \mathrm{Var}(B_{\text{omit}}),$$
*where $\mathrm{Var}(\psi_1) = \mathrm{Var}(w_1) - 2 \beta_0^\top \mathrm{Cov}(Z_1, w_1) + \beta_0^\top \Sigma_{ZZ} \beta_0$ and $\Sigma_{ZZ} := \mathrm{Cov}(Z_1, Z_1)$.*

*Proof.* By Lemma 2, $\mathbb{E}[Z_i] = \mu_Z$, so $\mathbb{E}[\bar{Z} - \mu_Z] = 0$. Since $\beta_0$ is deterministic, $\mathbb{E}[N_{\text{cpr}} \beta_0^\top (\bar{Z} - \mu_Z)] = 0$, proving (1). Conditioned on $\mathcal{F}_1$, $\psi_i$, $Z_i$, and $d_j$ are measurable, while $\mathbb{E}[1 - \delta_j / \pi \mid \mathcal{F}_1] = 0$. By the law of total expectation, $\mathbb{E}[\psi_i \eta_j] = \mathbb{E}[\psi_i \mathbb{E}[\eta_j \mid \mathcal{F}_1]] = 0$ and $\mathbb{E}[\eta_j] = 0$, so $\mathrm{Cov}(\psi_i, \eta_j) = 0$ (and identically $\mathrm{Cov}(Z_i, \eta_j) = 0$). For $i \ne j$, conditional independence of $\delta_i, \delta_j$ given $\mathcal{F}_1$ yields $\mathrm{Cov}(\eta_i, \eta_j) = \mathbb{E}[d_i d_j \mathrm{Cov}(1 - \delta_i/\pi, 1 - \delta_j/\pi \mid \mathcal{F}_1)] = 0$, proving (2). Since $(\psi_i)_{i=1}^n$ are i.i.d. and orthogonal to $(\eta_j)_{j=1}^n$, and $B_{\text{omit}}$ (`C7`) is an independent external error term,
$$\mathrm{Var}(\hat{L}_{\text{CV}}) = \frac{N_{\text{cpr}}^2}{n^2}\left(\sum_{i=1}^n \mathrm{Var}(\psi_i) + \sum_{i=1}^n \mathrm{Var}(\eta_i)\right) + \mathrm{Var}(B_{\text{omit}}),$$
and $\mathrm{Var}(\eta_i) = \mathbb{E}[\mathrm{Var}(\eta_i \mid \mathcal{F}_1)] = \frac{1-\pi}{\pi} \mathbb{E}[d_i^2]$, establishing (3). $\square$

### 1.3 Variance Estimators and 95% Confidence Intervals (`PROVEN`)

Let $S_Z = \sum_{i=1}^n Z_i$, $S_{ZZ} = \sum_{i=1}^n Z_i Z_i^\top$, $S_{Zw_1} = \sum_{i=1}^n Z_i w_{1,i}$, $A_1 = \sum_{i=1}^n w_{1,i}$, $A_2 = \sum_{i=1}^n w_{1,i}^2$ be the exact Phase-1 sums (computed over all $n$ draws by `cv_scan.exe` and cross-checked against `s1/c*.done.json`), and let $R_1 = \sum_{i \in S_2, \text{ill}} m_i^{-1}$, $R_2 = \sum_{i \in S_2, \text{ill}} m_i^{-2}$, and $S_{Zd}^{\text{S2}} = \sum_{i \in S_2, \text{ill}} Z_i / m_i$ be the Stage-2 illegal sums (evaluated for `low`: illegals + unknowns, and `high`: verified illegals only).

#### (A) Draw-Level Variance Estimator and 95% CI (Primary CV SE)
Define $\hat{T} = A_1 - R_1 / \pi$, $\hat{Q} = A_2 - R_2 / \pi$, and $\widehat{S_{Zw}} = S_{Zw_1} - S_{Zd}^{\text{S2}} / \pi$. Set:
$$\widehat{\mathrm{Var}}(w) := \frac{\hat{Q} - \hat{T}^2 / n}{n - 1}, \qquad \widehat{\Sigma}_{ZZ} := \frac{S_{ZZ} - \frac{1}{n} S_Z S_Z^\top}{n - 1}, \qquad \widehat{\mathrm{Cov}}(Z, w) := \frac{\widehat{S_{Zw}} - \frac{1}{n} S_Z \hat{T}}{n - 1},$$
$$\widehat{\mathrm{Var}}(\psi) := \widehat{\mathrm{Var}}(w) - 2 \beta_0^\top \widehat{\mathrm{Cov}}(Z, w) + \beta_0^\top \widehat{\Sigma}_{ZZ} \beta_0,$$
$$\hat{V}_{1,\text{CV}} := \frac{N_{\text{cpr}}^2}{n} \widehat{\mathrm{Var}}(\psi), \qquad \hat{V}_2 := \left(\frac{N_{\text{cpr}}}{n}\right)^2 \frac{1-\pi}{\pi^2} R_2, \qquad \mathrm{SE}_{\text{CV}} := \sqrt{\hat{V}_{1,\text{CV}} + \hat{V}_2 + \mathrm{SE}(B_{\text{omit}})^2}.$$

**Proposition 1 (Unbiasedness of Variance Components, `PROVEN`).**
1. $\mathbb{E}[\widehat{\Sigma}_{ZZ}] = \Sigma_{ZZ}$ **exactly** (pure Phase-1 sample covariance).
2. $\mathbb{E}[\widehat{\mathrm{Cov}}(Z, w)] = \mathrm{Cov}(Z_1, w_1)$ **exactly**: conditioned on $\mathcal{F}_1$, $\mathbb{E}[\widehat{S_{Zw}} \mid \mathcal{F}_1] = \sum_i Z_i w_i$ and $\mathbb{E}[S_Z \hat{T} \mid \mathcal{F}_1] = S_Z \sum_i w_i$ (zero Phase-2 cross-bias).
3. $\mathbb{E}[\hat{V}_2] = V_2$ **exactly**, since $\mathbb{E}[R_2 \mid \mathcal{F}_1] = \pi \sum_i d_i^2$.
4. $\mathbb{E}[\widehat{\mathrm{Var}}(w)] = \mathrm{Var}(w_1) - \frac{1}{n-1}\frac{1-\pi}{\pi}\mathbb{E}[d_1^2]$ (matching `estimate.py:60` identically so $\beta_0 = 0$ reproduces `estimate.py` to 15+ digits; the $O(1/n)$ Phase-2 subtraction term equals $-V_2 / (n - 1)$, which is $< 10^{-8} V_1$ on `pilot1e7` and $< 10^{-9} V_1$ on `big9e8`).

The draw-level 95% confidence interval is $\hat{L}_{\text{CV}} \pm Z_{95} \, \mathrm{SE}_{\text{CV}}$ with $Z_{95} = 1.959964$ (matching `estimate.py:29`).

#### (B) Model-Free $C$-Chunk Empirical Variance & Student-$t_{C-1}$ CI (Independent Cross-Check)
For each chunk $c \in \{0, \dots, C-1\}$ of $m = n/C$ draws, define the chunk estimator without $B_{\text{omit}}$:
$$\hat{L}_{0,c}^{\text{CV}} := \frac{N_{\text{cpr}}}{m}\!\left(A_{1,c} - \frac{R_{1,c}}{\pi}\right) - N_{\text{cpr}} \beta_0^\top (\bar{Z}_c - \mu_Z), \qquad \bar{Z}_c := \frac{1}{m} S_{Z,c}.$$
Because chunks use disjoint `xoshiro256**` `jump()` streams ($2^{128}$ steps apart) and independent Bernoulli($\pi$) Stage-2 selection, $(\hat{L}_{0,c}^{\text{CV}})_{c=0}^{C-1}$ are i.i.d. with mean $L_{\text{cpr}}$ and average $\frac{1}{C} \sum_{c=0}^{C-1} \hat{L}_{0,c}^{\text{CV}} = \hat{L}_0^{\text{CV}}$. Thus
$$\hat{V}_{\text{chunk}}^{\text{CV}} := \frac{1}{C(C-1)} \sum_{c=0}^{C-1} \left(\hat{L}_{0,c}^{\text{CV}} - \hat{L}_0^{\text{CV}}\right)^2, \qquad \mathrm{SE}_{\text{chunk}}^{\text{CV}} := \sqrt{\hat{V}_{\text{chunk}}^{\text{CV}} + \mathrm{SE}(B_{\text{omit}})^2}$$
is an **exact, model-free unbiased estimator** of $V_{1,\text{CV}} + V_2 + \mathrm{SE}(B_{\text{omit}})^2$ capturing both Phase 1 and Phase 2 simultaneously, yielding the Student-$t$ 95% CI $\hat{L}_{\text{CV}} \pm t_{C-1, 0.975} \, \mathrm{SE}_{\text{chunk}}^{\text{CV}}$ ($t_{99, 0.975} = 1.98421695$ for `pilot1e7`; $t_{899, 0.975} = 1.96260627$ for `big9e8`).

### 1.4 Conservative Unknowns Interval Handling (`PROVEN`)

Let $\mathcal{U}$ be the set of unresolved Stage-2 positions (`unknown`). For any hypothetical true illegal subset $S \subseteq \mathcal{U}$, let $\hat{L}_{\text{CV}}(S)$ and $\mathrm{SE}_{\text{CV}}(S)$ denote the estimate and draw-level SE when $S$ are treated as illegal and $\mathcal{U} \setminus S$ as legal (`low` corresponds to $S = \mathcal{U}$; `high` to $S = \emptyset$). We report the composite 95% interval
$$\mathcal{I}_{95}^{\text{CV}} := \left[\hat{L}_{\text{CV}}(\mathcal{U}) - Z_{95} \mathrm{SE}_{\text{CV}}(\mathcal{U}), \;\; \hat{L}_{\text{CV}}(\emptyset) + Z_{95} \mathrm{SE}_{\text{CV}}(\emptyset)\right].$$

**Lemma 3 (Deterministic Envelope Conservativeness, `PROVEN`).** *Let $U_1 := \sum_{i \in \mathcal{U}} m_i^{-1}$, and define for each $i \in \mathcal{U}$:*
$$c_i := -\frac{1}{m_i} + \frac{2\hat{T}(\emptyset)}{n} + 2 \beta_0^\top (Z_i - \bar{Z}), \qquad c_i^{\text{low}} := -\frac{1}{m_i} + \frac{2\hat{T}(\mathcal{U})}{n} + 2 \beta_0^\top (Z_i - \bar{Z}) = c_i - \frac{2 U_1}{n\pi}, \qquad c_+ := \max\!\left(0, \max_{i \in \mathcal{U}} c_i\right).$$
*If (i) for every $i \in \mathcal{U}$, $\Delta V_2(\{i\}) + \Delta V_1^{\text{lb}}(\{i\}) \ge 0$ (where $\Delta V_2(\{i\}) = (\frac{N_{\text{cpr}}}{n})^2 \frac{1-\pi}{\pi^2 m_i^2}$ and $\Delta V_1^{\text{lb}}(\{i\}) = \frac{N_{\text{cpr}}^2}{n(n-1)\pi m_i} c_i^{\text{low}}$), and (ii)*
$$\mathrm{SE}_{\text{CV}}(\emptyset) \ge \frac{Z_{95}}{2}\!\left[(1-\pi)\frac{N_{\text{cpr}}}{n\pi} + \frac{N_{\text{cpr}}}{n-1} c_+\right],$$
*then for EVERY subset $S \subseteq \mathcal{U}$, $[\hat{L}_{\text{CV}}(S) - Z_{95} \mathrm{SE}_{\text{CV}}(S), \, \hat{L}_{\text{CV}}(S) + Z_{95} \mathrm{SE}_{\text{CV}}(S)] \subseteq \mathcal{I}_{95}^{\text{CV}}$ deterministically.*

*Proof.* For the upper endpoint, adding $S$ to $\emptyset$ decreases $\hat{L}_{\text{CV}}$ by $\Delta L(S) = \frac{N_{\text{cpr}}}{n\pi} \sum_{i \in S} m_i^{-1} \ge 0$, increases $\hat{V}_2$ by $\Delta V_2(S) = (1-\pi)\sum_{i \in S} (\frac{N_{\text{cpr}}}{n\pi m_i})^2 \le (1-\pi)\frac{N_{\text{cpr}}}{n\pi}\Delta L(S)$, and changes $\hat{V}_{1,\text{CV}}$ by $\Delta V_1(S) = \frac{N_{\text{cpr}}^2}{n(n-1)\pi} \sum_{i \in S} \frac{c_i}{m_i} - \frac{N_{\text{cpr}}^2}{n^2(n-1)\pi^2}(\sum_{i \in S} m_i^{-1})^2 \le \frac{N_{\text{cpr}}}{n-1} c_+ \Delta L(S)$. If $\Delta V_2(S) + \Delta V_1(S) \le 0$ then $\mathrm{SE}_{\text{CV}}(S) \le \mathrm{SE}_{\text{CV}}(\emptyset)$ and $U(S) \le U(\emptyset)$ trivially; otherwise concavity of $\sqrt{\cdot}$ gives $\mathrm{SE}_{\text{CV}}(S) - \mathrm{SE}_{\text{CV}}(\emptyset) \le \frac{\Delta V_2(S) + \Delta V_1(S)}{2\,\mathrm{SE}_{\text{CV}}(\emptyset)}$, so condition (ii) yields $U(S) - U(\emptyset) \le -\Delta L(S) + \frac{Z_{95}}{2\,\mathrm{SE}_{\text{CV}}(\emptyset)}[(1-\pi)\frac{N_{\text{cpr}}}{n\pi} + \frac{N_{\text{cpr}}}{n-1}c_+]\Delta L(S) \le 0$. For the lower endpoint, let $R := \mathcal{U} \setminus S$ and $D(R) := \sum_{i \in R} m_i^{-1} \ge 0$. Moving from $S$ to $\mathcal{U}$ decreases $\hat{L}_{\text{CV}}$ by $\frac{N_{\text{cpr}}}{n\pi} D(R) \ge 0$, while using $\hat{T}(S)^2 - \hat{T}(\mathcal{U})^2 = \frac{D(R)}{\pi}(2\hat{T}(\mathcal{U}) + \frac{D(R)}{\pi})$ gives the exact identity
$$\hat{V}_{\text{CV}}(\mathcal{U}) - \hat{V}_{\text{CV}}(S) = \sum_{i \in R} \Delta V_2(\{i\}) + \frac{N_{\text{cpr}}^2}{n(n-1)\pi}\sum_{i \in R}\frac{1}{m_i}\!\left(c_i^{\text{low}} + \frac{D(R)}{n\pi}\right) \ge \sum_{i \in R}\!\left(\Delta V_2(\{i\}) + \Delta V_1^{\text{lb}}(\{i\})\right) \ge 0$$
by condition (i), so $\mathrm{SE}_{\text{CV}}(\mathcal{U}) \ge \mathrm{SE}_{\text{CV}}(S)$ and $L(\mathcal{U}) \le L(S)$ for every $S \subseteq \mathcal{U}$. $\square$

`apply_cv.py` verifies conditions (i) and (ii) explicitly at runtime on every run (`upper_safety_margin = 2.70x` on `pilot1e7`, projected `~5.1x` on `big9e8`).

---

## 2. Frozen Feature Vector, Exact Integer Numerators, and Frozen $\beta_0$ (`COMPUTED`)

All four features are evaluated on the **WTM-normalized** 4-field FEN (if Black is to move, swap piece colours, vertically mirror ranks $r \leftrightarrow 9-r$, swap KQ/kq castling bits, and reflect EP rank $3 \leftrightarrow 6$), multiplied by $w_{\text{BC}}(x) = m_{\text{BC,cpr}}(x)/m_{\text{cpr}}(x)$:
- `case000`: no castling rights and no EP square (`cstl == 0 && ep == none`).
- `!adjK`: kings are not adjacent ($\max(|f_K - f_k|, |r_K - r_k|) \ge 2$).
- `!localNTM`: the side-not-to-move king (`k` after WTM normalization) is NOT attacked locally by any white pawn, knight, distance-1 orthogonal Q/R, or distance-1 diagonal Q/B (`C31`/`C32`).
- `K_far`: number of clear sliding rays of length $\ge 2$ from `k` terminating at an attacking white Q/R (orthogonal) or Q/B (diagonal).
- `ModeB_fail_le4`: on `case000` with $w_M + b_M \le 4$ missing pieces ($w_M = 16 - w_{\text{tot}}, b_M = 16 - b_{\text{tot}}$), the exact `036` Mode B pawn-column DP (`C35`, proved 0 false exclusions on 216,173 legal positions) rejects the pawn structure as unreachable.

Exact denominator: $N_{\text{cpr}} = 8726713169886222032347729969256422370854716254$.

| Idx | Feature | Definition | Exact `cpr` Numerator $M_j$ (`2 * WTM`) | Exact $\mu_{Z,j} = M_j / N_{\text{cpr}}$ | Frozen $\beta_{0,j}$ (`prereg_params.json`) | $\mathrm{SE}(\hat{\beta}_j)$ (Pilot) |
|---:|---|---|---:|---:|---:|---:|
| 0 | `Z_U_pass_000` | $w_{\text{BC}} \mathbf{1}[\text{case000} \land \neg\text{adjK} \land \neg\text{localNTM} \land \neg\text{ModeB\_fail}_{\le 4}]$ | `1627575682522443056726284719288336598675229176` | `0.18650500490136576` | `+0.4874595872018072` | `0.0001675` |
| 1 | `Z_S1_pass_000` | $Z_0 \cdot K_{\text{far}}$ | `788403279363047624523985893904632669601059104` | `0.09034366823051280` | `-0.46627890893786567` | `0.0002503` |
| 2 | `Z_S2_pass_000` | $Z_0 \cdot \binom{K_{\text{far}}}{2}$ | `150338265847711896828145711242981575470259752` | `0.017227364177213125` | `+0.3559919189940091` | `0.0004347` |
| 3 | `Z_B2_o17` | $w_{\text{BC}} \mathbf{1}[\neg\text{case000} \land \neg\text{adjK} \land \neg\text{localNTM}] (1 - K_{\text{far}} + \binom{K_{\text{far}}}{2})$ | `14180549449819990136849927053263798140528814` | `0.0016249588102372424` | `+0.13025565674302284` | `0.0013038` |

**Exact Combinatorial Reconciliation (`PROVEN` / `COMPUTED` in `extract_exact_means_output.txt` & `freeze_params.py`)**:
- $M_0 = \text{033:GRAND\_U} - (\text{036:le3\_U} + \text{036:eq4\_U}) = \text{036:CASE000\_PASS\_GRAND U}$.
- $M_1 = \text{033:GRAND\_S1} - (\text{036:le3\_S1} + \text{036:eq4\_S1}) = \text{036:CASE000\_PASS\_GRAND S1}$.
- $M_2 = \text{033:GRAND\_S2} - (\text{036:le3\_S2} + \text{036:eq4\_S2}) = \text{036:CASE000\_PASS\_GRAND S2}$.
- $M_3 = 2 \cdot (\text{036:castling15\_B2} + \text{036:ep16\_B2}) = 2 \cdot \text{036:A2\_OTHER17\_CPR\_WTM B2}$.
- Exact Bonferroni-2 upper-bound sum identity (`C35`):
  $$(M_0 - M_1 + M_2) + M_3 = 1003691218456927319167294463679949302684958638 = N_{\text{036,comb}}(\text{cpr}).$$

---

## 3. Feature Selection, Cross-Validation & Justification of Frozen $\beta_0$ (`COMPUTED`)

We scanned 18 exact-mean `cpr` basis features (`Z_BC`, `Z_adjK`, `Z_loc_000`, `Z_S1_000`, `Z_S2_000`, `Z_loc_o17`, `Z_S1_o17`, `Z_S2_o17`, `Z_MB_{U,S1,S2}`, `Z_MB_le3_B2`, `Z_loc_ep`, `Z_B2_ep`, and 4 `033` king-square geometry zones) across all $10^7$ draws of `pilot1e7` and all $10^6$ draws of Tromp 1M (`calib_scan.cpp`, `calibrate_cv.py`; full logs in `calib_scan_output.txt` and `calibrate_cv_output.txt`).

### 3.1 Candidate Model Comparison (Selected Models from 23 Evaluated)

| Model | $k$ | $\kappa(\Sigma_{ZZ})$ | 1M IS $R^2$ | Pilot IS $R^2$ | OOS `1M->Pil` | OOS `Pil->1M` | Pilot 10-fold $R^2$ | Phase-1 VR (10f) | Phase-1 SE Ratio |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `M01_BC_1f` (`Z_BC`) | 1 | 1.0 | 0.03842 | 0.03858 | 0.03858 | 0.03842 | 0.03859 | 1.0401x | 0.98051 |
| `M02_adjK_1f` (`Z_adjK`) | 1 | 1.0 | 0.04954 | 0.04976 | 0.04976 | 0.04954 | 0.04977 | 1.0524x | 0.97479 |
| `M03_loc_1f` (`Z_loc_all18`) | 1 | 1.0 | 0.19382 | 0.19464 | 0.19464 | 0.19382 | 0.19468 | 1.2417x | 0.89739 |
| `M04_036comb_1f` (`Z_B2_036_comb`) | 1 | 1.0 | 0.44958 | 0.45095 | 0.45094 | 0.44957 | 0.45104 | 1.8216x | 0.74092 |
| `M06_A2_3f` (`all18 U,S1,S2`) | 3 | 17.1 | 0.35586 | 0.35717 | 0.35716 | 0.35585 | 0.35724 | 1.5558x | 0.80172 |
| `M09_036_5f` (`036` 5-feature CV) | 5 | 262.4 | 0.45462 | 0.45614 | 0.45614 | 0.45462 | 0.45624 | 1.8390x | 0.73740 |
| **`C3_p0_3f_B2o17_4f` (FROZEN)** | **4** | **132.4** | **0.45960** | **0.46107** | **0.46106** | **0.45959** | **0.46117** | **1.8559x** | **0.73405** |
| `C5_p0_3f_o17_3f_6f` | 6 | 1467.1 | 0.45960 | 0.46107 | 0.46107 | 0.45960 | 0.46117 | 1.8559x | 0.73405 |
| `M12_000_o17_MB_9f` | 9 | 1773.2 | 0.45960 | 0.46107 | 0.46107 | 0.45960 | 0.46117 | 1.8559x | 0.73405 |
| `M18_all18` (all 18 basis feats) | 18 | 11776.1 | 0.45968 | 0.46108 | 0.46104 | 0.45963 | 0.46117 | 1.8559x | 0.73405 |

### 3.2 Why `C3_p0_3f_B2o17_4f` Is Optimal (`COMPUTED`)

1. **Beats `036`'s 5-feature CV (`M09_036_5f`) with fewer features and $2\times$ better conditioning**: separating `case000` ModeB-pass (legal rate $\approx 48.75\%$) from `other-17` castling+EP (legal rate $\approx 13.03\%$) raises $R^2$ by $+0.00493$ (`0.45624` $\to$ `0.46117`, VR `1.8390x` $\to$ `1.8559x`) while cutting $k$ from $5 \to 4$ and condition number from $262.4 \to 132.4$.
2. **Matches the full 18-feature ceiling (`M18_all18`) to 5 decimal places**: adding `Z_BC`, `Z_adjK`, `Z_MB_le3`, `Z_EP`, 4 king-square geometry zones, or separate `(U,S1,S2)` for `other-17`/`ModeB_fail` gains $< 0.00001$ in-sample and slightly *hurts* `1M -> Pilot` OOS (`0.46106` vs `0.46104`) while inflating $\kappa$ by $90\times$ ($132.4 \to 11{,}776$). Because $w \equiv 0$ on `ModeB_fail` (0 false exclusions, `C35`), folding `ModeB_fail` out of `(U, S1, S2)` on `case000` discards three zero-signal covariates cleanly.
3. **Freeing `(U, S1, S2)` on `case000`** yields $\beta_0 \approx (+0.4875, -0.4663, +0.3560)$, optimally damping the Bonferroni-2 $K_{\text{far}} \ge 3$ overshoot compared to rigid $(+1, -1, +1)$ (`M04_036comb_1f`, $R^2 = 0.45104$).
4. **Cross-split stability**:
   - 50/50 `pilot1e7` splits: `chunks 0..49 -> 50..99` gives $R^2 = 0.46128$ (`VR = 1.8563x`); `50..99 -> 0..49` gives $R^2 = 0.46085$ (`VR = 1.8548x`).
   - `1M -> Pilot`: $R^2 = 0.46106$ (`SE_draw = 4.6429e41`, empirical 100-chunk `VR = 1.908x`).
   - `Pilot -> 1M`: $R^2 = 0.45959$ (vs `0.45960` IS!), `VR = 1.8505x`, lifting Tromp 1M from `4.790885e44` (`-1.66 SE` vs Österlund) to **`4.813188e44 ± 1.4541e42`** (`-0.72 SE` vs Österlund).

### 3.3 Justification for Freezing $\beta_0 = \hat{\beta}_{\text{pilot1e7,settled}}$ (Not Pooled with 1M)

1. **Pipeline & RNG parity**: `pilot1e7` uses the exact `cprgen` `xoshiro256**` ranker and Stage-1/Stage-2 `m_cpr` estimator of `big9e8`, whereas Tromp's 1M sample exhibits `C18`'s $-2.7\,\mathrm{SE}$ survivor-rate shift from Haskell `random-1.1` (visible also in `Z_U_pass_000` $z = -1.81$ and `Z_B2_pass_rank18` $z = -2.49$ on 1M vs $\chi^2_4 = 1.048, p = 0.9024$ on `pilot1e7`).
2. **Negligible coefficient estimation noise**: with $p = 4$ and $n_{\text{train}} = 10^7$, the finite-training-sample variance penalty $1 + p/n_{\text{train}} = 1 + 4 \times 10^{-7}$ is sub-parts-per-million. Comparing $\hat{\beta}_{\text{pilot,settled}}$ vs $\hat{\beta}_{\text{pooled,11M}}$ (`[+0.48732, -0.46615, +0.35601, +0.13037]`) shows $< 0.03\%$ shift in coefficients and $< 10^{-7}$ difference in Phase-1 variance.
3. **Clean external OOS benchmark**: keeping Tromp 1M out of $\beta_0$ preserves an uncontaminated $10^6$-draw external OOS test set.

### 3.4 Projected Impact on `big9e8` ($n = 9 \times 10^8$, $\pi = 0.001$) (`ESTIMATED`)

Using `pilot1e7` settled Phase-1 relative variance per draw (`16.9270` primary $\to$ `9.1209` CV at $R^2_{\text{10f}} = 0.46117$, $\text{VR}_1 = 1.8559\times$; $\mathbb{E}[n_{S2}] \approx 50{,}762$; Österlund 95% half-width $\pm 0.0802\%$, full width $0.1604\%$):

| Scenario (`q` = Stage-1-surviving illegal rate) | Primary Settled 95% HW | **CV Settled 95% HW** | Primary Auto Full Width | **CV Auto Full Width** |
|---|---:|---:|---:|---:|
| Phase 1 only ($q = 0$) | $\pm 0.0269\%$ (`2.98x` Ost) | **$\pm 0.0197\%$ (`4.07x` Ost)** | — | — |
| Österlund rate ($q = 0.017\%$, $\approx 8.6$ hard) | $\pm 0.0292\%$ (`2.75x` Ost) | **$\pm 0.0228\%$ (`3.52x` Ost)** | $0.0731\%$ (`2.20x` Ost) | **$0.0595\%$ (`2.70x` Ost)** |
| Pooled rate ($q = 0.032\%$, $\approx 16.2$ hard) | $\pm 0.0311\%$ (`2.58x` Ost) | **$\pm 0.0252\%$ (`3.19x` Ost)** | $0.0900\%$ (`1.78x` Ost) | **$0.0769\%$ (`2.09x` Ost)** |
| Pilot point rate ($q = 0.035\%$, $\approx 17.8$ hard) | $\pm 0.0315\%$ (`2.55x` Ost) | **$\pm 0.0256\%$ (`3.13x` Ost)** | $0.0934\%$ (`1.72x` Ost) | **$0.0804\%$ (`1.99x` Ost)** |

---

## 4. Pre-Registered Diagnostic Gates & Reporting Protocol

When `apply_cv.py` runs on `big9e8`, it evaluates:
1. **Per-chunk parity invariants (hard fail on any discrepancy)**: all $C = 900$ chunks present, `seed == 20261205`, `model_id == "C3_p0_3f_B2o17_4f"`, `m_cpr_mismatches == 0`, exact integer match on `draws`, `survivors`, `candidates`, `rank_rejections` vs `s1/cXXXXXX.done.json`, and `sum_w1`, `sum_w1_sq` matching exact rational `A1_c`, `A2_c` within $10^{-11}$ relative error.
2. **Feature balance diagnostic gates on $(\bar{Z} - \mu_Z)$**:
   - Marginal z-scores $z_j = (\bar{Z}_j - \mu_{Z,j}) / \sqrt{\widehat{\Sigma}_{ZZ,jj} / n}$ for $j = 0,1,2,3$.
   - Joint Mahalanobis statistic $Q = n (\bar{Z} - \mu_Z)^\top \widehat{\Sigma}_{ZZ}^{-1} (\bar{Z} - \mu_Z) \sim \chi^2_4$, with exact survival $p_{\chi^2} = (1 + Q/2) e^{-Q/2}$.
   - **`PASS`**: $\max_j |z_j| \le 3.0$ and $p_{\chi^2} \ge 0.005$.
   - **`WARN`**: $3.0 < \max_j |z_j| \le 4.0$ or $10^{-4} \le p_{\chi^2} < 0.005$ (inspect per-chunk distribution; still report CV with note).
   - **`FAIL`**: $\max_j |z_j| > 4.0$ or $p_{\chi^2} < 10^{-4}$ (**HALT** — diagnose RNG/unranking/evaluator defect before reporting CV!).
3. **Paired consistency vs Primary**: report $\Delta_{\text{CV}} = \hat{L}_{\text{CV}} - \hat{L}_{\text{primary}} = -N_{\text{cpr}} \beta_0^\top (\bar{Z} - \mu_Z)$, $\mathrm{SE}(\Delta_{\text{CV}}) = N_{\text{cpr}}\sqrt{\beta_0^\top \widehat{\Sigma}_{ZZ} \beta_0 / n}$, and $z_{\text{diff}} = \Delta_{\text{CV}} / \mathrm{SE}(\Delta_{\text{CV}}) \sim \mathcal{N}(0, 1)$.
4. **Reporting discipline**:
   - Primary pre-registered headline remains the unmodified Horvitz-Thompson estimate (`estimate.py` / `estimate_settled.py`, `C25`).
   - Secondary pre-registered estimate is $\hat{L}_{\text{CV}}$ using the frozen $\beta_0$ verbatim, reported symmetrically regardless of the sign or magnitude of $\Delta_{\text{CV}}$ (whenever Gate $\ne$ `FAIL`).
   - Both draw-level 95% CI and 900-chunk Student-$t_{899}$ 95% CI are reported alongside achieved vs predicted $R^2$ and VR. In-sample OLS $\hat{\beta}_{\text{OLS}}$ is logged solely as an exploratory diagnostic and is **never** substituted for $\beta_0$.

---

## 5. End-to-End Validation Results (`COMPUTED`)

All raw logs are saved in `experiments/038-cv-preregistration/`:

1. **`pilot1e7` Full End-to-End Test (`test_pilot1e7_scan_output.txt`, `test_pilot1e7_cv_output.txt`, `test_pilot1e7_cv.json`)**:
   - `cv_scan.exe scan` on unmodified `D:\tools\runs\pilot1e7` (100 chunks, $10^7$ draws, 2T BelowNormal): `133.745s` (`26.7 µs/draw/thread`, implying `~3.3 hours` at 12T for `big9e8` after `big9e8` finishes). Resume re-run: `todo=0 skipped=100` in `3.8s`.
   - Chunk parity: `100/100 verified`, `m_cpr_mismatches = 0`, `max rel err sum_w1 = 0.00e+00`, `sum_w1_sq = 0.00e+00`.
   - Balance gate: marginal $z = [-0.087, +0.718, +0.893, +0.128]$, $\chi^2_4 = 1.0482$ ($p = 0.9024$) $\implies$ **`PASS`**. $\Delta_{\text{CV}} = +2.1218 \times 10^{41}$ ($z_{\text{diff}} = +0.498, p = 0.6185$).
   - **Automatic baseline (`2,827` legal, `0` illegal, `24` unknown)**:
     - Primary: `[4.763805e+44, 4.835884e+44]` (exact `C21` match).
     - Secondary CV: `low = 4.786146e+44 ± 9.4112e+41`, `high = 4.825707e+44 ± 4.6061e+41`, draw 95% interval **`[4.767701e+44, 4.834735e+44]`** (`1.4006%` vs `1.5067%`), chunk $t_{99}$ interval `[4.768743e+44, 4.834535e+44]`, `conservativeness_check = True` (`upper_margin = 2.70x`).
   - **Fully settled (`2,850` legal, `1` verified illegal `#13`, `0` unknown; manifest `experiments/040-post-run-checklist/pilot1e7_settled_unknowns.json`)**:
     - Primary: **`4.823004e+44 ± 6.3016e+41`**, CI `[4.810653e+44, 4.835355e+44]` (exact `C23` match).
     - Secondary CV: **`4.825126e+44 ± 4.6429e+41`** (`p1 = 4.606e+41`, `p2 = 5.803e+40`), draw 95% CI **`[4.816026e+44, 4.834225e+44]`** ($\pm 0.1886\%$ vs $\pm 0.2561\%$), chunk $t_{99}$ CI `[4.816335e+44, 4.833916e+44]` (`SE_chunk = 4.4303e+41`, `0.954x` draw SE), Phase-1 $R^2 = 0.46107$, Phase-1 VR $= 1.8555\times$, total VR $= 1.8422\times$, empirical 100-chunk VR $= 1.9092\times$, vs Österlund $+0.0297\%$ ($z_{\text{indep}} = +0.28$).
2. **Tromp 1M External OOS Test (`test_1m_scan_output.txt`, `test_1m_cv_output.txt`, `test_1m_cv.json`)**:
   - `cv_scan.exe scan-fens`: `draws=1000000 legal=56011 mm_head=0 diff_cpr=16 sec=6.503`.
   - Balance gate: marginal $z = [-1.806, -0.097, +1.120, +0.935]$, $\chi^2_4 = 6.4761$ ($p = 0.1663$) $\implies$ **`PASS`**.
   - Primary: `4.790885e+44 ± 1.9781e+42` (`z = -1.66` vs Österlund) $\to$ Secondary CV: **`4.813188e+44 ± 1.4541e+42`** (`z = -0.72` vs Österlund), achieved OOS $R^2 = 0.45959$ (vs IS OLS `0.45960`), VR $= 1.8505\times$, SE ratio $= 0.73512$.
3. **Parity, Cross-Check, Fault-Injection & Read-Only Battery (`verify_parity_output.txt`)**:
   - **15,655 distinct FENs** row-by-row C++ `cv_scan.exe eval-fens` vs pure-Python `apply_cv.eval_cv4_py` (all 2,851 `pilot1e7` `s2/selected.tsv` + 7,348 EP + 537 castling + strided 1M; 957 `m_cpr > 1`, 5,328 `m_bc != m_cpr`, 5,066 `m_bc == 0`, 38 `m_bc > m_cpr`): **`max |z_cpp - z_py| = 0.000e+00`, 0 integer mismatches**.
   - **All 100 `pilot1e7` chunks individually** vs independent 18-feature `calib_scan.exe`: `max rel diff = 2.211e-16` (1 ULP); Tromp 1M vs `calib_scan.exe`: `max rel diff = 1.562e-16`.
   - **Independent cross-check vs `experiments/036-further-exclusions/mc_and_legal_5b_output.txt`**: exact 7-digit match on `a2_o17_B2 = 1.451543e+43`, `mb_pass_000_B2 = 9.853015e+44`, and `comb_036_B2 = 9.998169e+44`.
   - **15-case fault-injection battery** (writing inside `--outdir`, unverified illegal, self-verified illegal, certificate inside `--outdir`, SAN/UCI null moves, wrong target FEN, empty/malformed/missing-FEN/non-ILLEGAL JSON certificates, tampered chunk `seed`/`sum_w1`/`m_cpr_mismatches`) + positive `cert039-v1` (`fen4`) JSON certificate check + Lemma 3 Condition (i) counterexample test: all PASS.
   - **Read-only audit**: all `10,359` files in `D:\tools\runs\pilot1e7` 100% untouched.

---

## 6. Frozen SHA-256 Manifest

Zero `.exe` files exist in the repository (`EXE_IN_REPO_COUNT=0`). The compiled binary resides out-of-tree at `D:\tools\builds\cv038\cv_scan.exe` (reproducible from `cv_scan.cpp` with zero warnings under WinLibs GCC `g++ -O3 -std=c++17 -Wall -Wextra -static`).

| File | Bytes | SHA-256 |
|---|---:|---|
| `experiments/038-cv-preregistration/prereg_params.json` | 3,693 | `c975cdf38ed998e8c4186493117ef7e9150a742ae6faa816426db999d61f4a29` |
| `experiments/038-cv-preregistration/cv_scan.cpp` | 74,918 | `9bb22a69368878eaa37156140b04bb9ef546772d5bf772c2c5e7b834aed5d75a` |
| `experiments/038-cv-preregistration/apply_cv.py` | 76,525 | `7b41533e25c96e901ca4fdd58c3f02c7d97a612e3ac38d45105cb89db1602a3d` |
| `experiments/038-cv-preregistration/extract_exact_means.py` | 11,033 | `424473adc032cdf8442144a1df132d0bcd5927069dc0721024a2741d5200bd1b` |
| `experiments/038-cv-preregistration/exact_cpr_constants.json` | 6,043 | `ce8e6ad1b6c8b2f9d3f4b32703075b049a5f1f1b5d285fa038a542ea737026de` |
| `experiments/038-cv-preregistration/calib_scan.cpp` | 71,449 | `8fef4d55d51b9aebcd54e6551feaddb2363adddf5a0a54302886a8d774d02f36` |
| `experiments/038-cv-preregistration/calibrate_cv.py` | 25,581 | `5c3c936b58170567cdad81943f11971df3e0549ff1cb8c43f29606224131ac87` |
| `experiments/038-cv-preregistration/calibration_summary.json` | 29,449 | `ca60151d7a5e3a16e9af7bf747fd03ce18b0113872d8cecdb516759788f09df3` |
| `experiments/038-cv-preregistration/freeze_params.py` | 5,725 | `b544b24d4f7b783f3a2375ebaa7c447dd44dc3a4f2d8ec8a61273c2f288a6fc0` |
| `experiments/038-cv-preregistration/verify_parity.py` | 24,190 | `82db086b51622427ef9276ef3d98c3738cdcf78c96d5f3b76a9f15e795767ef2` |
| `D:\tools\builds\cv038\cv_scan.exe` (out-of-tree binary) | 3,051,646 | `b60b80b25136147a4c275acb434029844b9924e2c97124497bf778f5c1c3be83` |

---

## 7. Exact Post-Run Commands for `big9e8` (Run ONLY After `big9e8` Finishes)

### Step 1 — Verify Frozen SHA-256 Hashes Before Execution
```powershell
Get-FileHash -Algorithm SHA256 `
  experiments\038-cv-preregistration\prereg_params.json, `
  experiments\038-cv-preregistration\cv_scan.cpp, `
  experiments\038-cv-preregistration\apply_cv.py, `
  D:\tools\builds\cv038\cv_scan.exe | Format-Table Hash, Path -AutoSize
```
*(If rebuilding `cv_scan.exe`: `$env:PATH = "D:\tools\winlibs\mingw64\bin;" + $env:PATH; g++ -O3 -std=c++17 -Wall -Wextra -static experiments\038-cv-preregistration\cv_scan.cpp -o D:\tools\builds\cv038\cv_scan.exe`.)*

### Step 2 — Replay `big9e8` Phase-1 Stream & Compute Per-Chunk CV Sufficient Statistics
Strictly read-only on `D:\tools\runs\big9e8`; resumable per chunk (`c000000.cv.json`..`c000899.cv.json`, atomic `.tmp` rename). Adjust `--threads` (e.g., `12` once `big9e8` is idle; estimated wall time $\sim 2.5$–$3.5$ hours at 12 threads, RAM $< 200$ MB):
```powershell
& D:\tools\builds\cv038\cv_scan.exe scan `
    --outdir D:\tools\runs\big9e8 `
    --cv-chunks D:\tools\tmp\big9e8_cv_chunks `
    --threads 12 `
    --priority below_normal `
    | Tee-Object -FilePath experiments\041-big9e8-analysis\cv_scan_big9e8_output.txt
```

### Step 3 — Apply Frozen CV Analysis (Automatic + Verified Settled)
Strictly read-only on `D:\tools\runs\big9e8` (refuses writing inside `--outdir`). Uses the exact shared `settled_unknowns_schema.json` manifest from `experiments/040-post-run-checklist/`:
```powershell
# Automatic baseline + settled unknowns (once settled_unknowns.json is verified):
& D:\tools\venv\Scripts\python.exe -I experiments\038-cv-preregistration\apply_cv.py `
    --outdir D:\tools\runs\big9e8 `
    --cv-chunks D:\tools\tmp\big9e8_cv_chunks `
    --params experiments\038-cv-preregistration\prereg_params.json `
    --settled experiments\041-big9e8-analysis\big9e8_settled_unknowns.json `
    --require-verified-legal `
    --out-json experiments\041-big9e8-analysis\big9e8_cv_summary.json `
    --out-txt experiments\041-big9e8-analysis\big9e8_cv_summary.txt
```
*(Omit `--settled` and `--require-verified-legal` to run on automatic Stage-2 verdicts immediately after Step 2 before manual settlement completes.)*

### Output Schema Summary (for `experiments/040-post-run-checklist/`)
- **Per-chunk JSON** (`cXXXXXX.cv.json`, `schema_version: "1.0"`): `model_id`, `seed`, `chunk`, `draws`, `rank_rejections`, `survivors`, `candidates`, `m_cpr_mismatches`, `feature_names[4]`, `sum_w1`, `sum_w1_sq`, `sum_z[4]`, `sum_zw1[4]`, `sum_zz[4][4]`, `seconds`.
- **Summary JSON** (`--out-json`, `schema_version: "1.0"`): `model_id`, `params_sha256`, `draws`, `n_chunks`, `survivors`, `candidates`, `pi`, `parity`, `diagnostics` (`marginals[4]`, `mahalanobis_chi2`, `mahalanobis_p`, `gate_status`, `cv_adjustment_L`, `cv_adjustment_SE`, `z_diff_vs_primary`), `automatic_counts`, `automatic.{exact_rationals, primary, cv, exploratory_in_sample_ols, conservativeness_check, vs_osterlund}`, plus `settled_counts`, `settled_audit`, `settled` when `--settled` is passed.
