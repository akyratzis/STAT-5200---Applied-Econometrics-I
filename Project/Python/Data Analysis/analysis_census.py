"""
Figures and tables of the report: how did US imports of large grid power
equipment move relative to small equipment as data-center construction
grew, and how did imports vary with the 2025 tariffs? (Descriptive
associations, not causal effects.)

Design. Within each of five product families, the large size classes bought
by data centers and utilities ("exposed") are compared with the small size
classes of the same product ("comparison"), which can share market
conditions such as input costs and exchange rates. Two shocks:
  demand  log US data-center construction spending (lndc), 2015Q1-2026Q3
  tariff  the tariff collected on each product and origin, ln(1 + tau),
          monthly 2023-2026, which rose sharply in 2025

Regressions (p product, c origin country, t quarter or month, f family):
  demand   y_pct = b * exposed_p x lndc_t + a_pc + d_ct + e_ft + u
  event    y_pct = sum_k b_k * exposed_p x 1[year = k] + same FE, base 2022
  tariff   y_pct = r * ln(1+tau_pct) + phi * exposed_p x ln(1+tau_pct)
                   + a_pc + d_ct + e_ft + u
y is the log unit value (OLS) or units / value (Poisson PPML). The fixed
effects absorb each supplier's usual level (a), anything common to an origin
country in a period, such as exchange rates (d), and anything common to a
product family in a period, such as copper and steel prices or general grid
demand (e). Unit values exclude duty, so in the tariff regression r = 0 means
foreign suppliers did not cut their prices (US buyers paid the tariff).

Inference. Standard errors are clustered by HS6 product (14 clusters) in the
pooled regressions. With so few clusters, OLS results also get wild cluster
bootstrap p-values (restricted, Webb weights, 9,999 draws): the fixed effects
are partialled out first (Frisch-Waugh) because wildboottest does not handle
three-way fixed effects directly. Family regressions have only 2-5 products,
so there standard errors are clustered by origin country.

Input : Data/Processed/est_quarterly.parquet, est_monthly_tariff.parquet,
        datacenter_spending.parquet (Data Processing/build_estimation.py)
Output: Figures/fig_01_datacenter_imports.pdf
        Figures/fig_02_event_study.pdf
        Figures/fig_03_tariffs.pdf
        Tables/tab_01_descriptives.csv
        Tables/tab_02_demand.csv
        Tables/tab_03_tariff.csv
        Tables/tab_04_families.csv
        Tables/tab_05_robustness.csv
        Tables/tab_06_event_study.csv
"""

import sys
import warnings
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
import pyfixest as pf
from pyfixest.estimation import demean

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config import (DATACENTER_FILE, FIGURES_DIR, MONTHLY_TARIFF_FILE,  # noqa: E402
                    QUARTERLY_FILE, TABLES_DIR)

warnings.filterwarnings("ignore")      # pyfixest's informational warnings
BOOT_REPS, SEED = 9_999, 20261207
BASE_YEAR = 2022
EXPOSED_COLOR, COMPARISON_COLOR = "#1a476f", "#a0a0a0"
# Policy dates marked (1)-(3) in Figure 5; the report caption names them.
EVENTS = {"2025-04-02": "Reciprocal (IEEPA) tariffs announced",
          "2025-08-18": "Section 232 steel and aluminum derivative list expanded",
          "2026-02-20": "Supreme Court rules IEEPA tariffs unlawful"}


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------
def load():
    q = pd.read_parquet(QUARTERLY_FILE)
    q["pc"] = q["hs6"] + "_" + q["cty_code"]
    q["ct"] = q["cty_code"] + "_" + q["quarter"]
    q["ft"] = q["family"] + "_" + q["quarter"]
    q["exp_lndc"] = q["exposed"] * q["lndc"]
    q["exp_post"] = q["exposed"] * (q["year"] >= 2023)
    q["hs6_id"] = q["hs6"].astype(int)
    q["cty_id"] = q["cty_code"].astype(int)

    m = pd.read_parquet(MONTHLY_TARIFF_FILE)
    m = m[m["tau"].notna()].copy()
    m["lnt"] = np.log1p(m["tau"])
    m["exp_lnt"] = m["exposed"] * m["lnt"]
    m["pc"] = m["hs6"] + "_" + m["cty_code"]
    m["ct"] = m["cty_code"] + "_" + m["month"]
    m["ft"] = m["family"] + "_" + m["month"]
    m["hs6_id"] = m["hs6"].astype(int)
    m["cty_id"] = m["cty_code"].astype(int)
    return q, m


