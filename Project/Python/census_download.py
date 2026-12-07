"""
Downloads monthly US imports of the products studied, by HS10 product and
country of origin, from the US Census Bureau's International Trade API.

This script only downloads. The data are saved as the API serves them; all
cleaning is done by the Data Processing scripts.

Endpoint: https://api.census.gov/data/timeseries/intltrade/imports/hs
Documentation:
    https://www.census.gov/data/developers/data-sets/international-trade.html
    https://api.census.gov/data/timeseries/intltrade/imports/hs/variables.html

For each HS6 product in Data/Raw/Product_codes/product_codes.csv and each
year, one request returns every HS10 line within the HS6 code
(I_COMMODITY=<hs6>*), every origin country and every month of the year.
Asking by HS6 code catches HS10 codes that were split or renumbered over time.

What is downloaded, per HS10 product x country x month (all values in US
dollars, quantities in the units given by UNIT_QY1 and UNIT_QY2):
    GEN_VAL_MO   general imports, customs value (excludes freight and duty)
    GEN_CIF_MO   general imports, including freight and insurance
    CON_VAL_MO   imports for consumption, customs value
    DUT_VAL_MO   imports for consumption, dutiable part of the value
    CAL_DUT_MO   imports for consumption, duty collected
    GEN_QY1_MO, UNIT_QY1, GEN_QY2_MO, UNIT_QY2   quantities and their units
    VES_/AIR_/CNT_ VAL and WGT   value and shipping weight by vessel, air and
                 containerised vessel (no weight is reported for land
                 shipments)
For these products the only quantity reported is the number of units
(UNIT_QY1 = NO); Quantity 2 (KG) is listed for some transformer codes but is
always zero.

Where the output goes (paths set in config.py):
    Data/Raw/Census/<hs6>/imports_<hs6>_<year>.csv
        one file per HS6 product and year
    Data/Raw/Census/download_log.csv
        every file written: when, the number of rows, and its SHA-256
The Census revises previously released data once a year, with the April
release, so the log records which version of the data was used.

A rerun skips files already on disk, except those of the current year (still
incomplete), which are downloaded again. Use --overwrite to replace all files.

The API key is read from the environment variable CENSUS_API_KEY and is never
written to disk or printed. It is sent only to api.census.gov. Set it once in
~/.zshrc (or ~/.zshenv):

    export CENSUS_API_KEY=your_key

Usage (from the Python folder):

    python census_download.py --hs6 850423 --years 2024     # one test file
    python census_download.py --years 2023 2024             # all products
    python census_download.py                               # everything
"""

import argparse
import hashlib
import os
import sys
import time
from datetime import date, datetime, timezone
from urllib.parse import urlparse

import pandas as pd
import requests

from config import CENSUS_RAW_DIR, PRODUCT_CODES_FILE

URL = "https://api.census.gov/data/timeseries/intltrade/imports/hs"
API_HOST = "api.census.gov"
FIRST_YEAR = 2013                # Census API monthly data start in 2010
MAX_RETRIES = 5

VARIABLES = [
    "I_COMMODITY", "I_COMMODITY_LDESC", "CTY_CODE", "CTY_NAME",
    "GEN_VAL_MO", "GEN_CIF_MO", "CON_VAL_MO", "DUT_VAL_MO", "CAL_DUT_MO",
    "GEN_QY1_MO", "UNIT_QY1", "GEN_QY2_MO", "UNIT_QY2",
    "VES_VAL_MO", "VES_WGT_MO", "AIR_VAL_MO", "AIR_WGT_MO",
    "CNT_VAL_MO", "CNT_WGT_MO",
]


def api_key():
    key = os.environ.get("CENSUS_API_KEY", "").strip()
    if not key:
        sys.exit("CENSUS_API_KEY is not set. Add\n"
                 "    export CENSUS_API_KEY=your_key\n"
                 "to ~/.zshrc, open a new terminal, and run again.")
    return key


def check_url(url):
    """Only ever send the key to the Census API over HTTPS."""
    u = urlparse(url)
    if u.scheme != "https" or u.hostname != API_HOST:
        sys.exit(f"Refusing to request {url}: not https://{API_HOST}.")


