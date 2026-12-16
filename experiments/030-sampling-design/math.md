# Mathematical Derivations: Sampling Designs for Counting Legal Chess Positions

**Experiment**: `experiments/030-sampling-design/`  
**Epistemic convention**: Every theorem and algebraic derivation below is labeled `PROVEN`; numerical evaluations from saved datasets (`pilot1e7`, `s6_dryrun`, `sortedRnd1mFENs`, `Texel.out.94903/95544`, `17_illegal.txt`) are labeled `COMPUTED`; forward CPU/CI projections are labeled `ESTIMATED`.

---

## 0. Notation and Baseline Probability Space

Let $\mathcal{U}$ be Tromp's rankable `cpr` urposition space of exact size (`COMPUTED`, C6/C18):
$$N = |\mathcal{U}| = 8\,726\,713\,169\,886\,222\,032\,347\,729\,969\,256\,422\,370\,854\,716\,254 \approx 8.726713 \times 10^{45}.$$
Let $\text{pos}: \mathcal{U} \to \mathcal{P}$ map each urposition to its 4-field chess position $x \in \mathcal{P}$, and let $m(x) = m_{\text{cpr}}(x) = |\text{pos}^{-1}(x)| \ge 1$ be its multiplicity in $\mathcal{U}$. Let $L = |\mathcal{L}_{\text{all}}|$ be the exact number of D1-legal chess positions, $L_0 = |\mathcal{L}|$ be the number of legal positions with $m_{\text{cpr}}(x) \ge 1$, and $B_{\text{omit}} = L - L_0 = 6.64 \times 10^{39} \pm 8.8 \times 10^{38}$ (`ESTIMATED`, C7) be the omitted en-passant slice.

Every sound cheap static filter in `cprgen` (`adjK`, `ntmChk`, `tm3`, `budTrapped`, `cornerB`, `epBad`, `pawnCap`, `trompDbl`, `retro1`) and `texelutil proofgame -f` Stage 1 (with `TEXEL_PATCH_EP=1, TEXEL_PATCH_NFI=1`, up to the C11/C12 caveat) induces the nested subsets of urpositions:
$$\mathcal{L}_{\mathcal{U}} \subseteq \mathcal{C} \subseteq \mathcal{S} \subseteq \mathcal{U},$$
where $\mathcal{S}$ is the set of static-rule survivors, $\mathcal{C}$ is the set of Stage-1 `unknown:` candidates, and $\mathcal{I}_2 := \mathcal{C} \setminus \mathcal{L}_{\mathcal{U}}$ is the set of Stage-1-surviving illegal urpositions.

For a single uniform draw $U \sim \text{Unif}(\mathcal{U})$ with $X = \text{pos}(U)$, define:
- $S = \mathbf{1}[U \in \mathcal{S}]$ (static survivor indicator), $p_s := \mathbb{P}(U \in \mathcal{S})$;
- $Y = \frac{\mathbf{1}[U \in \mathcal{C}]}{m(X)}$ (candidate HT weight), $p_c := \mathbb{P}(U \in \mathcal{C})$, $\theta := p_c / p_s = \mathbb{P}(U \in \mathcal{C} \mid U \in \mathcal{S})$;
- $W = \frac{\mathbf{1}[U \in \mathcal{I}_2]}{m(X)}$ (Stage-2 illegal HT weight), $q := \mathbb{P}(U \in \mathcal{I}_2 \mid U \in \mathcal{C})$;
- $Z = Y - W = \frac{\mathbf{1}[U \in \mathcal{L}_{\mathcal{U}}]}{m(X)}$ (true legal HT weight).

Define the conditional multiplicity moments over candidates (and analogously $\mu_{1,s}, \mu_{2,s}, \kappa_{m,s}$ over $\mathcal{S}$):
$$\mu_1 := \mathbb{E}[m(X)^{-1} \mid U \in \mathcal{C}], \qquad \mu_2 := \mathbb{E}[m(X)^{-2} \mid U \in \mathcal{C}], \qquad \kappa_m := \frac{\mu_2}{\mu_1^2} \ge 1.$$
Define the weighted Stage-2 illegal shares $q_w := \frac{\mathbb{E}[W]}{\mathbb{E}[Y]}$ and $q_{w2} := \frac{\mathbb{E}[W^2]}{\mathbb{E}[Y^2]}$. Whenever $m(X)$ is independent of Stage-2 illegality given $U \in \mathcal{C}$, $q_w = q_{w2} = q$.

---

## 1. Two-Phase Estimator and Optimal Allocation of $\pi$ (`PROVEN`)

### Theorem 1.1 (Exact Unbiasedness and Variance Decomposition)
In Phase 1, draw $U_1, \dots, U_n \stackrel{\text{i.i.d.}}{\sim} \text{Unif}(\mathcal{U})$. In Phase 2, independently select each candidate $U_i \in \mathcal{C}$ with probability $R_i \sim \text{Bernoulli}(\pi)$ ($\pi \in (0, 1]$), resolving whether $U_i \in \mathcal{I}_2$. Define the two-phase Horvitz–Thompson estimator:
$$\hat{L}_0 := \frac{N}{n} \sum_{i=1}^n \tilde{Z}_i, \qquad \tilde{Z}_i := Y_i - \frac{R_i}{\pi} W_i = Z_i + \left(1 - \frac{R_i}{\pi}\right) W_i.$$
Then:
1. **Unbiasedness**: $\mathbb{E}[\hat{L}_0] = L_0$ exactly.
2. **Exact Variance**:
   $$\operatorname{Var}(\hat{L}_0) = \frac{N^2}{n} \left( \operatorname{Var}(Z_1) + \frac{1 - \pi}{\pi} \mathbb{E}[W_1^2] \right) = \frac{L_0^2}{n} \left( v_1 + \frac{1 - \pi}{\pi} v_2 \right) = L_0^2 \left( \frac{V_a}{n} + \frac{V_b}{n \pi} \right),$$
   where
   $$v_1 := \frac{\operatorname{Var}(Z_1)}{\mathbb{E}[Z_1]^2}, \qquad v_2 := \frac{\mathbb{E}[W_1^2]}{\mathbb{E}[Z_1]^2}, \qquad V_a := v_1 - v_2, \qquad V_b := v_2.$$
3. **Closed-Form Moments**: Since $\mathcal{I}_2 \subseteq \mathcal{C}$, $Y_1 W_1 = W_1^2$, so $Z_1^2 = Y_1^2 - W_1^2$. Hence:
   $$\mathbb{E}[Z_1] = p_c \mu_1 (1 - q_w), \qquad \mathbb{E}[Z_1^2] = p_c \mu_2 (1 - q_{w2}), \qquad \mathbb{E}[W_1^2] = p_c \mu_2 q_{w2}.$$
   Under $q_w = q_{w2} = q$:
   $$v_1(q) = \frac{\kappa_m}{p_c (1 - q)} - 1, \qquad V_b(q) = v_2(q) = \frac{q \, \kappa_m}{p_c (1 - q)^2}, \qquad V_a(q) = \frac{\kappa_m (1 - 2q)}{p_c (1 - q)^2} - 1.$$

