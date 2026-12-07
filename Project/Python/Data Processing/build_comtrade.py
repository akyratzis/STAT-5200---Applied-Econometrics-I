"""
Builds the Comtrade datasets for the US-versus-rest-of-world test.

1. Data/Processed/comtrade_exports.parquet
   Exports by exporter x destination x HS6 product x year, 2014-2025, all
   studied products, as reported by the exporting country. Dropped:
     - destinations that are not countries (World, "Areas, nes", bunkers,
       free zones, special categories, regional "nes" groups). Taiwan,
       which Comtrade calls "Other Asia, nes" (code 490), is kept.
     - the US as exporter, and exports to the exporter itself.
   Columns: exporter_code, exporter_iso, exporter, dest_code, dest_iso,
   dest, hs6, year, value (US$, FOB), net_kg (net weight, kg; 0 or missing
   when not reported).

2. Data/Processed/est_comtrade.parquet
   The estimation file: main-sample products (main_sample = 1), exporters
   that report in all twelve years (so a missing report is never mistaken
   for zero trade), destinations grouped into the US and the rest of the
   world (ROW). One row per exporter x product x destination group x year
   for every exporter-product-group that traded at least once; years
   without trade are zeros. Columns:
       value       exports, US$
       value_kg    exports with a reported net weight, US$
       net_kg      net weight of those exports, kg
       lnuv        log(value_kg / net_kg), US$ per kg; missing if either 0
       uv_sample   True if lnuv is within the 1st-99th percentile of its
                   product
       us          1 if the destination is the US
       dc, lndc    US data-center construction spending, annual mean of
                   the monthly seasonally adjusted annual rate (US$ million),
                   and its log
       exposed, family
"""

import glob
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config import (COMTRADE_FILE, COMTRADE_RAW_DIR, DATACENTER_FILE,  # noqa: E402
                    EST_COMTRADE_FILE, PRODUCT_CODES_FILE)

US = 842
# Partner codes that are not countries. Taiwan (490, "Other Asia, nes") is
# a country and is kept.
NOT_COUNTRIES = {0, 473, 527, 568, 577, 636, 637, 837, 838, 839, 899}
TRIM = (0.01, 0.99)


def load_raw():
    files = sorted(glob.glob(str(COMTRADE_RAW_DIR / "comtrade_exports_*.csv.gz")))
    if not files:
        sys.exit("No Comtrade files: run Python/comtrade_download.py first.")
    d = pd.concat([pd.read_csv(f, dtype={"cmdCode": str}) for f in files],
                  ignore_index=True)
    assert (d["flowCode"] == "X").all() and (d["partner2Code"] == 0).all()
    assert (d["customsCode"] == "C00").all() and (d["motCode"] == 0).all()
    keys = ["refYear", "reporterCode", "partnerCode", "cmdCode"]
    assert not d.duplicated(keys).any(), "duplicate rows"
    return d


def clean(d):
    d = d[~d["partnerCode"].isin(NOT_COUNTRIES)
          & (d["reporterCode"] != US)
          & (d["reporterCode"] != d["partnerCode"])]
    out = d.rename(columns={
        "reporterCode": "exporter_code", "reporterISO": "exporter_iso",
        "reporterDesc": "exporter", "partnerCode": "dest_code",
        "partnerISO": "dest_iso", "partnerDesc": "dest", "cmdCode": "hs6",
        "refYear": "year", "primaryValue": "value", "netWgt": "net_kg"})
    cols = ["exporter_code", "exporter_iso", "exporter", "dest_code",
            "dest_iso", "dest", "hs6", "year", "value", "net_kg"]
    return out[cols].reset_index(drop=True)


def datacenter_annual():
    dc = pd.read_parquet(DATACENTER_FILE)
    dc["year"] = dc["month"].str[:4].astype(int)
    a = dc.groupby("year").agg(dc=("dc_saar", "mean"), n=("dc_saar", "size"))
    return a[a["n"] == 12]["dc"].reset_index()


def build_estimation(x):
    products = pd.read_csv(PRODUCT_CODES_FILE, dtype={"hs6": str})
    main = products[products["main_sample"] == 1]
    x = x[x["hs6"].isin(main["hs6"])].copy()

    n_years = x["year"].nunique()
    years_reported = x.groupby("exporter_code")["year"].nunique()
    balanced = years_reported[years_reported == n_years].index
    x = x[x["exporter_code"].isin(balanced)]

    x["us"] = (x["dest_code"] == US).astype(int)
    has_kg = x["net_kg"].fillna(0) > 0
    x["value_kg"] = x["value"].where(has_kg, 0)
    x["net_kg"] = x["net_kg"].where(has_kg, 0)
    keys = ["exporter_code", "hs6", "us"]
    g = (x.groupby(keys + ["year"], as_index=False)
         [["value", "value_kg", "net_kg"]].sum())

    # Zeros for the years in which an exporter-product-group did not trade.
    cells = g.loc[g["value"] > 0, keys].drop_duplicates()
    grid = cells.merge(pd.DataFrame({"year": sorted(x["year"].unique())}),
                       how="cross")
    g = grid.merge(g, on=keys + ["year"], how="left")
    g[["value", "value_kg", "net_kg"]] = g[["value", "value_kg",
                                            "net_kg"]].fillna(0)

    names = x[["exporter_code", "exporter_iso", "exporter"]].drop_duplicates(
        "exporter_code")
    g = (g.merge(names, on="exporter_code")
         .merge(main[["hs6", "family", "exposed"]], on="hs6")
         .merge(datacenter_annual(), on="year", how="left"))
    g["lndc"] = np.log(g["dc"])

    ok = (g["value_kg"] > 0) & (g["net_kg"] > 0)
    g["lnuv"] = np.log(g["value_kg"].where(ok) / g["net_kg"].where(ok))
    lo = g.groupby("hs6")["lnuv"].transform(lambda s: s.quantile(TRIM[0]))
    hi = g.groupby("hs6")["lnuv"].transform(lambda s: s.quantile(TRIM[1]))
    g["uv_sample"] = g["lnuv"].between(lo, hi)
    return g, len(balanced), years_reported.size


def main():
    x = clean(load_raw())
    x.to_parquet(COMTRADE_FILE, index=False)
    print(f"{COMTRADE_FILE.name}: {len(x):,} rows, "
          f"{x['exporter_code'].nunique()} exporters, "
          f"{x['dest_code'].nunique()} destinations, "
          f"{x['year'].min()}-{x['year'].max()}")

    e, n_bal, n_all = build_estimation(x)
    e.to_parquet(EST_COMTRADE_FILE, index=False)
    share = (x[x["exporter_code"].isin(e["exporter_code"].unique())
               & x["hs6"].isin(e["hs6"].unique())]["value"].sum()
             / x[x["hs6"].isin(e["hs6"].unique())]["value"].sum())
    print(f"{EST_COMTRADE_FILE.name}: {len(e):,} rows; {n_bal} of {n_all} "
          f"exporters report in every year ({100 * share:.1f}% of export "
          f"value); {e['uv_sample'].sum():,} with a unit value")


if __name__ == "__main__":
    main()
