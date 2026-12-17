"""Rail Bookings Metrics Layer and GTV Dashboard (simulated data).

Question: why did ticket value grow this year in each market, and which customers stay?

Pipeline (dbt-style, run on SQLite so it needs no server):
  raw tables -> models/staging -> models/intermediate -> models/marts
  -> data tests from models/schema.yml -> analyses -> outputs/dashboard.html

Run:  python rail-bookings-metrics-layer/analysis.py
"""
from __future__ import annotations

import json
import re
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common.portfolio_common import save, plt  # noqa: E402

OUT = HERE / "outputs"
MODELS = HERE / "models"
SEED = 7
MONTHS = pd.period_range("2024-12", "2026-11", freq="M")         # reporting window
SIM = pd.period_range("2021-12", "2026-11", freq="M")            # customers acquired before the window keep booking
W0 = len(SIM) - len(MONTHS)
PRIOR, CURR = MONTHS[:12], MONTHS[12:]
MARKETS = {"UK": 0.50, "FR": 0.15, "IT": 0.15, "ES": 0.12, "DE": 0.08}
CHANNELS = {"Organic": (0.35, 1.00), "Paid search": (0.30, 0.70), "App store": (0.20, 1.15), "Partner": (0.15, 0.90)}
TYPES = {"freq": 0.12, "leisure": 0.50, "oneoff": 0.38}
STRIKE = pd.Period("2026-07", "M")          # UK industrial action: a quarter of UK bookings lost


# ------------------------------------------------------------------ 1. simulate raw source tables
def fx_table():
    t = np.arange(len(MONTHS))
    eur = np.where(t < 12, 0.840 + 0.0010 * t, 0.862 + 0.0015 * (t - 12)) + np.random.default_rng(3).normal(0, 0.002, len(t))
    rows = [(str(m), "EUR", round(r, 4)) for m, r in zip(MONTHS, eur)] + [(str(m), "GBP", 1.0) for m in MONTHS]
    return pd.DataFrame(rows, columns=["month", "currency", "rate_to_gbp"])


