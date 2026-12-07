"""
Paths shared by all project scripts.

Scripts
    Python/config.py                 this file
    Python/census_download.py        step 1: US Census monthly imports
    Python/construction_download.py  step 1: data-center construction spending
    Python/comtrade_download.py      step 1: UN Comtrade annual exports
    Python/Data Processing/          step 2: raw data -> Data/Processed
    Python/Data Analysis/            step 3: Data/Processed -> Figures, Tables

Scripts in the subfolders import this file with
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from config import ...

Everything lives inside this repository (Project/):
    Data/Raw/Product_codes   the HS6 products studied and their size classes
    Data/Raw/Census          monthly US imports by HS10 product and country,
                             as served by the Census API, and the download log
    Data/Raw/Construction    Census construction spending tables
    Data/Raw/Comtrade        annual exports by country and partner (UN
                             Comtrade API; data files not tracked)
    Data/Processed           datasets built by the Data Processing scripts
    Figures, Tables          outputs of the Data Analysis scripts
"""

from pathlib import Path

# --- This repository ---------------------------------------------------------
PROJECT_DIR = Path(__file__).resolve().parent.parent

RAW_DIR = PROJECT_DIR / "Data" / "Raw"
PROCESSED_DIR = PROJECT_DIR / "Data" / "Processed"
FIGURES_DIR = PROJECT_DIR / "Figures"
TABLES_DIR = PROJECT_DIR / "Tables"

# Raw data by source.
PRODUCT_CODES_FILE = RAW_DIR / "Product_codes" / "product_codes.csv"
CENSUS_RAW_DIR = RAW_DIR / "Census"     # one folder per HS6 product + log
CONSTRUCTION_RAW_DIR = RAW_DIR / "Construction"   # construction spending
COMTRADE_RAW_DIR = RAW_DIR / "Comtrade"  # annual exports, all countries

# Processed datasets (built by Data Processing/build_panel.py).
IMPORTS_PANEL_FILE = PROCESSED_DIR / "imports_hs6_month.parquet"
DATACENTER_FILE = PROCESSED_DIR / "datacenter_spending.parquet"

# Estimation files (built by Data Processing/build_estimation.py).
QUARTERLY_FILE = PROCESSED_DIR / "est_quarterly.parquet"
MONTHLY_TARIFF_FILE = PROCESSED_DIR / "est_monthly_tariff.parquet"

# Comtrade datasets (built by Data Processing/build_comtrade.py).
COMTRADE_FILE = PROCESSED_DIR / "comtrade_exports.parquet"
EST_COMTRADE_FILE = PROCESSED_DIR / "est_comtrade.parquet"