# ---------------------------------------------------------------------------
# Estimation helpers
# ---------------------------------------------------------------------------
FE = ["pc", "ct", "ft"]


def drop_singletons(d, fes):
    """Drop observations alone in a fixed-effect group, as pyfixest does."""
    while True:
        n = len(d)
        for f in fes:
            d = d[d.groupby(f)[f].transform("size") > 1]
        if len(d) == n:
            return d


def wild_p(d, y, xs, fes, cluster, weights=None):
    """Wild cluster bootstrap p-values (restricted, Webb weights) for each
    regressor in xs, after partialling out the fixed effects.

    With weights, the data are demeaned with those weights and then scaled
    by their square root, which turns the weighted regression into an
    unweighted one with the same coefficients.
    """
    d = drop_singletons(d.dropna(subset=[y] + xs), fes)
    flist = np.column_stack([pd.factorize(d[f])[0] for f in fes]
                            ).astype(np.uint64)
    w = (d[weights] if weights else pd.Series(1.0, index=d.index)
         ).to_numpy(float)
    res, ok = demean(d[[y] + xs].to_numpy(float), flist, w,
                     tol=1e-10, maxiter=100_000)
    if not ok:
        raise RuntimeError("demeaning did not converge")
    res = res * np.sqrt(w)[:, None]
    dm = pd.DataFrame(res, columns=["y"] + [f"x{i}" for i in range(len(xs))])
    dm["g"] = d[cluster].to_numpy()
    fml = "y ~ " + " + ".join(f"x{i}" for i in range(len(xs))) + " - 1"
    m = pf.feols(fml, data=dm, vcov={"CRV1": "g"})
    out = {}
    for i, x in enumerate(xs):
        b = m.wildboottest(param=f"x{i}", reps=BOOT_REPS, seed=SEED,
                           weights_type="webb")
        out[x] = float(b["Pr(>|t|)"])
    return out


def rows(model, label, outcome, method, cluster, n_clusters, pboot=None,
         keep=None):
    t = model.tidy()
    out = []
    for name, r in t.iterrows():
        if keep and name not in keep:
            continue
        out.append({
            "spec": label, "outcome": outcome, "method": method,
            "regressor": name, "estimate": r["Estimate"],
            "std_error": r["Std. Error"], "p_cluster": r["Pr(>|t|)"],
            "p_wild_bootstrap": (pboot or {}).get(name, np.nan),
            "n_obs": model._N, "cluster": cluster, "n_clusters": n_clusters})
    return out


def ols(d, y, xs, fes=FE, cluster="hs6_id", weights=None, boot=True,
        label="", outcome=""):
    s = d.dropna(subset=[y] + xs)
    vcov = {"CRV1": cluster}
    m = pf.feols(f"{y} ~ {' + '.join(xs)} | {' + '.join(fes)}", data=s,
                 vcov=vcov, weights=weights)
    pb = wild_p(s, y, xs, fes, cluster, weights) if boot else None
    return rows(m, label, outcome, "OLS" + (" (value-weighted)" if weights
                                             else ""),
                cluster, s[cluster].nunique(), pb)


def fit_ppml(d, y, xs, fes=FE, cluster="hs6_id"):
    return pf.fepois(f"{y} ~ {' + '.join(xs)} | {' + '.join(fes)}", data=d,
                     vcov={"CRV1": cluster})


def ppml(d, y, xs, fes=FE, cluster="hs6_id", label="", outcome=""):
    m = fit_ppml(d, y, xs, fes=fes, cluster=cluster)
    return rows(m, label, outcome, "PPML", cluster, d[cluster].nunique())


