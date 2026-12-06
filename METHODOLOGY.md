# Mathematical methodology and interview guide

## 1. Data and experiment design

The input contains 16,938 rows dated from 1962-01-02 through 2026-12-03. Restricting to 2006 onward leaves 5,459 rows; 225 have all ten observations missing and no rows are partially missing. Drop those rows, sort dates, reject duplicate dates, convert annual percent yields to decimals. No temporal interpolation or forward filling. The final 5,234 complete observations generate 5,233 adjacent-observation changes (a trading-observation horizon, not necessarily 24 hours). Holiday/weekend gaps are retained as elapsed time gaps, not fabricated observations. All ten series are Treasury constant-maturity rates, not spot rates or prices of a single security. The export is not a historical vintage archive, and publication/revision timing is not modeled.

At the final curve, allocate $100m across 10 securities: 3m and 6m zero-coupon bills (3%, 5%), 1y, 2y, 3y, 5y, 7y, 10y, 20y and 30y coupon notes/bonds (7%, 10%, 10%, 15%, 10%, 15%, 10%, 15%). Coupons are hypothetical and pre-specified: 0%, 0%, 3%, 3.5%, 4%, 4.5%, 4%, 4.5%, 5%, 4.5%. This deliberately includes both liquidity-like short positions and long exposures. Weights are market-value allocations, not face weights; no claim of investment optimality. At each forecast origin the same constant-maturity strategy is reset to target market weights using only that day's curve. Hold those faces and cash-flow times fixed for the next observation's shock. This isolates rate revaluation from carry, coupon accrual, roll-down, passage of time, transaction costs, and rebalancing P&L. It is a hypothetical clean shock P&L backtest, not an actual portfolio return series.

## 2. Curve construction and pricing

Let y(T) be a quoted annual par coupon rate at maturity T. For half-year times T_k=k/2, interpolate linearly in maturity between adjacent quoted par yields. This is cross-sectional interpolation, not missing-date imputation. A par instrument has unit price, coupon y(T_k)/2 each half-year, and final principal 1. With D_k the present value of $1 at T_k,

    1 = (y(T_k)/2) sum_{i=1}^{k-1} D_i + (1+y(T_k)/2) D_k.
    D_k = [1 - (y(T_k)/2) sum_{i<k} D_i] / [1+y(T_k)/2].

The recursion starts at D_1=1/(1+y(0.5)/2). The 3m bill is approximated by simple investment-basis discount D(0.25)=1/(1+0.25 y(0.25)). This is an explicit short-end approximation, not exact Treasury bill day-count conversion. D(0)=1. A continuously compounded spot rate is z(T)=-log(D(T))/T, derived AFTER bootstrapping. For these instruments all payment dates are on the grid, so no extra discount interpolation is needed. For arbitrary coupon times use log-linear D interpolation only as an extension; not implemented here. Reject nonpositive/nonfinite discount factors, never silently clip simulated shocks. Increasing discount factors can be consistent with negative rates; smoothness and forward-rate plausibility are not guaranteed by the linear par curve. This is an approximate construction from published CMT quotes, not an exact fitted Treasury zero curve using actual instruments, day-count, accrued interest and settlement conventions.

For a bond with face F, annual coupon c and maturity T, cash flows are Fc/2 on semiannual dates and F principal at maturity. Bills pay only principal. Price P=F sum_i CF_i D(T_i), where CF_i is per dollar of face. For target market value w_j V, face F_j=w_j V / p_j, where p_j is the unit-face price. The portfolio value V=sum_j F_j p_j. The same D curve prices every security; the vector of aggregate cash flows can be multiplied by D for each scenario. Tests check par instruments price to one and a flat par curve reproduces the analytic semiannual discount curve.

## 3. Duration, convexity and key-rate sensitivity

For conventional single-yield-to-maturity Y with semiannual compounding, the unit-face price is p(Y)=sum_i CF_i(1+Y/2)^(-2t_i). Solve p(Y)=observed curve price by Brent root finding. The three-month bill uses this as an equivalent mathematical YTM convention, not its quoted investment yield.

Differentiate term by term:

    p'(Y) = -sum_i t_i CF_i (1+Y/2)^(-2t_i-1)
    p''(Y) = sum_i t_i(t_i+1/2) CF_i (1+Y/2)^(-2t_i-2)
    D_Mac = sum_i t_i PV_i / p
    D_mod = D_Mac/(1+Y/2) = -p'/p
    C = p''/p

The first-order return is -D_mod dY; the second-order return adds 0.5 C dY^2. For small upward changes, YTM DV01 = pF D_mod * 0.0001. This conventional YTM derivative is not the same as a par-curve shock: the latter perturbs all ten quotes, rebuilds the entire discount curve, and reprices. Thus stress calculations use curve-consistent sensitivities, not single-yield derivatives.

