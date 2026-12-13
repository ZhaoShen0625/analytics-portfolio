"""See README.md in this folder. Case study: simulated half-hourly meter data (fixed seed) and illustrative
tariff assumptions, all set out in ASSUMPTIONS below."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[0] / "common"))
from portfolio_common import *  # noqa: E402,F401,F403

rng = np.random.default_rng(7)
IDX = pd.date_range("2025-10-01", "2026-09-30 23:30", freq="30min")      # one contract year, half-hourly

# Illustrative cost stack (GBP). Wholesale and network rates are assumptions for the case study, not live prices.
ASSUMPTIONS = {
    "wholesale_peak_gbp_mwh": 92.0,      # weekdays 07:00-19:00
    "wholesale_offpeak_gbp_mwh": 68.0,
    "shape_risk_premium": 0.04,          # on wholesale cost, for volume and shape risk
    "losses": 0.06,                      # transmission and distribution losses uplift on wholesale volume
    "duos_red_p_kwh": 7.5,               # weekdays 16:00-19:00
    "duos_amber_p_kwh": 1.2,             # weekdays 07:30-16:00 and 19:00-21:00
    "duos_green_p_kwh": 0.3,
    "policy_and_balancing_p_kwh": 5.2,   # RO, FiT, CfD, CM, BSUoS, aggregated for the case study
    "ccl_p_kwh": 0.775,                  # Climate Change Levy main rate
    "supplier_margin_p_kwh": 0.8,
    "standing_charge_p_day": 95.0,
}
A = ASSUMPTIONS
TYPES = {   # site type: (annual MWh range, weekday/weekend shape function)
    "Office": (60, 400), "Retail": (80, 500), "Restaurant": (50, 250), "Cold storage": (300, 1500), "Workshop": (100, 700)}
AGENTS = ["Agent A", "Agent B", "Agent C"]


def profile(kind):
    h = np.asarray(IDX.hour + IDX.minute / 60); wd = np.asarray(IDX.dayofweek < 5)
    winter = 1 + 0.25 * np.cos(2 * np.pi * (np.asarray(IDX.dayofyear) - 15) / 365)
    if kind == "Office":
        p = np.where(wd & (h >= 7) & (h < 19), 1.0, 0.25)
    elif kind == "Retail":
        p = np.where((h >= 8) & (h < 21), 1.0, 0.3)
    elif kind == "Restaurant":
        p = np.where((h >= 11) & (h < 15), 0.8, 0.2) + np.where((h >= 16.5) & (h < 22.5), 1.4, 0)
    elif kind == "Cold storage":
        p = np.full(len(IDX), 1.0) + 0.1 * np.sin(2 * np.pi * h / 24)
    else:  # Workshop: two shifts on weekdays
        p = np.where(wd & (h >= 6) & (h < 22), 1.0, 0.15)
    return p * winter


def make_sites(n=40):
    kinds = rng.choice(list(TYPES), n, p=[.25, .2, .2, .15, .2])
    rows, hh = [], {}
    for i, k in enumerate(kinds):
        lo, hi = TYPES[k]
        mwh = rng.uniform(lo, hi)
        p = profile(k) * rng.lognormal(0, .12, len(IDX))
        kwh = p / p.sum() * mwh * 1000
        sid = f"S{i + 1:02d}"
        agent = AGENTS[rng.choice(3, p=[.35, .3, .35])]
        # broker-supplied EAC: usually close, sometimes stale or mistyped
        eac = mwh * 1000 * (rng.normal(1, .05) if rng.random() > .2 else rng.choice([0.6, 0.7, 1.4, 1.6]))
        rows.append({"site": sid, "type": k, "meter_agent": agent, "true_annual_kwh": kwh.sum(), "broker_eac_kwh": eac})
        hh[sid] = pd.Series(kwh, index=IDX)
    return pd.DataFrame(rows).set_index("site"), hh


def corrupt(sites, hh):
    """Inject the data problems a supplier sees from meter agents; Agent B's feed is the weakest."""
    rate = {"Agent A": 1.0, "Agent B": 4.0, "Agent C": 1.0}
    raw = {}
    for sid, s in hh.items():
        s = s.copy(); r = rate[sites.loc[sid, "meter_agent"]]
        for _ in range(rng.poisson(1.5 * r)):                       # gaps of 1-3 days
            a = rng.integers(0, len(s) - 150); s.iloc[a:a + rng.integers(48, 150)] = np.nan
        for _ in range(rng.poisson(0.6 * r)):                       # stuck meter: zeros for 1-2 days on a 24/7 load
            a = rng.integers(0, len(s) - 100); s.iloc[a:a + rng.integers(48, 100)] = 0.0
        for _ in range(rng.poisson(1.0 * r)):                       # spikes from a mis-scaled read
            s.iloc[rng.integers(0, len(s))] *= rng.choice([10, 100])
        if rng.random() < 0.08 * r:                                 # duplicate half-hours sent twice in the file
            a = rng.integers(0, len(s) - 48); s = pd.concat([s, s.iloc[a:a + 48]]).sort_index()
        raw[sid] = s
    return raw


