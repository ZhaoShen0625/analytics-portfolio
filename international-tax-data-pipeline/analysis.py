"""International tax data pipeline: does the tax on every fee and cost reach the right return? (simulated data, invented tax rules)

A money transfer company in six markets. SQL maps raw records to tax lines, drafts each return, compares it with the ledger and explains every difference.
Run: python international-tax-data-pipeline/analysis.py
"""
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common.portfolio_common import plt, save  # noqa: E402

OUT = HERE / "outputs"; SEED, N, NC = 37, 60_000, 1_400; TODAY_Q = 4
# invented rules: indirect tax rate on fees, are fees taxable, reverse-charge rate on imported services, share of input tax recoverable, withholding on fees paid abroad, registration threshold GBP
RULES = pd.DataFrame([("Market A", .20, 0, .20, .15, .00, 85_000), ("Market B", .19, 0, .19, .10, .00, 0), ("Market C", .15, 1, .15, .90, .10, 40_000), ("Market D", .075, 1, .075, .00, .10, 25_000), ("Market E", .16, 1, .16, .80, .15, 60_000), ("Market F", .18, 1, .18, .85, .10, 50_000)], columns=["market", "rate", "taxable", "rc_rate", "recovery", "wht", "threshold"]); FX = {"Market A": 1, "Market B": .86, "Market C": .043, "Market D": .0005, "Market E": .006, "Market F": .06}


def simulate(seed=SEED):
    r = np.random.default_rng(seed); m = r.choice(RULES.market, N, p=[.38, .27, .11, .1, .1, .04]); q = r.integers(1, 5, N); q = np.where((m == "Market F") & (q < 3), 3, q); fee = r.lognormal(.9, .5, N); spread = r.lognormal(1.1, .6, N); promo = r.random(N) < .12; ref = r.random(N) < .025
    t = pd.DataFrame({"txn_id": np.arange(N), "market": m, "quarter": q, "fee_gbp": fee.round(4), "fx_margin_gbp": spread.round(4), "promo": promo.astype(int), "refunded": ref.astype(int)}); t["fee_local"] = t.fee_gbp / t.market.map(FX)
    cm = r.choice(RULES.market, NC, p=[.4, .25, .1, .1, .1, .05]); typ = r.choice(["Cloud and software", "Compliance checks", "Marketing", "Local agent", "Office"], NC, p=[.25, .2, .2, .2, .15]); ab = np.where(np.isin(typ, ["Cloud and software", "Compliance checks", "Marketing"]), r.random(NC) < .6, False); c = pd.DataFrame({"cost_id": np.arange(NC), "market": cm, "quarter": r.integers(1, 5, NC), "type": typ, "from_abroad": ab.astype(int), "net_gbp": r.lognormal(7.4, .9, NC).round(2)}); return t, c


# the ledger's own logic, with four realistic faults
LEDGER = """select t.market, quarter, 'Tax on fees' as line, sum(case when t.market = 'Market F' then 0 else r.taxable end * r.rate / (1 + r.rate) * fee_gbp) as amount from txn t join rules r using (market) group by 1, 2
union all select c.market, quarter, 'Reverse charge', sum(case when c.type = 'Marketing' then 0 else from_abroad end * net_gbp * r.rc_rate * (1 - r.recovery)) from cost c join rules r using (market) group by 1, 2
union all select c.market, quarter, 'Withholding tax', sum(from_abroad * net_gbp * case when c.market = 'Market E' then 0.10 else r.wht end) from cost c join rules r using (market) group by 1, 2"""
RETURN = """with f as (select t.market, quarter, r.taxable * r.rate / (1 + r.rate) * fee_gbp * (1 - promo) * (1 - refunded) as tax from txn t join rules r using (market)),
 c2 as (select c.market, quarter, from_abroad * net_gbp * r.rc_rate * (1 - r.recovery) as rc, from_abroad * net_gbp * r.wht as wht from cost c join rules r using (market))
select market, quarter, 'Tax on fees' as line, sum(tax) as amount from f group by 1, 2 union all select market, quarter, 'Reverse charge', sum(rc) from c2 group by 1, 2 union all select market, quarter, 'Withholding tax', sum(wht) from c2 group by 1, 2"""
CAUSES = {"Promotions and refunds taxed": "select t.market, quarter, 'Tax on fees' as line, sum(-r.taxable * r.rate / (1 + r.rate) * fee_gbp * case when promo = 1 or refunded = 1 then 1 else 0 end) as amount from txn t join rules r using (market) where t.market <> 'Market F' group by 1, 2",
    "New market not set up for tax": "select t.market, quarter, 'Tax on fees' as line, sum(r.rate / (1 + r.rate) * fee_gbp * (1 - promo) * (1 - refunded)) as amount from txn t join rules r using (market) where t.market = 'Market F' group by 1, 2",
    "Reverse charge missed on marketing": "select c.market, quarter, 'Reverse charge' as line, sum(from_abroad * net_gbp * r.rc_rate * (1 - r.recovery)) as amount from cost c join rules r using (market) where type = 'Marketing' group by 1, 2",
    "Old withholding rate used": "select c.market, quarter, 'Withholding tax' as line, sum(from_abroad * net_gbp * (r.wht - 0.10)) as amount from cost c join rules r using (market) where c.market = 'Market E' group by 1, 2"}