**Proof.**
1. Since $R_i \perp U_i$ with $\mathbb{E}[R_i] = \pi$, $\mathbb{E}[\tilde{Z}_i] = \mathbb{E}[Y_i] - \mathbb{E}[W_i] = \mathbb{E}[Z_i] = \frac{1}{N} \sum_{u \in \mathcal{L}_{\mathcal{U}}} \frac{1}{m(\text{pos}(u))} = \frac{1}{N} \sum_{x \in \mathcal{L}} \frac{m(x)}{m(x)} = \frac{L_0}{N}$.
2. Because $\tilde{Z}_1, \dots, \tilde{Z}_n$ are i.i.d., $\operatorname{Var}(\hat{L}_0) = \frac{N^2}{n} \operatorname{Var}(\tilde{Z}_1)$. Conditioning on $U_1$:
   - $\mathbb{E}[\tilde{Z}_1 \mid U_1] = Z_1$, whose variance is $\operatorname{Var}(Z_1)$;
   - $\operatorname{Var}(\tilde{Z}_1 \mid U_1) = W_1^2 \operatorname{Var}(1 - R_1 / \pi) = \frac{1 - \pi}{\pi} W_1^2$, whose expectation is $\frac{1 - \pi}{\pi} \mathbb{E}[W_1^2]$.
   By the Law of Total Variance, $\operatorname{Var}(\tilde{Z}_1) = \operatorname{Var}(Z_1) + \frac{1 - \pi}{\pi} \mathbb{E}[W_1^2]$. Dividing by $\mathbb{E}[Z_1]^2 = (L_0 / N)^2$ yields the relative variance.
3. Direct algebra: $\tilde{Z}_1^2 = Y_1^2 - \frac{2 R_1}{\pi} Y_1 W_1 + \frac{R_1^2}{\pi^2} W_1^2$. Using $R_1^2 = R_1$ and $Y_1 W_1 = W_1^2$, $\mathbb{E}[\tilde{Z}_1^2] = \mathbb{E}[Y_1^2] + (\pi^{-1} - 2) \mathbb{E}[W_1^2] = p_c \mu_2 (1 - 2q_{w2} + q_{w2}/\pi)$, recovering $V_a(q)$ and $V_b(q)$ identically. $\square$

Including the independent omitted-slice estimate $\hat{B}_{\text{omit}}$ with relative SE $r_B := \operatorname{SE}(\hat{B}_{\text{omit}}) / L_0 \approx 1.824 \times 10^{-6}$ ($r_B^2 = 3.33 \times 10^{-12}$, negligible until $n \gtrsim 10^{12}$), the total relative variance of $\hat{L} = \hat{L}_0 + \hat{B}_{\text{omit}}$ is:
$$\operatorname{RelVar}_{\text{settled}}(n, \pi) = \frac{V_a(q)}{n} + \frac{V_b(q)}{n \pi} + r_B^2.$$

### Theorem 1.2 (Lagrange / Cauchy–Schwarz Optimal $\pi^*_{\text{settled}}$)
Let expected total thread-time be
$$C(n, \pi) = n \cdot \underbrace{(c_{\text{gen}} + p_s c_{s1})}_{c_1} + n \pi \cdot \underbrace{p_c c_{s2,\text{eff}}}_{c_2} = n (c_1 + \pi c_2),$$
where $c_{s2,\text{eff}} = c_{s2} + r_{\text{retry}} c_{\text{retry}} + q \, c_{\text{fail}}$. Assume $V_a > 0$ (satisfied whenever $p_c < \frac{1-2q}{(1-q)^2}\kappa_m$; here $V_a \approx 16.92 \gg V_b \approx 0.006$).
For BOTH:
- (i) minimizing total CPU $C(n, \pi)$ subject to a fixed target settled relative variance $V_{\text{target}} > r_B^2$, and
- (ii) minimizing settled MSE / CI half-width subject to a fixed CPU budget $C$,

the unique global optimal Stage-2 sampling rate $\pi^*_{\text{settled}} \in (0, 1]$ is identical and given in closed form by:
$$\pi^*_{\text{settled}}(q) = \min\!\left(1,\; \sqrt{\frac{V_b(q)\, c_1}{V_a(q)\, c_2}}\right).$$
At the interior optimum ($\pi^* < 1$), the minimum CPU–variance product is
$$\left(\operatorname{RelVar}(\hat{L}_0) \cdot C\right)^* = \left(\sqrt{V_a c_1} + \sqrt{V_b c_2}\right)^2,$$
and the **Equal-Share Identity** holds: the optimal Stage-2 CPU share equals the optimal Stage-2 variance share:
$$\alpha^* := \frac{\pi^* c_2}{c_1 + \pi^* c_2} = \frac{V_b / \pi^*}{V_a + V_b / \pi^*} = \frac{\sqrt{V_b c_2}}{\sqrt{V_a c_1} + \sqrt{V_b c_2}}.$$

**Proof.**
Set $m_2 := n \pi$ (so $C = n c_1 + m_2 c_2$ and $\operatorname{RelVar}(\hat{L}_0) = V_a / n + V_b / m_2$). By Cauchy–Schwarz:
$$\left(\frac{V_a}{n} + \frac{V_b}{m_2}\right)(n c_1 + m_2 c_2) \ge \left(\sqrt{V_a c_1} + \sqrt{V_b c_2}\right)^2,$$
with equality iff $\frac{\sqrt{V_a / n}}{\sqrt{n c_1}} = \frac{\sqrt{V_b / m_2}}{\sqrt{m_2 c_2}} \iff \frac{m_2}{n} = \pi = \sqrt{\frac{V_b c_1}{V_a c_2}}$. Because the product is strictly convex in $\pi > 0$, clamping at $\pi \le 1$ yields the unique constrained minimizer. Dividing $\pi^* c_2$ by $c_1$ gives $\sqrt{V_b c_2 / (V_a c_1)}$, matching $(V_b / \pi^*) / V_a$. $\square$

### Theorem 1.3 (Exact Sensitivity Curve and Minimax Robustness)
Let $\pi = r \, \pi^*_{\text{settled}}$ ($r > 0$, interior optimum). The exact CPU inefficiency factor relative to the oracle optimum $\pi^*(q)$ is:
$$E(r; q) := \frac{(V_a + V_b/\pi)(c_1 + \pi c_2)}{(\sqrt{V_a c_1} + \sqrt{V_b c_2})^2} = 1 + \alpha^*(1 - \alpha^*) \frac{(r - 1)^2}{r}.$$