def validate(sites, raw):
    """Rule-based checks. Returns cleaned half-hourly data and an exception log."""
    log, clean, flags = [], {}, {}
    for sid, s in raw.items():
        agent = sites.loc[sid, "meter_agent"]
        dup = s.index.duplicated(keep="first")
        if dup.any():
            log.append((sid, agent, "Duplicate half-hours", int(dup.sum())))
        s = s[~dup].reindex(IDX)
        key = [s.index.dayofweek, s.index.hour, s.index.minute]
        like = s.groupby(key).transform(lambda x: x.rolling(9, center=True, min_periods=3).median())
        spike = s > 5 * like                                         # vs the same half-hour, same weekday, nearby weeks
        if spike.any():
            log.append((sid, agent, "Spike (>5x like-for-like median)", int(spike.sum())))
        s[spike] = np.nan
        zero_run = (s == 0).astype(int).groupby((s != 0).cumsum()).transform("sum") >= 12
        if zero_run.any():
            log.append((sid, agent, "Zero run (6h+)", int(zero_run.sum())))
        s[zero_run] = np.nan
        gap = s.isna() & ~spike & ~zero_run
        if gap.any():
            log.append((sid, agent, "Missing half-hours", int(gap.sum())))
        flags[sid] = (spike | zero_run | gap).values
        # estimate missing values from the same half-hour on the same weekday in nearby weeks
        est = s.groupby(key).transform(lambda x: x.rolling(9, center=True, min_periods=1).mean())
        s = s.fillna(est).fillna(s.groupby(key).transform("mean"))
        clean[sid] = s
        hh_annual = s.sum(); eac = sites.loc[sid, "broker_eac_kwh"]
        if abs(eac / hh_annual - 1) > 0.2:
            log.append((sid, agent, "Broker EAC differs from metered volume by >20%", 1))
    return clean, pd.DataFrame(log, columns=["site", "meter_agent", "check", "count"]), flags


def bands(index):
    h = np.asarray(index.hour + index.minute / 60); wd = np.asarray(index.dayofweek < 5)
    red = wd & (h >= 16) & (h < 19)
    amber = wd & (((h >= 7.5) & (h < 16)) | ((h >= 19) & (h < 21)))
    peak = wd & (h >= 7) & (h < 19)
    return red, amber, peak


RED, AMBER, PEAK = bands(IDX)


def quote(kwh: pd.Series):
    """HH-shaped quote: one unit rate (p/kWh) that recovers the site's actual cost stack, plus a standing charge."""
    v = kwh.values; tot = v.sum()
    whole = (v[PEAK].sum() * A["wholesale_peak_gbp_mwh"] + v[~PEAK].sum() * A["wholesale_offpeak_gbp_mwh"]) / 1000 * 100
    whole *= (1 + A["losses"]) * (1 + A["shape_risk_premium"])               # pence
    duos = v[RED].sum() * A["duos_red_p_kwh"] + v[AMBER].sum() * A["duos_amber_p_kwh"] + v[~RED & ~AMBER].sum() * A["duos_green_p_kwh"]
    other = tot * (A["policy_and_balancing_p_kwh"] + A["ccl_p_kwh"] + A["supplier_margin_p_kwh"])
    unit = (whole + duos + other) / tot
    return {"unit_rate_p_kwh": unit, "wholesale_p_kwh": whole / tot, "duos_p_kwh": duos / tot,
            "red_band_share": v[RED].sum() / tot, "peak_share": v[PEAK].sum() / tot, "annual_cost_gbp": (unit * tot + A["standing_charge_p_day"] * 365) / 100}


