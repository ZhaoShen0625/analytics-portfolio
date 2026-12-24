"""Motor insurance pricing: which risks are priced wrongly by a simple tariff, and should a partner's discount be accepted? (public data)

Data: freMTPL2 (677,991 French motor third-party policies, 26,444 claims) from the CASdatasets R package.
Steps: data checks -> Poisson claim frequency -> gamma claim severity -> hold-out validation -> test of a rate change.
Run: python motor-insurance-pricing-glm/analysis.py
"""
import sys
import urllib.request
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common.portfolio_common import CACHE, plt, save  # noqa: E402

OUT = HERE / "outputs"
URL = "https://raw.githubusercontent.com/dutangc/CASdatasets/master/data/{}.rda"
SEED, CAP, TARGET_LR = 7, 50_000, .65          # large claims capped at 50k; tariff aims for a 65% loss ratio
LEVELS = {"DrivAge": ([17, 21, 25, 30, 40, 50, 60, 70, 120], "41-50"), "VehAge": ([-1, 1, 5, 10, 15, 200], "2-5"), "BonusMalus": ([0, 50, 60, 75, 100, 400], "50"), "VehPower": ([0, 5, 7, 9, 20], "4-5")}
FACTORS = ["DrivAge_b", "VehAge_b", "BonusMalus_b", "VehPower_b", "Area", "VehGas"]


def load():
    import rdata
    warnings.filterwarnings("ignore", module="rdata"); CACHE.mkdir(parents=True, exist_ok=True); d = {}
    for n in ("freMTPL2freq", "freMTPL2sev"):
        p = CACHE / f"motor_{n}.pkl"
        if not p.exists():
            r = CACHE / f"motor_{n}.rda"; urllib.request.urlretrieve(URL.format(n), r); x = pd.DataFrame(list(rdata.read_rda(r).values())[0]); x.columns = [str(c) for c in x.columns]; x["IDpol"] = x.IDpol.astype(str).astype(float).astype(int)
            for c in x.columns: x[c] = x[c].astype(str) if str(x[c].dtype) == "category" else x[c].astype(float)
            x.to_pickle(p)
        d[n] = pd.read_pickle(p)
    return d["freMTPL2freq"], d["freMTPL2sev"]


def prepare(f, s):
    g = s.groupby("IDpol").ClaimAmount.agg(amount="sum", n="size"); s = s.assign(capped=s.ClaimAmount.clip(upper=CAP)); g["capped"] = s.groupby("IDpol").capped.sum(); d = f.join(g, on="IDpol").fillna({"amount": 0, "n": 0, "capped": 0})
    checks = {"claim_count_mismatch": int((d.n != d.ClaimNb).sum()), "exposure_over_one": int((d.Exposure > 1).sum()), "five_or_more_claims": int((d.ClaimNb > 4).sum()), "duplicate_ids": int(d.IDpol.duplicated().sum())}
    d["Exposure"] = d.Exposure.clip(upper=1)
    for c, (cut, _) in LEVELS.items():
        lab = [f"{a + 1}-{b}" if i < len(cut) - 2 else f"{a + 1}+" for i, (a, b) in enumerate(zip(cut, cut[1:]))]; lab = ["50" if (c, x) == ("BonusMalus", "1-50") else "0-1" if (c, i) == ("VehAge", 0) else "4-5" if (c, i) == ("VehPower", 0) else "18-21" if (c, i) == ("DrivAge", 0) else x for i, x in enumerate(lab)]; d[c + "_b"] = pd.cut(d[c], cut, labels=lab).astype(str)
    d["test"] = np.random.default_rng(SEED).random(len(d)) < .3; return d, checks


def design(d):
    base = {**{k + "_b": v[1] for k, v in LEVELS.items()}, "Area": "C", "VehGas": "Regular"}; X = {"const": np.ones(len(d))}
    for f in FACTORS:
        for l in sorted(d[f].unique()):
            if l != base[f]: X[f"{f}={l}"] = (d[f] == l).astype(float).values
    return pd.DataFrame(X, index=d.index)


def gini(actual, score, w):
    o = np.argsort(score); a = np.r_[0, np.cumsum(np.asarray(actual)[o])]; e = np.r_[0, np.cumsum(np.asarray(w)[o])]; return 1 - 2 * np.trapezoid(a / a[-1], e / e[-1])


def lr_ci(d, prem, n=500):
    r = np.random.default_rng(1); a, p = d.capped.values, prem.values; i = r.integers(0, len(d), (n, len(d))) if len(d) < 60_000 else None
    x = (a[i].sum(1) / p[i].sum(1)) if i is not None else np.array([(lambda w: (a * w).sum() / (p * w).sum())(r.poisson(1, len(d))) for _ in range(n)]); return np.quantile(x, [.025, .975])