# ---------------------------------------------------------------------------
# Tables
# ---------------------------------------------------------------------------
def table_descriptives(q):
    """Imports and unit values by family and group, before and after."""
    periods = {"2015-2019": range(2015, 2020), "2023-2025": range(2023, 2026)}
    out = []
    for (fam, exp), g in q.groupby(["family", "exposed"]):
        r = {"family": fam, "group": "exposed" if exp else "comparison",
             "hs6_products": " ".join(sorted(g["hs6"].unique()))}
        for p, yrs in periods.items():
            s = g[g["year"].isin(yrs)]
            r[f"imports_musd_per_year_{p}"] = s["value"].sum() / len(yrs) / 1e6
            r[f"units_per_year_{p}"] = s["units"].sum() / len(yrs)
            r[f"usd_per_unit_{p}"] = s["value"].sum() / s["units"].sum()
            r[f"origins_per_quarter_{p}"] = (s[s["value"] > 0]
                                             .groupby(["hs6", "quarter"])
                                             ["cty_code"].nunique().mean())
        out.append(r)
    t = pd.DataFrame(out)
    a, b = "2015-2019", "2023-2025"
    t["imports_growth_pct"] = 100 * (t[f"imports_musd_per_year_{b}"]
                                     / t[f"imports_musd_per_year_{a}"] - 1)
    return t


def table_demand(q):
    u = q[q["uv_sample"]]
    r = []
    r += ols(u, "lnuv", ["exp_lndc"], label="(1)", outcome="log unit value")
    r += ols(u, "lnuv", ["exp_lndc"], weights="value", label="(2)",
             outcome="log unit value")
    r += ppml(q, "units", ["exp_lndc"], label="(3)", outcome="units")
    # The same quarterly panel enters all three import-value specifications.
    # Construction spending is stored in millions and import value in dollars.
    levels = q.assign(
        exp_dc_billions=q["exposed"] * q["dc"] / 1_000,
        value_millions=q["value"] / 1_000_000,
    )
    log_spending = fit_ppml(levels, "value", ["exp_lndc"])
    level_spending = fit_ppml(levels, "value", ["exp_dc_billions"])
    n_clusters = levels["hs6_id"].nunique()
    r += rows(log_spending, "(4)", "import value", "PPML", "hs6_id", n_clusters)
    r += ols(levels, "value_millions", ["exp_dc_billions"], label="(5)",
             outcome="import value (USD millions)")
    r += rows(level_spending, "(6)", "import value", "PPML", "hs6_id", n_clusters)

    dropped = level_spending.sample_info.dropped_row_index
    if dropped != log_spending.sample_info.dropped_row_index:
        raise RuntimeError("The two import-value PPML models use different rows.")
    common = levels.drop(index=list(dropped))
    check = ols(common, "value_millions", ["exp_dc_billions"], label="(7), PPML sample",
                outcome="import value (USD millions)")
    if check[0]["n_obs"] != len(common):
        raise RuntimeError("Common-sample OLS did not use every retained PPML row.")
    r += check
    return pd.DataFrame(r)


def table_tariff(m):
    u = m[m["uv_sample"]]
    xs = ["lnt", "exp_lnt"]
    r = []
    r += ols(u, "lnuv", xs, label="(1)", outcome="log unit value")
    r += ppml(m, "units", xs, label="(2)", outcome="units")
    r += ppml(m, "value", xs, label="(3)", outcome="import value")
    return pd.DataFrame(r)


def table_families(q):
    """Demand-shock regressions family by family, clustered by country."""
    r = []
    fes = ["pc", "ct", "ft"]
    for fam, g in q.groupby("family"):
        u = g[g["uv_sample"]]
        r += ols(u, "lnuv", ["exp_lndc"], fes=fes, cluster="cty_id",
                 boot=False, label=fam, outcome="log unit value")
        r += ppml(g, "units", ["exp_lndc"], fes=fes, cluster="cty_id",
                  label=fam, outcome="units")
        r += ppml(g, "value", ["exp_lndc"], fes=fes, cluster="cty_id",
                  label=fam, outcome="import value")
    return pd.DataFrame(r)


