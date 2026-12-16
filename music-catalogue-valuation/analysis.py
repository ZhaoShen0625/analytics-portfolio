"""Music publishing catalogue acquisition: royalty statement checks, decay curves, DCF and deal structure.

Case study with simulated royalty data (fictional songwriter catalogue of 160 works).
Question: the seller asks 18x trailing net publisher's share (NPS). What is the catalogue worth,
and how should the bid be structured?
Also writes a formula-driven Excel model (outputs/catalogue_model.xlsx).
"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import brentq

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from portfolio_common import save  # noqa: E402

OUT = Path(__file__).parent / "outputs"
SEED, N_WORKS, MONTHS = 21, 160, 36
BANDS = [("0-2 yrs", 0, 3), ("3-5 yrs", 3, 6), ("6-10 yrs", 6, 11), ("11+ yrs", 11, 99)]
TRUE_DECAY = {"0-2 yrs": 0.30, "3-5 yrs": 0.15, "6-10 yrs": 0.07, "11+ yrs": 0.03}   # annual decline in streaming income
SOURCES = {"streaming": 0.62, "performance": 0.20, "sync": 0.10, "physical & download": 0.08}
DISCOUNT, MARKET_GROWTH, HORIZON, TERMINAL_G, ASK_MULT = 0.085, 0.03, 10, 0.0, 16.0


def band_of(age):
    return next(b for b, lo, hi in BANDS if lo <= age < hi)


def simulate():
    rng = np.random.default_rng(SEED)
    age0 = rng.choice(np.arange(0, 25), N_WORKS, p=np.r_[np.full(6, .07), np.full(19, .58 / 19)])
    level = rng.lognormal(7.2, 1.1, N_WORKS)          # monthly NPS of each work 36 months ago, £
    age0[7], level[7] = 15, 30_000                     # an older hit that goes viral in the last six months
    rows = []
    for w in range(N_WORKS):
        for m in range(MONTHS):
            age = age0[w] + m / 12
            d = TRUE_DECAY[band_of(int(age))]
            base = level[w] * (1 - d) ** (m / 12) * (1 + MARKET_GROWTH) ** (m / 12)
            viral = 4.0 if (w == 7 and m >= MONTHS - 6) else 1.0     # one older work goes viral on short-form video
            for s, share in SOURCES.items():
                amt = base * share * (viral if s == "streaming" else 1)
                if s == "sync":
                    amt = rng.choice([0, amt * 6], p=[5 / 6, 1 / 6])   # lumpy licences
                if s == "physical & download":
                    amt *= 0.82 ** (m / 12)
                rows.append((f"W{w:03d}", int(age0[w]), m, s, amt * rng.lognormal(0, 0.08)))
    df = pd.DataFrame(rows, columns=["work", "age_at_start", "month", "source", "nps"])
    # statement problems a buyer's diligence finds: duplicated lines and lines not matched to a work
    dup = df.sample(frac=0.015, random_state=1)
    unmatched = df.sample(frac=0.02, random_state=2).assign(work=None)
    return pd.concat([df, dup, unmatched], ignore_index=True), age0, level


def clean(raw):
    n0 = len(raw)
    dups = raw.duplicated().sum()
    df = raw.drop_duplicates()
    unmatched = df.work.isna().sum()
    unmatched_value = df.loc[df.work.isna(), "nps"].sum()
    df = df.dropna(subset=["work"])
    return df, dict(raw_lines=n0, duplicate_lines=int(dups), unmatched_lines=int(unmatched), unmatched_value=unmatched_value)


def fit_decay(df):
    """Log-linear regression of each work's streaming income on time, grouped by age band (excluding the viral work's spike)."""
    s = df[(df.source == "streaming") & ~((df.work == "W007") & (df.month >= MONTHS - 6))]
    out = {}
    for b, lo, hi in BANDS:
        g = s[(s.age_at_start >= lo) & (s.age_at_start < hi)].groupby(["work", "month"]).nps.sum().reset_index()
        g["lny"] = np.log(g.nps)
        g["lny"] -= g.groupby("work").lny.transform("mean")
        g["t"] = g.month / 12 - g.groupby("work").month.transform("mean") / 12
        slope = (g.t * g.lny).sum() / (g.t ** 2).sum()
        out[b] = 1 - np.exp(slope) / (1 + MARKET_GROWTH)      # strip market growth to get the catalogue's own decay
    return out


def project(df, decay, normalise=True, growth=MARKET_GROWTH, decay_mult=1.0, years=HORIZON):
    """Year-by-year NPS from a run-rate base (last 12 months; viral spike and sync normalised)."""
    last = df[df.month >= MONTHS - 12]
    by = last.groupby(["work", "source"]).nps.sum().unstack(fill_value=0)
    if normalise:
        pre = df[(df.work == "W007") & (df.source == "streaming") & (df.month.between(MONTHS - 18, MONTHS - 7))].nps.sum()
        by.loc["W007", "streaming"] = pre                       # use pre-viral run-rate, pay for the spike via an earn-out
        by["sync"] = df.groupby("work").apply(lambda g: g[g.source == "sync"].nps.sum() / 3, include_groups=False).reindex(by.index).fillna(0)
    project.last_by = by
    ages = df.groupby("work").age_at_start.first() + 3
    flows = np.zeros(years)
    per_work = {}
    for w, row in by.iterrows():
        cf = []
        for y in range(1, years + 1):
            a = int(ages[w]) + y
            d = min(decay[band_of(a)] * decay_mult, 0.95)
            stream = row.get("streaming", 0) * np.prod([(1 - min(decay[band_of(int(ages[w]) + k)] * decay_mult, .95)) * (1 + growth) for k in range(1, y + 1)])
            other = (row.get("performance", 0) + row.get("sync", 0)) * (1 - d) ** y + row.get("physical & download", 0) * 0.82 ** y
            cf.append(stream + other)
        per_work[w] = np.array(cf); flows += np.array(cf)
    return flows, per_work, by.sum().sum()


def npv(flows, r=DISCOUNT, g=TERMINAL_G):
    t = np.arange(1, len(flows) + 1) - 0.5
    tv = flows[-1] * (1 + g) / (r - g) / (1 + r) ** len(flows)
    return float(np.sum(flows / (1 + r) ** t) + tv)


def irr(price, flows, g=TERMINAL_G):
    return brentq(lambda r: npv(flows, r, g) - price, 0.001, 0.5)


def signing_advance(advance=400_000, annual_writer_income=(180_000, 110_000, 50_000), probs=(0.25, 0.5, 0.25), decay=0.15, years=8):
    """New songwriter signing: months to recoup an advance from the writer's share, by scenario."""
    out = []
    for inc, p in zip(annual_writer_income, probs):
        cum, months = 0.0, None
        for m in range(1, years * 12 + 1):
            cum += inc / 12 * (1 - decay) ** ((m - 1) / 12)
            if months is None and cum >= advance:
                months = m
        out.append(dict(annual_income=inc, prob=p, recoup_months=months, recouped_share=min(cum / advance, 1)))
    return pd.DataFrame(out)