**Proof.**
Let $\rho := \sqrt{\frac{V_b c_2}{V_a c_1}} = \frac{\alpha^*}{1 - \alpha^*}$, so $\pi c_2 / c_1 = r \rho$ and $(V_b/\pi)/V_a = \rho/r$. Then:
$$E(r; q) = \frac{(1 + \rho / r)(1 + r \rho)}{(1 + \rho)^2} = \frac{1 + \rho^2 + \rho (r + r^{-1})}{(1 + \rho)^2} = 1 + \frac{\rho}{(1 + \rho)^2} \frac{(r - 1)^2}{r} = 1 + \alpha^*(1 - \alpha^*) \frac{(r - 1)^2}{r}. \quad \square$$

**Corollary (Flatness & Minimax $\pi_{\text{mm}}$)**: Since $\alpha^*(1 - \alpha^*) \le \frac{1}{4}$, a $2\times$ misspecification in $\pi$ ($r = 2$ or $r = \frac{1}{2}$, where $(r-1)^2/r = \frac{1}{2}$) costs at most $+12.5\%$ CPU (only $+6.1\%$ CI half-width). Because $E(\pi; q)$ is strictly convex in $\log \pi$ and increasing in $q$ when $\pi < \pi^*(q)$ (decreasing when $\pi > \pi^*(q)$), the unique minimax-optimal $\pi_{\text{mm}}$ over $q \in [q_{\min}, q_{\max}]$ solves $E(\pi_{\text{mm}}; q_{\min}) = E(\pi_{\text{mm}}; q_{\max})$.

### Theorem 1.4 (Automatic-Only Interval Optimum $\pi^*_{\text{auto}}$ and Asymptotic Floor)
If unresolved Stage-2 candidates are NOT manually settled and are bounded both ways (as in `estimate.py` / C25), the reported 95% interval is $[\hat{L}_{\text{low}} - z \, \widehat{\operatorname{SE}}_{\text{low}},\; \hat{L}_{\text{high}} + z \, \widehat{\operatorname{SE}}_{\text{high}}]$. Neglecting $r_B^2 = 3.3 \times 10^{-12}$, its expected full width relative to $L_0$ is:
$$W_{\text{auto}}(n, \pi) = \underbrace{\frac{q_w}{1 - q_w}}_{\text{irreducible gap}} + \frac{z}{\sqrt{n}} \left( \sqrt{V_a(q) + \frac{V_b(q)}{\pi}} + \frac{\sqrt{v_{1,\text{high}}}}{1 - q_w} \right), \qquad v_{1,\text{high}} := \frac{\kappa_m}{p_c} - 1.$$
1. **Asymptotic Floor**: For every $(n, \pi)$, $W_{\text{auto}}(n, \pi) > \frac{q_w}{1 - q_w}$. Any target full width $W_{\text{target}} \le \frac{q_w}{1 - q_w}$ is mathematically infeasible without manual settlement.
2. **Exact Optimum**: For any fixed CPU budget $C = n(c_1 + \pi c_2)$ (or any feasible target width $W_{\text{target}} > \frac{q_w}{1 - q_w}$), substituting $n = C/(c_1 + \pi c_2)$ reduces minimization to
   $$\min_{\pi \in (0, 1]}\; g(\pi) := \sqrt{c_1 + \pi c_2}\left(\sqrt{V_a + \frac{V_b}{\pi}} + s_{\text{hi}}\right), \qquad s_{\text{hi}} := \frac{\sqrt{v_{1,\text{high}}}}{1 - q_w}.$$
   Setting $g'(\pi) = 0$ yields the exact cancellation of $\frac{c_2 V_b}{\pi}$, leaving the unique root $\pi^*_{\text{auto}} \in (0, \infty)$ of:
   $$\frac{c_1 V_b}{\pi^2} = c_2 \left( V_a + s_{\text{hi}} \sqrt{V_a + \frac{V_b}{\pi}} \right).$$
3. **Strict Inequality**: Whenever $s_{\text{hi}} \ge \sqrt{V_a}$ (which holds for all $q > 0$, since $v_{1,\text{high}} > V_a$ and $(1 - q_w)^{-1} > 1$),
   $$\pi^*_{\text{auto}} < \frac{1}{\sqrt{2}}\,\pi^*_{\text{settled}} \approx 0.7071\,\pi^*_{\text{settled}}.$$

**Proof.**
Differentiating $g(\pi)$:
$$2 g'(\pi) = \frac{c_2}{\sqrt{c_1 + \pi c_2}}\left(\sqrt{V_a + \frac{V_b}{\pi}} + s_{\text{hi}}\right) - \frac{\sqrt{c_1 + \pi c_2}\, (V_b / \pi^2)}{\sqrt{V_a + V_b / \pi}} = 0.$$
Multiplying by $\sqrt{c_1 + \pi c_2}\sqrt{V_a + V_b/\pi} > 0$:
$$c_2\left(V_a + \frac{V_b}{\pi} + s_{\text{hi}}\sqrt{V_a + \frac{V_b}{\pi}}\right) = \frac{c_1 V_b}{\pi^2} + \frac{c_2 V_b}{\pi}.$$
Canceling $\frac{c_2 V_b}{\pi}$ on both sides gives the stated equation. Multiplying by $\pi^2$, the RHS becomes $c_2(V_a \pi^2 + s_{\text{hi}}\sqrt{V_a \pi^4 + V_b \pi^3})$, which is strictly increasing on $(0, \infty)$ from $0$ to $\infty$, proving existence and uniqueness. Since $s_{\text{hi}}\sqrt{V_a + V_b/\pi} > s_{\text{hi}}\sqrt{V_a} \ge V_a$, we have $c_1 V_b / (\pi^*_{\text{auto}})^2 > 2 c_2 V_a = 2 c_1 V_b / (\pi^*_{\text{settled}})^2$, giving $\pi^*_{\text{auto}} < \pi^*_{\text{settled}} / \sqrt{2}$. $\square$

---

## 2. Stratified Sampling: Phase 1 and Phase 2 (`PROVEN`)

### Theorem 2.1 (Exact Unbiasedness and Cost-Weighted Neyman Allocation)
Let $\mathcal{U} = \bigsqcup_{h=1}^H \mathcal{U}_h$ be ANY partition of the urposition space with known exact sizes $N_h = |\mathcal{U}_h|$ and weights $W_h = N_h / N$. Draw $n_h \ge 1$ i.i.d. uniform urpositions independently within each stratum $\mathcal{U}_h$ ($\sum_h n_h = n$), and form $\hat{L}_{0,\text{strat}} = N \sum_{h=1}^H W_h \bar{Z}_h$.
1. **Unbiasedness**: Even if urpositions of the same chess position $x$ were split across strata (in fact, for all army/case/`minOpp` partitions, all $m(x)$ urpositions of $x$ lie in the same stratum!),
   $$\mathbb{E}[\hat{L}_{0,\text{strat}}] = \sum_{h=1}^H N_h \frac{1}{N_h} \sum_{u \in \mathcal{U}_h} \frac{\mathbf{1}[\text{pos}(u) \in \mathcal{L}]}{m(\text{pos}(u))} = \sum_{u \in \mathcal{U}} \frac{\mathbf{1}[\text{pos}(u) \in \mathcal{L}]}{m(\text{pos}(u))} = L_0.$$