def table_robustness(q):
    """Main log-unit-value and import-value regressions under alternatives."""
    specs = {
        "baseline": (q, "exp_lndc", "hs6_id"),
        "drop Mexico and Canada": (q[~q["cty_code"].isin(["2010", "1220"])],
                                   "exp_lndc", "hs6_id"),
        "sample ends 2025Q4": (q[q["year"] <= 2025], "exp_lndc", "hs6_id"),
        "shock = post-2023 dummy": (q, "exp_post", "hs6_id"),
        "two-way clusters (product, country)": (q, "exp_lndc",
                                                "hs6_id+cty_id"),
    }
    r = []
    for label, (d, x, cl) in specs.items():
        u = d[d["uv_sample"]]
        boot = "+" not in cl
        m = pf.feols(f"lnuv ~ {x} | pc + ct + ft", data=u, vcov={"CRV1": cl})
        pb = wild_p(u, "lnuv", [x], FE, "hs6_id") if boot else None
        r += rows(m, label, "log unit value", "OLS", cl.replace("_id", ""),
                  u["hs6_id"].nunique(), pb)
        m = pf.fepois(f"value ~ {x} | pc + ct + ft", data=d,
                      vcov={"CRV1": cl})
        r += rows(m, label, "import value", "PPML", cl.replace("_id", ""),
                  d["hs6_id"].nunique())
    return pd.DataFrame(r)


def event_study(q):
    years = sorted(q["year"].unique())
    dummies = []
    for y in years:
        if y == BASE_YEAR:
            continue
        q[f"ev{y}"] = ((q["year"] == y) & (q["exposed"] == 1)).astype(int)
        dummies.append(f"ev{y}")
    rhs = " + ".join(dummies)
    u = q[q["uv_sample"]]
    out = []
    for outcome, model in [
            ("log unit value", pf.feols(f"lnuv ~ {rhs} | pc + ct + ft",
                                        data=u, vcov={"CRV1": "hs6_id"})),
            ("import value", pf.fepois(f"value ~ {rhs} | pc + ct + ft",
                                       data=q, vcov={"CRV1": "hs6_id"}))]:
        t = model.tidy()
        for y in years:
            if y == BASE_YEAR:
                out.append({"outcome": outcome, "year": y, "estimate": 0.0,
                            "std_error": 0.0, "ci_low": 0.0, "ci_high": 0.0})
                continue
            r = t.loc[f"ev{y}"]
            out.append({"outcome": outcome, "year": y,
                        "estimate": r["Estimate"], "std_error": r["Std. Error"],
                        "ci_low": r["2.5%"], "ci_high": r["97.5%"]})
    return pd.DataFrame(out)


# ---------------------------------------------------------------------------
# Figures
# ---------------------------------------------------------------------------
def fig_datacenter_imports(q):
    dc = pd.read_parquet(DATACENTER_FILE)
    dc["date"] = pd.PeriodIndex(dc["month"], freq="M").to_timestamp()
    imp = q.groupby(["quarter", "exposed"])["value"].sum().unstack()
    imp = imp.rolling(4).sum().dropna()           # trailing 4-quarter imports
    imp = 100 * imp / imp.iloc[0]
    imp.index = pd.PeriodIndex(imp.index, freq="Q").to_timestamp(how="end")

    fig, ax = plt.subplots(1, 2, figsize=(10, 3.8))
    ax[0].plot(dc["date"], dc["dc_saar"] / 1e3, color=EXPOSED_COLOR)
    ax[0].set_title("A. US data-center construction spending", loc="left",
                    fontsize=10)
    ax[0].set_ylabel("US$ billion, seasonally adjusted annual rate")
    ax[1].plot(imp.index, imp[1], color=EXPOSED_COLOR,
               label="Exposed (large size classes)")
    ax[1].plot(imp.index, imp[0], color=COMPARISON_COLOR,
               label="Comparison (small size classes)")
    ax[1].set_title("B. US imports of power equipment", loc="left",
                    fontsize=10)
    ax[1].set_ylabel("Trailing 4-quarter value, 2015Q4 = 100")
    ax[1].legend(frameon=False, fontsize=8)
    for a in ax:
        a.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    return fig


