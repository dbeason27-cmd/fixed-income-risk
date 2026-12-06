# Fixed-Income Portfolio Risk Modeling and Yield Curve Stress Testing

A reproducible interest-rate-risk study of a hypothetical $100 million Treasury-like portfolio. It uses actual observations in the supplied FRED export, not historical security returns or real positions. All dollar results are hypothetical. The model covers interest-rate risk only.

## Run on macOS

Install Python 3.11 or 3.12 (e.g. `brew install python@3.12` if you have Homebrew). Open Terminal, unzip the project, and change to the extracted folder:

```sh
cd ~/Downloads/fixed_income_risk
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m unittest -v
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python risk_model.py
```

The original file is included in `data/fredgraph.csv`. To fetch a new file (on an internet-connected machine):

```sh
curl -fL 'https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS3MO,DGS6MO,DGS1,DGS2,DGS3,DGS5,DGS7,DGS10,DGS20,DGS30' -o data/new_yields.csv
python risk_model.py --data data/new_yields.csv --out refreshed_outputs
```

The default run starts in 2006 and ends at the final complete observation in the input. To reproduce the delivered numbers, use the included unchanged file. The data hash and model seed appear in `outputs/summary.json`. Runtime depends on hardware. The executed environment used NumPy 2.3.5, pandas 2.2.3, SciPy 1.17.0 and Matplotlib 3.10.8; small platform-dependent rounding differences are possible. Use Python 3.12 with those versions where available, or the compatible ranges in requirements.txt. `sqlite3` is included with Python.

The delivered Excel dashboard is ready to open. `build_dashboard.py` records its construction using the artifact_tool spreadsheet API in the creation environment; artifact_tool is not a guaranteed public macOS dependency. The core analysis, CSVs, plots, SQL database and tests do not need it. For local refresh, import the new CSVs into Excel, retaining the dashboard formulas and charts, or run the workbook builder in an environment where artifact_tool is installed.

## What to inspect

- `risk_model.py`: curve bootstrap, pricing, duration, convexity, PCA, risk estimates, rolling backtest, stress scenarios, plots, SQL storage.
- `test_risk_model.py`: nine tests, including an independent flat-curve pricing benchmark and a future-data perturbation test.
- `METHODOLOGY.md`: formulas, assumptions and interview guide.
- `VALIDATION.md`: actual findings, model limitations and independent-style challenge (not externally reviewed).
- `queries.sql`: three executed SQLite queries; `snowflake_queries.sql`: equivalent query examples, not executed on Snowflake.
- `outputs/`: numeric results in CSV, SQLite database, log files, plots and Excel dashboard.

Open the database locally with `sqlite3 outputs/risk.sqlite` and use `.tables`, `.schema backtest`, `.read queries.sql` (or run queries from Python). The CSVs contain full daily forecasts, yield observations and shock contributions. The workbook has summary metrics, portfolio, scenarios, all-period and crisis backtest summaries, annual breakdown and a recent daily forecast extract. It is a reporting workbook, not a replacement for Python pricing.

## Research workflow

1. Run tests, inspect the data hash and missingness.
2. Read the curve and portfolio outputs; reproduce prices with the cash-flow equation.
3. Compare PCA loadings to level/slope/curvature, then compare training and held-out reconstruction.
4. Compare VaR and ES estimates, then test calibration and independence; do not choose a model on complexity alone.
5. Examine stress losses and the first-/second-order errors. Check individual maturity contributions with SQL.
6. Change assumptions (weights, coupon rates, calibration windows, PCA factors), rerun, and document differences. The delivered portfolio is fixed in maturity and target weight at each backtest origin, so it does not measure buy-and-hold realized P&L.

## Source and attribution

Federal Reserve Board H.15 via FRED, Federal Reserve Bank of St. Louis: https://fred.stlouisfed.org/series/DGS10 (the analogous series IDs for each maturity are in `risk_model.py`). Treasury methodology: https://home.treasury.gov/policy-issues/financing-the-government/interest-rate-statistics/treasury-yield-curve-methodology . The included file was supplied by the user; its provenance is the FRED export as supplied, not an independently authenticated vintage. No claims are made about proprietary bank data, Snowflake deployment, production readiness or actual trading losses.

## Development note
This educational implementation was developed with AI assistance. Review and reproduce the calculations independently before relying on the results.
