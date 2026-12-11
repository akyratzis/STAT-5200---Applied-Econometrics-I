# Project: AI data centers and imports of grid power equipment

STAT 5200 — Applied Econometrics I, Fall 2026
Apostolos Kyratzis - 13130833

## Question

How did US imports of large grid power equipment move relative to small
equipment as data-center construction grew, was the shift specific to the
US, who supplied it, and how did imports vary with the 2025 tariffs? The
estimates are descriptive associations, not causal effects; the report
(`Report/Project - Report.tex`) is the main write-up.

Within each of five product families (liquid-filled and dry-type
transformers, diesel generator sets, switchgear, circuit breakers), the large
size classes bought by data centers and utilities ("exposed") are compared
with the small size classes of the same product ("comparison"), which can
share market conditions such as input costs, exchange rates and broad
equipment demand, although their tariff rates and suppliers differ. Two
shocks are studied:

- **Demand:** US data-center construction spending, which rose from about
  $2 billion a year in 2014 to over $100 billion in late 2026.
- **Tariffs:** the tariff collected on each product and origin country,
  which rose sharply in 2025 (the "reciprocal" IEEPA tariffs announced in
  April, and the Section 232 steel and aluminum derivative list expanded in
  August) and fell after the Supreme Court ruled the IEEPA tariffs unlawful
  on 20 February 2026.

A second test uses UN Comtrade exports from every country: did exporters
ship more of the large equipment to the US than to the rest of the world as
US data-center spending grew? This helps distinguish US demand from
worldwide grid investment; in practice the US-specific shift is clear only
in 2025, and part of it predates the build-out. A third part asks where the extra US imports
came from: shares and concentration of supplier countries, and the demand
response by supplier region, including China, which faced much higher
tariffs than other suppliers.

Background, the literature and the alternatives considered are in
`Research_Questions.md`.

## Folder layout

```
Project/
├── README.md
├── Research_Questions.md        planning notes: literature, candidate questions
├── requirements.txt             pinned Python packages
├── Project.pdf                  the assignment
├── Python/
│   ├── config.py                all file locations
│   ├── census_download.py       step 1: US Census monthly imports
│   ├── construction_download.py step 1: data-center construction spending
│   ├── comtrade_download.py     step 1: UN Comtrade exports, all countries
│   ├── Data Processing/         step 2: raw data -> Data/Processed
│   │   ├── build_panel.py
│   │   ├── build_estimation.py
│   │   └── build_comtrade.py
│   └── Data Analysis/           step 3: Data/Processed -> Figures, Tables
│       ├── analysis_census.py   Census regressions
│       ├── analysis_comtrade.py US-versus-rest-of-world regressions
│       └── analysis_sourcing.py where the extra US imports came from
├── Data/
│   ├── Raw/
│   │   ├── Product_codes/       the products studied, size classes
│   │   ├── Census/              imports by HS10 x country x month
│   │   ├── Comtrade/            exports by country x partner x year
│   │   └── Construction/        Census construction spending tables
│   └── Processed/               datasets built in step 2
├── Figures/                     fig_01 ... fig_06 (PDF)
├── Tables/                      tab_01 ... tab_14 (CSV)
└── Report/                      the LaTeX report (compiled in Overleaf)
```

Outputs are numbered in pipeline order: 01–06 come from
`analysis_census.py`, 07–11 from `analysis_comtrade.py` and 12–14 from
`analysis_sourcing.py` (figures 01–03, 04–05 and 06). The numbers in the
report need not match.

All data files are in the repository (none is larger than 10 MB), except
the Comtrade flows, which UN Comtrade terms do not allow to be
redistributed: the raw files and their cleaned copy
(`Data/Processed/comtrade_exports.parquet`) are rebuilt with
`comtrade_download.py` and `build_comtrade.py`. The download log (with
checksums) and the estimation file, aggregated to US and rest of world, are
tracked.

## Setup (once)

