"""
Where did the extra US imports of power equipment come from? Sourcing
analysis with the Census import data.

Countries are grouped into six supplier regions:
    China
    Mexico and Canada               (USMCA neighbours)
    Korea, Japan and Taiwan
    South and Southeast Asia        (the "China plus one" suppliers)
    Europe                          (including Turkey)
    Rest of world                   (including Brazil)

1. Shares. Each region's share of US imports, exposed vs comparison
   products, in 2015-2019, 2020-2022, 2023-2025 and 2026 (January-
   September), with the tariff collected in 2025.

2. Concentration. The Herfindahl-Hirschman index of origin countries for
   each product and year (sum of squared import shares, 0-10,000), and the
   number of origin countries. Regression, 2015-2025:
       HHI_pt = b * exposed_p x lndc_t + a_p + e_ft + u
   b < 0: the data-center boom spread US purchases over more suppliers.
   Also with exposed x 1[year >= 2023] in place of exposed x lndc, because
   lndc also rises steadily before 2023, when concentration trends differ.

3. Who supplied the boom. The quarterly demand regression of
   analysis_census.py with the shock interacted with each region:
       y_pct = sum_r b_r * exposed_p x lndc_t x 1[c in r]
               + a_pc + d_ct + e_ft + u
   b_r is the response of imports from region r. The bystander question
   is whether b_China is smaller than for the other regions: China paid
   tariffs of 25-50% throughout, other suppliers far less.

Inference as in analysis_census.py: clustered by HS6 product (14 clusters); OLS
also gets the wild cluster bootstrap.

Input : Data/Processed/est_quarterly.parquet, imports_hs6_month.parquet
Output: Tables/tab_12_sourcing_shares.csv
        Tables/tab_13_concentration.csv
        Tables/tab_14_sourcing_regressions.csv
        Figures/fig_06_sourcing_shares.pdf
"""

import sys
import warnings
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
import pyfixest as pf

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from analysis_census import load, rows, wild_p  # noqa: E402
from config import FIGURES_DIR, IMPORTS_PANEL_FILE, TABLES_DIR  # noqa: E402

warnings.filterwarnings("ignore")

REGIONS = ["China", "Mexico and Canada", "Korea, Japan and Taiwan",
           "South and Southeast Asia", "Europe", "Rest of world"]
REGION_COLORS = ["#c0392b", "#1a476f", "#5b8db8", "#e39c37", "#6a9a58",
                 "#b0b0b0"]
PERIODS = {"2015-2019": range(2015, 2020), "2020-2022": range(2020, 2023),
           "2023-2025": range(2023, 2026), "2026 (Jan-Sep)": [2026]}
# Census country codes.
SOUTH_SE_ASIA = {"5330", "5520", "5570", "5490", "5590", "5600", "5650",
                 "5380", "5350"}   # India, Vietnam, Malaysia, Thailand,
#                                    Singapore, Indonesia, Philippines,
#                                    Bangladesh, Pakistan


def region(code):
    if code == "5700":
        return "China"
    if code in {"2010", "1220"}:
        return "Mexico and Canada"
    if code in {"5800", "5880", "5830"}:
        return "Korea, Japan and Taiwan"
    if code in SOUTH_SE_ASIA:
        return "South and Southeast Asia"
    if code.startswith("4"):
        return "Europe"
    return "Rest of world"


def monthly():
    p = pd.read_parquet(IMPORTS_PANEL_FILE)
    p = p[p["main_sample"] == 1].copy()
    p["year"] = p["month"].str[:4].astype(int)
    p["region"] = p["cty_code"].map(region)
    return p


def table_shares(p):
    out = []
    for exp, g in p.groupby("exposed"):
        for period, yrs in PERIODS.items():
            s = g[g["year"].isin(yrs)]
            v = s.groupby("region")["value"].sum()
            for r in REGIONS:
                out.append({"group": "exposed" if exp else "comparison",
                            "period": period, "region": r,
                            "share_pct": 100 * v.get(r, 0) / v.sum()})
        s = g[g["year"] == 2025].groupby("region")[["duty", "con_value"]].sum()
        for r in REGIONS:
            out.append({"group": "exposed" if exp else "comparison",
                        "period": "tariff collected 2025 (%)", "region": r,
                        "share_pct": 100 * s.loc[r, "duty"]
                        / s.loc[r, "con_value"]})
    t = pd.DataFrame(out).pivot_table(index=["group", "region"],
                                      columns="period", values="share_pct",
                                      sort=False)
    return t[list(PERIODS) + ["tariff collected 2025 (%)"]].reset_index()


def concentration(p):
    a = (p[p["year"] <= 2025].groupby(["hs6", "family", "exposed", "year",
                                       "cty_code"])["value"].sum()
         .reset_index())
    a["share"] = a["value"] / a.groupby(["hs6", "year"])["value"].transform(
        "sum")
    h = (a.groupby(["hs6", "family", "exposed", "year"])
         .agg(hhi=("share", lambda s: 10_000 * (s ** 2).sum()),
              n_origins=("value", lambda v: (v > 0).sum()))
         .reset_index())
    dc = (pd.read_parquet(IMPORTS_PANEL_FILE.parent
                          / "datacenter_spending.parquet"))
    dc["year"] = dc["month"].str[:4].astype(int)
    h = h.merge(dc.groupby("year")["dc_saar"].mean().rename("dc"),
                on="year")
    h["exp_lndc"] = h["exposed"] * np.log(h["dc"])
    h["exp_post"] = h["exposed"] * (h["year"] >= 2023)
    h["ft"] = h["family"] + "_" + h["year"].astype(str)
    h["hs6_id"] = h["hs6"].astype(int)
    return h