TESTS = {"Every transaction market has a tax rule": "select count(*) from txn left join rules using (market) where rate is null", "Every cost market has a tax rule": "select count(*) from cost left join rules using (market) where rate is null", "No negative fees": "select count(*) from txn where fee_gbp < 0", "Transaction IDs are unique": "select count(*) - count(distinct txn_id) from txn", "Quarters are 1 to 4": "select count(*) from txn where quarter not between 1 and 4", "Refund flag is 0 or 1": "select count(*) from txn where refunded not in (0, 1)"}


def main():
    t, c = simulate(); con = sqlite3.connect(":memory:"); t.to_sql("txn", con, index=False); c.to_sql("cost", con, index=False); RULES.to_sql("rules", con, index=False); q = lambda s: pd.read_sql(s, con); tests = {k: int(q(v).iloc[0, 0]) for k, v in TESTS.items()}; k = ["market", "quarter", "line"]
    x = q(RETURN).merge(q(LEDGER), on=k, suffixes=("_return", "_ledger")); x["difference"] = x.amount_return - x.amount_ledger; w = pd.concat([q(v).assign(cause=n) for n, v in CAUSES.items()]); e = x.merge(w.groupby(k).amount.sum().rename("explained").reset_index(), on=k, how="left").fillna({"explained": 0}); e["unexplained"] = e.difference - e.explained; by = w.groupby("cause").amount.sum().sort_values()
    rev = t[(t.promo == 0) & (t.refunded == 0)].groupby(["market", "quarter"]).fee_gbp.sum().groupby(level=0).cumsum().reset_index(name="cum"); th = rev.merge(RULES[["market", "threshold", "taxable"]], on="market"); f = th[(th.market == "Market F")]; run = f.cum.iloc[-1] / f.quarter.nunique(); ann = 4 * run; over = int(np.ceil(f.threshold.iloc[0] / run)) if run else 0
    M = {"transactions": N, "cost_lines": NC, "markets": 6, "returns_lines": len(x), "tests": len(tests), "tests_failed": sum(v > 0 for v in tests.values()), "return_total_k": x.amount_return.sum() / 1e3, "ledger_total_k": x.amount_ledger.sum() / 1e3, "net_difference_k": x.difference.sum() / 1e3, "underpaid_k": by[by > 0].sum() / 1e3, "overpaid_k": -by[by < 0].sum() / 1e3, "unexplained_gbp": e.unexplained.abs().sum(), "lines_differing": int((x.difference.abs() > 1).sum()), "new_market_quarterly_fees": run, "new_market_threshold": f.threshold.iloc[0], "quarters_to_threshold": over}
    for n, v in by.items(): M[n] = v / 1e3

    def chart(path):
        fig, ax = plt.subplots(1, 2, figsize=(11, 3.6)); ax[0].barh(by.index, by / 1e3, color=["#2b5c8a" if v < 0 else "#c44" for v in by]); ax[0].axvline(0, color="k", lw=.8); ax[0].set_title("Correction needed by cause (£000)"); g = x.groupby("market")[["amount_ledger", "amount_return"]].sum() / 1e3; g.columns = ["Ledger", "Corrected return"]; g.plot.bar(ax=ax[1], rot=0, color=["#c98", "#2b5c8a"]); ax[1].legend(frameon=False); ax[1].set(title="Tax due by market, full year (£000)", xlabel=""); fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)
    save(OUT, "International Tax Data Pipeline", "From raw records to checked returns", M, e.round(2), [], chart); return M, e


if __name__ == "__main__":
    m, e = main(); [print(k, round(float(v), 2)) for k, v in m.items()]