2. **Variance and Cost-Weighted Optimum**: Let $\mu_h = \mathbb{E}[Z \mid U \in \mathcal{U}_h]$, $\sigma_h^2 = \operatorname{Var}(Z \mid U \in \mathcal{U}_h)$, and per-draw Phase-1 cost $c_{1,h} = c_{\text{gen}} + p_{s,h} c_{s1,h}$. Then:
   $$\operatorname{Var}(\hat{L}_{0,\text{strat}}) = N^2 \sum_{h=1}^H \frac{W_h^2 \sigma_h^2}{n_h}, \qquad C_1 = \sum_{h=1}^H n_h c_{1,h}.$$
   By Cauchy–Schwarz, the unique CPU-optimal allocation is $f_h^* := \frac{n_h^*}{n} \propto \frac{W_h \sigma_h}{\sqrt{c_{1,h}}}$, giving exact Phase-1 CPU ratio vs SRS ($\sigma^2 = \sum W_h \sigma_h^2 + \sum W_h(\mu_h - \mu)^2$, $\bar{c}_1 = \sum W_h c_{1,h}$):
   $$\frac{C_{1,\text{opt}}}{C_{1,\text{SRS}}} = \frac{\left(\sum_{h=1}^H W_h \sigma_h \sqrt{c_{1,h}}\right)^2}{\sigma^2 \, \bar{c}_1}.$$
   By contrast:
   - **Proportional stratification** ($f_h = W_h$) preserves mean cost $\bar{c}_1$ and gives CPU ratio $\frac{\sum_h W_h \sigma_h^2}{\sigma^2} = 1 - \frac{\operatorname{Var}_h(\mu_h)}{\sigma^2}$.
   - **Cost-blind Neyman** ($f_h \propto W_h \sigma_h$) minimizes draws at fixed variance ($\text{VR} = (\sum W_h \sigma_h)^2 / \sigma^2$), but has CPU ratio $\frac{(\sum W_h \sigma_h)(\sum W_h \sigma_h c_{1,h})}{\sigma^2 \bar{c}_1}$, which can **exceed $1$** (worse than SRS!) when $\sigma_h$ and $c_{1,h}$ are positively correlated!

### Proposition 2.2 (Cost–Variance Cancellation in Filtered Phase-1 Sampling)
Suppose $c_{\text{gen}} \ll p_{s,h} c_{s1}$, stage-1 cost per survivor is uniform ($c_{s1,h} = c_{s1}$), and multiplicity variation is small ($\kappa_m \approx 1$). Writing $\mu_h \approx \theta_h p_{s,h}$ with $\theta_h = \mathbb{P}(\mathcal{L} \mid \mathcal{S}, h)$:
$$\sigma_h \sqrt{c_{1,h}} \approx \sqrt{\theta_h p_{s,h}(1 - \theta_h p_{s,h})} \cdot \sqrt{p_{s,h} c_{s1}} = p_{s,h} \sqrt{\theta_h (1 - \theta_h p_{s,h}) c_{s1}}.$$
Consequently, the factor $\sqrt{p_{s,h}}$ cancels out of $f_h^* \propto W_h \sigma_h / \sqrt{c_{1,h}} \approx W_h \sqrt{\theta_h(1 - \theta_h p_{s,h})}$. If $\theta_h \equiv \bar{\theta}$ were constant and $\mu_h \ll 1$, then $(\sum W_h \sigma_h \sqrt{c_{1,h}})^2 \approx \bar{\theta} c_{s1} (\sum W_h p_{s,h})^2 = \bar{\mu} \bar{c}_1 \approx \sigma^2 \bar{c}_1$, yielding **almost zero** CPU saving despite large variation in $p_{s,h}$! Thus in 2-phase sampling, Phase-1 stratification gains CPU **only** through strata where $\theta_h$ (the Stage-1 pass rate among static survivors) varies strongly (notably `caps` and `pawns`) or where $\mu_h$ is large enough that $1 - \mu_h$ shrinks appreciably. $\square$

**Invariance of Stage-2 Cost–Variance under Unequal Phase-1 Stratification**: When Phase 1 allocates unequal stratum sampling fractions $f_h = n_h / n \neq W_h$, setting Stage-2 subsampling probabilities $\pi_{2,h} = \frac{W_h}{f_h}\tilde{\pi}_h$ cancels $f_h$ identically from both Phase-2 variance $\frac{1}{n}\sum_h \frac{W_h^2 p_{c,h} q_h \mu_{2,\text{ill},h}}{f_h \pi_{2,h}} = \frac{1}{n}\sum_h \frac{W_h p_{c,h} q_h \mu_{2,\text{ill},h}}{\tilde{\pi}_h}$ and Stage-2 cost $n \sum_h f_h p_{c,h} \pi_{2,h} c_{s2,h} = n \sum_h W_h p_{c,h} \tilde{\pi}_h c_{s2,h}$, preserving the Stage-2 cost–variance product $v_2 c_2$ (or $f_{\text{S2}} v_2 c_2$ when Stage 2 is also stratified).

### Proposition 2.3 (Phase-2 Unequal-$\pi_h$ Stratification and the $E[\text{hard}]$ Trade-Off)
Partition the observed Stage-1 candidates $\mathcal{C}_n$ into observable strata $h = 1, \dots, H$ with candidate shares $\omega_h = M_h / M$, Stage-2 illegal rates $q_h$, second multiplicity moments $\mu_{2,\text{ill},h} = \mathbb{E}[m^{-2} \mid \mathcal{I}_2, h]$, and per-candidate Stage-2 costs $c_{s2,h}$. Subsampling candidates in stratum $h$ with probability $\pi_h \in (0, 1]$ yields:
$$\mathbb{E}[\operatorname{Var}_2] = \frac{N^2}{n} p_c \sum_{h=1}^H \omega_h \frac{1 - \pi_h}{\pi_h} q_h \mu_{2,\text{ill},h}, \qquad C_2 = n p_c \sum_{h=1}^H \omega_h \pi_h c_{s2,h}.$$
1. **Optimal Stage-2 Rates** (for small $\pi_h \ll 1$): By Cauchy–Schwarz, $\pi_h^* \propto \sqrt{\frac{q_h \mu_{2,\text{ill},h}}{c_{s2,h}}}$, giving exact Stage-2 CPU ratio vs uniform $\pi$:
   $$\frac{C_{2,\text{opt}}}{C_{2,\text{unif}}} = \frac{\left(\sum_h \omega_h \sqrt{q_h \mu_{2,\text{ill},h} c_{s2,h}}\right)^2}{\left(\sum_h \omega_h q_h \mu_{2,\text{ill},h}\right)\left(\sum_h \omega_h c_{s2,h}\right)}.$$