def simulate(seed=SEED):
    rng = np.random.default_rng(seed)
    n_m = len(SIM)
    signups = np.round(600 * 1.008 ** np.arange(n_m)).astype(int)
    cm = np.repeat(np.arange(n_m), signups)
    n = len(cm)
    cust = pd.DataFrame({
        "customer_id": np.arange(100001, 100001 + n),
        "signup_idx": cm,
        "home_market": rng.choice(list(MARKETS), n, p=list(MARKETS.values())),
        "acquisition_channel": rng.choice(list(CHANNELS), n, p=[v[0] for v in CHANNELS.values()]),
        "platform": rng.choice(["App", "Web"], n, p=[0.6, 0.4]),
        "ctype": rng.choice(list(TYPES), n, p=list(TYPES.values())),
    })
    day = rng.integers(1, 28, n)
    cust["signed_up_at"] = [f"{SIM[i]}-{d:02d} 09:00:00" for i, d in zip(cm, day)]
    cust["email"] = [f"user{c}@mail.example" for c in cust.customer_id]
    test_ids = rng.choice(n, 150, replace=False)
    cust.loc[test_ids, "email"] = [f"qa{c}@test.trainco" for c in cust.customer_id.iloc[test_ids]]

    # customer-month activity
    reps = n_m - cm
    cid = np.repeat(np.arange(n), reps)
    k = np.concatenate([np.arange(r) for r in reps])
    month_idx = cust.signup_idx.values[cid] + k
    ctype = cust.ctype.values[cid]
    chan_mult = cust.acquisition_channel.map({c: v[1] for c, v in CHANNELS.items()}).values[cid]
    p = np.select([ctype == "freq", ctype == "leisure"], [0.85 * 0.985 ** k, 0.25 * 0.96 ** k], 0.0)
    p = np.where(k == 0, 0.92, np.clip(p * chan_mult, 0, 0.97))
    active = rng.random(len(p)) < p
    nb = np.where(ctype == "freq", 1 + rng.poisson(5, len(p)), np.where(ctype == "leisure", 1 + rng.poisson(0.5, len(p)), 1))
    nb = nb * active
    b_c = np.repeat(cid, nb)
    b_m = np.repeat(month_idx, nb) - W0
    inwin = b_m >= 0
    b_c, b_m = b_c[inwin], b_m[inwin]
    nbk = len(b_c)

    home = cust.home_market.values[b_c]
    other = rng.choice(list(MARKETS), nbk, p=list(MARKETS.values()))
    market = np.where(rng.random(nbk) < 0.95, home, other)
    curr_year = b_m >= 12
    is_freq = cust.ctype.values[b_c] == "freq"
    # UK strike: drop a quarter of UK bookings in the strike month
    keep = ~((market == "UK") & (b_m == list(MONTHS).index(STRIKE)) & (rng.random(nbk) < 0.25))
    b_c, b_m, market, curr_year, is_freq = b_c[keep], b_m[keep], market[keep], curr_year[keep], is_freq[keep]
    nbk = len(b_c)

    u = rng.random(nbk)
    hs_share = np.where(np.isin(market, ["IT", "ES"]), np.where(curr_year, 0.42, 0.30), np.where(market == "UK", 0.0, 0.25))
    fare = np.where(u < hs_share, "High-speed", np.where(u < hs_share + (1 - hs_share) * 0.55, "Advance", "Flexible"))
    base = np.select([(market == "UK") & (fare == "Advance"), market == "UK", fare == "Advance", fare == "Flexible"],
                     [24.0, 38.0, 22.0, 30.0], 58.0)
    infl = np.where(curr_year, np.where(market == "UK", 1.046, 1.02), 1.0)
    amount = np.round(base * infl * np.where(is_freq, 0.6, 1.0) * rng.lognormal(-0.06, 0.35, nbk), 2)
    day = rng.integers(1, 28, nbk)
    bookings = pd.DataFrame({
        "booking_id": np.arange(5000001, 5000001 + nbk),
        "customer_id": cust.customer_id.values[b_c],
        "booked_at": [f"{MONTHS[m]}-{d:02d} 12:00:00" for m, d in zip(b_m, day)],
        "market": market, "carrier_type": np.where(rng.random(nbk) < 0.9, "Rail", "Coach"),
        "fare_type": fare, "currency": np.where(market == "UK", "GBP", "EUR"),
        "gross_amount_local": amount, "record_type": "booking", "loaded_at": "load_1",
    })
    # refunds: separate negative rows, same month
    refund_p = np.where(fare == "Flexible", 0.07, 0.03)
    rf = bookings[rng.random(nbk) < refund_p].copy()
    rf["gross_amount_local"] = -rf.gross_amount_local
    rf["record_type"] = "refund"
    # data issues a pipeline has to handle
    dup = bookings.sample(frac=0.01, random_state=seed).assign(loaded_at="load_2")
    raw = pd.concat([bookings, rf, dup], ignore_index=True)
    is_b = raw.record_type == "booking"
    null_idx = raw[is_b].sample(frac=0.006, random_state=seed + 1).index
    raw.loc[null_idx, "market"] = None
    eur_idx = raw[is_b & (raw.currency == "EUR")].sample(frac=0.02, random_state=seed + 2).index
    raw.loc[eur_idx, "currency"] = " eur"
    cust = cust.drop(columns=["signup_idx", "ctype"])
    return cust, raw, fx_table()


# ------------------------------------------------------------------ 2. build the models and run tests
def compile_sql(sql):
    return re.sub(r"\{\{\s*ref\('(\w+)'\)\s*\}\}", r"\1", sql)


def model_order():
    files = {p.stem: p for p in MODELS.rglob("*.sql")}
    deps = {m: set(re.findall(r"ref\('(\w+)'\)", f.read_text())) for m, f in files.items()}
    order, done = [], set()
    while len(order) < len(files):
        ready = sorted(m for m in files if m not in done and deps[m] <= done)
        if not ready:
            raise ValueError("circular refs")
        order += ready; done |= set(ready)
    return order, files


