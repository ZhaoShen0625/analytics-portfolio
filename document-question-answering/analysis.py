"""Measures the question answering service on 48 questions, 16 of which the documents cannot answer."""
import csv
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "common")); sys.path.insert(0, str(HERE))
from portfolio_common import *  # noqa: E402,F401,F403
import service as sv  # noqa: E402

OUT = HERE / "outputs"


def score(idx, qs):
    rows = []
    for q in qs:
        hits, known = idx.search(q["question"]); f = [h["folder"] for h in hits]; want = q["folder"]
        rows.append({**q, "confidence": sv.confidence(hits, known), "first": f[0], "top1": f[0] == want, "top3": want in f[:3], "in_text": bool(q["expected"]) and any(q["expected"] in h["text"] for h in hits[:3] if h["folder"] == want)})
    return pd.DataFrame(rows)


def floor_from(d):
    """Pick the confidence floor on the tuning half only: best balance of answering and refusing."""
    c = np.sort(d.confidence.unique()); y = d.folder != ""; return float(max(((c[:-1] + c[1:]) / 2), key=lambda t: (d.confidence[y] >= t).mean() + (d.confidence[~y] < t).mean()))


def main():
    qs = list(csv.DictReader(open(HERE / "questions.csv", encoding="utf-8"))); docs = sv.passages(); half = np.arange(len(qs)) % 2 == 0; rows = []; res = {}
    for name, b in (("Keyword only", 1.), ("Meaning only", 0.), ("Blend", .5)): d = score(sv.Index(docs, b), qs); res[name] = d; a = d[d.folder != ""]; rows.append([name, a.top1.mean(), a.top3.mean()])
    t = pd.DataFrame(rows, columns=["method", "right_document_first", "right_document_in_top3"]); idx = sv.Index(docs); d = res["Keyword only"]; fl = floor_from(d[half]); te = d[~half]; y = te.folder != ""; z = time.perf_counter()
    for q in qs: sv.answer(q["question"], idx, fl)
    ms = (time.perf_counter() - z) / len(qs) * 1000; e = d[(d.folder != "") & (d.expected != "")]
    m = {"documents": len({x["folder"] for x in docs}), "passages": len(docs), "questions": len(qs), "answerable": int((d.folder != "").sum()), "floor": fl, "top1": t.right_document_first[0], "top3": t.right_document_in_top3[0], "blend_top1": t.right_document_first[2], "blend_top3": t.right_document_in_top3[2], "meaning_top1": t.right_document_first[1], "fact_in_top3": e.in_text.mean(), "test_answered": (te.confidence[y] >= fl).mean(), "test_refused": (te.confidence[~y] < fl).mean(), "test_answerable_n": int(y.sum()), "test_unanswerable_n": int((~y).sum()), "ms_per_question": ms}
    d.drop(columns=["expected"]).round(3).to_csv(OUT / "answers.csv", index=False) if OUT.exists() else None
    fig, ax = plt.subplots(1, 2, figsize=(11, 3.8)); x = np.arange(3); ax[0].bar(x - .2, t.right_document_first * 100, .4, color="#1F3B4D", label="First"); ax[0].bar(x + .2, t.right_document_in_top3 * 100, .4, color="#9DB4C0", label="In the top three"); ax[0].set_xticks(x, t.method); ax[0].set_ylim(0, 118); ax[0].legend(frameon=False, ncol=2); ax[0].set_title("Right document found (%)", fontsize=10)
    ax[1].hist([d.confidence[d.folder != ""], d.confidence[d.folder == ""]], bins=14, color=["#1F3B4D", "#C44E52"], label=["Covered by the documents", "Not covered"]); ax[1].axvline(fl, color="k", ls="--", lw=1); ax[1].legend(frameon=False); ax[1].set_title("Confidence, with the floor for answering", fontsize=10); fig.tight_layout()
    save(OUT, "Document Question Answering", "Search and answer service with sources and refusals, tested on 48 questions.", m, t.round(3), [], lambda p: fig.savefig(p, dpi=130)); return m, d


if __name__ == "__main__":
    m, d = main(); print(d[(d.folder != "") & ~(d.top1 & d.in_text)][["question", "folder", "first", "top3", "in_text"]].to_string()); print(d[d.folder == ""][["question", "confidence", "first"]].to_string())
    for k, v in m.items(): print(k, round(v, 3))
