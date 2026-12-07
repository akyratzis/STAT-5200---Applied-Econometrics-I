"""
Builds the two estimation files used by Data Analysis/analysis.py, from the
products in the main sample (main_sample = 1 in product_codes.csv: 14 HS6
products in five families, each with exposed and comparison size classes).

1. Data/Processed/est_quarterly.parquet  (demand-shock regressions)
   One row per HS6 product x origin country x quarter, 2015Q1-2026Q3, for
   every product-country pair that traded at least once. Quarters without
   trade are filled with zeros, so Poisson (PPML) regressions see the
   extensive margin. Columns:
       value, units       general imports, US$ and number of units
       lnuv               log unit value, log(value / units); missing when
                          value or units is zero
       uv_sample          True if lnuv is within the 1st-99th percentile of
                          its product (outliers from odd shipments dropped)
       dc                 data-center construction spending: quarterly mean
                          of the 12-month moving average of the monthly
                          seasonally adjusted annual rate, US$ million
       lndc               log(dc)
       exposed, family, year, quarter

2. Data/Processed/est_monthly_tariff.parquet  (tariff regressions)
   One row per HS6 product x origin country x month with trade,
   January 2023 - September 2026. Columns as above plus
       con_value, duty    imports for consumption and the duty collected
       tau                collected tariff rate, duty / con_value
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config import (DATACENTER_FILE, IMPORTS_PANEL_FILE, MONTHLY_TARIFF_FILE,
                    QUARTERLY_FILE)

TARIFF_START = "2023-01"
TRIM = (0.01, 0.99)


def datacenter_quarterly():
    dc = pd.read_parquet(DATACENTER_FILE)
    dc["dc12"] = dc["dc_saar"].rolling(12).mean()
    dc["quarter"] = (pd.PeriodIndex(dc["month"], freq="M").asfreq("Q")
                     .astype(str))
    q = dc.groupby("quarter", as_index=False)["dc12"].mean()
    return q.rename(columns={"dc12": "dc"}).dropna()


def add_uv(d):
    """Log unit value and the trimming flag, within product."""
    ok = (d["value"] > 0) & (d["units"] > 0)
    d["lnuv"] = np.where(ok, np.log(d["value"].where(ok) / d["units"].where(ok)),
                         np.nan)
    lo = d.groupby("hs6")["lnuv"].transform(lambda s: s.quantile(TRIM[0]))
    hi = d.groupby("hs6")["lnuv"].transform(lambda s: s.quantile(TRIM[1]))
    d["uv_sample"] = d["lnuv"].between(lo, hi)
    return d


def build_quarterly(panel):
    panel = panel.assign(quarter=pd.PeriodIndex(panel["month"], freq="M")
                         .asfreq("Q").astype(str))
    q = (panel.groupby(["hs6", "cty_code", "quarter"], as_index=False)
         [["value", "units"]].sum())
    # Balanced pair x quarter grid: zeros where a pair did not trade.
    quarters = sorted(q["quarter"].unique())
    pairs = q[["hs6", "cty_code"]].drop_duplicates()
    grid = pairs.merge(pd.DataFrame({"quarter": quarters}), how="cross")
    q = grid.merge(q, on=["hs6", "cty_code", "quarter"], how="left")
    q[["value", "units"]] = q[["value", "units"]].fillna(0)

    info = panel[["hs6", "family", "exposed"]].drop_duplicates()
    names = panel[["cty_code", "cty_name"]].drop_duplicates("cty_code")
    q = q.merge(info, on="hs6").merge(names, on="cty_code")
    q = q.merge(datacenter_quarterly(), on="quarter", how="left")
    q["lndc"] = np.log(q["dc"])
    q["year"] = q["quarter"].str[:4].astype(int)
    return add_uv(q)


def build_monthly_tariff(panel):
    t = panel[panel["month"] >= TARIFF_START].copy()
    t["tau"] = np.where(t["con_value"] > 0,
                        t["duty"] / t["con_value"].where(t["con_value"] > 0),
                        np.nan)
    t["year"] = t["month"].str[:4].astype(int)
    return add_uv(t)


def main():
    panel = pd.read_parquet(IMPORTS_PANEL_FILE)
    panel = panel[panel["main_sample"] == 1]

    q = build_quarterly(panel)
    q.to_parquet(QUARTERLY_FILE, index=False)
    print(f"{QUARTERLY_FILE.name}: {len(q):,} rows "
          f"({q['hs6'].nunique()} products, {q['cty_code'].nunique()} "
          f"countries, {q['quarter'].min()}-{q['quarter'].max()}); "
          f"{q['uv_sample'].sum():,} with a unit value")

    t = build_monthly_tariff(panel)
    t.to_parquet(MONTHLY_TARIFF_FILE, index=False)
    print(f"{MONTHLY_TARIFF_FILE.name}: {len(t):,} rows "
          f"({t['month'].min()} to {t['month'].max()})")


if __name__ == "__main__":
    main()