def flat_quote_rate():
    """Broker-style quick quote: cost stack for an 'average' business shape (equal mix of the five site types)."""
    avg = sum(profile(k) / profile(k).sum() for k in TYPES) / len(TYPES)
    return quote(pd.Series(avg * 1e5, index=IDX))["unit_rate_p_kwh"]


def run(out):
    sites, hh = make_sites()
    raw = corrupt(sites, hh)
    clean, log, flags = validate(sites, raw)
    tp = fp = fn = 0
    for sid in sites.index:                                          # score the checks against the injected problems
        r = raw[sid][~raw[sid].index.duplicated()].reindex(IDX)
        bad = (r.isna() | ~np.isclose(r.fillna(-1).values, hh[sid].values)).values
        tp += int((flags[sid] & bad).sum()); fp += int((flags[sid] & ~bad).sum()); fn += int((~flags[sid] & bad).sum())
    flat = flat_quote_rate()
    rows = []
    for sid in sites.index:
        q_true = quote(hh[sid]); q_clean = quote(clean[sid])
        r_raw = raw[sid][~raw[sid].index.duplicated()].reindex(IDX).fillna(0)          # no checks: gaps as zero, spikes kept
        q_raw = quote(r_raw)
        kwh_true = hh[sid].sum()
        flat_bill = (flat * sites.loc[sid, "broker_eac_kwh"] + A["standing_charge_p_day"] * 365) / 100   # what the flat quote expects to bill
        flat_rev = (flat * kwh_true + A["standing_charge_p_day"] * 365) / 100                             # what it actually earns
        rows.append({"site": sid, "type": sites.loc[sid, "type"], "meter_agent": sites.loc[sid, "meter_agent"],
                     "annual_mwh": kwh_true / 1000, "eac_error_pct": (sites.loc[sid, "broker_eac_kwh"] / kwh_true - 1) * 100,
                     "red_band_share_pct": q_true["red_band_share"] * 100, "weekday_daytime_share_pct": q_true["peak_share"] * 100,
                     "hh_unit_rate_p_kwh": q_true["unit_rate_p_kwh"], "clean_data_unit_rate_p_kwh": q_clean["unit_rate_p_kwh"],
                     "raw_data_annual_mwh": r_raw.sum() / 1000, "raw_data_unit_rate_p_kwh": q_raw["unit_rate_p_kwh"],
                     "flat_unit_rate_p_kwh": flat, "true_cost_gbp": q_true["annual_cost_gbp"],
                     "flat_quote_revenue_gbp": flat_rev, "flat_quote_expected_bill_gbp": flat_bill})
    q = pd.DataFrame(rows).set_index("site")
    q["flat_minus_cost_gbp"] = q.flat_quote_revenue_gbp - q.true_cost_gbp
    q["flat_mispricing_pct"] = q.flat_minus_cost_gbp / q.true_cost_gbp * 100
    q["clean_vs_true_rate_error_pct"] = (q.clean_data_unit_rate_p_kwh / q.hh_unit_rate_p_kwh - 1) * 100

    q["raw_volume_error_pct"] = (q.raw_data_annual_mwh / q.annual_mwh - 1) * 100
    by_agent = log.groupby("meter_agent").size()
    bad_hh = log[log.check != "Broker EAC differs from metered volume by >20%"].groupby("meter_agent")["count"].sum()
    sites_per_agent = sites.meter_agent.value_counts()
    by_type = q.groupby("type").agg(sites=("annual_mwh", "size"), red_share=("red_band_share_pct", "mean"), daytime_share=("weekday_daytime_share_pct", "mean"),
                                    hh_rate=("hh_unit_rate_p_kwh", "mean"), mispricing_pct=("flat_mispricing_pct", "mean")).round(2)
    under = q[q.flat_mispricing_pct < -5]
    # sensitivity: wholesale +/-20%
    base_total = q.true_cost_gbp.sum()
    sens = {}
    for shock in (-0.2, 0.2):
        A["wholesale_peak_gbp_mwh"] *= 1 + shock; A["wholesale_offpeak_gbp_mwh"] *= 1 + shock
        sens[f"{int(shock * 100):+d}%"] = sum(quote(hh[s])["annual_cost_gbp"] for s in sites.index) / base_total - 1
        A["wholesale_peak_gbp_mwh"] /= 1 + shock; A["wholesale_offpeak_gbp_mwh"] /= 1 + shock

    def chart(path):
        fig, ax = plt.subplots(figsize=(7.5, 3.6))
        for t, g in q.groupby("type"):
            ax.scatter(g.weekday_daytime_share_pct, g.flat_mispricing_pct, s=22, label=t)
        ax.axhline(0, color="0.5", lw=.8)
        ax.set(xlabel="Share of consumption on weekdays 07:00-19:00 (%)", ylabel="Flat quote vs true cost (%)",
               title="A flat rate under-prices weekday daytime load")
        ax.grid(alpha=.2); ax.spines[["top", "right"]].set_visible(False); ax.legend(frameon=False, fontsize=7.5)
        fig.tight_layout(); fig.savefig(path, dpi=160); plt.close(fig)

    return save(out, "Business Energy Quote Builder and Meter Data Checks",
                "HH-shaped electricity quotes for 40 business sites, with meter-data validation and broker EAC checks.",
                {"sites": len(q), "half_hours_per_site": len(IDX), "exceptions": len(log),
                 "check_recall": tp / (tp + fn), "check_precision": tp / (tp + fp), "bad_half_hours_found": tp,
                 "agent_b_share_of_exceptions": by_agent.get("Agent B", 0) / len(log),
                 "agent_b_share_of_bad_half_hours": bad_hh.get("Agent B", 0) / bad_hh.sum(),
                 "max_raw_volume_error_pct": q.raw_volume_error_pct.abs().max(),
                 "sites_raw_volume_off_10pct": int((q.raw_volume_error_pct.abs() > 10).sum()),
                 "office_workshop_underpricing_gbp": -q[q.type.isin(["Office", "Workshop"])].flat_minus_cost_gbp.sum(),
                 "cold_storage_overpricing_gbp": q[q.type == "Cold storage"].flat_minus_cost_gbp.sum(),
                 "sites_underpriced_2pct": int((q.flat_mispricing_pct < -2).sum()),
                 "eac_hedge_mismatch_mwh": (q.annual_mwh * q.eac_error_pct / 100).abs().sum(),
                 "agent_b_share_of_sites": sites_per_agent.get("Agent B", 0) / len(sites),
                 "eac_off_by_20pct_sites": int((q.eac_error_pct.abs() > 20).sum()),
                 "flat_unit_rate_p_kwh": flat, "hh_rate_min": q.hh_unit_rate_p_kwh.min(), "hh_rate_max": q.hh_unit_rate_p_kwh.max(),
                 "underpriced_sites": len(under), "underpriced_loss_gbp": -under.flat_minus_cost_gbp.sum(),
                 "max_underpricing_pct": -q.flat_mispricing_pct.min(),
                 "max_rate_error_after_cleaning_pct": q.clean_vs_true_rate_error_pct.abs().max(),
                 "portfolio_cost_gbp": base_total},
                q.round(3).reset_index(), [], chart,
                extra={"assumptions": ASSUMPTIONS, "exceptions_by_check": log.groupby("check")["count"].agg(["size", "sum"]).to_dict("index"),
                       "exceptions_by_agent": by_agent.to_dict(), "bad_half_hours_by_agent": bad_hh.to_dict(), "sites_by_agent": sites_per_agent.to_dict(),
                       "by_site_type": by_type.reset_index().to_dict("records"), "wholesale_sensitivity_of_total_cost": sens,
                       "data": "simulated half-hourly data, seed 7; illustrative tariff assumptions"})


if __name__ == "__main__":
    import json
    r = run(HERE / "outputs")
    print(json.dumps({k: r[k] for k in ["metrics", "exceptions_by_check", "exceptions_by_agent", "sites_by_agent", "by_site_type", "wholesale_sensitivity_of_total_cost"]}, indent=1, default=str))