def fig_event_study(es):
    fig, ax = plt.subplots(1, 2, figsize=(10, 3.8))
    for a, (outcome, title) in zip(ax, [
            ("log unit value", r"A. Unit value (OLS): $\log(V_{pct}/Q_{pct})$"),
            ("import value", r"B. Import value (PPML): model for $\log(\mu_{pct})$")]):
        e = es[es["outcome"] == outcome]
        a.axhline(0, color="black", lw=0.6)
        a.axvline(BASE_YEAR, color=COMPARISON_COLOR, ls="--", lw=0.8)
        a.errorbar(e["year"], e["estimate"],
                   yerr=[e["estimate"] - e["ci_low"],
                         e["ci_high"] - e["estimate"]],
                   fmt="o", color=EXPOSED_COLOR, ecolor=EXPOSED_COLOR,
                   capsize=3, ms=4)
        a.set_title(title, loc="left", fontsize=10)
        a.set_xlabel(r"Calendar year $y$ (2026: January–September)")
        a.set_ylabel(r"Year coefficient $\hat{\beta}_y$ (log points)")
        a.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    return fig


def fig_tariffs(m):
    g = (m.groupby(["month", "exposed"])[["duty", "con_value"]].sum()
         .reset_index())
    g["rate"] = 100 * g["duty"] / g["con_value"]
    g["date"] = pd.PeriodIndex(g["month"], freq="M").to_timestamp()
    fig, ax = plt.subplots(figsize=(7, 3.6))
    for exp, color, lab in [(1, EXPOSED_COLOR, "Exposed"),
                            (0, COMPARISON_COLOR, "Comparison")]:
        s = g[g["exposed"] == exp]
        ax.plot(s["date"], s["rate"], color=color, label=lab)
    # Numbered markers above the data instead of rotated labels over it.
    ax.set_ylim(top=ax.get_ylim()[1] * 1.12)
    for i, day in enumerate(EVENTS, start=1):
        ax.axvline(pd.Timestamp(day), color="black", ls=":", lw=0.8)
        ax.text(pd.Timestamp(day), 0.985, f"({i})", fontsize=8, ha="center",
                va="top", transform=ax.get_xaxis_transform(),
                bbox=dict(facecolor="white", edgecolor="none", pad=0.5))
    ax.set_ylabel("Calculated duties / import value (%)")
    ax.set_title("Calculated duty rates on US imports of power equipment",
                 loc="left", fontsize=10)
    ax.legend(frameon=False, fontsize=8, loc="upper left",
              bbox_to_anchor=(0.0, 0.85))
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    return fig


# ---------------------------------------------------------------------------
def main():
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    TABLES_DIR.mkdir(parents=True, exist_ok=True)
    q, m = load()

    tables = {
        "tab_01_descriptives": table_descriptives(q),
        "tab_02_demand": table_demand(q),
        "tab_03_tariff": table_tariff(m),
        "tab_04_families": table_families(q),
        "tab_05_robustness": table_robustness(q),
    }
    es = event_study(q)
    tables["tab_06_event_study"] = es
    for name, t in tables.items():
        t.to_csv(TABLES_DIR / f"{name}.csv", index=False, float_format="%.6g")

    for name, fig in {"fig_01_datacenter_imports": fig_datacenter_imports(q),
                      "fig_02_event_study": fig_event_study(es),
                      "fig_03_tariffs": fig_tariffs(m)}.items():
        fig.savefig(FIGURES_DIR / f"{name}.pdf")
        plt.close(fig)

    pd.set_option("display.width", 200, "display.max_columns", 20)
    cols = ["spec", "outcome", "method", "regressor", "estimate", "std_error",
            "p_cluster", "p_wild_bootstrap", "n_obs", "n_clusters"]
    for name in ["tab_02_demand", "tab_03_tariff", "tab_04_families",
                 "tab_05_robustness"]:
        print(f"\n{name}")
        print(tables[name][cols].round(4).to_string(index=False))
    print("\ntab_01_descriptives")
    print(tables["tab_01_descriptives"].round(1).to_string(index=False))
    print("\ntab_06_event_study")
    print(es.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
