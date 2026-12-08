# BUS 310 RideShare Final Project: Airport Trip Economics

**Team:** Lasiah, Caleb, and Jon (`jwest667`)  
**Business question:** Do airport pickup trips generate higher gross fares and lower unit revenue than non-airport pickup trips, and does pickup at an airport change cancellation risk?  
**Segment:** Primary fare and unit-revenue analysis uses all completed trips (`n = 16,827`). Cancellation analysis uses all trips (`n = 20,000`), with a sensitivity analysis excluding 207 `in_progress` trips (`n = 19,793`).  
**Dashboard:** A responsive, static dashboard designed for GitHub Pages is available at the repository root (`index.html`). The Pages workflow builds its aggregate data from the read-only SQLite database and deploys only the static site files.

## Executive recommendation

Airport pickups are a higher-gross-fare segment, but they are not higher unit-revenue trips. Airport pickups averaged $51.62 per completed trip versus $32.48 for non-airport pickups (Welch $t = 37.60$, $p < 0.001$). Airport trips averaged $1.98 per km versus $2.33 per km (Welch $t = -18.05$, $p < 0.001$). Airport and non-airport pickup cancellation rates were not statistically distinguishable (14.3416% vs. 14.94%; Pearson $\chi^2 = 0.8226$, $p = 0.3644$). The project therefore recommends retaining airport demand for gross-fare growth while prioritizing longer-route pricing and efficiency because airport rides earn less per kilometer.

## Baseline verification

The required baseline is reproduced from `rideshare.db`:

| Metric | Result |
|---|---:|
| Completed trips | 16,827 |
| Mean completed fare | $35.93 |
| SD completed fare | $26.44 |

## Core results

| Branch | Result | Statistical result |
|---|---|---|
| 1. Gross fare | Airport $51.62; non-airport $32.48 | Airport $19.14 higher; Welch $t = 37.60$, $p = 5.35e-269$ |
| 2. Fare per km | Airport $1.98; non-airport $2.33 | Airport $0.36 lower; Welch $t = -18.05$, $p = 3.26e-71$ |
| 3. Cancellation | Airport 14.3416%; non-airport 14.94% | $\chi^2 = 0.8226$, $p = 0.3644$ |
| 4. Fare prediction | Numeric-hour R-squared 0.209; categorical-hour R-squared 0.345 | 80/20 test R-squared $= 0.224$/0.350; RMSE $= \$22.28$/\$20.39 |
| 5. Cancellation prediction | Numeric-hour airport pickup odds ratio 0.95 | ROC-AUC 0.514; LLR $p = 0.504$ |

## Three independent verification metrics

| Metric | SQL | Python | Difference |
|---|---:|---:|---:|
| Airport mean fare | $51.6174 | $51.6174 | $0 |
| Airport fare per km | $1.9751 | $1.9751 | $0 |
| Airport cancellation rate | 14.3416% | 14.3416% | 0 pp |

## How to re-run this project

1. Create and activate a Python 3.12 virtual environment:
   ```bash
   python -m venv .venv
   # Windows PowerShell: .venv\Scripts\Activate.ps1
   # Mac / Linux:        source .venv/bin/activate
   ```
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Run the saved SQL queries in `queries/` against `rideshare.db` (read-only).
4. Run `python analysis/airport_trip_analysis.py` to reproduce tests, models, CSV outputs, and figures.
   On Windows, activate the environment first with `.venv\Scripts\Activate.ps1`.
5. Run `python -m pytest -q tests/test_verification.py` to verify the three core metrics.
6. Launch the optional local Streamlit dashboard:
   ```bash
   streamlit run app.py
   ```
7. Rebuild the static dashboard data locally:
   ```bash
   python analysis/build_dashboard_data.py
   ```
   Serve the repository over HTTP to preview `index.html` (for example, `python -m http.server 8000`).
8. To publish with GitHub Pages, push to `main` or `master` and enable **Settings → Pages → GitHub Actions**. The workflow stages only `index.html`, `assets/`, and the aggregated `data/dashboard.json`; it does not deploy the database or analysis files.

## Project layout

- `queries/` — every SQL query you relied on (one `.sql` file each)
- `analysis/` — Python scripts for statistical tests and models
- `data/` — small result files read by the dashboard
- `app.py` — Streamlit dashboard
- `index.html`, `assets/` — static GitHub Pages dashboard
- `analysis/build_dashboard_data.py` — read-only export of aggregate dashboard data
- `.github/workflows/pages.yml` — automated GitHub Pages build and deployment
- `AGENTS.md` — standing instructions for your AI coding tool
- `AI_DISCLOSURE.md` — AI tool used, prompt summary, and AI-built parts