1. **Python 3.12 and the pinned packages.** The project uses the same
   environment as the replication study (`~/.venvs/stat5200`; see
   `../Replication Study/README.md`, Setup, step 1), plus `wildboottest`:

   ```bash
   ~/.venvs/stat5200/bin/python -m pip install -r requirements.txt
   ```

2. **A Census API key**, needed only to download the import data again.
   Request one at <https://api.census.gov/data/key_signup.html> and add this
   line to `~/.zshrc` (or `~/.zshenv`), then open a new terminal:

   ```bash
   export CENSUS_API_KEY=your_key
   ```

   The script reads the key from this environment variable, sends it only to
   `api.census.gov`, and never prints or saves it.

3. **A UN Comtrade key**, needed only to download the Comtrade data again
   (the Penn subscription, or a free key from
   <https://comtradedeveloper.un.org>), added the same way:

   ```bash
   export COMTRADE_API_KEY=your_key
   ```

All commands below are run from the `Python/` folder. The whole pipeline,
without the downloads, runs in about two minutes (most of it the Comtrade
regressions).

## 1. Data download

| Data | Source | Script | Output |
|---|---|---|---|
| US imports of the 16 products in `product_codes.csv`, by HS10 line, origin country and month, January 2015 – September 2026: value, units, duty collected | US Census Bureau, International Trade API, `timeseries/intltrade/imports/hs` | `census_download.py` | `Data/Raw/Census/<hs6>/imports_<hs6>_<year>.csv` (192 files), `download_log.csv` |
| Exports of the 16 products by every reporting country to every partner, annual, 2014–2025: value (FOB) and net weight | UN Comtrade data API, `data/v1/get/C/A/HS`, exports as reported by the exporter | `comtrade_download.py` | `Data/Raw/Comtrade/comtrade_exports_<year>.csv.gz` (not tracked), `download_log.csv` |
| Value of private construction put in place, monthly, January 2014 – October 2026, with a "Data center" series | US Census Bureau, construction spending tables (`privsatime.xlsx`, `privtime.xlsx`); the series is not in the Census API | `construction_download.py` | `Data/Raw/Construction/`, `download_log.csv` |

```bash
~/.venvs/stat5200/bin/python census_download.py
~/.venvs/stat5200/bin/python construction_download.py
~/.venvs/stat5200/bin/python comtrade_download.py
```

The import data were downloaded on 7 December 2026 (2024–2025 on
19 November 2026), the Comtrade data on 7 December 2026; the logs record the time and SHA-256 of every file. The
Census revises past trade data once a year (April) and recent construction
data every month.

## 2. Data processing

```bash
~/.venvs/stat5200/bin/python "Data Processing/build_panel.py"
~/.venvs/stat5200/bin/python "Data Processing/build_estimation.py"
~/.venvs/stat5200/bin/python "Data Processing/build_comtrade.py"
```

| Script | Output (`Data/Processed/`) | Content |
|---|---|---|
| `build_panel.py` | `imports_hs6_month.parquet` | Imports by HS6 product × origin country × month: value, units, value for consumption, duty collected; product family, size class, exposure |
| | `datacenter_spending.parquet` | Data-center construction spending, monthly, seasonally adjusted annual rate |
| `build_estimation.py` | `est_quarterly.parquet` | The 14 main-sample products × origin country × quarter, 2015Q1–2026Q3, zeros where a pair did not trade; log unit value with outliers flagged; log data-center spending |
| | `est_monthly_tariff.parquet` | Product × country × month with trade, 2023–2026, with the collected tariff rate |
| `build_comtrade.py` | `comtrade_exports.parquet` | Exports by exporter × destination country × HS6 × year, 2014–2025; non-country partners and the US as exporter dropped |
| | `est_comtrade.parquet` | Main sample, the 109 exporters that report in all 12 years (97% of export value), destinations grouped into US and rest of world; export value with zeros where a cell did not trade |

**Main sample.** 14 of the 16 downloaded products (`main_sample = 1` in
`product_codes.csv`). Excluded: small transformers up to 1 kVA (850431),
which belong to the electronics industry, and static converters (850440),
which have no comparison size class and also include solar inverters, motor
drives and computer power supplies.

**Notes on the Census data.**

- **Country rows include aggregates** (world, continents, EU, USMCA, ...);
  only individual countries (codes 1000–7999) are kept.
- **Quantities are unit counts only.** Every line reports "number of units";
  a second quantity in kilograms is listed for some transformer lines but
  is always zero, and shipping weight is missing for land shipments from
  Mexico and Canada. Unit values are therefore value per unit, which mixes
  equipment of different sizes within a product.
- **Values exclude freight and duty.** The collected tariff is duty ÷ value
  of imports for consumption.
- **Comtrade cross-check.** Exports to the US in all available exporter
  reports differ from US-reported Census imports by at most 11.3% of Census
  import value by year and exposure group over 2015–2025
  (`Tables/tab_10_comtrade_census_check.csv`). Reports for 2025 were
  incomplete when downloaded (126 reporters against about 165 in earlier
  years; Taiwan and Vietnam missing), hence the balanced set of exporters.
- **HS6 codes are stable** over 2015–2026 for these products, so the
  analysis uses HS6 and needs no concordance of HS10 lines.

## 3. Analysis

```bash
~/.venvs/stat5200/bin/python "Data Analysis/analysis_census.py"
~/.venvs/stat5200/bin/python "Data Analysis/analysis_comtrade.py"
~/.venvs/stat5200/bin/python "Data Analysis/analysis_sourcing.py"
```

To reproduce the saved results from a local raw-data snapshot, run steps 2
and 3 in order. Step 1 fetches the current source releases, which may contain
revisions. Verify the snapshot against the SHA-256 values in the download
logs. The full Comtrade script needs the cleaned bilateral flows for its
Census cross-check, in addition to the tracked estimation panel.

| Output | Content |
|---|---|
| `Figures/fig_01_datacenter_imports.pdf` | Data-center spending; imports of exposed vs comparison equipment |
| `Figures/fig_02_event_study.pdf` | Exposed vs comparison by year, relative to 2022: log unit value and import value |
| `Figures/fig_03_tariffs.pdf` | Tariff collected by month, exposed vs comparison, with the policy dates |
| `Tables/tab_01_descriptives.csv` | Imports, units, unit values and number of origins by family and group, 2015–19 vs 2023–25 |
| `Tables/tab_02_demand.csv` | Demand shock: log unit value (OLS, unweighted and value-weighted), units (PPML), and three import-value models: baseline PPML with log spending, plus OLS and PPML with spending in billions of US dollars. The last row refits level OLS on the exact rows retained by both PPML import-value models. |
| `Tables/tab_03_tariff.csv` | Tariff shock: log unit value, units and import value on ln(1 + tariff) and its interaction with exposure |
| `Tables/tab_04_families.csv` | Demand-shock regressions family by family |
| `Tables/tab_05_robustness.csv` | Dropping Mexico and Canada, ending in 2025, a post-2023 dummy as the shock, two-way clustering |
| `Tables/tab_06_event_study.csv` | The coefficients behind Figure 2 |
| `Figures/fig_04_us_vs_row.pdf` | Exports of exposed vs comparison equipment, to the US and to the rest of the world |
| `Figures/fig_05_us_vs_row_event_study.pdf` | Exposed × US by year, relative to 2022: export value (PPML) |
| `Tables/tab_07_us_vs_row.csv` | US vs rest of world: export value (PPML), baseline and with a China interaction |
| `Tables/tab_08_us_vs_row_robustness.csv` | Ending in 2024, post-2023 dummy, dropping China, dropping Mexico and Canada, clustering by exporter, two-way clustering |
| `Tables/tab_09_us_vs_row_event_study.csv` | The coefficients behind Figure 5 |
| `Tables/tab_10_comtrade_census_check.csv` | Comtrade exports to the US vs Census US imports, by year and group |
| `Tables/tab_11_us_share_by_exporter.csv` | The 15 largest exporters of exposed equipment: export value and share going to the US, 2015–19 vs 2023–25 |
| `Figures/fig_06_sourcing_shares.pdf` | Shares of US imports by supplier region and year, exposed vs comparison |
| `Tables/tab_12_sourcing_shares.csv` | Shares of US imports by supplier region, 2015–19, 2020–22, 2023–25 and 2026, with the tariff collected in 2025 |
| `Tables/tab_13_concentration.csv` | Concentration of supplier countries (HHI) and number of origins by year; regressions on exposed × log data-center spending and exposed × post-2023 |
| `Tables/tab_14_sourcing_regressions.csv` | The demand regression with the shock interacted with each supplier region (import value, units, log unit value), and China vs the average of the other regions |

### Methods

The report gives the equations; in short (p product, c origin country,
t quarter, f family, E = 1 for exposed products):

- **Spending measure.** Monthly data-center spending (seasonally adjusted
  annual rate) is smoothed with a trailing 12-month average and averaged
  within each quarter for the Census regressions; the Comtrade regressions
  use the calendar-year average of the monthly rates.
- **Main demand regression.** log E[value_pct] = β · E_p × log(spending_t)
  + product × country + country × quarter + family × quarter fixed effects,
  estimated by PPML on import value in dollars, zeros included. β is read
  as the change in the large-to-small import-value ratio: 10% higher
  spending multiplies it by 1.10^β. Units use the same PPML model; log unit
  value uses OLS, with unit values below the 1st and above the 99th
  percentile of each product dropped.
- **Year-by-year (event-study) estimates.** E_p × log(spending_t) is
  replaced by E_p × 1[year = y] for every year except 2022, the base year.
- **Tariff regressions.** Monthly, January 2023 – September 2026. The
  outcomes are general import value and units (PPML) and log unit value
  (OLS). The duty rate τ is calculated duty ÷ value of imports for
  consumption, so only product–country–months with positive imports for
  consumption are kept. Regressors: log(1 + τ) and E_p × log(1 + τ); fixed
  effects product × country, country × month, family × month.
- **US vs rest of world (Comtrade).** The same idea with exposed × US ×
  log(spending), estimated by PPML on export value, with the fixed effects
  described below.

### Fixed effects and inference

The Census trade-flow regressions have product × country, country × period
and family × period fixed effects. Pooled regressions cluster standard
errors by product (14 clusters); OLS results also report wild cluster bootstrap p-values
(Webb weights, 9,999 draws). `wildboottest` does not handle three-way fixed
effects directly, so the fixed effects are partialled out first
(Frisch–Waugh), which leaves the coefficients unchanged. Family-level
regressions have 2–5 products, so they cluster by origin country.

The Comtrade regressions have four sets of fixed effects: exporter ×
product × destination, exporter × product × year (each exporter's capacity
and worldwide demand for each product), exporter × destination × year
(tariffs and exchange rates common to an exporter's US sales) and family ×
destination × year. The regressor, exposed × US × log data-center spending,
varies by product, destination and year, so standard errors are clustered
by product (14 clusters); clustering by exporter (109 clusters) gives much
smaller standard errors and is reported only as a robustness check. They
take about a minute.

The sourcing regressions group origin countries into six regions: China;
Mexico and Canada; Korea, Japan and Taiwan; South and Southeast Asia;
Europe (with Turkey); rest of world. They use the fixed effects and
clustering of `analysis_census.py`. Because of the country × quarter fixed
effects, the China coefficient compares large with small equipment within
China: it does not measure China's overall loss of US market share, which
is absorbed by those fixed effects.

## AI disclosure

AI coding assistants (Anthropic's Claude Code and OpenAI's Codex) supported
the author in writing the data download and processing scripts, in
implementing and running the statistical analysis, and in drafting and
editing the report. The author chose the research question and design,
reviewed the code, results and text, and is responsible for all content.