def run():
    raw, age0, level = simulate()
    df, dq = clean(raw)
    decay = fit_decay(df)
    ltm_reported = df[df.month >= MONTHS - 12].nps.sum()
    flows, per_work, base = project(df, decay)
    value = npv(flows)
    ask = ASK_MULT * ltm_reported
    viral_ltm = df[(df.work == "W007") & (df.month >= MONTHS - 6) & (df.source == "streaming")].nps.sum()
    top10 = sorted(((npv(v), w) for w, v in per_work.items()), reverse=True)[:10]
    sens = pd.DataFrame({
        "case": ["Base", "Decay 25% faster", "Decay 25% slower", "Streaming market +0%", "Streaming market +5%", "Discount 7.5%", "Discount 9.5%"],
        "value": [value, npv(project(df, decay, decay_mult=1.25)[0]), npv(project(df, decay, decay_mult=0.75)[0]),
                  npv(project(df, decay, growth=0.0)[0]), npv(project(df, decay, growth=0.05)[0]),
                  npv(flows, 0.075), npv(flows, 0.095)]})
    bid_low, bid_high = sens.value.quantile(0.25), value
    upfront = round(bid_low / 1e5) * 1e5
    earnout = round((value - upfront) / 1e5) * 1e5
    adv = signing_advance()
    exp_recoup = (adv.recouped_share * adv.prob).sum()

    def chart(path):
        import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
        m = df.groupby("month").nps.sum() / 1e3
        fig, ax = plt.subplots(1, 2, figsize=(10, 3.8))
        ax[0].plot(m.index, m.values, color="#3b6ea5"); ax[0].set_title("Monthly NPS (£k): viral spike in last 6 months", fontsize=9)
        ax[0].set_xlabel("Month")
        s = sens.iloc[::-1]
        ax[1].barh(s.case, s.value / 1e6, color=["#7f7f7f" if c == "Base" else "#3b6ea5" for c in s.case])
        ax[1].axvline(ask / 1e6, color="#c0504d", ls="--", label=f"Ask £{ask/1e6:.1f}m ({ASK_MULT:.0f}x LTM)")
        ax[1].set_xlabel("Value £m"); ax[1].legend(fontsize=8); ax[1].tick_params(labelsize=8)
        ax[1].set_title("DCF value by case", fontsize=9)
        fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)

    metrics = {**dq, "works": N_WORKS, "ltm_nps_reported": ltm_reported, "ltm_overstatement": ltm_reported / base - 1, "run_rate_nps": base, "viral_streaming_last6m": viral_ltm,
               **{f"decay_{k}": v for k, v in decay.items()}, "dcf_value": value, "implied_multiple_of_ltm": value / ltm_reported,
               "implied_multiple_of_run_rate": value / base, "ask": ask, "irr_at_ask": irr(ask, flows), "irr_at_value": irr(value, flows),
               "top10_share_of_value": sum(v for v, _ in top10) / sum(npv(v) for v in per_work.values()),
               "bid_low": bid_low, "upfront_offer": upfront, "earnout": earnout,
               "advance_expected_recoup_share": exp_recoup, "advance_base_recoup_months": int(adv.recoup_months[1])}
    ev = sens.round(0)
    d = save(OUT, "Music Publishing Catalogue Valuation and Deal Structure",
             f"Catalogue worth £{value/1e6:.1f}m ({value/ltm_reported:.1f}x reported LTM NPS) vs £{ask/1e6:.1f}m asked at "
             f"{ASK_MULT:.0f}x, which returns only {irr(ask, flows):.1%}; bid £{upfront/1e6:.1f}m upfront plus a £{earnout/1e6:.1f}m earn-out.", metrics, ev, [], chart,
             {"decay_by_age_band": {k: round(v, 3) for k, v in decay.items()}, "signing_advance": adv.to_dict("records"),
              "note": "Fictional catalogue, simulated royalty statements."})
    project(df, decay)
    write_excel(df, decay, project.last_by.sum(axis=1))
    return d