With quote vector y, gradient g_j = [V(y+h e_j)-V(y-h e_j)]/(2h), h=1 bp=0.0001. Key-rate DV01_j=-h g_j and key-rate duration_j=-g_j/V. Positive DV01 means a loss when that quote rises. Parallel effective duration D_eff=[V(y-h1)-V(y+h1)]/(2h V). Effective convexity C_eff=[V(y+h1)-2V(y)+V(y-h1)]/(h^2 V). Parallel DV01=V D_eff h; sum of key DV01 approximates it, with finite-difference truncation error. Centered differences have O(h^2) error for smooth functions; too small h amplifies floating-point cancellation. The tests compare this sum and independent analytical coupon-bond derivatives.

For scenario shock s, positive loss L=V(y)-V(y+s). Taylor expansion:

    L_1 = -g^T s
    L_2 = -g^T s - (1/2) s^T H s

H is the Hessian of V with respect to par quotes. Compute its directional quadratic form with [V(y+eps s)-2V(y)+V(y-eps s)]/eps^2, eps=0.01. This includes cross-key curvature without constructing a 10x10 Hessian. In parallel scenarios s=d 1, the expressions correspond to effective duration and convexity times V (up to finite differences). Compare signed approximation minus exact loss, not percentages divided by near-zero loss. For large shocks, third and higher terms matter.

## 4. Principal component analysis

Let x_t=y_t-y_(t-1) in decimal rate units. Estimate mean mu and sample covariance S=sum(x_t-mu)(x_t-mu)^T/(n-1). Solve S q_i=lambda_i q_i with orthonormal eigenvectors, descending nonnegative eigenvalues. The variance of q_i^T(x-mu) is lambda_i; cross-component covariances vanish. Explained share lambda_i/sum lambda_j. The optimal rank-k orthogonal projection in sample squared reconstruction error is Q_k Q_k^T. No standardization: each yield is measured in the same rate unit and the objective is absolute yield-change variance, not variance of correlations.

The descriptive PCA uses the earliest 60% of changes (3,139; through 2018-07-17), and projects the last 2,094 with the training mean/eigenvectors. Held-out reconstruction share = 1 - squared residual energy / squared centered held-out energy; it is not a forecast R-squared. PC1 has positive loadings throughout but is not perfectly parallel. PC2 changes sign from front end to long end (slope), PC3 has a negative belly and positive wings (curvature). Sign is arbitrary, not an economic direction. Risk models refit on the most recent 500 changes at each origin; training PCA is descriptive, not leaked into early backtests.

## 5. Risk measures

Define loss L as base market value minus repriced value; gains are negative. VaR at alpha is inf{x: F_L(x)>=alpha}; ES is (1/(1-alpha)) integral_alpha^1 VaR_u du. For continuous losses it equals the conditional average above the quantile. For empirical losses sort ascending; VaR is the ceiling-order statistic and ES averages the largest n(1-alpha) losses with fractional boundary weight. This prevents a discrete tie or interpolation choice from changing the intended tail mass. With 500 shocks at 99%, only five equivalent tail observations determine ES.

Historical simulation: apply each of the 500 past vector changes to today's par curve, bootstrap and fully reprice. Equal weights, preserves observed cross-maturity dependence and nonlinear pricing, but assumes recent changes represent the next observation. Limited samples and regime shifts are weaknesses.

Parametric delta-normal: linear loss -g^T X. If X~N(mu,S), then L~N(m,sigma^2) with m=-g^T mu and variance g^T S g. Let z=Phi^{-1}(alpha). VaR=m+sigma z. Since integral_z^infinity u phi(u)du=phi(z), ES=m+sigma phi(z)/(1-alpha). This is computationally efficient and uses all ten factors, but neglects curvature and non-Gaussian tails.

PCA Monte Carlo: X=mu+Q_k Lambda_k^(1/2) Z, Z~N(0,I_k), k=3. Its covariance is Q_k Lambda_k Q_k^T. Draw 100,000 independent vectors for current risk (fixed seed), rebuild curves and fully reprice. Reuse common random numbers in sensitivity comparisons to reduce Monte Carlo noise. The backtest uses 2,048 fixed-seed draws per forecast for feasibility; roughly 20 simulated tail points at 99%, which adds numerical quantile uncertainty. Gaussian factors omit skew/tail dependence and extreme residual movements; high explained variance alone does not guarantee portfolio-risk accuracy. The 100k current simulations are not 100k historical observations. No claim of a multi-day VaR; historical five-observation stress is a separate exercise, not a probability estimate.