def build(con):
    order, files = model_order()
    for m in order:
        con.execute(f"drop table if exists {m}")
        con.execute(f"create table {m} as {compile_sql(files[m].read_text())}")
    return order


def run_tests(con, schema_path=MODELS / "schema.yml"):
    spec = yaml.safe_load(schema_path.read_text())["models"]
    results = []
    for model, tests in spec.items():
        for col in tests.get("unique", []):
            q = f"select count(*) from (select {col} from {model} group by {col} having count(*) > 1)"
            results.append((model, f"unique({col})", con.execute(q).fetchone()[0]))
        for col in tests.get("not_null", []):
            results.append((model, f"not_null({col})", con.execute(f"select count(*) from {model} where {col} is null").fetchone()[0]))
        for col in tests.get("positive", []):
            results.append((model, f"positive({col})", con.execute(f"select count(*) from {model} where {col} <= 0").fetchone()[0]))
        for col, vals in tests.get("accepted_values", {}).items():
            vl = ",".join(f"'{v}'" for v in vals)
            q = f"select count(*) from {model} where {col} not in ({vl}) or {col} is null"
            results.append((model, f"accepted_values({col})", con.execute(q).fetchone()[0]))
        for expr in tests.get("expression_is_true", []):
            results.append((model, f"expression_is_true({expr})", con.execute(f"select count(*) from {model} where not ({expr})").fetchone()[0]))
        for col, ref in tests.get("relationships", {}).items():
            rt, rc = ref.split(".")
            q = f"select count(*) from {model} m left join {rt} r on r.{rc} = m.{col} where r.{rc} is null"
            results.append((model, f"relationships({col} -> {ref})", con.execute(q).fetchone()[0]))
    return pd.DataFrame(results, columns=["model", "test", "failing_rows"])


def raw_issues(con):
    q = {
        "Resent duplicate booking rows": "select count(*) - count(distinct booking_id) from raw_bookings where record_type='booking'",
        "Bookings by test accounts": "select count(*) from raw_bookings b join raw_customers c using (customer_id) "
                                     "where c.email like '%@test.%' and b.record_type='booking'",
        "Bookings with no market": "select count(*) from raw_bookings where market is null and record_type='booking'",
        "Non-standard currency codes": "select count(*) from raw_bookings where currency not in ('GBP','EUR')",
        "Missing market that cannot be inferred (held for review)": "select count(*) from stg_bookings_quarantine",
        "Refund rows mixed into bookings feed": "select count(*) from raw_bookings where record_type='refund'",
    }
    return {k: int(con.execute(v).fetchone()[0]) for k, v in q.items()}


