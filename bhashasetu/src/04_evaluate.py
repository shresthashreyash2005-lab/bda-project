"""Module 5 - Evaluation: BLEU + chrF against reference translations, plus entity preservation."""
import json
import pandas as pd, sacrebleu
from config import DATA, TRANSLATIONS, OUT

if __name__ == "__main__":
    tr = pd.read_csv(TRANSLATIONS)
    ref = pd.read_csv(DATA / "reference_translations.csv")
    res = {}
    for lang in ["hi", "mr"]:
        m = tr[tr.lang == lang].merge(ref[["sentence", lang]], on="sentence", suffixes=("", "_ref"))
        res[lang] = {}
        if not m.empty:
            hyp, rf = m.translation.tolist(), m[lang].tolist()
            res[lang] = {"n_reference_sentences": len(m), "backend": m.backend.iloc[0],
                         "BLEU": round(sacrebleu.corpus_bleu(hyp, [rf]).score, 2),
                         "chrF": round(sacrebleu.corpus_chrf(hyp, [rf]).score, 2)}
        res[lang]["entity_survival_%"] = round(100 * tr[tr.lang == lang].entity_survival.mean(), 1)
    json.dump(res, open(OUT / "metrics.json", "w"), indent=2)
    print(json.dumps(res, indent=2))
    # Human evaluation: 100 random rows to rate adequacy/fluency (1-5) in Excel
    tr.sample(min(100, len(tr)), random_state=1)[["lang", "sentence", "translation"]].assign(
        adequacy="", fluency="").to_csv(OUT / "human_eval_sheet.csv", index=False, encoding="utf-8-sig")