def main():
    import statsmodels.api as sm
    d, checks = prepare(*load()); X = design(d); tr, te = ~d.test, d.test; pois = sm.GLM(d.ClaimNb[tr], X[tr], family=sm.families.Poisson(), offset=np.log(d.Exposure[tr])).fit()
    c = tr & (d.n > 0); gam = sm.GLM(d.capped[c] / d.n[c], X[c], family=sm.families.Gamma(sm.families.links.Log()), var_weights=d.n[c]).fit()
    d["freq"] = np.exp(X @ pois.params); d["sev"] = np.exp(X @ gam.params); d["pure"] = d.freq * d.sev; adj = d.capped[tr].sum() / (d.pure * d.Exposure)[tr].sum(); d["pure"] *= adj; flat = d.capped[tr].sum() / d.Exposure[tr].sum()
    t = d[te].copy(); t["exp_loss"] = t.pure * t.Exposure; t["premium"] = t.exp_loss / TARGET_LR; t["flat_prem"] = flat * t.Exposure / TARGET_LR
    from sklearn.metrics import mean_poisson_deviance as dev
    nullf = d.ClaimNb[tr].sum() / d.Exposure[tr].sum(); D0 = dev(t.ClaimNb / t.Exposure, np.full(len(t), nullf), sample_weight=t.Exposure); D1 = dev(t.ClaimNb / t.Exposure, t.freq, sample_weight=t.Exposure)
    t["decile"] = pd.qcut(t.pure.rank(method="first"), 10, labels=range(1, 11)); dec = t.groupby("decile", observed=True).agg(exposure=("Exposure", "sum"), actual=("capped", "sum"), expected=("exp_loss", "sum"), flat=("flat_prem", "sum"), claims=("ClaimNb", "sum")).reset_index(); dec["actual_per_year"] = dec.actual / dec.exposure; dec["expected_per_year"] = dec.expected / dec.exposure; dec["flat_loss_ratio_pct"] = 100 * dec.actual / dec.flat
    rel = pd.DataFrame({"factor": X.columns, "frequency": np.exp(pois.params.values), "freq_low": np.exp(pois.conf_int()[0].values), "freq_high": np.exp(pois.conf_int()[1].values), "severity": np.exp(gam.params.values), "sev_p": gam.pvalues.values})
    # partner proposal: a hypothetical MGA asks for 10% off cars up to one year old, arguing that new cars are safer
    seg = t.VehAge_b == "0-1"; new = t[seg]; prop = new.premium * .9; ci0, ci1 = lr_ci(new, new.premium), lr_ci(new, prop); simple = d[tr].groupby("VehAge_b")[["ClaimNb", "Exposure"]].sum(); simple = simple.ClaimNb / simple.Exposure; young = t.DrivAge_b.isin(["18-21", "22-25"]); ag = d[tr].groupby("DrivAge_b")[["ClaimNb", "Exposure"]].sum(); ag = ag.ClaimNb / ag.Exposure
    r = lambda k: float(rel.set_index("factor").frequency[k]); M = {"policies": len(d), "claims": int(d.n.sum()), "exposure_years": d.Exposure.sum(), **checks, "claim_frequency_pct": 100 * d.ClaimNb.sum() / d.Exposure.sum(), "claims_over_cap": int((d.amount > CAP).sum()), "cost_above_cap_pct": 100 * (1 - d.capped.sum() / d.amount.sum()),
        "test_policies": len(t), "gini_model": gini(t.capped, t.pure, t.Exposure), "deviance_reduction_pct": 100 * (1 - D1 / D0), "test_actual_expected": t.capped.sum() / t.exp_loss.sum(), "claims_actual_expected": t.ClaimNb.sum() / (t.freq * t.Exposure).sum(), "low_decile_flat_lr": dec.flat_loss_ratio_pct.iloc[0], "high_decile_flat_lr": dec.flat_loss_ratio_pct.iloc[-1], "low_decile_cost": dec.actual_per_year.iloc[0], "high_decile_cost": dec.actual_per_year.iloc[-1],
        "rel_18_21": r("DrivAge_b=18-21"), "simple_18_21": ag["18-21"] / ag["41-50"], "rel_bm_100plus": r("BonusMalus_b=101+"), "rel_new_car": r("VehAge_b=0-1"), "simple_new_car": simple["0-1"] / simple["2-5"], "young_actual_expected": t.capped[young].sum() / t.exp_loss[young].sum(), "new_car_policies": int(seg.sum()), "new_car_lr": 100 * new.capped.sum() / new.premium.sum(), "new_car_lr_low": 100 * ci0[0], "new_car_lr_high": 100 * ci0[1], "proposal_lr": 100 * new.capped.sum() / prop.sum(), "proposal_lr_low": 100 * ci1[0], "proposal_lr_high": 100 * ci1[1], "new_car_premium": new.premium.sum(), "premium_given_up": (new.premium - prop).sum(), "severity_factors_significant": int((rel.sev_p[1:] < .01).sum()), "severity_factors": len(rel) - 1}

    def chart(path):
        fig, ax = plt.subplots(1, 2, figsize=(11, 3.6)); ax[0].plot(dec.decile.astype(int), dec.actual_per_year, "o-", label="Actual"); ax[0].plot(dec.decile.astype(int), dec.expected_per_year, "s--", label="Model"); ax[0].axhline(flat, color="grey", ls=":", label="One flat rate"); ax[0].set(title="Hold-out claim cost per policy-year (EUR)", xlabel="Risk decile (model)"); ax[0].legend(frameon=False)
        x = rel[rel.factor.str.startswith("DrivAge")].copy(); x.loc[len(rel)] = ["DrivAge_b=41-50 (base)", 1, 1, 1, 1, 1]; x["l"] = x.factor.str.split("=").str[1]; x = x.sort_values("l"); ax[1].errorbar(x.l, x.frequency, yerr=[x.frequency - x.freq_low, x.freq_high - x.frequency], fmt="o", capsize=3); ax[1].axhline(1, color="grey", ls=":"); ax[1].set_title("Claim frequency by driver age (41-50 = 1.0)"); ax[1].tick_params(axis="x", labelsize=7); fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)
    save(OUT, "Motor Insurance Pricing", "Frequency-severity pricing on 677,991 real policies", M, dec.round(3), [], chart, {"public_data_sources": {"freMTPL2 (CASdatasets)": URL.format("freMTPL2freq")}}); rel.round(4).to_csv(OUT / "relativities.csv", index=False); return M, rel, dec


if __name__ == "__main__":
    m, rel, dec = main(); [print(k, v) for k, v in m.items()]; print(rel.round(3).to_string()); print(dec.round(1).to_string())
