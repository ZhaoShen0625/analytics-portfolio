"""Treasury and planning pack for a parcel delivery company: bank reconciliation, 13-week cash forecast and budget variance."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from portfolio_common import *  # noqa: E402,F401,F403
import xl  # noqa: E402

OUT = Path(__file__).resolve().parent / "outputs"
SEED, HIST, FWD, MIN_CASH = 77, 52, 13, 1500.        # weeks of history, weeks ahead, minimum cash in £000
REG = {"London": (92, 2.62, 1.71), "Midlands": (74, 2.41, 1.38), "North": (61, 2.36, 1.44), "South": (55, 2.48, 1.62)}   # weekly parcels (000), price, delivery cost


def history(seed=SEED):
    """Simulated weeks. Peak season is weeks 44 to 52. Customers pay late in a pattern that can be learned."""
    g = np.random.default_rng(seed); w = np.arange(HIST + FWD); woy = (w + 1) % 52 + 1; season = 1 + .42 * np.exp(-((woy - 48) / 3.2) ** 2) - .12 * (woy <= 6); grow = 1.0035 ** w; rows = []
    for r, (v, p, c) in REG.items():
        vol = v * season * grow * g.normal(1, .035, len(w)); pr = p * (1 - .02 * (r == "London") * (w > 30)); cost = c * (1 + .09 * (r == "South") * (w > 26)) * g.normal(1, .015, len(w)); rows.append(pd.DataFrame({"week": w, "region": r, "parcels": vol, "revenue": vol * pr, "delivery": vol * cost}))
    d = pd.concat(rows); inv = d.groupby("week").revenue.sum() * 1.2; pay = np.array([0, .06, .14, .24, .27, .16, .08, .035, .015]); rec = np.zeros(len(w) + 9)
    for i, x in inv.items(): s = g.dirichlet(pay[1:] * 120); rec[i + 1:i + 9] += x * s
    k = np.convolve(d.groupby("week").delivery.sum(), [0, 1])[: len(w)]; c = pd.DataFrame({"week": w, "receipts": rec[: len(w)], "drivers": -k, "payroll": np.where(w % 4 == 3, -520, 0.), "linehaul": -.17 * d.groupby("week").parcels.sum().to_numpy(), "rent": np.where(w % 13 == 0, -610, 0.), "overheads": -g.normal(62, 5, len(w))})
    net = d.groupby("week").agg(r=("revenue", "sum"), k=("delivery", "sum")); q = (net.r * .2 - net.k * .06).groupby(net.index // 13).sum(); c["vat"] = [-(q.get(i // 13 - 1, 0)) if i % 13 == 5 else 0. for i in w]; return d, inv, c.iloc[8:].reset_index(drop=True)


ITEMS = ["receipts", "drivers", "payroll", "linehaul", "rent", "overheads", "vat"]


def forecast(d, inv, c, now, delay=0, growth=.0035):
    """13 weeks from `now` using only what was known then: past invoices, learned payment timing and the calendar."""
    past = c[c.week <= now]; iv = inv[inv.index <= now]; X = np.column_stack([iv.reindex(past.week - k).to_numpy() for k in range(1, 9)]); ok = ~np.isnan(X).any(1); y = past.receipts.to_numpy()[ok]; prior = np.full(8, 1 / 8); lam = (iv.mean() ** 2) * 1.5
    b = np.linalg.solve(X[ok].T @ X[ok] + lam * np.eye(8), X[ok].T @ y + lam * prior).clip(0); b *= .995 / b.sum(); base = d[d.week <= now].groupby("week").agg(parcels=("parcels", "sum"), delivery=("delivery", "sum")); wk = np.arange(now + 1, now + FWD + 1)
    woy = lambda w: (w + 1) % 52 + 1; sf = lambda w: 1 + .42 * np.exp(-((woy(w) - 48) / 3.2) ** 2) - .12 * (woy(w) <= 6); lvl = (base.parcels / sf(base.index.to_numpy())).tail(8).mean(); vol = lvl * sf(wk) * (1 + growth) ** (wk - now + 3.5); yld = (iv / base.parcels).tail(8).mean(); cpp = (base.delivery / base.parcels).tail(8).mean()
    full = pd.concat([iv, pd.Series(vol * yld, wk)]); cost = pd.concat([base.delivery, pd.Series(vol * cpp, wk)]); par = pd.Series(vol, wk); f = pd.DataFrame({"week": wk}); f["receipts"] = [sum(b[k - 1] * full.get(w - k, 0) for k in range(1, 9)) for w in wk]
    if delay: big = .18 * f.receipts; f["receipts"] = f.receipts - big + big.shift(delay).fillna(0)
    f["drivers"] = [-cost[w - 1] for w in wk]; f["payroll"] = np.where(wk % 4 == 3, -520, 0.); f["linehaul"] = -.17 * par.to_numpy(); f["rent"] = np.where(wk % 13 == 0, -610, 0.); f["overheads"] = past.overheads.tail(8).mean()
    q = (full / 1.2 * .2 - cost.reindex(full.index) * .06); q = q.groupby(q.index // 13).sum(); f["vat"] = [-(q.get(w // 13 - 1, 0)) if w % 13 == 5 else 0. for w in wk]; f["net"] = f[ITEMS].sum(axis=1); return f, b


def backtest(d, inv, c):
    """Compares cumulative cash after 4 and 13 weeks with a simple run rate."""
    act = c.assign(net=c[ITEMS].sum(axis=1)).set_index("week").net; r = []
    for now in range(24, HIST):
        f, _ = forecast(d, inv, c, now); a = act.reindex(f.week).to_numpy(); n = act.loc[:now].tail(8).mean()
        if np.isnan(a).any(): continue
        for h in (4, 13): r.append([h, abs(f.net[:h].sum() - a[:h].sum()), abs(n * h - a[:h].sum())])
    return pd.DataFrame(r, columns=["weeks", "model", "run_rate"]).groupby("weeks").mean()


def bank(c, seed=SEED):
    """One month of bank lines against the cash book, with planted differences."""
    g = np.random.default_rng(seed); n = 640; led = pd.DataFrame({"ref": [f"T{i:04d}" for i in range(n)], "day": g.integers(1, 29, n), "amount": np.round(g.lognormal(1.6, 1.1, n) * g.choice([1, -1], n, p=[.45, .55]), 2)}); b = led.copy(); truth = pd.Series("Matched", led.ref); p = g.permutation(n)
    late, fee, dup, sw = p[:14], p[14:23], p[23:28], p[28:34]; b = b.drop(late); truth.iloc[late] = "Not yet at bank"; b.loc[fee, "amount"] = (b.loc[fee, "amount"] - .02).round(2); truth.iloc[fee] = "Bank charge taken"; b.loc[sw, "amount"] = (b.loc[sw, "amount"] * 10).round(2); truth.iloc[sw] = "Keying error"
    extra = b.loc[dup].copy(); truth.iloc[dup] = "Paid twice"; new = pd.DataFrame({"ref": [f"B{i:03d}" for i in range(7)], "day": g.integers(1, 29, 7), "amount": np.round(-g.uniform(.05, .6, 7), 2)}); b = pd.concat([b, extra, new], ignore_index=True); return led, b, truth, set(new.ref)


def reconcile(led, b):
    s = b.groupby("ref").amount.agg(["sum", "count", "first"]); m = led.set_index("ref").join(s, how="outer"); d = (m["first"] - m.amount).round(2)
    m["result"] = np.select([m.amount.isna(), m["count"].isna(), m["count"] > 1, d == 0, (d.abs() <= .02), (m["first"] / m.amount).round(1) == 10], ["Not in cash book", "Not yet at bank", "Paid twice", "Matched", "Bank charge taken", "Keying error"], "Investigate"); m["difference"] = m["sum"].fillna(0) - m.amount.fillna(0); return m


def variance(d):
    """Last 13 weeks against budget: volume, regional mix, price and cost per parcel. The four parts add up exactly."""
    a = d[(d.week >= HIST - 13) & (d.week < HIST)].groupby("region")[["parcels", "revenue", "delivery"]].sum(); w = np.arange(HIST - 13, HIST); woy = (w + 1) % 52 + 1; s = (1 + .42 * np.exp(-((woy - 48) / 3.2) ** 2)).sum(); b = pd.DataFrame({r: {"parcels": v * s * 1.15, "price": p, "cost": c} for r, (v, p, c) in REG.items()}).T
    a = a.assign(price=a.revenue / a.parcels, cost=a.delivery / a.parcels); V, B = a.parcels.sum(), b.parcels.sum(); mb = b.price - b.cost; avg = (b.parcels * mb).sum() / B
    t = pd.DataFrame({"volume": (V - B) * b.parcels / B * mb, "mix": (a.parcels - V * b.parcels / B) * mb, "price": a.parcels * (a.price - b.price), "delivery cost": -a.parcels * (a.cost - b.cost)}); return t, (b.parcels * mb).sum(), (a.revenue - a.delivery).sum(), avg


def workbook(path, f, open_cash, t, bud, m):
    wb = xl.book(); n = FWD + 1; L = "BCDEFGH"
    xl.put(wb, "Inputs", ["Input", "Value"], [["Opening cash (£000)", round(open_cash, 1)], ["Minimum cash (£000)", MIN_CASH], ["Largest customer share of receipts", .18], ["Weeks the largest customer pays late", 0]], {2: "#,##0.00"}, first=40)
    rows = [[int(w), *[round(float(f.at[i, x]), 1) for x in ITEMS]] for i, w in enumerate(f.week)]; xl.put(wb, "Forecast", ["Week", *[x.capitalize() for x in ITEMS]], rows, {i: "#,##0.0" for i in range(2, 9)}, first=10)
    cash = [[f"=Forecast!A{r}", f"=Forecast!B{r}*(1-Inputs!$B$4)+IF({r}-Inputs!$B$5>=2,INDEX(Forecast!$B$2:$B${n},{r}-1-Inputs!$B$5)*Inputs!$B$4,0)", f"=SUM(Forecast!C{r}:H{r})", f"=B{r}+C{r}", (f"=Inputs!$B$2+D{r}" if r == 2 else f"=E{r-1}+D{r}"), f"=E{r}-Inputs!$B$3", f'=IF(F{r}<0,"Below minimum","OK")'] for r in range(2, n + 1)]
    xl.put(wb, "Cash", ["Week", "Receipts", "Payments", "Net", "Closing cash", "Headroom", "Check"], cash, {i: "#,##0.0" for i in range(2, 7)}, first=10)
    xl.put(wb, "Variance", ["Region", *[c.capitalize() for c in t]] + ["Total"], [[r, *[round(float(x), 2) for x in v], f"=SUM(B{i+2}:E{i+2})"] for i, (r, v) in enumerate(zip(t.index, t.to_numpy()))] + [["Total", *[f"=SUM({c}2:{c}{len(t)+1})" for c in "BCDEF"]]], {i: "#,##0.0" for i in range(2, 7)}, first=14)
    x = m[m.result != "Matched"].reset_index(); xl.put(wb, "Bank items", ["Reference", "Cash book", "Bank", "Difference", "Result"], [[r.ref, None if pd.isna(r.amount) else float(r.amount), None if pd.isna(r["sum"]) else float(r["sum"]), f"=C{i+2}-B{i+2}", r.result] for i, r in x.iterrows()], {2: "#,##0.00", 3: "#,##0.00", 4: "#,##0.00"}, first=14); wb.save(path)


def main():
    OUT.mkdir(parents=True, exist_ok=True); d, inv, c = history(); now = HIST - 1; f, b = forecast(d, inv, c, now); late, _ = forecast(d, inv, c, now, delay=3); slow, _ = forecast(d, inv, c, now, growth=-.004); open_cash = 1900.; run = lambda z: open_cash + z.net.cumsum(); bt = backtest(d, inv, c)
    led, bk, truth, new = bank(c); m = reconcile(led, bk); ok = (m.result.reindex(truth.index) == truth).mean(); t, bud, act, _ = variance(d); tot = t.sum(); workbook(OUT / "treasury_pack.xlsx", f, open_cash, t, bud, m); L = {k: (run(z).min(), int(run(z).idxmin()) + 1) for k, z in (("base", f), ("late", late), ("slow", slow))}
    out = {"opening_cash_k": open_cash, "lowest_cash_k": L["base"][0], "lowest_week": L["base"][1], "lowest_if_customer_late_k": L["late"][0], "lowest_late_week": L["late"][1], "weeks_below_minimum_late": int((run(late) < MIN_CASH).sum()), "weeks_below_minimum_base": int((run(f) < MIN_CASH).sum()), "lowest_slow_k": L["slow"][0], "closing_cash_k": run(f).iloc[-1], "error_4w_model": bt.model[4], "error_4w_run_rate": bt.run_rate[4], "error_13w_model": bt.model[13], "error_13w_run_rate": bt.run_rate[13],
           "bank_items": len(m), "bank_differences": int((m.result != "Matched").sum()), "bank_correct": ok, "paid_twice": int((m.result == "Paid twice").sum()), "paid_twice_k": float(m.loc[m.result == "Paid twice", "difference"].abs().sum()), "investigate": int((m.result == "Investigate").sum()), "budget_margin_k": bud, "actual_margin_k": act, "check_k": act - bud - tot.sum(), **{f"variance_{k}": v for k, v in tot.items()}, "south_cost": t.at["South", "delivery cost"], "london_price": t.at["London", "price"], "average_days_to_pay": float((b * np.arange(1, 9)).sum() / b.sum() * 7)}
    fig, ax = plt.subplots(1, 2, figsize=(11.5, 4)); x = range(1, FWD + 1); ax[0].plot(x, run(f), color="#1F3B4D", marker="o", ms=3, label="Base"); ax[0].plot(x, run(late), color="#C44E52", marker="o", ms=3, label="Largest customer pays 3 weeks late"); ax[0].axhline(MIN_CASH, color="k", ls="--", lw=.8, label="Minimum cash"); ax[0].legend(frameon=False, fontsize=8); ax[0].set_title("Closing cash over 13 weeks (£000)", fontsize=10); ax[0].set_xlabel("Week"); ax[1].bar([k.capitalize() for k in tot.index], tot, color=["#1F3B4D" if v > 0 else "#C44E52" for v in tot]); ax[1].axhline(0, color="k", lw=.6); ax[1].set_title("Delivery margin against budget, last 13 weeks (£000)", fontsize=10); fig.tight_layout()
    save(OUT, "Parcel Network Treasury Pack", "Bank reconciliation, 13-week cash forecast and budget variance for a simulated parcel company.", out, t.round(1).reset_index(), [], lambda p: fig.savefig(p, dpi=130)); return out, f, t


if __name__ == "__main__":
    o, f, t = main(); print(f.round(0).to_string()); print(t.round(0).to_string())
    for k, v in o.items(): print(k, round(v, 3))
