# Model validation report

**Status:** educational, internally challenged prototype; not independently reviewed by an outside validator. As-of 2026-12-03. Dataset as supplied, hash in summary.json. No real positions or actual losses.

## Executive conclusion

The implementation ran successfully on the full supplied data. Nine automated tests passed. The portfolio's parallel par-curve DV01 is $65,882.40, effective duration 6.58824 and effective convexity 94.7663. The 95% unconditional coverage tests do not reject any model at the 5% level; all three 99% tests reject. Historical simulation has the lowest 99% pinball loss and closest breach frequency, but is not adequately calibrated. The Gaussian PCA Monte Carlo model also rejects independence at 99% (p=0.0395). Do not promote any model to unqualified tail-risk use.

## Observations and tests

Data: 5,234 complete curves, 52,340 yield cells, 5,233 changes, 225 all-missing rows excluded, zero partial rows. Ten synthetic securities, $100m target market value. The curve construction returned positive finite discounts for all historical curves, current simulations and stress shocks. `tests.log` records independent formula benchmarks (flat-curve discount factors, par repricing, analytical duration/convexity, empirical ES, PCA eigendecomposition, likelihood/transition behavior, no-lookahead perturbation, aggregation and key-rate sums). This is verification of mathematical implementation, not proof that the economic assumptions are correct. All three SQLite examples executed and returned CSVs.

Current latest-window VaR and ES ($):

| Model | 95% VaR | 95% ES | 99% VaR | 99% ES |
|---|---:|---:|---:|---:|
| Historical | 475,948 | 626,262 | 722,755 | 826,959 |
| Delta normal | 499,010 | 622,603 | 700,580 | 800,809 |
| PCA Monte Carlo | 497,269 | 618,813 | 698,122 | 799,179 |

PCA first 3 training shares 72.953%, 16.185%, 6.174% (95.312% cumulative); held-out reconstruction 95.516%. Latest 500 changes: 83.122%, 10.846%, 2.495%. Different covariance regimes are evident. The three-factor model is not automatically justified by reconstruction alone.

| Model | Confidence | Hits / 4,733 | Rate | 95% exact CI | Kupiec p | Independence p | Pinball loss ($) |
|---|---:|---:|---:|---|---:|---:|---:|
| Historical | .95 | 248 | 5.24% | 4.62–5.91% | .4524 | .7717 | 40,941 |
| Delta normal | .95 | 249 | 5.26% | 4.64–5.94% | .4139 | .5878 | 40,959 |
| PCA Monte Carlo | .95 | 260 | 5.49% | 4.86–6.18% | .1250 | .3155 | 41,037 |
| Historical | .99 | 67 | 1.42% | 1.10–1.79% | .00684 | .9577 | 11,607 |
| Delta normal | .99 | 75 | 1.58% | 1.25–1.98% | .000195 | .8566 | 11,791 |
| PCA Monte Carlo | .99 | 91 | 1.92% | 1.55–2.36% | 1.51e-8 | .03948 | 11,996 |

Nominal expected counts: 236.65 at 95%, 47.33 at 99%. Confidence intervals presume iid Bernoulli hits, especially questionable for the Monte Carlo 99% series. Crisis analysis at 99%: late GFC 8/207 (3.86%) across all models; COVID 4/92 (4.35%) across all; 2022 historical/delta normal 13/249 (5.22%), PCA MC 17/249 (6.83%); spring 2023 1/65 (delta) or 2/65 (historical/MC). Crisis periods have limited sample sizes. Selection and multiple testing limit formal inference. No formal ES backtest is claimed.

## Stress testing and approximation errors

| Shock | Full loss ($m) | First-order error ($) | Second-order error ($) |
|---|---:|---:|---:|
| +50 bp | 3.180 | 114,462 | -3,996 |
| +100 bp | 6.145 | 442,813 | -31,019 |
| +200 bp | 11.515 | 1,661,249 | -234,079 |
| -50 bp | -3.417 | 122,712 | 4,254 |
| -100 bp | -7.097 | 508,992 | 35,160 |
| -200 bp | -15.373 | 2,196,212 | 300,883 |

Positive loss is adverse; negative loss represents hypothetical gain. At +200bp, first-order error is about 14.43% of exact loss; second-order absolute error is 2.03%. Convexity materially improves approximation, but not enough for exact large-shock analysis. Steepener loss $4.638m, flattener gain $1.715m, inverted target curve gain $8.913m (long rate declines dominate). Historical one-observation worst replay 2020-03-16 to 2020-03-17, $1.724m; five-observation worst replay 2022-06-07 to 2022-06-14, $2.869m. These are current portfolio shocks, retrospectively selected, not actual historical losses. All 13 stress results and 130 security contributions reconcile.

## Sensitivity and model risk

At 99%, historical VaR varies from $722,755 (500 obs) to $886,934 (1,250 obs); 250 gives $744,642 and 750 gives $850,942. PCA MC 99% VaR ranges from $669,452 (250 obs) to $894,567 (1,250 obs). At 500 obs, 1, 3, 5 and 10 factors produce approximately $665,380, $698,122, $698,637 and $697,732. The much larger window effect than 3-to-10 factor effect suggests testing regime/volatility modeling before simply adding factors; this is a current-date sensitivity, not a causal attribution of backtest failure. Common random numbers reduce but do not eliminate MC uncertainty. Rolling MC uses 2,048 draws per date versus 100,000 in current risk; its 99% order statistic is noisy. No convergence intervals across seeds were performed. A more expensive independent MC convergence test is recommended.

## Findings and next actions

| Finding | Severity | Recommended follow-up |
|---|---|---|
| 99% coverage fails all three models | High | Compare pre-specified EWMA/filtered historical simulation and heavy-tailed models on a fresh holdout; do not tune on reported outcomes. |
| PCA Monte Carlo 99% clustering | High | Investigate volatility regimes and serial dependence; evaluate full-factor and t-factor variants with controlled seeds. |
| Risk horizon omits time passage and market frictions | High for production | Model accrued interest, carry, roll-down, actual holdings, bid/ask and transaction costs; reconcile to actual P&L. |
| CMT bootstrap approximation | Medium | Compare with official Treasury zero-coupon estimates and security-level pricing; check forward curve smoothness and conventions. |
| ES not formally backtested | Medium | Use joint VaR/ES scoring and appropriate ES calibration tests. |
| Rare-event sampling | Medium | Increase rolling MC simulations, quantify simulation uncertainty, use longer/regime-weighted samples with holdout testing. |
| Data vintage and publication timing unverified | Medium | Archive timestamped source vintages; use point-in-time information and explicit cutoffs. |

No external independent validation or Snowflake execution was performed. The database is SQLite and its queries are verified. The workbook is a reporting dashboard; all authoritative numerical results remain in the CSVs and Python source. The included source file is not independently authenticated beyond checking its schema, dates, missingness and hash.

## Résumé wording after independently reproducing and understanding the work

- Built and stress-tested a hypothetical $100M fixed-income portfolio across 10 maturities using 5,234 daily Treasury curves; implemented par-curve bootstrapping, bond repricing, DV01 and key-rate sensitivity.
- Estimated 95%/99% VaR and Expected Shortfall using historical, delta-normal and 100,000-path PCA Monte Carlo simulations; backtested 4,733 forecast dates using Kupiec and Christoffersen tests and identified 99% calibration failures.
- Quantified losses across 13 interest-rate stress scenarios and reduced +200bp approximation error from $1.66M to $234K using convexity; built SQLite queries and an Excel risk dashboard.