2. **Multiplicity-only Special Case** ($q_h \equiv q$, $c_{s2,h} \equiv c_{s2}$, stratifying by $m$): $\pi_m^* \propto 1/m$, giving exact Stage-2 CPU ratio $\frac{(\mathbb{E}[1/m])^2}{\mathbb{E}[1/m^2]} = \frac{1}{\kappa_m}$.
3. **Manual-Settlement Trade-Off**: Suppose $c_{s2,h} \equiv c_{s2}$ and $\mu_{2,\text{ill},h} \equiv \mu_2$, and we choose $\pi_h \propto \sqrt{q_h}$ scaled to match the **same** Phase-2 variance as uniform $\pi$. Then total Stage-2 evaluations drop by $\frac{(\sum \omega_h \sqrt{q_h})^2}{\bar{q}} \le 1$, whereas the expected number of hard/illegal positions sampled changes by:
   $$\frac{\mathbb{E}[\text{hard}_{\text{strat}}]}{\mathbb{E}[\text{hard}_{\text{unif}}]} = \frac{\left(\sum_h \omega_h \sqrt{q_h}\right)\left(\sum_h \omega_h q_h^{3/2}\right)}{\left(\sum_h \omega_h q_h\right)^2} \ge 1,$$
   with strict inequality whenever $q_h$ is non-constant!

**Proof of (3).**
For fixed variance $\sum_h \omega_h q_h / \pi_h = \bar{q} / \pi_{\text{unif}}$, setting $\pi_h = \lambda \sqrt{q_h}$ forces $\lambda = \pi_{\text{unif}} \frac{\sum_h \omega_h \sqrt{q_h}}{\bar{q}}$. Therefore $\mathbb{E}[\text{hard}_{\text{strat}}] = M \sum_h \omega_h \pi_h q_h = M \lambda \sum_h \omega_h q_h^{3/2} = (M \pi_{\text{unif}} \bar{q}) \cdot \frac{(\sum_h \omega_h \sqrt{q_h})(\sum_h \omega_h q_h^{3/2})}{\bar{q}^2}$. By Cauchy–Schwarz with $a_h = \sqrt{\omega_h} q_h^{1/4}$ and $b_h = \sqrt{\omega_h} q_h^{3/4}$, $(\sum a_h b_h)^2 = (\sum \omega_h q_h)^2 \le (\sum \omega_h \sqrt{q_h})(\sum \omega_h q_h^{3/2})$. $\square$

---

## 3. Bishop-Colour Space, Multiplicity Thinning, Rao–Blackwellization & Importance Sampling (`PROVEN`)

### Proposition 3.1 (Direct Sampling in Bishop-Colour Space $S_{\text{BC}}$ vs `cpr`)
Let $S_{\text{BC}}$ be the bishop-colour urposition space of size $N_{\text{BC}}$ (C16/C19) with multiplicity $m_{\text{BC}}(x)$ and ratio $\gamma := N_{\text{BC}} / N \approx 0.604684$. A uniform draw $U' \sim \text{Unif}(S_{\text{BC}})$ yields HT weight $Z' = \mathbf{1}[\text{pos}(U') \in \mathcal{L}] / m_{\text{BC}}(\text{pos}(U'))$, with $\mathbb{E}_{S_{\text{BC}}}[Z'] = L_0 / N_{\text{BC}}$ and $\mathbb{E}_{S_{\text{BC}}}[(Z')^2] = \frac{1}{N_{\text{BC}}} \sum_{x \in \mathcal{L}} \frac{1}{m_{\text{BC}}(x)}$. Hence:
1. **Exact Relative Variance per Draw**:
   $$v_{1,\text{BC}} = \frac{N_{\text{BC}}}{L_0^2} \sum_{x \in \mathcal{L}} \frac{1}{m_{\text{BC}}(x)} - 1 = \gamma \cdot \frac{\mathbb{E}_{\text{cpr}}[\mathbf{1}_{\mathcal{L}} / (m_{\text{cpr}} m_{\text{BC}})]}{\mathbb{E}_{\text{cpr}}[\mathbf{1}_{\mathcal{L}} / m_{\text{cpr}}]^2} - 1.$$