# ------------------------------------------------------------------ 3. analyses on the marts
def gtv_bridge(mm, fx):
    """Year-on-year GTV change per market split into volume, mix, price and FX. Components sum exactly."""
    mm = mm.assign(year=np.where(mm.booked_month.isin([str(m) for m in CURR]), "curr", "prior"))
    rate = fx.assign(year=np.where(fx.month.isin([str(m) for m in CURR]), "curr", "prior"))
    rows = []
    for mk, g in mm.groupby("market"):
        cur = "GBP" if mk == "UK" else "EUR"
        r = rate[rate.currency == cur]
        # effective FX = GBP value / local value in each year (weights rates by when bookings happened)
        agg = g.groupby(["year", "fare_type"])[["bookings", "gtv_local", "gtv_gbp"]].sum()
        p, c = agg.loc["prior"], agg.loc["curr"].reindex(agg.loc["prior"].index.union(agg.loc["curr"].index), fill_value=0)
        p = p.reindex(c.index, fill_value=0)
        fx0, fx1 = p.gtv_gbp.sum() / p.gtv_local.sum(), c.gtv_gbp.sum() / c.gtv_local.sum()
        B0, B1 = p.bookings.sum(), c.bookings.sum()
        f0 = (p.gtv_local / p.bookings.replace(0, np.nan)).fillna(0)
        f1 = (c.gtv_local / c.bookings.replace(0, np.nan)).fillna(0)
        s0, s1 = p.bookings / B0, c.bookings / B1
        avg0, avg1 = (s0 * f0).sum(), (s1 * f1).sum()
        # fare types that are new this year get last year's market average as their base fare
        f0_fill = f0.where(p.bookings > 0, avg0)
        mix_avg = (s1 * f0_fill).sum()
        vol = (B1 - B0) * avg0 * fx0
        mix = B1 * (mix_avg - avg0) * fx0
        price = B1 * (avg1 - mix_avg) * fx0
        fxe = B1 * avg1 * (fx1 - fx0)
        g0, g1 = p.gtv_gbp.sum(), c.gtv_gbp.sum()
        rows.append({"market": mk, "gtv_prior": g0, "gtv_curr": g1, "volume": vol, "mix": mix, "price": price, "fx": fxe,
                     "growth_pct": 100 * (g1 / g0 - 1), "cc_growth_pct": 100 * ((g1 - fxe) / g0 - 1),
                     "bookings_growth_pct": 100 * (B1 / B0 - 1)})
    return pd.DataFrame(rows).set_index("market").loc[list(MARKETS)]


def retention(con):
    rt = pd.read_sql("select * from mart_cohort_retention", con)
    mature = [str(m) for m in PRIOR[:-1]]       # cohorts with at least 12 months of history
    rt = rt[rt.signup_month.isin(mature)]
    pv = rt.groupby(["acquisition_channel", "months_since_signup"])[["active", "customers"]].sum()
    size = rt.drop_duplicates(["signup_month", "acquisition_channel"]).groupby("acquisition_channel").customers.sum()
    curve = (pv.active / size.reindex(pv.index.get_level_values(0)).values).unstack().loc[list(CHANNELS)]
    return curve


def segments(con):
    d = pd.read_sql("select segment, count(*) n, sum(net_gtv_12m) gtv from dim_customers "
                    "where signup_month between '2024-12' and '2025-11' group by segment", con).set_index("segment")
    d["share_customers"] = 100 * d.n / d.n.sum()
    d["share_gtv"] = 100 * d.gtv / d.gtv.sum()
    d["gtv_per_customer"] = d.gtv / d.n
    return d.loc[["Frequent", "Repeat leisure", "One-off", "No booking"]]


def anomalies(mm):
    """Flag market-months whose YoY booking growth is far from that market's usual YoY growth."""
    m = mm.groupby(["market", "booked_month"]).bookings.sum().unstack(0)
    m.index = pd.PeriodIndex(m.index, freq="M")
    yoy = (m.loc[CURR].values / m.loc[PRIOR].values - 1) * 100
    yoy = pd.DataFrame(yoy, index=CURR, columns=m.columns)
    med = yoy.median()
    mad = (yoy - med).abs().median() * 1.4826
    z = (yoy - med) / mad
    flags = z.stack()[lambda s: s.abs() > 4.5]
    return yoy, z, flags


# ------------------------------------------------------------------ 4. outputs
def dashboard_html(kpi, bridge, curve, seg, monthly, issues, tests):
    data = {
        "kpi": kpi, "months": [str(m) for m in MONTHS],
        "monthly": {mk: [round(v, 1) for v in monthly[mk].values] for mk in monthly.columns},
        "bridge": {k: round(float(v) / 1e3, 1) for k, v in bridge[["volume", "mix", "price", "fx"]].sum().items()},
        "bridge_start": round(bridge.gtv_prior.sum() / 1e3, 1), "bridge_end": round(bridge.gtv_curr.sum() / 1e3, 1),
        "retention": {ch: [round(100 * v, 1) for v in curve.loc[ch, 0:12].values] for ch in curve.index},
        "markets": bridge.reset_index()[["market", "growth_pct", "cc_growth_pct", "bookings_growth_pct"]].round(1).to_dict("records"),
        "segments": seg.reset_index()[["segment", "share_customers", "share_gtv", "gtv_per_customer"]].round(1).to_dict("records"),
        "issues": issues, "tests_passed": int((tests.failing_rows == 0).sum()), "tests_total": len(tests),
    }
    tpl = (HERE / "dashboard_template.html").read_text()
    (OUT / "dashboard.html").write_text(tpl.replace("/*DATA*/null", json.dumps(data)), encoding="utf-8")


