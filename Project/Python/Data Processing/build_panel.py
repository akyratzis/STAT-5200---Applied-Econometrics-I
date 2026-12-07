"""
Builds the two datasets the analysis uses:

1. Data/Processed/imports_hs6_month.parquet
   US imports of the products in Data/Raw/Product_codes/product_codes.csv,
   one row per HS6 product x origin country x month, January 2015 onwards:
       value     general imports, customs value (US$; excludes freight, duty)
       units     number of units imported
       con_value imports for consumption, customs value (US$)
       duty      duty collected on imports for consumption (US$)
   plus the product's family, size class, exposure and main-sample flag from
   product_codes.csv.

2. Data/Processed/datacenter_spending.parquet
   Monthly value of private data-center construction put in place,
   seasonally adjusted annual rate, millions of US$, January 2014 onwards.

Steps for the imports:
  - keep individual countries only: the Census files also hold rows for the
    world total ("-"), continents ("1XXX".."7XXX") and country groups
    ("0003".."0028"); individual countries have four-digit codes 1000-7999;
  - sum the HS10 lines of each HS6 product. Every line reports its quantity
    in number of units (UNIT_QY1 = "NO"), so units can be added; the script
    stops if that ever changes;
  - drop product-country-months with neither value nor units.
HS6 codes are used because they are identical over 2015-2026 for these
products, whereas HS10 lines are occasionally split or renumbered.
"""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config import (CENSUS_RAW_DIR, CONSTRUCTION_RAW_DIR, DATACENTER_FILE,
                    IMPORTS_PANEL_FILE, PROCESSED_DIR, PRODUCT_CODES_FILE)

COLUMNS = {"GEN_VAL_MO": "value", "GEN_QY1_MO": "units",
           "CON_VAL_MO": "con_value", "CAL_DUT_MO": "duty"}


def build_imports():
    files = sorted(CENSUS_RAW_DIR.glob("*/imports_*.csv"))
    d = pd.concat([pd.read_csv(f, dtype=str) for f in files],
                  ignore_index=True)
    if set(d["UNIT_QY1"]) != {"NO"}:
        sys.exit(f"Unexpected quantity units: {sorted(set(d['UNIT_QY1']))}")
    d = d[d["CTY_CODE"].str.fullmatch(r"[1-7]\d{3}")]
    d[list(COLUMNS)] = d[list(COLUMNS)].apply(pd.to_numeric)
    d["hs6"] = d["I_COMMODITY"].str[:6]
    panel = (d.groupby(["hs6", "CTY_CODE", "CTY_NAME", "time"],
                       as_index=False)[list(COLUMNS)].sum()
             .rename(columns=COLUMNS | {"CTY_CODE": "cty_code",
                                        "CTY_NAME": "cty_name"}))
    panel = panel[(panel["value"] > 0) | (panel["units"] > 0)]
    panel["month"] = pd.PeriodIndex(panel["time"], freq="M")
    panel = panel.drop(columns="time")

    products = pd.read_csv(PRODUCT_CODES_FILE, dtype={"hs6": str})
    panel = panel.merge(products[["hs6", "family", "size_class", "exposed",
                                  "main_sample"]],
                        on="hs6", how="left", validate="many_to_one")
    panel["month"] = panel["month"].astype(str)
    return panel.sort_values(["hs6", "cty_code", "month"]).reset_index(drop=True)


def build_datacenter():
    x = pd.read_excel(CONSTRUCTION_RAW_DIR / "privsatime.xlsx", header=None)
    header = [str(v).replace("\n", " ") for v in x.iloc[3]]
    col = next(i for i, h in enumerate(header) if "Data center" in h)
    dc = x.iloc[4:, [0, col]].copy()
    dc.columns = ["label", "dc_saar"]
    dc = dc.dropna(subset=["dc_saar"])
    # Labels look like "Oct-26p" (preliminary) or "Sep-26r" (revised).
    dc["month"] = pd.to_datetime(dc["label"].str[:6], format="%b-%y"
                                 ).dt.to_period("M").astype(str)
    dc["dc_saar"] = pd.to_numeric(dc["dc_saar"])
    return dc[["month", "dc_saar"]].sort_values("month").reset_index(drop=True)


def main():
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    panel = build_imports()
    panel.to_parquet(IMPORTS_PANEL_FILE, index=False)
    print(f"{IMPORTS_PANEL_FILE.name}: {len(panel):,} rows, "
          f"{panel['hs6'].nunique()} products, "
          f"{panel['cty_code'].nunique()} countries, "
          f"{panel['month'].min()} to {panel['month'].max()}")
    dc = build_datacenter()
    dc.to_parquet(DATACENTER_FILE, index=False)
    print(f"{DATACENTER_FILE.name}: {len(dc)} months, "
          f"{dc['month'].min()} to {dc['month'].max()}")


if __name__ == "__main__":
    main()