def get(params, key):
    """GET with retries. Returns the JSON rows, or None if there is no data.

    Error messages never include the request URL, because it contains the key.
    """
    check_url(URL)
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            r = requests.get(URL, params={**params, "key": key}, timeout=120)
        except (requests.ConnectionError, requests.Timeout) as e:
            wait = 2 ** attempt * 5
            print(f"    network error ({type(e).__name__}), waiting {wait}s "
                  f"(attempt {attempt}/{MAX_RETRIES})")
            time.sleep(wait)
            continue
        if r.status_code == 204:                 # valid query, no records
            return None
        if r.status_code == 200:
            try:
                return r.json()
            except ValueError:
                # The API answers an invalid key with an HTML page.
                sys.exit("The API did not return data; the key may be "
                         "invalid. Response starts: "
                         + r.text[:200].replace(key, "<key>"))
        if r.status_code in (429, 500, 502, 503, 504):
            wait = 2 ** attempt * 5
            print(f"    HTTP {r.status_code}, waiting {wait}s "
                  f"(attempt {attempt}/{MAX_RETRIES})")
            time.sleep(wait)
            continue
        sys.exit(f"HTTP {r.status_code}: "
                 + r.text[:300].replace(key, "<key>"))
    sys.exit(f"Giving up after {MAX_RETRIES} attempts.")


def target_path(hs6, year):
    return CENSUS_RAW_DIR / hs6 / f"imports_{hs6}_{year}.csv"


def download(hs6, year, key):
    """All HS10 lines of one HS6 product, all countries, one year."""
    last_month = 12
    if year == date.today().year:
        last_month = date.today().month       # the API returns what exists
    params = {
        "get": ",".join(VARIABLES),
        "COMM_LVL": "HS10",
        "I_COMMODITY": f"{hs6}*",
        "time": f"from {year}-01 to {year}-{last_month:02d}",
    }
    rows = get(params, key)
    if rows is None:
        return None
    d = pd.DataFrame(rows[1:], columns=rows[0], dtype=str)
    # The API repeats predicate variables (I_COMMODITY) at the end; keep the
    # first copy of each column.
    return d.loc[:, ~d.columns.duplicated()]


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--hs6", nargs="+",
                   help="HS6 codes (default: all in product_codes.csv)")
    p.add_argument("--years", type=int, nargs="+",
                   default=list(range(FIRST_YEAR, date.today().year + 1)))
    p.add_argument("--overwrite", action="store_true",
                   help="download again files already on disk")
    args = p.parse_args()

    key = api_key()
    products = pd.read_csv(PRODUCT_CODES_FILE, dtype={"hs6": str})
    codes = args.hs6 or products["hs6"].tolist()
    unknown = sorted(set(codes) - set(products["hs6"]))
    if unknown:
        print(f"Note: {unknown} are not in {PRODUCT_CODES_FILE.name}.")

    CENSUS_RAW_DIR.mkdir(parents=True, exist_ok=True)
    log_path = CENSUS_RAW_DIR / "download_log.csv"
    this_year = date.today().year
    jobs = [(c, y) for c in codes for y in sorted(args.years)]
    written = skipped = empty = 0

    for i, (hs6, year) in enumerate(jobs, start=1):
        path = target_path(hs6, year)
        if path.exists() and not args.overwrite and year != this_year:
            skipped += 1
            continue
        d = download(hs6, year, key)
        if d is None or d.empty:
            print(f"[{i}/{len(jobs)}] {hs6} {year}: no records")
            empty += 1
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        text = d.to_csv(index=False)
        path.write_text(text)
        entry = pd.DataFrame([{
            "hs6": hs6, "year": year,
            "file": path.relative_to(CENSUS_RAW_DIR).as_posix(),
            "rows": len(d),
            "sha256": hashlib.sha256(text.encode()).hexdigest(),
            "downloaded_utc": datetime.now(timezone.utc)
                              .isoformat(timespec="seconds")}])
        entry.to_csv(log_path, mode="a", index=False,
                     header=not log_path.exists())
        written += 1
        print(f"[{i}/{len(jobs)}] {hs6} {year}: {len(d):,} rows, "
              f"{d['I_COMMODITY'].nunique()} HS10 codes, "
              f"{d['CTY_CODE'].nunique()} countries")
        time.sleep(0.2)                      # be gentle with the API

    print(f"\nWrote {written} files; skipped {skipped} already on disk; "
          f"{empty} requests had no records.")


if __name__ == "__main__":
    main()