## 6. Backtesting and validation

For origin index t>=500 use exactly changes x_(t-499) through x_t; realized shock x_(t+1) is excluded. Value the hypothetical constant-maturity portfolio at the origin, then compute forecast VaR/ES from past changes; compare with the next observed curve shock. Repeat each day through the penultimate observation. There are 4,733 dates, 3 models, 2 alpha levels. Define hit I_t=1{L_t>VaR_t}; equality is not a breach. Expected hits n(1-alpha).

Kupiec unconditional coverage: for k hits in n forecasts and nominal p=1-alpha, log likelihood ell(p)=k log p+(n-k)log(1-p). LR_UC=2[ell(k/n)-ell(p)] is asymptotically chi-square(1). Use the convention 0 log 0=0.

Christoffersen independence: transition counts n_ij from previous hit i to current hit j; p_i=n_i1/(n_i0+n_i1). Unrestricted likelihood is the product of row-wise Bernoulli probabilities. Restricted likelihood uses pooled p=(n_01+n_11)/(n_00+n_01+n_10+n_11). LR_IND=2(log L_unrestricted-log L_restricted), asymptotically chi-square(1). Conditional coverage LR_CC=LR_UC+LR_IND, asymptotically chi-square(2). If a transition row is empty, report independence and combined tests as unavailable. p-values use chi-square survival functions. Small samples or rare transitions can make asymptotic inference unreliable. The exact Clopper-Pearson 95% confidence interval on hit probability uses beta quantiles: lower Beta^{-1}(.025;k,n-k+1), upper Beta^{-1}(.975;k+1,n-k) with endpoint rules. Assumes independent Bernoulli hits; clustering can invalidate nominal coverage.

Compare average pinball loss rho_alpha(u)=max(alpha*u,(alpha-1)*u), u=realized loss minus VaR; smaller is better for a fixed alpha and same forecast dates. Coverage checks calibration but not tail-loss severity. ES backtesting is not implemented as a formal statistical test; the report does not claim ES validation. Crisis-window tests are descriptive, not adjusted for multiple comparisons. Stress windows and portfolio parameters were selected for illustration, not pre-registered. Historical shocks were selected retrospectively by portfolio loss and are not independent predictive validation.

## 7. Scenario design and model challenge

Parallel +/-50, 100, 200 bp, log-maturity steepener (-50bp front/+100bp long), flattener (+100bp front/-50bp long), and an illustrative inverted target curve (6.5% front to 3.5% long, linearly across nodes). Historical replay: find maximum and minimum current-portfolio loss when applying observed 1- and 5-trading-observation changes from the complete history. Each replay uses a real historical shock but today's positions/curve; this is not the historical return. All shocks are in `stress_shocks.csv`, with maturity contributions in `stress_detail.csv`. Compare first and second order with full rebootstrap/reprice. Additional current-date sensitivity compares 250, 500, 750, 1,250 changes and 1, 3, 5, 10 Gaussian PCA factors.

## 8. Interview prompts and answers

**Why bootstrap?** A par yield prices a coupon-bearing instrument at par; it does not discount every cash flow at that maturity's rate. Bootstrapping uses shorter discount factors already solved and isolates the final factor. An incorrect par-as-spot approach can distort prices and risk.

**Why is DV01 useful?** It translates a unit shock to dollars. A key-rate vector distinguishes steepening from parallel risk. A 100 bp move is large enough that multiplying DV01 by 100 can be materially wrong because of convexity and changing sensitivities.

**Why PCA?** The curve's shocks are strongly correlated; eigenvectors provide a compact representation. Yet directions explaining small unconditional variance can matter to a portfolio with targeted exposure. Factor selection should be tested using forecast loss and calibration, not variance alone.

**Why did historical simulation beat Gaussian Monte Carlo at 99%?** The tested historical model preserves empirical shocks while Gaussian draws suppress heavy tails and the three-factor truncation omits some variance. This is a plausible mechanism, not proven causal attribution. Window sensitivity and full-factor experiments help challenge it; regime adaptation or heavy-tailed factors could be tested next with a pre-specified validation plan.

**What does rejection mean?** The observed hit rate is statistically inconsistent with the nominal 1% rate under the test's assumptions. It does not prove every individual forecast is wrong. Failure to reject at 95% is not proof of reliability. Independence tests can detect clustering, and ES needs separate validation.

**What would a bank require beyond this?** Real instrument reference data, settlement/day-count/accrual, carry and roll, historical vintages, risk factor mapping, credit spread and liquidity shocks, model governance, independently authored validation, benchmark curves, model change control, formal ES testing, and integration into production systems. This is an educational research prototype, not a regulatory capital model.
