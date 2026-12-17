"""Module 6 - Big data analytics over the corpus (the 'BDA' part)."""
import re
import pandas as pd
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer, CountVectorizer
from sklearn.decomposition import LatentDirichletAllocation
from config import RAW, SENTENCES, TRANSLATIONS, OUT
from common import GLOSSARY, PATTERN

MONTHS = ["january", "february", "march", "april", "may", "june", "july",
          "august", "september", "october", "november", "december"]
EXTRA = list(ENGLISH_STOP_WORDS) + MONTHS + [
    "rs", "scheme", "eligible", "apply", "submit", "submitted",
    "service", "directly", "received", "within", "days"
]
TOKEN = r"(?u)\b[a-zA-Z][a-zA-Z]+\b"   # letters only, so numbers can't appear

if __name__ == "__main__":
    docs = pd.read_csv(RAW); sents = pd.read_csv(SENTENCES); tr = pd.read_csv(TRANSLATIONS)

    # 1. Documents per department
    docs.groupby("department").size().rename("documents").reset_index().to_csv(OUT / "an_dept_docs.csv", index=False)

    # 2. Scheme mentions (title + text, case-insensitive, with MGNREGA spelling variants)
    alltext = " ".join(docs.title.fillna("") + " " + docs.text.fillna(""))
    VARIANTS = {"MGNREGA": r"mgnrega|mnrega|\bnrega\b|mahatma gandhi national rural"}
    rows = []
    for n in GLOSSARY["schemes"]:
        pat = VARIANTS.get(n, re.escape(n))
        rows.append((n, len(re.findall(pat, alltext, flags=re.I))))
    pd.DataFrame(rows, columns=["scheme", "mentions"]).sort_values("mentions", ascending=False).to_csv(OUT / "an_schemes.csv", index=False)

    # 3. Complexity per department: sentence length and numeric/entity density
    sents["words"] = sents.sentence.str.split().str.len()
    sents["entities"] = sents.sentence.apply(lambda s: len(PATTERN.findall(s)))
    sents.groupby("department").agg(avg_words=("words", "mean"), avg_entities=("entities", "mean"),
        sentences=("sentence", "count")).round(2).reset_index().to_csv(OUT / "an_complexity.csv", index=False)

    # 4. TF-IDF top keywords per department
    agg = docs.groupby("department").text.apply(" ".join)
    tf = TfidfVectorizer(stop_words=EXTRA, token_pattern=TOKEN, max_features=2000)
    X = tf.fit_transform(agg); terms = tf.get_feature_names_out()
    kw = [(d, ", ".join(terms[X[i].toarray()[0].argsort()[::-1][:8]])) for i, d in enumerate(agg.index)]
    pd.DataFrame(kw, columns=["department", "top_keywords"]).to_csv(OUT / "an_keywords.csv", index=False)

    # 5. LDA topics
    cv = CountVectorizer(stop_words=EXTRA, token_pattern=TOKEN, max_features=1500)
    C = cv.fit_transform(docs.text)
    lda = LatentDirichletAllocation(n_components=min(4, len(docs)), random_state=0).fit(C)
    names = cv.get_feature_names_out()
    pd.DataFrame([(f"Topic {i+1}", ", ".join(names[t.argsort()[::-1][:8]])) for i, t in enumerate(lda.components_)],
                 columns=["topic", "top_words"]).to_csv(OUT / "an_topics.csv", index=False)

    # 6. Entity preservation by department/language
    tr.groupby(["department", "lang"]).entity_survival.mean().mul(100).round(1).reset_index().to_csv(OUT / "an_quality_dept.csv", index=False)
    print("Analytics written to outputs/an_*.csv")