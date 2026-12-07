# Project: AI data centers and imports of grid power equipment

STAT 5200 — Applied Econometrics I, Fall 2026
Apostolos Kyratzis - 13130833

## Question

Did AI data-center demand pull in US imports of grid power equipment, and
did it show up in prices and in how the 2025 tariffs affected those imports?

Within each of five product families (liquid-filled and dry-type
transformers, diesel generator sets, switchgear, circuit breakers), the large
size classes bought by data centers and utilities ("exposed") are compared
with the small size classes of the same product ("comparison"), which use
the same inputs and factories. Two shocks are studied:

- **Demand:** US data-center construction spending, which rose from about
  $2 billion a year in 2014 to over $100 billion in late 2026.
- **Tariffs:** the tariff collected on each product and origin country,
  which rose sharply in 2025 (the "reciprocal" tariffs, and steel tariffs
  extended to transformers in August 2025) and fell after the Supreme Court
  ruling of February 2026.

Background, the literature and the alternatives considered are in
`Research_Questions.md`.

## Folder layout

```
Project/
├── README.md
├── Research_Questions.md        literature, candidate questions, plan
├── requirements.txt             pinned Python packages
├── Project.pdf                  the assignment
├── Python/
│   ├── config.py                all file locations
│   ├── census_download.py       step 1: US Census monthly imports
│   ├── construction_download.py step 1: data-center construction spending
│   ├── Data Processing/         step 2: raw data -> Data/Processed
│   │   ├── build_panel.py
│   │   └── build_estimation.py
│   └── Data Analysis/           step 3: Data/Processed -> Figures, Tables
│       └── analysis.py
├── Data/
│   ├── Raw/
│   │   ├── Product_codes/       the products studied, size classes
│   │   ├── Census/              imports by HS10 x country x month
│   │   └── Construction/        Census construction spending tables
│   └── Processed/               datasets built in step 2
├── Figures/
└── Tables/
```

All data files are in the repository; none is larger than 3 MB.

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

All commands below are run from the `Python/` folder. The whole pipeline,
without the downloads, runs in under a minute.

## 1. Data download

| Data | Source | Script | Output |
|---|---|---|---|
| US imports of the 16 products in `product_codes.csv`, by HS10 line, origin country and month, January 2015 – September 2026: value, units, duty collected | US Census Bureau, International Trade API, `timeseries/intltrade/imports/hs` | `census_download.py` | `Data/Raw/Census/<hs6>/imports_<hs6>_<year>.csv` (192 files), `download_log.csv` |
| Value of private construction put in place, monthly, January 2014 – October 2026, with a "Data center" series | US Census Bureau, construction spending tables (`privsatime.xlsx`, `privtime.xlsx`); the series is not in the Census API | `construction_download.py` | `Data/Raw/Construction/`, `download_log.csv` |

```bash
~/.venvs/stat5200/bin/python census_download.py
~/.venvs/stat5200/bin/python construction_download.py
```

The import data were downloaded on 7 December 2026 (2024–2025 on
19 November 2026); the logs record the time and SHA-256 of every file. The
Census revises past trade data once a year (April) and recent construction
data every month.

## 2. Data processing

```bash
~/.venvs/stat5200/bin/python "Data Processing/build_panel.py"
~/.venvs/stat5200/bin/python "Data Processing/build_estimation.py"
```

| Script | Output (`Data/Processed/`) | Content |
|---|---|---|
| `build_panel.py` | `imports_hs6_month.parquet` | Imports by HS6 product × origin country × month: value, units, value for consumption, duty collected; product family, size class, exposure |
| | `datacenter_spending.parquet` | Data-center construction spending, monthly, seasonally adjusted annual rate |
| `build_estimation.py` | `est_quarterly.parquet` | The 14 main-sample products × origin country × quarter, 2015Q1–2026Q3, zeros where a pair did not trade; log unit value with outliers flagged; log data-center spending |
| | `est_monthly_tariff.parquet` | Product × country × month with trade, 2023–2026, with the collected tariff rate |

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
- **HS6 codes are stable** over 2015–2026 for these products, so the
  analysis uses HS6 and needs no concordance of HS10 lines.

## 3. Analysis

```bash
~/.venvs/stat5200/bin/python "Data Analysis/analysis.py"
```

| Output | Content |
|---|---|
| `Figures/fig_1_datacenter_imports.pdf` | Data-center spending; imports of exposed vs comparison equipment |
| `Figures/fig_2_event_study.pdf` | Exposed vs comparison by year, relative to 2022: log unit value and import value |
| `Figures/fig_3_tariffs.pdf` | Tariff collected by month, exposed vs comparison, with the policy dates |
| `Tables/tab_1_descriptives.csv` | Imports, units, unit values and number of origins by family and group, 2015–19 vs 2023–25 |
| `Tables/tab_2_demand.csv` | Demand shock: log unit value (OLS, unweighted and value-weighted), units and import value (PPML) |
| `Tables/tab_3_tariff.csv` | Tariff shock: log unit value, units and import value on ln(1 + tariff) and its interaction with exposure |
| `Tables/tab_4_families.csv` | Demand-shock regressions family by family |
| `Tables/tab_5_robustness.csv` | Dropping Mexico and Canada, ending in 2025, a post-2023 dummy as the shock, two-way clustering |
| `Tables/event_study.csv` | The coefficients behind Figure 2 |

Every regression has product × country, country × period and family ×
period fixed effects. Pooled regressions cluster standard errors by product
(14 clusters); OLS results also report wild cluster bootstrap p-values
(Webb weights, 9,999 draws). `wildboottest` does not handle three-way fixed
effects directly, so the fixed effects are partialled out first
(Frisch–Waugh), which leaves the coefficients unchanged. Family-level
regressions have 2–5 products, so they cluster by origin country.