2. **Asymptotic Phase-1 CPU Limit**: Because `cprgen` already rejects all `budColour` violations in $0.65\text{ }\mu\text{s}$ before Stage 1, every static survivor passes `budColour`, so the exact survivor rate in $S_{\text{BC}}$ is $p_{s,\text{BC}} = p_s \cdot \frac{\mathbb{E}[m_{\text{BC,cpr}}/m_{\text{cpr}} \mid \mathcal{S}]}{\gamma} \approx p_s / \gamma$ (where $\mathbb{E}[m_{\text{BC,cpr}}/m_{\text{cpr}} \mid \mathcal{S}] = 0.99518$ on Tromp's 1M sample). As $c_{\text{gen}} / (p_s c_{s1}) \to 0$, the exact Phase-1 CPU ratio approaches:
   $$\lim_{c_{\text{gen}} \to 0} \frac{C_{1,\text{BC}}}{C_{1,\text{cpr}}} = \frac{v_{1,\text{BC}}\,\mathbb{E}[m_{\text{BC,cpr}}/m_{\text{cpr}} \mid \mathcal{S}]}{\gamma \, v_{1,\text{cpr}}}.$$
3. **Stage-2 Invariance**: For Stage 2, $p_{c,\text{BC}} \approx p_c / \gamma$ and $v_{2,\text{BC}} \approx \gamma \, v_2$, while $c_{2,\text{BC}} = p_{c,\text{BC}} c_{s2} \approx c_2 / \gamma$. Thus $v_{2,\text{BC}} c_{2,\text{BC}} = v_2 c_2$ (up to $\kappa_{m,\text{BC}} / \kappa_m \approx 1$): shrinking the outer space saves **zero** Stage-2 CPU!
4. **Naive Rejection Bias**: Conditioning `cpr` draws on `budColour == 0` (empirical share $1 - f_{\text{budC}} = 0.606651$ on 1M) while multiplying by $N_{\text{BC}} / N = 0.604684$ WITHOUT reweighting by $m_{\text{BC}}/m_{\text{cpr}}$ is biased by factor $\frac{N_{\text{BC}}/N}{1 - f_{\text{budC}}} - 1 \approx -0.324\%$ (because $m_{\text{BC}}(x) \neq m_{\text{cpr}}(x)$ on $\sim 1\%$ of positions).

### Theorem 3.2 (Multiplicity Thinning vs Horvitz–Thompson $1/m$: Variance vs CPU)
Compare two unbiased estimators from uniform draws $U \sim \text{Unif}(\mathcal{U})$ ($X = \text{pos}(U)$):
- **Horvitz–Thompson (`HT`)**: pass every static survivor to Stage 1; $Z_{\text{HT}}(X) = \frac{\mathbf{1}[X \in \mathcal{L}]}{m(X)}$.
- **Multiplicity Thinning (`Thin`)**: before Stage 1, keep a static survivor with probability $A \sim \text{Bernoulli}(1/m(X))$ (equivalently, deterministic canonical representative $\mathbf{1}[U = u^*(X)]$); $Z_{\text{thin}} = A \cdot \mathbf{1}[X \in \mathcal{L}] \in \{0, 1\}$.
- **General Importance Thinning (`Alpha`)**: before Stage 1, keep a static survivor with probability $\alpha(m) \in (0, 1]$ and return $Z_\alpha = \frac{A}{\alpha(m)} \frac{\mathbf{1}[X \in \mathcal{L}]}{m}$.

Then:
1. **Rao–Blackwellization (Per-Draw Variance)**: $\mathbb{E}[Z_{\text{thin}} \mid X] = Z_{\text{HT}}(X)$, so HT is the exact Rao–Blackwellization of multiplicity thinning, and strictly dominates it in per-draw variance:
   $$\operatorname{Var}(Z_{\text{thin}}) - \operatorname{Var}(Z_{\text{HT}}) = \mathbb{E}[\operatorname{Var}(Z_{\text{thin}} \mid X)] = \frac{1}{N} \sum_{x \in \mathcal{L}} \left(1 - \frac{1}{m(x)}\right) > 0.$$
2. **CPU Optimality of Thinning Before Stage 1**: For any $\alpha(m) \in (0, 1]$, $\mathbb{E}[Z_\alpha] = L_0 / N$, $\mathbb{E}[Z_\alpha^2] = \frac{1}{N} \sum_{x \in \mathcal{L}} \frac{1}{m(x) \alpha(m(x))} = p_s \sum_m \mathbb{P}(m \mid \mathcal{S}) \frac{\theta_m (1 - q_m)}{m^2 \alpha(m)}$, and Phase-1 cost is $c_1(\alpha) = c_{\text{gen}} + p_s c_{s1} \sum_m \mathbb{P}(m \mid \mathcal{S}) \alpha(m)$. Neglecting tiny $c_{\text{gen}}$ and $(L_0/N)^2$, by Cauchy–Schwarz:
   $$\mathbb{E}[Z_\alpha^2] \cdot \mathbb{E}_{\mathcal{S}}[\alpha(m)] \ge p_s \left(\sum_m \mathbb{P}(m \mid \mathcal{S}) \frac{\sqrt{\theta_m (1 - q_m)}}{m}\right)^2,$$
   with equality at $\alpha^*(m) \propto \frac{\sqrt{\theta_m (1 - q_m)}}{m}$. In particular, when $\theta_m$ is constant, **simple multiplicity thinning $\alpha(m) = 1/m$ is CPU-optimal**, beating HT in Phase-1 CPU whenever $\operatorname{Var}_{\mathcal{L}}(1/m) > p_{\mathcal{L}} \mu_1^2 (1 - \mu_1)$ (and beating HT even more when $\theta_m$ decreases with $m$, as empirically observed!).
3. **Stage-2 Bonus**: Every thinned candidate has weight $1$ instead of $1/m$, eliminating multiplicity variance in Stage 2 ($\kappa_{m,\text{thin}} = 1 < \kappa_m$) and cutting Stage-2 CPU by exact factor $1/\kappa_m$. $\square$

### Theorem 3.3 (Dominance of Stratified Sampling over Importance Sampling)
Let $\mathcal{U} = \bigsqcup_{h=1}^H \mathcal{U}_h$ with known weights $W_h = N_h / N$. For any stratum sampling probabilities $g_h > 0$ ($\sum_h g_h = 1$), compare:
- **Importance Sampling (`IS`)**: draw $n$ i.i.d. pairs $(H_i, U_i)$ with $\mathbb{P}(H_i = h) = g_h$ and $U_i \mid H_i \sim \text{Unif}(\mathcal{U}_{H_i})$, estimator $\hat{L}_{\text{IS}} = \frac{N}{n} \sum_{i=1}^n \frac{W_{H_i}}{g_{H_i}} Z(U_i)$.
- **Stratified Sampling (`Strat`)**: allocate deterministic counts $n_h = n g_h$ to stratum $h$, estimator $\hat{L}_{\text{strat}} = N \sum_{h=1}^H W_h \bar{Z}_h$.

Both estimators have identical mean $L_0$ and identical expected CPU $n \sum_h g_h c_{1,h}$, yet:
$$\operatorname{Var}(\hat{L}_{\text{IS}}) - \operatorname{Var}(\hat{L}_{\text{strat}}) = \frac{N^2}{n} \left( \sum_{h=1}^H \frac{W_h^2 \mu_h^2}{g_h} - \mu^2 \right) \ge 0,$$
with equality iff $g_h \propto W_h \mu_h$ (which generally differs from the cost-weighted optimum $f_h^* \propto W_h \sigma_h / \sqrt{c_{1,h}}$).

**Proof.**
For IS, $\mathbb{E}\!\left[\left(\frac{W_H}{g_H} Z\right)^2\right] = \sum_h g_h \frac{W_h^2}{g_h^2}(\sigma_h^2 + \mu_h^2) = \sum_h \frac{W_h^2 \sigma_h^2}{g_h} + \sum_h \frac{W_h^2 \mu_h^2}{g_h}$. Subtracting $\mu^2$ and subtracting $\operatorname{Var}(\hat{L}_{\text{strat}}) = \frac{N^2}{n}\sum_h \frac{W_h^2 \sigma_h^2}{g_h}$ gives the stated identity; non-negativity follows from Cauchy–Schwarz: $\left(\sum_h \frac{W_h^2 \mu_h^2}{g_h}\right)\left(\sum_h g_h\right) \ge \left(\sum_h W_h \mu_h\right)^2 = \mu^2$. $\square$

---

## 4. Control Variates, Three-Phase Design & Inverse-Variance Pooling (`PROVEN`)

### Proposition 4.1 (Exact Control Variates)
For any vector $h(U) \in \mathbb{R}^d$ with known exact population mean $\bar{\eta} = \mathbb{E}[h(U)]$ (such as `cpr` army invariants or the exact bishop-colour multiplicity ratio $h_{\text{BC}}(U) = m_{\text{BC}}(\text{pos}(U)) / m_{\text{cpr}}(\text{pos}(U))$ with $\mathbb{E}[h_{\text{BC}}] = N_{\text{BC}}(\text{cpr}) / N_{\text{cpr}}$), the control-variate estimator $\hat{L}_{\text{CV}} = \hat{L}_0 - N \beta^\top (\bar{h} - \bar{\eta})$ is unbiased for any fixed (or cross-fitted) $\beta \in \mathbb{R}^d$ and reduces Phase-1 variance by $1 - R^2$, where $R^2 = \frac{\operatorname{Cov}(Z, h)^\top \operatorname{Cov}(h)^{-1} \operatorname{Cov}(Z, h)}{\operatorname{Var}(Z)}$ with zero extra Stage-1 cost.

### Theorem 4.2 (Exact Three-Phase Estimator and Cauchy–Schwarz Optimum)
Decouple `cprgen` static filtering (Phase 0, cost $c_0 = c_{\text{gen}} \approx 9.5\text{ }\mu\text{s}$/draw) from `texel` Stage 1 (Phase 1, cost $c_{s1} \approx 32\text{–}40\text{ ms}$/survivor) and `texel` Stage 2 (Phase 2, cost $c_{s2} \approx 18\text{–}33\text{ s}$/candidate):
- **Phase 0**: Draw $n_0$ i.i.d. uniform urpositions from $\mathcal{U}$ using `cprgen`, recording the exact unweighted static-survivor rate $\hat{p}_s = \frac{M_0}{n_0}$ (where $M_0 = \sum_{i=1}^{n_0} S_i$).
- **Phase 1**: Draw $M_1$ i.i.d. uniform static survivors from $\mathcal{S}$ (either an independent `cprgen` stream stopping at $M_1$ survivors, or a uniform subsample of size $M_1 = \lfloor \pi_1 M_0 \rfloor$ from Phase 0; define equivalent raw draws $n_1 := M_1 / p_s = n_0 \pi_1$) and run `texel` Stage 1 on all $M_1$ survivors.
- **Phase 2**: Independently subsample Stage-1 candidates among the $M_1$ survivors with probability $\pi_2 \in (0, 1]$ ($n_2 := n_1 \pi_2$, $\mathbb{E}[M_2] = n_2 p_c$) and run `texel` Stage 2, forming:
  $$\hat{\tilde{\theta}} := \frac{1}{M_1} \sum_{j=1}^{M_1} \left( Y_j - \frac{R_j}{\pi_2} W_j \right), \qquad \hat{L}_{\text{3p}} := N \cdot \hat{p}_s \cdot \hat{\tilde{\theta}}.$$

Then:
1. **Exact Finite-Sample Unbiasedness**: With independent Phase 0 and Phase 1 (or nested Phase 1 conditional on $M_0 \ge 1$, where $\mathbb{P}(M_0 = 0) = (1 - p_s)^{n_0} < 10^{-10^8}$):
   $$\mathbb{E}[\hat{L}_{\text{3p}}] = N \cdot \mathbb{E}[\hat{p}_s] \cdot \mathbb{E}[\hat{\tilde{\theta}}] = N \cdot \frac{|\mathcal{S}|}{N} \cdot \frac{L_0}{|\mathcal{S}|} = L_0.$$
2. **Exact Variance Decomposition**: Let $v_0 := \frac{1 - p_s}{p_s}$ and $v_{\text{cond},1} := \frac{\operatorname{Var}(Z \mid U \in \mathcal{S})}{p_s \, \mathbb{E}[Z \mid U \in \mathcal{S}]^2} = \frac{\kappa_m / (\theta(1 - q)) - 1}{p_s}$. Then identically:
   $$v_0 + v_{\text{cond},1} = \frac{1 - p_s}{p_s} + \frac{\kappa_m / (\theta(1 - q)) - 1}{p_s} = \frac{\kappa_m}{p_s \theta (1 - q)} - 1 = \frac{\kappa_m}{p_c (1 - q)} - 1 = v_1(q),$$
   and (up to the negligible $O(a_0 a_1) \sim 10^{-16}$ product term for independent Phase 0/1):
   $$\operatorname{RelVar}(\hat{L}_{\text{3p}}) = \frac{v_0}{n_0} + \frac{v_{\text{cond},1} - v_2}{n_1} + \frac{v_2}{n_2}.$$
   *(At $n_1 = n_0$, i.e. $\pi_1 = 1$, this collapses identically to Theorem 1.1: $\frac{v_1 - v_2}{n_0} + \frac{v_2}{n_0 \pi_2}$.)*
3. **Closed-Form 3-Phase Cauchy–Schwarz Optimum**: With expected total CPU $C = n_0 c_0 + n_1 (p_s c_{s1}) + n_2 (p_c c_{s2,\text{eff}})$, Cauchy–Schwarz gives:
   $$\operatorname{RelVar}(\hat{L}_{\text{3p}}) \cdot C \ge \left( \sqrt{v_0 c_0} + \sqrt{(v_{\text{cond},1} - v_2) p_s c_{s1}} + \sqrt{v_2 p_c c_{s2,\text{eff}}} \right)^2,$$
   attained uniquely at:
   $$\pi_1^* = \frac{n_1^*}{n_0^*} = \sqrt{\frac{(v_{\text{cond},1} - v_2)\, c_0}{v_0\, p_s c_{s1}}}, \qquad \pi_2^* = \frac{n_2^*}{n_1^*} = \sqrt{\frac{v_2\, p_s c_{s1}}{(v_{\text{cond},1} - v_2)\, p_c c_{s2,\text{eff}}}}.$$
   Notice that $\pi_2^*$ is larger than the 2-phase optimum $\pi^*_{\text{settled}}$ by $\approx \sqrt{v_1 / v_{\text{cond},1}} \approx 1.69\times$ because Phase 1 now spends $2.5\times$ less CPU per unit variance.
4. **Ratio Variant ($1/m$-Weighted Phase 0)**: Weighting Phase 0 by $1/m$ ($\hat{A} = \frac{N}{n_0}\sum S_i/m_i$, $\hat{\theta}_w = \frac{\sum_{\mathcal{S}_1} \tilde{Z}_j}{\sum_{\mathcal{S}_1} 1/m_j}$ on an independent Phase-1 survivor sample) shifts multiplicity variance from Phase 1 into Phase 0: $v_0^{(w)} = \frac{\kappa_{m,s}}{p_s} - 1$, and by the exact linearized delta method (using $Z A = Z^2$ on $\mathcal{S}$ since $A = 1/m$ and $Z = \mathbf{1}_{\mathcal{L}}/m$):
   $$v_{\text{ratio},1} = \frac{\operatorname{Var}(Z - \theta_w A \mid \mathcal{S})}{p_s \, \mathbb{E}[Z \mid \mathcal{S}]^2} = \frac{1}{p_s}\left(\frac{\kappa_{m,c}}{\theta(1 - q)} - 2\frac{\mu_{2,c}}{\mu_{1,c}\mu_{1,s}} + \kappa_{m,s}\right).$$
   *(When $\mu_{1,c} = \mu_{1,s}$ and $\kappa_{m,c} = \kappa_{m,s}$ this simplifies to $v_1 - v_0^{(w)}$; when $m$ correlates with Stage-1 survival so $\mu_{1,c} \neq \mu_{1,s}$, the cross term $-2\mu_{2,c}/(\mu_{1,c}\mu_{1,s}) + \kappa_{m,s}$ is exact.)* This adds $\sim 2.5\%$ Phase-0+1 speedup at the cost of a negligible $O(1/M_1) \sim 10^{-8}$ ratio bias.
5. **Prefilter Amplification Identity**: Writing $p_{\text{ill},1} := p_s - p_c$ (the draw share that survives static rules yet fails Stage 1):
   $$(p_s c_{s1}) \cdot v_{\text{cond},1} = c_{s1} \left( \frac{\kappa_m}{\theta(1 - q)} - 1 \right) \stackrel{q \ll 1}{\approx} c_{s1} \left( \frac{p_{\text{ill},1}}{p_c} + (\kappa_m - 1) \frac{p_s}{p_c} \right).$$
   Thus, in a 3-phase design, Phase-1 CPU is proportional to $p_{\text{ill},1} / p_c$ rather than $p_s / p_c$: removing a fraction $r$ of Stage-1-illegal survivors shrinks Phase-1 CPU by nearly $r$ (vs only $\frac{p_{\text{ill},1}}{p_s} r \approx 0.32 \, r$ in a 2-phase design)!
6. **Survivor Stratification inside 3-Phase**: Partitioning the static-survivor set $\mathcal{S} = \bigsqcup_{h=1}^H \mathcal{S}_h$ by observable features (`caps`, `caps_pawns`, `tot_proms_pawns`) and forming $\hat{L}_{\text{3p,strat}} = N \sum_{h=1}^H \hat{p}_{s,h} \hat{\tilde{\theta}}_h$ (where $\hat{p}_{s,h} = M_{0,h}/n_0$ is measured in Phase 0 and $\hat{\tilde{\theta}}_h$ is estimated from $M_{1,h}$ Stage-1 runs in Phase 1) moves the between-stratum survivor variance from expensive Phase 1 into dirt-cheap Phase 0! Specifically:
   - For a single Phase-0 draw $U_i$, define $G_i = \sum_h \mathbf{1}[U_i \in \mathcal{S}_h]\tilde{\theta}_h$. Its exact relative variance is:
     $$v_{0,\text{strat}} = \frac{\sum_h p_{s,h} \tilde{\theta}_h^2}{(p_s \tilde{\theta})^2} - 1 = v_0 + \frac{\operatorname{Var}_{\mathcal{S}}(\tilde{\theta}_h)}{p_s \tilde{\theta}^2} = v_0 + (1 - \operatorname{VR}_{\text{prop},\mathcal{S}}) \, v_{\text{cond},1}.$$
   - Because Phase 1 operates directly on static survivors $\mathcal{S}$ where every survivor has equal Stage-1 cost $c_{s1}$ (eliminating the cost–variance cancellation of Proposition 2.2!), allocating $M_{1,h} \propto W_{\mathcal{S},h} \sigma_{\mathcal{S},h}$ reduces Phase-1 relative variance to $v_{1,\text{strat}} = \operatorname{VR}_{\text{Ney},\mathcal{S}} \, v_{\text{cond},1}$, where $\operatorname{VR}_{\text{Ney},\mathcal{S}} = \frac{(\sum_h W_{\mathcal{S},h} \sigma_{\mathcal{S},h})^2}{\sigma_{\mathcal{S}}^2}$. (Identity check at proportional allocation & $n_1 = n_0$: $v_{0,\text{strat}} + \operatorname{VR}_{\text{prop},\mathcal{S}} v_{\text{cond},1} = v_0 + v_{\text{cond},1} = v_1$ identically!) By the Stage-2 rescaling invariance of §2 ($\pi_{2,h} = (W_{\mathcal{S},h}/f_{\mathcal{S},h})\tilde{\pi}_h$), combining unequal Phase-1 survivor allocation $f_{\mathcal{S},h} \neq W_{\mathcal{S},h}$ with Stage 2 preserves $v_2 c_2$ (or $f_{\text{S2}} v_2 c_2$ when Stage 2 is stratified by pawn count). Since $c_0 \ll p_s c_{s1}$, shifting $(1 - \operatorname{VR}_{\text{prop},\mathcal{S}}) v_{\text{cond},1}$ into Phase 0 costs $< 1\%$ CPU while cutting expensive Phase-1 variance by $\sim 28\%\text{–}29\%$! $\square$

### Proposition 4.3 (Inverse-Variance Pooling with Österlund and Shared-Bias MSE)
Let $\hat{L}_{\text{Ost}} = L + b_{\text{Ost}} + \epsilon_{\text{Ost}}$ ($\operatorname{SD}(\epsilon_{\text{Ost}}) = \sigma_{\text{Ost}} = 1.9743 \times 10^{41}$) and an independent next-run estimate $\hat{L}_{\text{new}} = L + b_{\text{new}} + \epsilon_{\text{new}}$ ($\sigma_{\text{new}} = \sigma_{\text{Ost}} / K$, $\epsilon_{\text{new}} \perp \epsilon_{\text{Ost}}$). The inverse-variance pooled estimator is:
$$\hat{L}_{\text{pool}} = w_{\text{Ost}} \hat{L}_{\text{Ost}} + (1 - w_{\text{Ost}}) \hat{L}_{\text{new}}, \qquad w_{\text{Ost}} = \frac{1}{K^2 + 1}, \qquad \sigma_{\text{pool}} = \frac{\sigma_{\text{Ost}}}{\sqrt{K^2 + 1}}.$$
1. **Equivalent CPU Saved**: Reaching $\sigma_{\text{pool}}$ without Österlund requires $(\sigma_{\text{new}} / \sigma_{\text{pool}})^2 = 1 + K^{-2}$ times the CPU of $\hat{L}_{\text{new}}$, so pooling saves fraction $\frac{1}{K^2 + 1} = w_{\text{Ost}}$ of CPU (50% at $K=1$, 13.3% at $K=2.55$, 8.8% at $K=3.22$, 3.7% at $K=5$).
2. **Shared-Bias MSE**: Both estimators depend on `texelutil proofgame -f` Stage 1. Separating known C9/C10 bias (present in Österlund's unmodified build, switched off in ours) from any undiscovered shared Stage-1 false-rejection bias $b_{\text{shared}} \le 0$:
   $$b_{\text{pool}} = b_{\text{shared}} + w_{\text{Ost}} b_{\text{C9+C10}}, \qquad \operatorname{RMSE}(\hat{L}_{\text{pool}}) = \sqrt{\sigma_{\text{pool}}^2 + b_{\text{pool}}^2}.$$
   While pooling attenuates Österlund's unpatched C9/C10 bias by $w_{\text{Ost}}$, it provides **zero** attenuation of $b_{\text{shared}}$. Since the empirical C11/C12 95% upper bound is $1.65 \times 10^{40}$ ($0.084\,\sigma_{\text{Ost}}$), once $K \gtrsim 4\text{–}5$ ($\sigma_{\text{pool}} \lesssim 4\text{–}5 \times 10^{40}$), Stage-1 soundness bias becomes a first-order share of total RMSE. $\square$
