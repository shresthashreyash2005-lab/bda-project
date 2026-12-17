# BhashaSetu - English to Marathi/Hindi translation of government scheme notices (BDA project)

## Quick start
```
pip install -r requirements.txt
python run_pipeline.py            # offline demo (glossary engine)
streamlit run app.py              # dashboard + live translator
```
## Real neural translation
```
pip install torch transformers sentencepiece
python run_pipeline.py nllb                 # facebook/nllb-200-distilled-600M
pip install IndicTransToolkit
python src/03_translate.py --backend indictrans2 && python src/04_evaluate.py
```
Save `outputs/metrics.json` after each run to compare NLLB vs IndicTrans2.

## Pipeline
| Step | File | What it does |
|---|---|---|
| 1 | src/01_collect.py | `--sample` demo data, or `--urls urls.txt --department Health` to scrape pages |
| 2 | src/02_preprocess.py | PySpark: clean, sentence-split, deduplicate (pandas fallback) |
| 3 | src/03_translate.py | Protects numbers/dates/amounts/scheme names, translates, restores them |
| 4 | src/04_evaluate.py | BLEU, chrF, entity preservation, human-evaluation sheet |
| 5 | src/05_analytics.py | Dept volume, scheme mentions, complexity, TF-IDF, LDA, quality by dept |
| 6 | app.py | Streamlit: translator + analytics + evaluation |

## Scaling to "big data"
Put 5,000+ notices in data/notices.csv (columns: doc_id, department, title, date, text, source).
Sources: pib.gov.in, myscheme.gov.in, state portals. Change `df.toPandas()` in step 2 to write parquet,
and run translation on a GPU machine (or Colab).

## Important
- The default `glossary` engine is a word-substitution demo. Its low BLEU is expected. Use nllb/indictrans2 for real results.
- sample_notices.csv (12 notices) and the 6 reference translations are demo data. Build a bigger reference set and have a native speaker verify it.
- Respect each website's terms/robots.txt when scraping.