def chart(bridge, curve, monthly, seg):
    def draw(path):
        fig, ax = plt.subplots(2, 2, figsize=(11, 7))
        a = ax[0, 0]
        for mk in monthly.columns:
            a.plot(range(len(MONTHS)), monthly[mk] / 1e3, lw=1.4, label=mk)
        a.axvline(list(MONTHS).index(STRIKE), color="grey", ls=":", lw=1)
        a.set_xticks(range(0, 24, 3), [str(m) for m in MONTHS[::3]], fontsize=7)
        a.set_title("Monthly GTV by market (£k)"); a.legend(fontsize=7, ncol=5)
        a = ax[0, 1]
        steps = bridge[["volume", "mix", "price", "fx"]].sum() / 1e3
        start = bridge.gtv_prior.sum() / 1e3
        cum = start
        a.bar(0, start, color="#888")
        for i, (k, v) in enumerate(steps.items(), 1):
            a.bar(i, v, bottom=cum if v >= 0 else cum + v, color="#2a7" if v >= 0 else "#c44"); cum += v
        a.bar(5, cum, color="#888")
        a.set_xticks(range(6), ["Last year", "Volume", "Mix", "Price", "FX", "This year"], fontsize=8)
        a.set_ylim(start * 0.9, cum * 1.03); a.set_title("GTV bridge, all markets (£k)")
        a = ax[1, 0]
        for ch in curve.index:
            a.plot(range(1, 13), 100 * curve.loc[ch, 1:12], marker="o", ms=3, label=ch)
        a.set_title("Retention by acquisition channel (%)"); a.set_xlabel("Months since sign-up"); a.legend(fontsize=7)
        a = ax[1, 1]
        x = np.arange(len(seg))
        a.bar(x - 0.2, seg.share_customers, 0.4, label="% of customers")
        a.bar(x + 0.2, seg.share_gtv, 0.4, label="% of first-year net GTV")
        a.set_xticks(x, seg.index, fontsize=8); a.legend(fontsize=7); a.set_title("Customer segments")
        fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)
    return draw


