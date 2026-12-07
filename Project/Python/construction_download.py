"""
Downloads the US Census Bureau's monthly value of private construction put
in place, which includes a "Data center" series from January 2014.

This script only downloads. The files are saved exactly as the Census
serves them; Data Processing/build_panel.py reads the data-center column.

The data-center series is not in the Census API (the API's construction
endpoint, timeseries/eits/vip, has only broad categories such as Office), so
the Excel tables of the construction spending release are used:
    https://www.census.gov/construction/c30/historical_data.html
    privsatime.xlsx   seasonally adjusted annual rate, millions of dollars
    privtime.xlsx     not seasonally adjusted, millions of dollars
The Census revises recent months with every monthly release, so the log
records when each file was downloaded.

Where the output goes (paths set in config.py):
    Data/Raw/Construction/privsatime.xlsx, privtime.xlsx
    Data/Raw/Construction/download_log.csv

Usage (from the Python folder):

    python construction_download.py
"""

import hashlib
import sys
from datetime import datetime, timezone

import pandas as pd
import requests

from config import CONSTRUCTION_RAW_DIR

BASE = "https://www.census.gov/construction/c30/xlsx/"
FILES = ["privsatime.xlsx", "privtime.xlsx"]


def main():
    CONSTRUCTION_RAW_DIR.mkdir(parents=True, exist_ok=True)
    log_path = CONSTRUCTION_RAW_DIR / "download_log.csv"
    for name in FILES:
        r = requests.get(BASE + name, timeout=120,
                         headers={"User-Agent": "Mozilla/5.0"})
        if r.status_code != 200 or not r.content.startswith(b"PK"):
            sys.exit(f"{name}: HTTP {r.status_code}, not an Excel file.")
        path = CONSTRUCTION_RAW_DIR / name
        path.write_bytes(r.content)
        entry = pd.DataFrame([{
            "file": name, "url": BASE + name, "bytes": len(r.content),
            "sha256": hashlib.sha256(r.content).hexdigest(),
            "downloaded_utc": datetime.now(timezone.utc)
                              .isoformat(timespec="seconds")}])
        entry.to_csv(log_path, mode="a", index=False,
                     header=not log_path.exists())
        print(f"{name}: {len(r.content) / 1e3:.0f} KB")


if __name__ == "__main__":
    main()
