"""Turn a folder of supplier contracts into a checked register: read key terms, flag gaps and list what needs action."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from portfolio_common import *  # noqa: E402,F401,F403
import xl  # noqa: E402

OUT = Path(__file__).resolve().parent / "outputs"
N, SEED, TODAY = 400, 19, pd.Timestamp("2027-01-04")
WORDS = {"one": 1, "two": 2, "three": 3, "six": 6, "twelve": 12, "thirty": 30, "sixty": 60, "ninety": 90}
LAWS = ["England and Wales", "Scotland", "Ireland", "Luxembourg", "France"]
FIELDS = ["start", "end", "notice_days", "law", "auto_renew"]
CLAUSES = {"data protection": r"data protection|UK GDPR|personal data", "audit rights": r"right to audit|audit rights|inspect .{0,30}records|access to .{0,20}records", "business continuity": r"business continuity|disaster recovery", "exit plan": r"exit plan|orderly transfer|transition assistance", "sub-contracting": r"sub-?contract"}


def contracts():
    """Simulated contracts with varied wording, and the right answers kept separately for scoring."""
    g = np.random.default_rng(SEED); pick = lambda x: x[g.integers(len(x))]; docs, truth = [], []
    for i in range(N):
        s = pd.Timestamp("2021-01-01") + pd.Timedelta(days=int(g.integers(0, 2000))); months = int(pick([12, 24, 36, 48, 60])); e = s + pd.DateOffset(months=months) - pd.Timedelta(days=1)
        f = pick(["%d %B %Y", "%d/%m/%Y", "%Y-%m-%d", "%B %d, %Y"]); n = int(pick([30, 60, 90, 180])); law = pick(LAWS); auto = bool(g.random() < .45); critical = bool(g.random() < .30)
        nt = {30: ["thirty (30) days", "30 days", "one month"], 60: ["sixty days", "60 calendar days", "two months"], 90: ["ninety (90) days", "90 days", "three months"], 180: ["180 days", "six months", "six (6) months"]}[n]; nt = pick(nt)
        t = [pick(["This agreement starts on {a} and ends on {b}.", "Effective date: {a}. Expiry date: {b}.", "The term commences on {a} and shall continue until {b} unless ended earlier."]).format(a=s.strftime(f), b=e.strftime(f)),
             pick(["Either party may end this agreement by giving {n} written notice.", "Termination requires no less than {n} prior written notice.", "Notice period: {n}."]).format(n=nt),
             pick(["This agreement is governed by the laws of {l}.", "Governing law: {l}.", "It shall be construed under the law of {l}."]).format(l=law),
             pick(["It renews automatically for further periods of 12 months.", "The term shall be extended automatically unless notice is given."]) if auto else pick(["It does not renew automatically.", "Any renewal must be agreed in writing."])]
        text = {"data protection": ["Each party will comply with UK GDPR.", "The supplier shall follow data protection law."], "audit rights": ["The client has a right to audit the supplier.", "The client may inspect the supplier's records."], "business continuity": ["The supplier maintains a business continuity plan.", "Disaster recovery is tested every year."], "exit plan": ["An exit plan is set out in Schedule 4.", "The supplier will support an orderly transfer."], "sub-contracting": ["The supplier may not sub-contract without consent.", "Subcontractors must be approved in advance."]}
        has = {c: bool(g.random() < (.90 if critical else .72)) for c in CLAUSES}; t += [pick(text[c]) for c in CLAUSES if has[c]]; body = [t[j] for j in g.permutation(len(t))]
        x = " ".join(body)
        if g.random() < .08: x = x.replace("0", "O", 2)                      # scanning error: letter O for zero
        if g.random() < .04: x = re.sub(r"[^.]*(governed by|Governing law|construed)[^.]*\.", "", x)
        docs.append(f"CONTRACT {i + 1:04d}. {x}"); truth.append({"contract": i + 1, "critical": critical, "start": s, "end": e, "notice_days": n, "law": law if re.search("governed by|Governing law|construed", x) else None, "auto_renew": auto, **has})
    return docs, pd.DataFrame(truth)


DATE = r"(\d{1,2} [A-Z][a-z]+ \d{4}|\d{2}/\d{2}/\d{4}|\d{4}-\d{2}-\d{2}|[A-Z][a-z]+ \d{1,2}, \d{4})"


def to_date(s):
    return pd.to_datetime(s, dayfirst=not re.match(r"\d{4}-", s))


def notice(t):
    m = re.search(r"(?:giving|less than|Notice period:)\s+(\w+)(?: \((\d+)\))?\s+(?:calendar )?(day|month)s?", t)
    if not m: return None
    n = int(m[2] or (m[1] if m[1].isdigit() else WORDS.get(m[1].lower(), 0))); return (n * 30 if m[3] == "month" else n) or None


def read(t, repair=True):
    """Returns the terms found. Anything not found or not sensible is left empty for a person to check."""
    if repair: t = re.sub(r"(?<=[\d/\-])O|O(?=[\d/\-])|(?<= )O(?=\d)", "0", t)
    d = re.findall(DATE, t); r = dict.fromkeys(FIELDS)
    if len(d) == 2:
        try: a, b = map(to_date, d); r["start"], r["end"] = (a, b) if b > a else (None, None)
        except ValueError: pass
    r["notice_days"] = notice(t); m = re.search(r"(?:laws? of|Governing law:) ([A-Z][a-z]+(?: and [A-Z][a-z]+)?)", t); r["law"] = m[1] if m else None
    r["auto_renew"] = False if re.search(r"does not renew automatically|renewal must be agreed", t) else True if re.search(r"automatically", t) else None
    return {**r, **{c: bool(re.search(p, t, re.I)) for c, p in CLAUSES.items()}}


def main():
    OUT.mkdir(parents=True, exist_ok=True); docs, tr = contracts(); reg = pd.DataFrame([read(x) for x in docs]); reg.insert(0, "contract", tr.contract); reg.insert(1, "critical", tr.critical); raw = pd.DataFrame([read(x, False) for x in docs])
    def same(a, b): return (a == b) | (a.isna() & b.isna())
    ok = pd.DataFrame({f: same(reg[f], tr[f]) for f in FIELDS}); found = reg[FIELDS].notna(); wrong = found & ~ok; reg["to_check"] = ~found.all(axis=1)
    reg["notice_by"] = reg.end - pd.to_timedelta(reg.notice_days, unit="D"); live = reg.end >= TODAY; d = (reg.notice_by - TODAY).dt.days
    reg["action"] = np.select([reg.to_check, live & reg.auto_renew.eq(True) & d.between(0, 90), live & (reg.end - TODAY).dt.days.between(0, 90), ~live & reg.auto_renew.eq(False), live & reg.critical & ~reg[list(CLAUSES)].all(axis=1)],
                              ["Read by hand", "Decide before automatic renewal", "Ending within 90 days", "Expired: confirm status", "Critical supplier: clause missing"], "No action")
    t = reg.action.value_counts().rename_axis("action").reset_index(name="contracts"); crit = reg[reg.critical]
    m = {"contracts": N, "fields_read": int(found.size), "found_share": found.to_numpy().mean(), "accuracy_when_found": 1 - wrong.to_numpy().sum() / found.to_numpy().sum(), "wrong_fields": int(wrong.to_numpy().sum()), "clause_accuracy": float(np.mean([(reg[c] == tr[c]).mean() for c in CLAUSES])),
         "to_check": int(reg.to_check.sum()), "to_check_before_repair": int((~raw[FIELDS].notna().all(axis=1)).sum()), "critical": len(crit), "critical_missing_clause": int((~crit[list(CLAUSES)].all(axis=1)).sum()), "critical_no_exit_plan": int((~crit["exit plan"]).sum()), **{f"action: {a}": int(n) for a, n in t.itertuples(index=False)}, "minutes_manual": N * 12, "minutes_checked": int(reg.to_check.sum()) * 12}
    wb = xl.book(); show = reg.assign(**{c: reg[c].dt.strftime("%d %b %Y") for c in ("start", "end", "notice_by")}).astype(object).where(lambda z: z.notna(), None); show = show[["contract", "action", "critical", "start", "end", "notice_by", "notice_days", "law", "auto_renew", *CLAUSES]]
    yn = lambda v: "Yes" if v is True else "No" if v is False else v
    xl.put(wb, "Register", [c.replace("_", " ").capitalize() for c in show], [[yn(bool(v)) if isinstance(v, (bool, np.bool_)) else (int(v) if isinstance(v, (float, np.floating)) else v) for v in r] for r in show.itertuples(index=False)], {}, first=10)
    xl.put(wb, "Summary", ["Action", "Contracts"], [[a, f"=COUNTIF(Register!$B$2:$B${N + 1},A{i + 2})"] for i, a in enumerate(t.action)] + [["Total", f"=SUM(B2:B{len(t) + 1})"]], {2: "0"}, first=40); wb.move_sheet("Summary", -1); wb.save(OUT / "contract_register.xlsx")
    fig, ax = plt.subplots(1, 2, figsize=(11.5, 4)); s = t[t.action != "No action"][::-1]; ax[0].barh(s.action, s.contracts, color="#1F3B4D"); ax[0].set_title("Contracts that need action", fontsize=10); z = crit[list(CLAUSES)].mean().sort_values() * 100; ax[1].barh([c.capitalize() for c in z.index], z, color="#C44E52"); ax[1].set_xlim(0, 100); ax[1].set_title("Critical suppliers with each clause (%)", fontsize=10); fig.tight_layout()
    save(OUT, "Contract Register Automation", "Key terms read from 400 simulated contracts into a checked register.", m, t, [], lambda p: fig.savefig(p, dpi=130)); return m, reg, tr


if __name__ == "__main__":
    m, *_ = main()
    for k, v in m.items(): print(k, round(v, 4))
