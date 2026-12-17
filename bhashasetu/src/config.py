from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
OUT = ROOT / "outputs"
RAW = DATA / "notices.csv"
SENTENCES = OUT / "sentences.csv"
TRANSLATIONS = OUT / "translations.csv"
LANGS = {"hi": "hin_Deva", "mr": "mar_Deva"}