def main():
    cust, raw, fx = simulate()
    OUT.mkdir(parents=True, exist_ok=True)
    db = OUT / "warehouse.sqlite"
    if db.exists():
        db.unlink()
    con = sqlite3.connect(":memory:")
    cust.to_sql("raw_customers", con, index=False)
    raw.to_sql("raw_bookings", con, index=False)
    fx.to_sql("raw_fx_rates", con, index=False)
    order = build(con)
    issues = raw_issues(con)
    tests = run_tests(con)

    mm = pd.read_sql("select * from mart_market_month", con)
    bridge = gtv_bridge(mm, pd.read_sql("select * from stg_fx_rates", con))
    curve = retention(con)
    seg = segments(con)
    yoy, z, flags = anomalies(mm)
    monthly = mm.groupby(["booked_month", "market"]).gtv_gbp.sum().unstack()[list(MARKETS)]

    tot = pd.read_sql(
        "select case when booked_month >= '2025-12' then 'curr' else 'prior' end yr, sum(gtv_gbp) gtv, "
        "sum(net_gtv_gbp) net, count(*) bookings, count(distinct customer_id) active from fct_bookings group by yr", con
    ).set_index("yr")
    kpi = {"gtv_m": round(tot.loc["curr", "gtv"] / 1e6, 2), "gtv_growth": round(100 * (tot.loc["curr", "gtv"] / tot.loc["prior", "gtv"] - 1), 1),
           "net_gtv_m": round(tot.loc["curr", "net"] / 1e6, 2), "bookings_k": round(tot.loc["curr", "bookings"] / 1e3, 1),
           "active_k": round(tot.loc["curr", "active"] / 1e3, 1),
           "refund_rate": round(100 * (1 - tot.loc["curr", "net"] / tot.loc["curr", "gtv"]), 1)}
    eu = bridge.drop("UK")
    eu_growth = 100 * (eu.gtv_curr.sum() / eu.gtv_prior.sum() - 1)
    eu_cc = 100 * ((eu.gtv_curr.sum() - eu.fx.sum()) / eu.gtv_prior.sum() - 1)
    itx = bridge.loc[["IT", "ES"]]
    strike_flag = flags.get((STRIKE, "UK"), np.nan)

    dashboard_html(kpi, bridge, curve, seg, monthly, issues, tests)
    evidence = bridge.reset_index().round(1)
    metrics = {
        "raw_booking_rows": int((raw.record_type == "booking").sum()), "clean_bookings": int(con.execute("select count(*) from fct_bookings").fetchone()[0]),
        **{f"issue_{k}": v for k, v in issues.items()},
        "tests_total": len(tests), "tests_failing": int((tests.failing_rows > 0).sum()),
        "gtv_curr_m": kpi["gtv_m"], "gtv_growth_pct": kpi["gtv_growth"],
        "eu_growth_pct": eu_growth, "eu_cc_growth_pct": eu_cc, "eu_fx_share_of_growth_pct": 100 * eu.fx.sum() / (eu.gtv_curr.sum() - eu.gtv_prior.sum()),
        "it_es_mix_k": itx.mix.sum() / 1e3, "it_es_mix_share_of_growth_pct": 100 * itx.mix.sum() / (itx.gtv_curr.sum() - itx.gtv_prior.sum()),
        "uk_growth_pct": bridge.loc["UK", "growth_pct"], "uk_bookings_growth_pct": bridge.loc["UK", "bookings_growth_pct"],
        "uk_price_k": bridge.loc["UK", "price"] / 1e3,
        "strike_month_uk_yoy_pct": yoy.loc[STRIKE, "UK"], "strike_month_uk_median_yoy_pct": yoy["UK"].median(),
        "strike_z": strike_flag, "n_flags": len(flags),
        "m3_ret_paid_pct": 100 * curve.loc["Paid search", 3], "m3_ret_app_pct": 100 * curve.loc["App store", 3],
        "m12_ret_paid_pct": 100 * curve.loc["Paid search", 12], "m12_ret_app_pct": 100 * curve.loc["App store", 12],
        "frequent_share_customers_pct": seg.loc["Frequent", "share_customers"], "frequent_share_gtv_pct": seg.loc["Frequent", "share_gtv"],
        "frequent_vs_oneoff_value_x": seg.loc["Frequent", "gtv_per_customer"] / seg.loc["One-off", "gtv_per_customer"],
    }
    headline = (f"GTV grew {kpi['gtv_growth']:.1f}%; in EU markets {metrics['eu_fx_share_of_growth_pct']:.0f}% of growth was FX "
                f"(constant-currency {eu_cc:.1f}% vs {eu_growth:.1f}% reported)")
    save(OUT, "Rail Bookings Metrics Layer and GTV Dashboard", headline, metrics, evidence, [],
         chart(bridge, curve, monthly, seg), extra={"model_build_order": order, "data_tests": tests.to_dict("records")})
    tests.to_csv(OUT / "data_tests.csv", index=False)
    return metrics, bridge, curve, seg, tests


if __name__ == "__main__":
    m, b, c, s, t = main()
    pd.set_option("display.width", 200)
    print(json.dumps({k: (round(v, 2) if isinstance(v, float) else v) for k, v in m.items()}, indent=1))
    print(b.round(1)); print((100 * c.loc[:, [1, 3, 6, 12]]).round(1)); print(s.round(1)); print(t)
