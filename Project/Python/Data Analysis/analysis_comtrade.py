"""
US-versus-rest-of-world test with UN Comtrade exports: did exporters ship
more of the large (data-center-exposed) equipment to the US than to other
destinations as US data-center spending grew?

Why. The Census regressions compare large and small size classes in US
imports. If grid investment rose worldwide, large equipment would gain in
every market, not only in the US. Here each exporter's sales to the US are
compared with its sales of the same product to the rest of the world (ROW),
so worldwide demand for large equipment, and each exporter's capacity, are
held fixed. This is the destination comparison used for "bystander"
countries in Fajgelbaum et al. (2024), applied to a demand shock.

Regression (c exporter, p product, d in {US, ROW}, t year 2014-2025,
f family):
    y_cpdt = b * exposed_p x US_d x lndc_t
             + a_cpd + g_cpt + h_cdt + k_fdt + u
  a_cpd  each exporter-product-destination's usual level
  g_cpt  exporter-product-year: the exporter's capacity and costs for that
         product, and worldwide demand for it
  h_cdt  exporter-destination-year: tariffs and exchange rates common to all
         products an exporter ships to the US (e.g. the China tariffs)
  k_fdt  family-destination-year: US demand for the family as a whole
b > 0: exporters shifted large equipment towards the US, relative to small
equipment, when US data-center spending was high. y is export value
(Poisson PPML), net weight (PPML), or the log unit value per kg (OLS).

Extensions:
  China   adds exposed x US x lndc x China: did China, facing high US
          tariffs, take a smaller part of the shift? (the bystander
          question)
  event   exposed x US x year dummies, base 2022

Inference: clustered by HS6 product (14 clusters); OLS also gets the wild
cluster bootstrap. Robustness clusters by exporter.

Input : Data/Processed/est_comtrade.parquet, comtrade_exports.parquet
        (Data Processing/build_comtrade.py), imports_hs6_month.parquet
Output: Tables/tab_07_us_vs_row.csv, tab_08_us_vs_row_robustness.csv,
        tab_09_us_vs_row_event_study.csv, tab_10_comtrade_census_check.csv,
        tab_11_us_share_by_exporter.csv
        Figures/fig_04_us_vs_row.pdf, fig_05_us_vs_row_event_study.pdf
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
from analysis_census import (BASE_YEAR, COMPARISON_COLOR, EXPOSED_COLOR,  # noqa: E402
                      rows, wild_p)
from config import (COMTRADE_FILE, EST_COMTRADE_FILE, FIGURES_DIR,  # noqa: E402
                    IMPORTS_PANEL_FILE, PRODUCT_CODES_FILE, TABLES_DIR)

warnings.filterwarnings("ignore")
FE = ["cpd", "cpt", "cdt", "fdt"]
# Four sets of fixed effects need more iterations than the default 1,000.
DEMEANER = pf.LsmrDemeaner(fixef_maxiter=100_000)
CHINA, MEXICO, CANADA = 156, 484, 124


def load():
    e = pd.read_parquet(EST_COMTRADE_FILE)
    e["cpd"] = e["exporter_code"].astype(str) + "_" + e["hs6"] + "_" + \
        e["us"].astype(str)
    e["cpt"] = e["exporter_code"].astype(str) + "_" + e["hs6"] + "_" + \
        e["year"].astype(str)
    e["cdt"] = e["exporter_code"].astype(str) + "_" + e["us"].astype(str) + \
        "_" + e["year"].astype(str)
    e["fdt"] = e["family"] + "_" + e["us"].astype(str) + "_" + \
        e["year"].astype(str)
    e["china"] = (e["exporter_code"] == CHINA).astype(int)
    e["x"] = e["exposed"] * e["us"] * e["lndc"]
    e["x_china"] = e["x"] * e["china"]
    e["x_post"] = e["exposed"] * e["us"] * (e["year"] >= 2023)
    e["hs6_id"] = e["hs6"].astype(int)
    e["exp_id"] = e["exporter_code"].astype(int)
    return e


def fit(d, y, xs, method, cluster="hs6_id", boot=True, label="", outcome=""):
    fml = f"{y} ~ {' + '.join(xs)} | {' + '.join(FE)}"
    if method == "PPML":
        m = pf.fepois(fml, data=d, vcov={"CRV1": cluster},
                      demeaner=DEMEANER)
        pb = None
    else:
        d = d[d["uv_sample"]]
        m = pf.feols(fml, data=d, vcov={"CRV1": cluster},
                      demeaner=DEMEANER)
        pb = (wild_p(d, y, xs, FE, cluster)
              if boot and "+" not in cluster else None)
    n_cl = d[cluster.split("+")[0]].nunique()
    return rows(m, label, outcome, method, cluster.replace("_id", ""), n_cl,
                pb)


def table_main(e):
    r = []
    r += fit(e, "value", ["x"], "PPML", label="(1)", outcome="export value")
    r += fit(e, "net_kg", ["x"], "PPML", label="(2)", outcome="net weight")
    r += fit(e, "lnuv", ["x"], "OLS", label="(3)",
             outcome="log unit value per kg")
    r += fit(e, "value", ["x", "x_china"], "PPML", label="(4)",
             outcome="export value")
    r += fit(e, "lnuv", ["x", "x_china"], "OLS", label="(5)",
             outcome="log unit value per kg")
    return pd.DataFrame(r)


def table_robustness(e):
    specs = {
        "baseline": (e, "x", "hs6_id"),
        "sample ends 2024 (2025 reports incomplete)": (e[e["year"] <= 2024],
                                                       "x", "hs6_id"),
        "shock = post-2023 dummy": (e, "x_post", "hs6_id"),
        "drop China": (e[e["exporter_code"] != CHINA], "x", "hs6_id"),
        "drop Mexico and Canada": (e[~e["exporter_code"].isin([MEXICO,
                                                              CANADA])],
                                   "x", "hs6_id"),
        "clusters: exporter": (e, "x", "exp_id"),
        "two-way clusters (product, exporter)": (e, "x", "hs6_id+exp_id"),
    }
    r = []
    for label, (d, x, cl) in specs.items():
        r += fit(d, "value", [x], "PPML", cluster=cl, label=label,
                 outcome="export value")
        r += fit(d, "lnuv", [x], "OLS", cluster=cl, boot=(cl == "hs6_id"),
                 label=label, outcome="log unit value per kg")
    return pd.DataFrame(r)


def event_study(e):
    years = sorted(e["year"].unique())
    dummies = []
    for y in years:
        if y == BASE_YEAR:
            continue
        e[f"ev{y}"] = ((e["year"] == y) & (e["exposed"] == 1)
                       & (e["us"] == 1)).astype(int)
        dummies.append(f"ev{y}")
    rhs = " + ".join(dummies)
    fes = " + ".join(FE)
    out = []
    for outcome, model in [
            ("log unit value per kg",
             pf.feols(f"lnuv ~ {rhs} | {fes}", data=e[e["uv_sample"]],
                      vcov={"CRV1": "hs6_id"}, demeaner=DEMEANER)),
            ("export value", pf.fepois(f"value ~ {rhs} | {fes}", data=e,
                                       vcov={"CRV1": "hs6_id"}, demeaner=DEMEANER))]:
        t = model.tidy()
        for y in years:
            if y == BASE_YEAR:
                out.append({"outcome": outcome, "year": y, "estimate": 0.0,
                            "std_error": 0.0, "ci_low": 0.0, "ci_high": 0.0})
                continue
            r = t.loc[f"ev{y}"]
            out.append({"outcome": outcome, "year": y,
                        "estimate": r["Estimate"],
                        "std_error": r["Std. Error"],
                        "ci_low": r["2.5%"], "ci_high": r["97.5%"]})
    return pd.DataFrame(out)


def census_check():
    """Comtrade exports to the US (as reported by all exporters) against
    Census US imports (as reported by US customs), main sample, by year."""
    main = pd.read_csv(PRODUCT_CODES_FILE, dtype={"hs6": str})
    main = main[main["main_sample"] == 1]
    x = pd.read_parquet(COMTRADE_FILE)
    x = x[(x["dest_code"] == 842) & x["hs6"].isin(main["hs6"])]
    x = x.merge(main[["hs6", "exposed"]], on="hs6")
    ct = x.groupby(["year", "exposed"])["value"].sum() / 1e9
    c = pd.read_parquet(IMPORTS_PANEL_FILE)
    c = c[c["main_sample"] == 1]
    c["year"] = c["month"].str[:4].astype(int)
    cs = c.groupby(["year", "exposed"])["value"].sum() / 1e9
    t = pd.DataFrame({"comtrade_exports_to_us_busd": ct,
                      "census_us_imports_busd": cs}).dropna().reset_index()
    t["ratio"] = t["comtrade_exports_to_us_busd"] / t["census_us_imports_busd"]
    return t


def us_share_by_exporter(e):
    """Share of each large exporter's exposed-product exports going to the
    US, 2015-2019 vs 2023-2025."""
    s = e[e["exposed"] == 1]
    out = []
    for period, yrs in {"2015-2019": range(2015, 2020),
                        "2023-2025": range(2023, 2026)}.items():
        g = (s[s["year"].isin(yrs)].groupby(["exporter", "us"])["value"]
             .sum().unstack(fill_value=0))
        g["total_busd_per_year"] = g.sum(axis=1) / len(yrs) / 1e9
        g["us_share_pct"] = 100 * g[1] / (g[0] + g[1])
        g["period"] = period
        out.append(g[["period", "total_busd_per_year", "us_share_pct"]])
    t = pd.concat(out).reset_index()
    t = t.pivot(index="exporter", columns="period",
                values=["total_busd_per_year", "us_share_pct"])
    t.columns = [f"{a}_{b}" for a, b in t.columns]
    t = t.sort_values("total_busd_per_year_2023-2025", ascending=False)
    return t.head(15).reset_index()


def fig_us_vs_row(e):
    g = e.groupby(["year", "exposed", "us"])["value"].sum().unstack([1, 2])
    g = 100 * g / g.loc[2015]
    fig, ax = plt.subplots(1, 2, figsize=(10, 3.8), sharey=True)
    for a, us, title in [(ax[0], 1, "A. Exports to the US"),
                         (ax[1], 0, "B. Exports to the rest of the world")]:
        a.plot(g.index, g[(1, us)], color=EXPOSED_COLOR, marker="o", ms=3,
               label="Exposed (large size classes)")
        a.plot(g.index, g[(0, us)], color=COMPARISON_COLOR, marker="o", ms=3,
               label="Comparison (small size classes)")
        a.set_title(title, loc="left", fontsize=10)
        a.spines[["top", "right"]].set_visible(False)
    ax[0].set_ylabel("Export value, 2015 = 100")
    ax[0].legend(frameon=False, fontsize=8)
    fig.tight_layout()
    return fig


def fig_event_study(es):
    fig, ax = plt.subplots(1, 2, figsize=(10, 3.8))
    for a, (outcome, title) in zip(ax, [
            ("log unit value per kg", "A. Log unit value per kg (OLS)"),
            ("export value", "B. Export value (PPML)")]):
        d = es[es["outcome"] == outcome]
        a.axhline(0, color="black", lw=0.6)
        a.axvline(BASE_YEAR + 0.5, color=COMPARISON_COLOR, ls="--", lw=0.8)
        a.errorbar(d["year"], d["estimate"],
                   yerr=[d["estimate"] - d["ci_low"],
                         d["ci_high"] - d["estimate"]],
                   fmt="o", color=EXPOSED_COLOR, ecolor=EXPOSED_COLOR,
                   capsize=3, ms=4)
        a.set_title(title, loc="left", fontsize=10)
        a.set_xlabel("Year")
        a.set_ylabel(f"Exposed x US, relative to {BASE_YEAR}")
        a.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    return fig


def main():
    e = load()
    es = event_study(e)
    tables = {"tab_07_us_vs_row": table_main(e),
              "tab_08_us_vs_row_robustness": table_robustness(e),
              "tab_09_us_vs_row_event_study": es,
              "tab_10_comtrade_census_check": census_check(),
              "tab_11_us_share_by_exporter": us_share_by_exporter(e)}
    for name, t in tables.items():
        t.to_csv(TABLES_DIR / f"{name}.csv", index=False, float_format="%.6g")
    for name, fig in {"fig_04_us_vs_row": fig_us_vs_row(e),
                      "fig_05_us_vs_row_event_study": fig_event_study(es)
                      }.items():
        fig.savefig(FIGURES_DIR / f"{name}.pdf")
        plt.close(fig)

    pd.set_option("display.width", 220, "display.max_columns", 20)
    cols = ["spec", "outcome", "method", "regressor", "estimate", "std_error",
            "p_cluster", "p_wild_bootstrap", "n_obs", "cluster", "n_clusters"]
    for name in ["tab_07_us_vs_row", "tab_08_us_vs_row_robustness"]:
        print(f"\n{name}")
        print(tables[name][cols].round(4).to_string(index=False))
    for name in ["tab_10_comtrade_census_check", "tab_11_us_share_by_exporter"]:
        print(f"\n{name}")
        print(tables[name].round(2).to_string(index=False))
    print("\ntab_09_us_vs_row_event_study")
    print(es.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
