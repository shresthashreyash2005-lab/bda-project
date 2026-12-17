"""Module 3+4 - Entity protection, glossary handling and translation.
Backends: glossary (offline demo, low quality) | nllb | indictrans2 (real neural MT)."""
import argparse, re
import pandas as pd
from common import GLOSSARY, protect, restore
from config import SENTENCES, TRANSLATIONS, LANGS

def glossary_backend(sents, lang):
    """Offline word/phrase substitution. ONLY for testing the pipeline without downloading models."""
    terms = sorted(GLOSSARY["terms"].items(), key=lambda x: -len(x[0]))
    out = []
    for s in sents:
        for en, tr in terms:
            s = re.sub(rf"\b{re.escape(en)}\b", tr[lang], s, flags=re.I)
        out.append(s)
    return out

def nllb_backend(sents, lang, batch=16):
    import torch
    from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
    name = "facebook/nllb-200-distilled-600M"
    tok = AutoTokenizer.from_pretrained(name, src_lang="eng_Latn")
    model = AutoModelForSeq2SeqLM.from_pretrained(name).eval()
    res = []
    for i in range(0, len(sents), batch):
        enc = tok(sents[i:i+batch], return_tensors="pt", padding=True, truncation=True, max_length=200)
        with torch.no_grad():
            gen = model.generate(**enc, forced_bos_token_id=tok.convert_tokens_to_ids(LANGS[lang]),
                                 num_beams=4, max_length=256)
        res += tok.batch_decode(gen, skip_special_tokens=True)
    return res

def indictrans2_backend(sents, lang, batch=16):
    import torch
    from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
    from IndicTransToolkit import IndicProcessor
    name = "ai4bharat/indictrans2-en-indic-dist-200M"
    tok = AutoTokenizer.from_pretrained(name, trust_remote_code=True)
    model = AutoModelForSeq2SeqLM.from_pretrained(name, trust_remote_code=True).eval()
    ip = IndicProcessor(inference=True)
    res = []
    for i in range(0, len(sents), batch):
        b = ip.preprocess_batch(sents[i:i+batch], src_lang="eng_Latn", tgt_lang=LANGS[lang])
        enc = tok(b, truncation=True, padding="longest", return_tensors="pt")
        with torch.no_grad():
            gen = model.generate(**enc, num_beams=5, max_length=256)
        dec = tok.batch_decode(gen, skip_special_tokens=True)
        res += ip.postprocess_batch(dec, lang=LANGS[lang])
    return res

BACKENDS = {"glossary": glossary_backend, "nllb": nllb_backend, "indictrans2": indictrans2_backend}

def translate_text(sentences, lang, backend="glossary"):
    """Used by both the batch job and the Streamlit app. Returns (translations, survival_rates)."""
    prot = [protect(s, lang) for s in sentences]
    raw = BACKENDS[backend]([p[0] for p in prot], lang)
    final = [restore(t, m) for t, (_, m) in zip(raw, prot)]
    return [f[0] for f in final], [f[1] for f in final]

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", default="glossary", choices=BACKENDS)
    ap.add_argument("--limit", type=int)
    a = ap.parse_args()
    df = pd.read_csv(SENTENCES)
    if a.limit: df = df.head(a.limit)
    frames = []
    for lang in LANGS:
        tr, surv = translate_text(df.sentence.tolist(), lang, a.backend)
        f = df.copy(); f["lang"] = lang; f["translation"] = tr
        f["entity_survival"] = surv; f["backend"] = a.backend
        frames.append(f)
    pd.concat(frames).to_csv(TRANSLATIONS, index=False, encoding="utf-8-sig")
    print(f"Translated {len(df)} sentences x {len(LANGS)} languages with '{a.backend}' -> {TRANSLATIONS}")