def write_excel(df, decay, run_rate):
    from openpyxl import Workbook
    from openpyxl.styles import Font
    wb = Workbook(); blue = Font(name="Arial", color="0000FF"); bold = Font(name="Arial", bold=True)
    gbp, pct, mx = '£#,##0;(£#,##0);-', "0.0%", '0.0"x"'
    last = df[df.month >= MONTHS - 12]
    ages = df.groupby("work").age_at_start.first() + 3
    band_nps = run_rate.groupby(run_rate.index.map(lambda w: band_of(int(ages[w])))).sum().reindex([b for b, _, _ in BANDS]).fillna(0)
    ws = wb.active; ws.title = "Inputs"
    ws["A1"] = "Catalogue DCF by age band (blue = input). Fictional catalogue"; ws["A1"].font = bold
    ws["A3"], ws["B3"] = "Discount rate", DISCOUNT
    ws["A4"], ws["B4"] = "Streaming market growth", MARKET_GROWTH
    ws["A5"], ws["B5"] = "Terminal growth", TERMINAL_G
    ws["A6"], ws["B6"] = "Asking multiple of LTM NPS", ASK_MULT
    ws["A7"], ws["B7"] = "Reported LTM NPS", float(last.nps.sum())
    for r, f in ((3, pct), (4, pct), (5, pct), (6, mx), (7, gbp)):
        ws[f"B{r}"].font = blue; ws[f"B{r}"].number_format = f
    ws["A9"], ws["B9"], ws["C9"] = "Age band (today)", "Run-rate NPS (viral and sync normalised)", "Annual decay (fitted)"
    for i, (b, _, _) in enumerate(BANDS):
        ws.cell(10 + i, 1, b); c = ws.cell(10 + i, 2, float(band_nps[b])); c.font = blue; c.number_format = gbp
        c = ws.cell(10 + i, 3, round(decay[b], 4)); c.font = blue; c.number_format = pct
    ws.column_dimensions["A"].width = 32
    d = wb.create_sheet("DCF")
    d["A1"] = "Screening DCF by age band (each band keeps today's decay rate; the full work-level model in analysis.py lets works age into slower bands)"; d["A1"].font = bold
    for y in range(1, HORIZON + 1):
        d.cell(2, 1 + y, f"Year {y}").font = bold
    for i in range(len(BANDS)):
        r = 3 + i; d.cell(r, 1, f"=Inputs!A{10+i}")
        for y in range(1, HORIZON + 1):
            col = d.cell(r, 1 + y).column_letter
            d[f"{col}{r}"] = f"=Inputs!$B${10+i}*((1-Inputs!$C${10+i})*(1+Inputs!$B$4))^{y}"
            d[f"{col}{r}"].number_format = gbp
    n = 3 + len(BANDS)
    d.cell(n, 1, "Total NPS").font = bold
    d.cell(n + 1, 1, "Discount factor (mid-year)")
    d.cell(n + 2, 1, "PV")
    for y in range(1, HORIZON + 1):
        col = d.cell(2, 1 + y).column_letter
        d[f"{col}{n}"] = f"=SUM({col}3:{col}{n-1})"; d[f"{col}{n}"].number_format = gbp
        d[f"{col}{n+1}"] = f"=1/(1+Inputs!$B$3)^({y}-0.5)"; d[f"{col}{n+1}"].number_format = "0.000"
        d[f"{col}{n+2}"] = f"={col}{n}*{col}{n+1}"; d[f"{col}{n+2}"].number_format = gbp
    lc = d.cell(2, 1 + HORIZON).column_letter
    rows = [("Sum of PV, years 1-10", f"=SUM(B{n+2}:{lc}{n+2})", gbp),
            ("PV of terminal value", f"={lc}{n}*(1+Inputs!B5)/(Inputs!B3-Inputs!B5)/(1+Inputs!B3)^{HORIZON}", gbp),
            ("Catalogue value", f"=B{n+5}+B{n+6}", gbp),
            ("Implied multiple of LTM NPS", f"=B{n+7}/Inputs!B7", mx),
            ("Asking price", "=Inputs!B6*Inputs!B7", gbp),
            ("Ask above value", f"=B{n+9}/B{n+7}-1", pct)]
    for k, (l, f, fmt) in enumerate(rows):
        d.cell(n + 5 + k, 1, l); c = d.cell(n + 5 + k, 2, f); c.number_format = fmt
    d.column_dimensions["A"].width = 32
    for sh in wb.worksheets:
        for row in sh.iter_rows():
            for c in row:
                if c.font.color is None or c.font.color.rgb in (None, "FF000000"):
                    c.font = Font(name="Arial", bold=c.font.bold)
    OUT.mkdir(exist_ok=True); wb.save(OUT / "catalogue_model.xlsx")


if __name__ == "__main__":
    import json
    d = run(); print(d["headline"]); print(json.dumps(d["metrics"], indent=1)); print(json.dumps(d["decay_by_age_band"]))
