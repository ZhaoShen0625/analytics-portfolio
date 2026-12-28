"""Do primary-school pupils in poorer schools start behind, fall further behind, or both? Multilevel growth model on real data."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from portfolio_common import *  # noqa: E402,F401,F403
import statsmodels.formula.api as smf  # noqa: E402

OUT = Path(__file__).resolve().parent / "outputs"
URL = "https://raw.githubusercontent.com/vincentarelbundock/Rdatasets/master/csv/mlmRev/egsingle.csv"


def load():
    f = CACHE / "rd_egsingle.csv"
    if not f.exists(): f.parent.mkdir(parents=True, exist_ok=True); pd.read_csv(URL).to_csv(f, index=False)
    return pd.read_csv(f)


def check(d):
    """Quality checks before any model."""
    k = ["childid", "year"]; per = d.groupby("childid")
    return {"rows": len(d), "pupils": d.childid.nunique(), "schools": d.schoolid.nunique(), "missing_values": int(d.isna().sum().sum()), "repeated_pupil_years": int(d.duplicated(k).sum()),
            "pupils_in_two_schools": int((per.schoolid.nunique() > 1).sum()), "tests_min": int(per.size().min()), "tests_median": float(per.size().median()), "tests_max": int(per.size().max()), "scores_beyond_4sd": int((np.abs(stats.zscore(d.math)) > 4).sum())}


def fit(d, formula, slope=True):
    return smf.mixedlm(formula, d, groups="schoolid", re_formula="~t" if slope else "1", vc_formula={"pupil": "0 + C(childid)"}).fit(reml=False, method="bfgs", maxiter=500)


def pupil_slopes(d):
    """One growth line per pupil with at least three tests. A simple check on the model."""
    g = d.groupby("childid").filter(lambda x: len(x) >= 3).groupby("childid")
    return pd.DataFrame({"slope": g.apply(lambda x: np.polyfit(x.t, x.math, 1)[0]), "poor10": g.poor10.first(), "schoolid": g.schoolid.first()})


def main():
    d = load(); q = check(d); d["t"] = d.year - d.year.min(); d["poor10"] = (d.lowinc - d.lowinc.mean()) / 10
    base = fit(d, "math ~ 1", slope=False); v_s, v_p, v_e = base.cov_re.iloc[0, 0], base.vcomp[0], base.scale; tot = v_s + v_p + v_e
    m1 = fit(d, "math ~ t"); m2 = fit(d, "math ~ t * poor10"); ci = m2.conf_int()
    naive = smf.ols("math ~ t * poor10", d).fit(); ps = pupil_slopes(d); sc = ps.groupby("schoolid").agg(slope=("slope", "mean"), poor10=("poor10", "first")); chk = smf.ols("slope ~ poor10", sc).fit()
    last = d.sort_values("t").groupby("childid").tail(1); drop = d.groupby("childid").t.max() < d.t.max(); lt = d.groupby("childid").poor10.first()
    grow = m2.params["t"]; start, slow = m2.params["poor10"], m2.params["t:poor10"]; spread = (d.groupby("schoolid").lowinc.first().quantile(.9) - d.groupby("schoolid").lowinc.first().quantile(.1)) / 10
    m = {**q, "share_between_schools": v_s / tot, "yearly_growth": m1.params["t"], "start_gap_per_10pts": start, "start_low": ci.loc["poor10", 0], "start_high": ci.loc["poor10", 1], "growth_gap_per_10pts": slow, "growth_low": ci.loc["t:poor10", 0], "growth_high": ci.loc["t:poor10", 1],
         "p_growth": m2.pvalues["t:poor10"], "lr_p": 1 - stats.chi2.cdf(2 * (m2.llf - m1.llf), 2), "poor_rich_spread_pts": spread * 10, "gap_start_years": -start * spread / grow, "gap_after_5_years": -(start + 5 * slow) * spread / grow, "se_ratio_start": m2.bse["poor10"] / naive.bse["poor10"], "check_growth_gap": chk.params["poor10"], "check_p": chk.pvalues["poor10"],
         "share_missing_last_test": drop.mean(), "converged": bool(m2.converged)}
    tab = pd.DataFrame({"estimate": m2.params, "low": ci[0], "high": ci[1], "p": m2.pvalues}).loc[["Intercept", "t", "poor10", "t:poor10"]].rename_axis("term").reset_index()
    fig, ax = plt.subplots(1, 2, figsize=(11, 4.2)); d["band"] = pd.qcut(d.lowinc, 3, labels=["Fewest low-income pupils", "Middle", "Most low-income pupils"])
    for (b, g), c in zip(d.groupby("band", observed=True), ["#1F3B4D", "#9DB4C0", "#C44E52"]): s = g.groupby("t").math; ax[0].errorbar(s.mean().index, s.mean(), 1.96 * s.std() / np.sqrt(s.size()), color=c, label=b, marker="o", ms=4, capsize=2)
    ax[0].set_title("Average maths score by year of testing", fontsize=10); ax[0].set_xlabel("Years since first test"); ax[0].legend(frameon=False, fontsize=8)
    ax[1].scatter(sc.poor10 * 10 + d.lowinc.mean(), sc.slope, color="#1F3B4D", s=22); x = np.linspace(sc.poor10.min(), sc.poor10.max(), 20); ax[1].plot(x * 10 + d.lowinc.mean(), chk.params["Intercept"] + chk.params["poor10"] * x, color="#C44E52"); ax[1].set_title("Yearly progress in each school", fontsize=10); ax[1].set_xlabel("Low-income pupils in the school (%)"); fig.tight_layout()
    save(OUT, "Pupil Progress Multilevel Model", "Growth model for 1,721 primary pupils in 60 schools.", m, tab.round(4), [], lambda p: fig.savefig(p, dpi=130), {"data": URL}); return m, tab


if __name__ == "__main__":
    m, tab = main(); print(tab.round(3).to_string())
    for k, v in m.items(): print(k, v)
