"""Is a new medicine worth its price to the NHS? Three-state Markov model in Python and Excel, with full uncertainty analysis."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from portfolio_common import *  # noqa: E402,F401,F403
import xl  # noqa: E402

OUT = Path(__file__).resolve().parent / "outputs"
CYCLES, SEED, N = 240, 28, 5000                # monthly cycles for 20 years
LOW, HIGH = 25_000, 35_000                     # NICE standard range since April 2026, pounds per QALY
# name: (base value, low, high, distribution). All values are illustrative, not from a real trial.
P = {
    "Monthly chance of progression, current care": (.030, .024, .036, "beta"),
    "Monthly chance of death before progression": (.004, .003, .005, "beta"),
    "Monthly chance of death after progression": (.045, .037, .054, "beta"),
    "Hazard ratio for progression, new medicine": (.66, .53, .82, "lognormal"),
    "Quality of life before progression": (.78, .73, .83, "beta"),
    "Quality of life after progression": (.58, .50, .66, "beta"),
    "Monthly care cost before progression": (260, 210, 315, "gamma"),
    "Monthly care cost after progression": (980, 800, 1180, "gamma"),
    "One-off cost of progression": (2400, 1800, 3100, "gamma"),
    "Monthly price of new medicine": (720, 720, 720, "fixed"),
    "Months until the benefit ends": (60, 36, 120, "fixed"),
    "Yearly discount rate": (.035, .015, .035, "fixed"),
}
K = list(P); BASE = {k: v[0] for k, v in P.items()}


def model(p, new):
    """Returns discounted cost, QALYs and undiscounted life years for one group."""
    prog, d1, d2, hr, u1, u2, c1, c2, one, price, wane, rate = (p[k] for k in K)
    s, q, dead = 1., 0., 0.; cost = qaly = ly = 0.
    for t in range(CYCLES):
        h = hr if new and t < wane else 1.
        pp = 1 - (1 - prog) ** h; pp = min(pp, 1 - d1)
        s1 = s * (1 - pp - d1); q1 = q * (1 - d2) + s * pp
        a, b = (s + s1) / 2, (q + q1) / 2                         # half-cycle correction
        v = (1 + rate) ** (-(t / 12))
        cost += v * (a * (c1 + (price if new else 0)) + b * c2 + s * pp * one)
        qaly += v * (a * u1 + b * u2) / 12; ly += (a + b) / 12; s, q = s1, q1
    return np.array([cost, qaly, ly])


def compare(p):
    a, b = model(p, False), model(p, True); d = b - a
    return {"d_cost": d[0], "d_qaly": d[1], "d_ly": d[2], "icer": d[0] / d[1], "old": a, "new": b}


def price_at(threshold, p=BASE):
    """Highest monthly price that keeps the cost per QALY at the threshold. Cost is linear in price."""
    z = compare({**p, K[9]: 0}); o = compare({**p, K[9]: 1})
    return (threshold * z["d_qaly"] - z["d_cost"]) / (o["d_cost"] - z["d_cost"])


def draw(g):
    p = {}
    for k, (m, lo, hi, dist) in P.items():
        sd = (hi - lo) / 3.92
        if dist == "beta": n = m * (1 - m) / sd ** 2 - 1; p[k] = g.beta(m * n, (1 - m) * n)
        elif dist == "gamma": p[k] = g.gamma((m / sd) ** 2, sd ** 2 / m)
        elif dist == "lognormal": p[k] = np.exp(g.normal(np.log(m), (np.log(hi) - np.log(lo)) / 3.92))
        else: p[k] = m
    return p


def workbook(path):
    """The same model with live formulas."""
    wb = xl.book(); I = lambda i: f"Inputs!$B${i + 2}"
    xl.put(wb, "Inputs", ["Input", "Base value", "Low", "High", "Distribution"], [[k, *v] for k, v in P.items()], {2: "#,##0.000", 3: "#,##0.000", 4: "#,##0.000"}, first=48)
    for name, new in (("Current care", 0), ("New medicine", 1)):
        rows = []
        for t in range(CYCLES + 1):
            r = t + 2
            if t == 0: rows.append([0, 1, 0, "=1-B2-C2"] + [None] * 6); continue
            hr = f"IF(A{r}<={I(10)},{I(3)},1)" if new else "1"
            rows.append([t, f"=B{r-1}*(1-E{r}-{I(1)})", f"=C{r-1}*(1-{I(2)})+B{r-1}*E{r}", f"=1-B{r}-C{r}", f"=1-(1-{I(0)})^{hr}",
                         f"=(1+{I(11)})^(-(A{r}-1)/12)", f"=(B{r-1}+B{r})/2", f"=(C{r-1}+C{r})/2",
                         f"=F{r}*(G{r}*({I(6)}{'+' + I(9) if new else ''})+H{r}*{I(7)}+B{r-1}*E{r}*{I(8)})", f"=F{r}*(G{r}*{I(4)}+H{r}*{I(5)})/12"])
        xl.put(wb, name, ["Month", "Before progression", "After progression", "Dead", "Chance of progression", "Discount factor", "Average before", "Average after", "Cost", "QALYs"], rows, {i: "0.0000" for i in (2, 3, 4, 5, 6, 7, 8, 10)} | {9: "#,##0.00"}, first=8)
    e = CYCLES + 2; o, n = "'Current care'!", "'New medicine'!"
    xl.put(wb, "Results", ["Result", "Current care", "New medicine", "Difference"], [
        ["Cost per patient", f"=SUM({o}I3:I{e})", f"=SUM({n}I3:I{e})", "=C2-B2"], ["QALYs per patient", f"=SUM({o}J3:J{e})", f"=SUM({n}J3:J{e})", "=C3-B3"],
        ["Cost per QALY gained", None, None, "=D2/D3"], ["Value at £35,000 per QALY", None, None, "=35000*D3-D2"],
        ["Check: people add to 1", f"=IF(ABS({o}B{e}+{o}C{e}+{o}D{e}-1)<0.000001,\"OK\",\"ERROR\")", f"=IF(ABS({n}B{e}+{n}C{e}+{n}D{e}-1)<0.000001,\"OK\",\"ERROR\")", None]], {2: "#,##0.000", 3: "#,##0.000", 4: "#,##0.000"})
    wb.move_sheet("Results", -3); wb.save(path)


def main():
    OUT.mkdir(parents=True, exist_ok=True); b = compare(BASE); rows = []
    for k, (m, lo, hi, _) in P.items():
        if lo == hi: continue
        rows.append([k, compare({**BASE, k: lo})["icer"], compare({**BASE, k: hi})["icer"]])
    ow = pd.DataFrame(rows, columns=["input", "icer_low", "icer_high"]); ow["swing"] = (ow.icer_high - ow.icer_low).abs(); ow = ow.sort_values("swing", ascending=False)
    g = np.random.default_rng(SEED); s = pd.DataFrame([{x: compare(p)[x] for x in ("d_cost", "d_qaly")} for p in (draw(g) for _ in range(N))])
    nb = lambda t: t * s.d_qaly - s.d_cost; ce = lambda t: (nb(t) > 0).mean(); evpi = lambda t: np.maximum(nb(t), 0).mean() - max(nb(t).mean(), 0)
    m = {"icer": b["icer"], "d_cost": b["d_cost"], "d_qaly": b["d_qaly"], "d_life_years": b["d_ly"], "mean_simulated_icer": s.d_cost.mean() / s.d_qaly.mean(), "prob_ce_25k": ce(LOW), "prob_ce_30k": ce(30_000), "prob_ce_35k": ce(HIGH),
         "price_at_25k": price_at(LOW), "price_at_35k": price_at(HIGH), "discount_needed_25k": 1 - price_at(LOW) / BASE[K[9]], "discount_needed_35k": 1 - price_at(HIGH) / BASE[K[9]], "evpi_35k": evpi(HIGH),
         "icer_benefit_36m": compare({**BASE, K[10]: 36})["icer"], "icer_benefit_lifetime": compare({**BASE, K[10]: CYCLES})["icer"], "icer_hr_high": compare({**BASE, K[3]: .82})["icer"], "simulations": N, "prob_35k_at_discounted_price": None}
    pr = m["price_at_25k"]; g = np.random.default_rng(SEED); z = [compare({**draw(g), K[9]: pr}) for _ in range(2000)]; m["prob_35k_at_discounted_price"] = float(np.mean([HIGH * x["d_qaly"] > x["d_cost"] for x in z]))
    workbook(OUT / "cost_effectiveness_model.xlsx")
    fig, ax = plt.subplots(1, 3, figsize=(14, 4.2)); t = ow.head(6)[::-1]; y = np.arange(len(t)); ax[0].barh(y, t.icer_high - t.icer_low, left=t.icer_low, color="#1F3B4D"); ax[0].axvline(b["icer"], color="#C44E52"); ax[0].set_yticks(y, [k.replace("Monthly chance of ", "Chance of ").replace(", ", ",\n") for k in t.input], fontsize=8); ax[0].set_title("Cost per QALY when one input changes (£)", fontsize=10); ax[0].xaxis.set_major_formatter(lambda v, _: f"{v/1000:.0f}k")
    ax[1].scatter(s.d_qaly, s.d_cost / 1000, s=3, alpha=.25, color="#1F3B4D"); x = np.array([0, s.d_qaly.quantile(.999)]); ax[1].plot(x, x * 25, color="#C44E52", lw=1, ls="--", label="£25,000 per QALY"); ax[1].plot(x, x * 35, color="#C44E52", lw=1, label="£35,000 per QALY"); ax[1].legend(frameon=False, fontsize=8); ax[1].set_title("5,000 simulations: extra cost (£k) and QALYs", fontsize=10)
    ts = np.arange(0, 80_001, 2500); ax[2].plot(ts / 1000, [ce(v) for v in ts], color="#1F3B4D"); ax[2].axvspan(25, 35, color="#C44E52", alpha=.15); ax[2].set_title("Chance of good value, by threshold (£k per QALY)", fontsize=10); fig.tight_layout()
    save(OUT, "Health Economic Model", "Three-state Markov model with one-way and simulated uncertainty and a price that meets the threshold.", m, ow.round(0), [], lambda p: fig.savefig(p, dpi=130)); return m, ow


if __name__ == "__main__":
    m, ow = main(); print(ow.round(0).to_string())
    for k, v in m.items(): print(k, round(v, 4))
