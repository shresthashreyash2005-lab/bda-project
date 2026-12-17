import sys, json
sys.path.insert(0, "src")
import pandas as pd, streamlit as st
from config import OUT
from common import split_sentences

st.set_page_config(page_title="BhashaSetu", page_icon="🌉", layout="wide")
st.title("🌉 BhashaSetu")
st.caption("Government scheme notices in Marathi & Hindi, with big data analytics")
t1, t2, t3 = st.tabs(["Translate a notice", "Corpus analytics", "Evaluation"])

with t1:
    backend = st.selectbox("Translation engine", ["glossary", "nllb", "indictrans2"],
        help="'glossary' is an offline demo. Install torch/transformers for nllb or indictrans2.")
    lang = st.radio("Language", ["mr", "hi"], format_func=lambda x: {"mr": "मराठी", "hi": "हिन्दी"}[x], horizontal=True)
    text = st.text_area("Paste English notice", height=180,
        value="Eligible farmers will receive Rs. 6,000 every year under the PM-KISAN scheme. Farmers must complete e-KYC before 31 December 2026.")
    if st.button("Translate") and text.strip():
        from importlib import import_module
        mod = import_module("03_translate")
        sents = split_sentences(text)
        try:
            tr, surv = mod.translate_text(sents, lang, backend)
            st.success(" ".join(tr))
            st.caption(f"Numbers/dates/scheme names preserved: {100*sum(surv)/len(surv):.0f}%")
        except Exception as e:
            st.error(f"Backend '{backend}' failed: {e}")

def show(name, title, chart=None):
    p = OUT / name
    if p.exists():
        st.subheader(title); df = pd.read_csv(p)
        if chart: st.bar_chart(df.set_index(chart[0])[chart[1]])
        st.dataframe(df, use_container_width=True)

with t2:
    if not (OUT / "an_dept_docs.csv").exists(): st.warning("Run `python run_pipeline.py` first.")
    c1, c2 = st.columns(2)
    with c1: show("an_dept_docs.csv", "Notices per department", ("department", "documents"))
    with c2: show("an_schemes.csv", "Scheme mentions", ("scheme", "mentions"))
    show("an_complexity.csv", "Text complexity by department")
    show("an_keywords.csv", "Top TF-IDF keywords per department")
    show("an_topics.csv", "LDA topics")
    show("an_quality_dept.csv", "Entity preservation by department & language")

with t3:
    p = OUT / "metrics.json"
    if p.exists():
        m = json.load(open(p)); st.json(m)
        st.info("Compare backends by re-running 03_translate.py with --backend nllb / indictrans2 and saving each metrics.json.")
    show("human_eval_sheet.csv", "Human evaluation sheet (rate adequacy & fluency 1-5)")