def table_concentration(h):
    desc = (h.groupby(["exposed", "year"])[["hhi", "n_origins"]].mean()
            .reset_index())
    desc["group"] = np.where(desc["exposed"] == 1, "exposed", "comparison")
    desc = desc.drop(columns="exposed").assign(row="mean by year")
    r = []
    for x in ["exp_lndc", "exp_post"]:
        for y in ["hhi", "n_origins"]:
            m = pf.feols(f"{y} ~ {x} | hs6 + ft", data=h,
                         vcov={"CRV1": "hs6_id"})
            pb = wild_p(h, y, [x], ["hs6", "ft"], "hs6_id")
            r += rows(m, "product + family x year FE", y, "OLS", "hs6", 14,
                      pb)
    reg = pd.DataFrame(r).assign(row="regression")
    return pd.concat([desc, reg], ignore_index=True)


def table_regressions(q):
    q["region"] = q["cty_code"].map(region)
    xs = []
    for i, r in enumerate(REGIONS):
        q[f"x{i}"] = q["exp_lndc"] * (q["region"] == r)
        xs.append(f"x{i}")
    names = dict(zip(xs, REGIONS))
    fml = " + ".join(xs)
    out = []
    for outcome, y, model in [
            ("import value", "value",
             pf.fepois(f"value ~ {fml} | pc + ct + ft", data=q,
                       vcov={"CRV1": "hs6_id"})),
            ("units", "units",
             pf.fepois(f"units ~ {fml} | pc + ct + ft", data=q,
                       vcov={"CRV1": "hs6_id"}))]:
        out += rows(model, "by region", outcome, "PPML", "hs6", 14)
    u = q[q["uv_sample"]]
    m = pf.feols(f"lnuv ~ {fml} | pc + ct + ft", data=u,
                 vcov={"CRV1": "hs6_id"})
    pb = wild_p(u, "lnuv", xs, ["pc", "ct", "ft"], "hs6_id")
    out += rows(m, "by region", "log unit value", "OLS", "hs6", 14, pb)
    t = pd.DataFrame(out)
    t["region"] = t["regressor"].map(names)

    # Test: is China's response equal to the average of the other regions?
    m = pf.fepois(f"value ~ {fml} | pc + ct + ft", data=q,
                  vcov={"CRV1": "hs6_id"})
    b, V = m.coef().to_numpy(), m._vcov
    w = np.array([1.0] + [-1 / (len(REGIONS) - 1)] * (len(REGIONS) - 1))
    diff, se = w @ b, np.sqrt(w @ V @ w)
    from scipy import stats
    p = 2 * stats.t.sf(abs(diff / se), df=13)
    t = pd.concat([t, pd.DataFrame([{
        "spec": "China minus average of other regions",
        "outcome": "import value", "method": "PPML", "regressor": "contrast",
        "region": "China vs others", "estimate": diff, "std_error": se,
        "p_cluster": p, "n_obs": m._N, "cluster": "hs6",
        "n_clusters": 14}])], ignore_index=True)
    return t


def fig_shares(p):
    fig, ax = plt.subplots(1, 2, figsize=(10, 3.8), sharey=True)
    for a, exp, title in [(ax[0], 1, "A. Exposed (large size classes)"),
                          (ax[1], 0, "B. Comparison (small size classes)")]:
        g = (p[p["exposed"] == exp].groupby(["year", "region"])["value"]
             .sum().unstack(fill_value=0)[REGIONS])
        g = 100 * g.div(g.sum(axis=1), axis=0)
        a.stackplot(g.index, g.T.to_numpy(), labels=REGIONS,
                    colors=REGION_COLORS, alpha=0.9)
        a.set_xlim(g.index.min(), g.index.max())
        a.set_ylim(0, 100)
        a.set_title(title, loc="left", fontsize=10)
        a.set_xlabel("Year (2026: January-September)")
        a.spines[["top", "right"]].set_visible(False)
    ax[0].set_ylabel("Share of US import value (%)")
    ax[1].legend(frameon=False, fontsize=7, loc="center left",
                 bbox_to_anchor=(1.0, 0.5), reverse=True)
    fig.tight_layout()
    return fig


def main():
    p = monthly()
    q, _ = load()
    h = concentration(p)
    tables = {"tab_12_sourcing_shares": table_shares(p),
              "tab_13_concentration": table_concentration(h),
              "tab_14_sourcing_regressions": table_regressions(q)}
    for name, t in tables.items():
        t.to_csv(TABLES_DIR / f"{name}.csv", index=False, float_format="%.6g")
    fig = fig_shares(p)
    fig.savefig(FIGURES_DIR / "fig_06_sourcing_shares.pdf",
                bbox_inches="tight")
    plt.close(fig)

    pd.set_option("display.width", 220, "display.max_columns", 20)
    print("\ntab_10_sourcing_shares")
    print(tables["tab_12_sourcing_shares"].round(1).to_string(index=False))
    print("\ntab_11_concentration")
    print(tables["tab_13_concentration"].round(3).to_string(index=False))
    cols = ["outcome", "method", "region", "estimate", "std_error",
            "p_cluster", "p_wild_bootstrap", "n_obs"]
    print("\ntab_12_sourcing_regressions")
    print(tables["tab_14_sourcing_regressions"][cols].round(4)
          .to_string(index=False))


if __name__ == "__main__":
    main()
