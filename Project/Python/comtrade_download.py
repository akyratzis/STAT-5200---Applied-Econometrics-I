"""
Downloads annual UN Comtrade exports of the studied products, from every
reporting country to every partner, 2014-2025.

These data are used for the US-versus-rest-of-world test: did exporters ship
more of the large (data-center-exposed) equipment to the US than to other
destinations, as US data-center spending grew? The Census data cover only US
imports, so they cannot answer that.

One request per year to the UN Comtrade data API (the key from the Penn
subscription; the free tier also works for requests this small):

    GET https://comtradeapi.un.org/data/v1/get/C/A/HS
        cmdCode=<the HS6 codes in Data/Raw/Product_codes/product_codes.csv>
        flowCode=X        exports, as reported by the exporting country
        period=<year>
        partner2Code=0    no second-partner breakdown
        customsCode=C00   all customs procedures
        motCode=0         all modes of transport
    reporterCode and partnerCode are left out, which returns all of them.

"HS" returns each country's data in the HS edition it reported in (HS 2012,
2017 or 2022). The studied codes are identical in these editions.

Where the output goes:
    Data/Raw/Comtrade/comtrade_exports_<year>.csv.gz
        the response, saved as served (all columns, including the World and
        regional aggregates, which Data Processing/build_comtrade.py drops)
    Data/Raw/Comtrade/download_log.csv
        year, rows, SHA-256 and time of each download (Comtrade revises
        data, so the date identifies the version used)

The data files are not committed (UN Comtrade terms restrict
redistribution); the log is.

The key is read from the environment variable COMTRADE_API_KEY and is never
printed or saved. It is sent only to comtradeapi.un.org.

Usage (from the Python folder):

    python comtrade_download.py                 # 2014-2025, skips existing
    python comtrade_download.py --years 2024    # one year
    python comtrade_download.py --overwrite     # download again
"""

import argparse
import hashlib
import io
import os
import sys
import time
from datetime import datetime, timezone

import pandas as pd
import requests

from config import COMTRADE_RAW_DIR, PRODUCT_CODES_FILE

URL = "https://comtradeapi.un.org/data/v1/get/C/A/HS"
YEARS = list(range(2014, 2026))
MAX_RETRIES = 5


def api_key():
    key = os.environ.get("COMTRADE_API_KEY", "").strip()
    if not key:
        sys.exit("COMTRADE_API_KEY is not set. Add\n"
                 "    export COMTRADE_API_KEY=your_key\n"
                 "to ~/.zshenv, open a new terminal, and run again.")
    return key


def fetch(session, year, codes):
    params = {"cmdCode": ",".join(codes), "flowCode": "X",
              "period": str(year), "partner2Code": "0",
              "customsCode": "C00", "motCode": "0",
              "includeDesc": "true", "maxRecords": "250000"}
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            r = session.get(URL, params=params, timeout=180)
        except (requests.ConnectionError, requests.Timeout) as e:
            wait = 2 ** attempt * 5
            print(f"    network error ({type(e).__name__}), waiting {wait}s")
            time.sleep(wait)
            continue
        if r.status_code == 200:
            body = r.json()
            if body.get("error"):
                sys.exit(f"{year}: API error: {body['error']}")
            return pd.DataFrame(body.get("data", []))
        if r.status_code == 401:
            sys.exit("401: the subscription key was rejected.")
        if r.status_code in (429, 500, 502, 503, 504):
            wait = 2 ** attempt * 5
            print(f"    {r.status_code}, waiting {wait}s "
                  f"(attempt {attempt}/{MAX_RETRIES})")
            time.sleep(wait)
            continue
        r.raise_for_status()
    sys.exit(f"Giving up on {year} after {MAX_RETRIES} attempts.")


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--years", type=int, nargs="+", default=YEARS)
    p.add_argument("--overwrite", action="store_true")
    args = p.parse_args()

    codes = (pd.read_csv(PRODUCT_CODES_FILE, dtype={"hs6": str})["hs6"]
             .tolist())
    session = requests.Session()
    session.headers["Ocp-Apim-Subscription-Key"] = api_key()
    COMTRADE_RAW_DIR.mkdir(parents=True, exist_ok=True)
    log_path = COMTRADE_RAW_DIR / "download_log.csv"

    for year in args.years:
        path = COMTRADE_RAW_DIR / f"comtrade_exports_{year}.csv.gz"
        if path.exists() and not args.overwrite:
            print(f"{year}: already on disk, skipped")
            continue
        df = fetch(session, year, codes)
        if len(df) >= 250000:
            sys.exit(f"{year}: hit the 250,000-row limit; split the request.")
        buf = io.BytesIO()
        df.to_csv(buf, index=False, compression={"method": "gzip",
                                                 "mtime": 0})
        path.write_bytes(buf.getvalue())
        entry = pd.DataFrame([{
            "year": year, "file": path.name, "rows": len(df),
            "reporters": df["reporterCode"].nunique() if len(df) else 0,
            "sha256": hashlib.sha256(buf.getvalue()).hexdigest(),
            "downloaded_utc": datetime.now(timezone.utc)
                              .isoformat(timespec="seconds")}])
        entry.to_csv(log_path, mode="a", index=False,
                     header=not log_path.exists())
        print(f"{year}: {len(df):,} rows, "
              f"{entry.reporters.iloc[0]} reporting countries")
        time.sleep(1)                      # stay inside rate limits


if __name__ == "__main__":
    main()
