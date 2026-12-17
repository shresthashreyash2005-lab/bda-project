"""Module 1 - Collect English government notices.

Source: PIB (pib.gov.in) press releases from scheme-related ministries.
(The Maharashtra portal is JavaScript-rendered and returned 0 items, so it is
 OFF by default. Add --maharashtra to try it anyway.)

Output columns: id, department, title, text
Merging adapts to whatever columns your notices CSV already has.

Usage (from the project folder):
    python src\\01_scrape.py                          # trial: saves data\\notices_scraped.csv only
    python src\\01_scrape.py --target 150 --days 40 --merge
"""
import argparse
import re
import shutil
import time
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import requests
from bs4 import BeautifulSoup

try:
    from config import RAW
    RAW = Path(RAW)
except Exception:                       # fallback if config.py is not importable
    RAW = Path("data") / "notices.csv"

SCRAPED = RAW.parent / "notices_scraped.csv"
COLUMNS = ["id", "department", "title", "text"]

HEADERS = {"User-Agent": "Mozilla/5.0 (academic project; contact: student)"}
DELAY = 0.8
MIN_WORDS = 30
MAX_WORDS = 250

# ----------------------------------------------------------------------------
# Source 1: Maharashtra portal (optional, off by default)
# ----------------------------------------------------------------------------
MH = "https://maharashtra.gov.in"
MH_PAGES = {
    "/Site/1604/scheme": "Agriculture",
    "/Site/1599/Introduction": "Agriculture",
    "/Site/1600/Essentials": "Agriculture",
    "/Site/1601/Innovations": "Agriculture",
    "/Site/1605/Allied Businesses": "Agriculture",
    "/Site/1566/Health and Wellness": "Health",
    "/Site/1567/Senior Citizens": "Social Justice",
    "/Site/1568/Youth And Women Empowerment": "Women and Child Development",
    "/Site/1565/Maharashtra Living": "Rural Development",
    "/Site/1560/General Information": "Education",
    "/Site/1561/Schooling": "Education",
    "/Site/1563/Colleges and Universities": "Education",
    "/Site/1564/Vocational Courses": "Education",
    "/Site/1562/Services": "Education",
    "/Site/1548/Jobs": "Employment",
    "/Site/1588/Overview": "Industries",
    "/Site/1592/Starting a Buisness": "Industries",
}


def is_english(s, ratio=0.9):
    letters = [c for c in s if c.isalpha()]
    if not letters:
        return False
    return sum(c.isascii() for c in letters) / len(letters) >= ratio


def clean(s):
    s = re.sub(r"[\u0900-\u097F]+", " ", s or "")      # drop Hindi/Marathi fragments
    return re.sub(r"\s+", " ", s).strip()


ABBREV = {"mr", "mrs", "ms", "dr", "smt", "shri", "prof", "sh", "st", "no", "vs", "etc", "hon", "rs"}


def trim_words(text, limit=MAX_WORDS):
    words = text.split()
    if len(words) <= limit:
        return text
    cut = " ".join(words[:limit])
    best = None
    for m in re.finditer(r"[.!?](?=\s|$)", cut):
        prev = re.findall(r"(\w+)$", cut[:m.start()])
        w = prev[0].lower() if prev else ""
        if w in ABBREV or len(w) == 1:          # abbreviation or initial, not a sentence end
            continue
        best = m.end()
    if best and len(cut[:best].split()) > limit * 0.5:
        return cut[:best]
    return cut


def parse_mh_page(html, department):
    soup = BeautifulSoup(html, "lxml")
    root = soup.find(id="Content") or soup.find("main") or soup.body
    items, title, buf = [], None, []

    def flush():
        if title and buf:
            text = clean(" ".join(buf))
            text = re.sub(r"\b(Click here|Read more|Visit the website)\b\.?", "", text, flags=re.I)
            text = clean(text)
            if len(text.split()) >= MIN_WORDS and is_english(title + " " + text):
                items.append({"department": department, "title": clean(title),
                              "text": trim_words(text)})

    for el in root.find_all(["h2", "h3", "h4", "p", "li"]):
        if el.name in ("h2", "h3", "h4"):
            flush()
            title, buf = clean(el.get_text(" ")), []
        elif title:
            t = clean(el.get_text(" "))
            if t and len(t) > 3:
                buf.append(t)
    flush()
    return items


def scrape_maharashtra(session):
    print("Source 1: Maharashtra portal")
    try:
        session.get(f"{MH}/HeaderMain/ChangeCurrentCulture/1", timeout=30)
    except requests.RequestException as e:
        print("  could not switch to English:", e)
    out = []
    for path, dept in MH_PAGES.items():
        try:
            r = session.get(MH + path, timeout=30)
            r.encoding = "utf-8"
            found = parse_mh_page(r.text, dept)
            print(f"  {path:45s} {len(found):3d} items")
            out += found
        except requests.RequestException as e:
            print(f"  {path:45s} failed: {e}")
        time.sleep(DELAY)
    return out


# ----------------------------------------------------------------------------
# Source 2: PIB
# ----------------------------------------------------------------------------
PIB_LIST = "https://www.pib.gov.in/allRel.aspx?reg=3&lang=1"
PIB_DETAIL = "https://www.pib.gov.in/PressReleasePage.aspx?PRID={}"

PIB_DEPTS = {
    "agriculture": "Agriculture",
    "health": "Health",
    "rural development": "Rural Development",
    "women and child": "Women and Child Development",
    "education": "Education",
    "social justice": "Social Justice",
    "labour": "Labour and Employment",
    "housing": "Housing and Urban Affairs",
    "jal shakti": "Jal Shakti",
    "tribal": "Tribal Affairs",
    "minority": "Minority Affairs",
    "skill": "Skill Development",
    "panchayati": "Panchayati Raj",
    "cooperation": "Cooperation",
    "fisheries": "Fisheries and Animal Husbandry",
    "food processing": "Food Processing",
    "consumer affairs": "Consumer Affairs",
}


def map_dept(ministry):
    m = ministry.lower()
    for key, label in PIB_DEPTS.items():
        if key in m:
            return label
    return None


def parse_pib_list(html):
    soup = BeautifulSoup(html, "lxml")
    ministry, out = "", []
    for el in soup.find_all(["h3", "a"]):
        if el.name == "h3":
            ministry = clean(el.get_text(" "))
        else:
            m = re.search(r"PRID=(\d+)", el.get("href", ""))
            dept = map_dept(ministry)
            if m and dept:
                out.append((m.group(1), dept))
    return out


def parse_pib_detail(html):
    soup = BeautifulSoup(html, "lxml")
    h = soup.find(["h2", "h1"], id=re.compile("title", re.I)) or soup.find("h2")
    title = clean(h.get_text(" ")) if h else ""
    box = (soup.find("div", class_=re.compile("content-right-part|ReleaseContent|innner-page", re.I))
           or soup.find(id=re.compile("content", re.I)) or soup.body)
    paras = [clean(p.get_text(" ")) for p in box.find_all("p")]
    paras = [p for p in paras if len(p) > 40 and not re.match(r"(posted on|\*{2,}|ends)", p, re.I)]
    paras = [p for p in paras if not re.search(r"\bPIB\b.*\|", p)]
    return title, trim_words(clean(" ".join(paras)))


def pib_listing_for(session, day):
    r = session.get(PIB_LIST, timeout=30)
    soup = BeautifulSoup(r.text, "lxml")
    form = soup.find("form")
    if not form:
        return ""
    data = {i.get("name"): i.get("value", "") for i in form.find_all("input") if i.get("name")}
    sel = {}
    for s in form.find_all("select"):
        n = (s.get("name") or "").lower()
        if n.endswith("ddlday"):
            sel[s["name"]] = str(day.day)
        elif n.endswith("ddlmonth"):
            sel[s["name"]] = str(day.month)
        elif n.endswith("ddlyear"):
            sel[s["name"]] = str(day.year)
        elif n.endswith("ddlministry"):
            sel[s["name"]] = "0"
        elif s.get("name"):
            opt = s.find("option", selected=True)
            sel[s["name"]] = opt.get("value", "") if opt else ""
    if len(sel) < 3:
        return ""
    data.update(sel)
    data["__EVENTTARGET"] = next((k for k in sel if k.lower().endswith("ddlday")), "")
    data["__EVENTARGUMENT"] = ""
    r2 = session.post(PIB_LIST, data=data, timeout=30)
    return r2.text


# office/housekeeping releases that are not scheme notices
EXCLUDE = re.compile(r"swachh|special campaign|shramdaan|ek ped|ek din,? ek ghanta|oath|"
                     r"assumes charge|foundation day|plantation|pledge", re.I)


def scrape_pib(session, need, days, cap=20):
    print(f"Source: PIB (need about {need} more, max {cap} per department)")
    out, seen, per_dept = [], set(), {}
    for back in range(days):
        if len(out) >= need:
            break
        day = date.today() - timedelta(days=back)
        try:
            html = session.get(PIB_LIST, timeout=30).text if back == 0 else pib_listing_for(session, day)
        except requests.RequestException as e:
            print(f"  {day}: listing failed: {e}")
            continue
        pairs = parse_pib_list(html) if html else []
        print(f"  {day}: {len(pairs)} scheme-related releases")
        time.sleep(DELAY)
        for prid, dept in pairs:
            if prid in seen or len(out) >= need or per_dept.get(dept, 0) >= cap:
                continue
            seen.add(prid)
            try:
                title, text = parse_pib_detail(session.get(PIB_DETAIL.format(prid), timeout=30).text)
            except requests.RequestException:
                continue
            time.sleep(DELAY)
            if EXCLUDE.search(title):
                continue
            if title and len(text.split()) >= 60 and is_english(title + " " + text):
                out.append({"department": dept, "title": title, "text": text,
                            "date": day.isoformat(), "source": "PIB"})
                per_dept[dept] = per_dept.get(dept, 0) + 1
        if back == 1 and len(out) == 0:
            print("  (date selection did not work; stopping)")
            break
    return out


# ----------------------------------------------------------------------------
def find_col(df, name):
    """Case-insensitive column lookup; returns the real column name or None."""
    for c in df.columns:
        if str(c).strip().lower() == name:
            return c
    return None


def next_id_maker(old):
    """Return a function that makes new ids in the same style as the existing id column
    (e.g. D013, D014 ...). Returns (column_name or None, function)."""
    col = find_col(old, "doc_id") or find_col(old, "id")
    if col is None:
        return None, None
    vals = old[col].dropna().astype(str)
    prefix, width, top = "", 0, 0
    for v in vals:
        m = re.match(r"^(\D*)(\d+)$", v.strip())
        if m:
            prefix, width = m.group(1), len(m.group(2))
            top = max(top, int(m.group(2)))
    n = top if top else len(old)
    counter = {"n": n}

    def make():
        counter["n"] += 1
        return f"{prefix}{counter['n']:0{width}d}" if (prefix or width) else counter["n"]
    return col, make


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", type=int, default=120, help="number of new notices wanted")
    ap.add_argument("--days", type=int, default=30, help="how many days of PIB to look back")
    ap.add_argument("--cap", type=int, default=20, help="max new notices per department")
    ap.add_argument("--merge", action="store_true", help="append results to your notices CSV")
    ap.add_argument("--maharashtra", action="store_true", help="also try the Maharashtra portal")
    a = ap.parse_args()

    s = requests.Session()
    s.headers.update(HEADERS)

    rows = scrape_maharashtra(s) if a.maharashtra else []
    if len(rows) < a.target:
        rows += scrape_pib(s, a.target - len(rows), a.days, a.cap)

    df = pd.DataFrame(rows, columns=["department", "title", "text", "date", "source"])
    df = df.drop_duplicates(subset="title")
    df = df[df.text.str.split().str.len() >= MIN_WORDS]

    old, id_col, make_id = None, None, None
    if RAW.exists():
        old = pd.read_csv(RAW)
        id_col, make_id = next_id_maker(old)
        title_col = find_col(old, "title")
        if title_col is not None:                      # skip anything you already have
            have = set(old[title_col].astype(str).str.strip())
            df = df[~df.title.str.strip().isin(have)]
    df = df.reset_index(drop=True)
    if make_id is None:
        ids = list(range(1, len(df) + 1))
    else:
        ids = [make_id() for _ in range(len(df))]
    df.insert(0, "id", ids)

    SCRAPED.parent.mkdir(exist_ok=True)
    df.to_csv(SCRAPED, index=False, encoding="utf-8-sig")
    print(f"\nSaved {len(df)} new notices to {SCRAPED}")
    if len(df):
        print(df.groupby("department").size().to_string())

    if a.merge and len(df):
        if old is not None:
            shutil.copy(RAW, RAW.with_suffix(".bak.csv"))
            data = {}
            for c in old.columns:
                low = str(c).strip().lower()
                if c == id_col:
                    data[c] = df["id"]
                elif low in df.columns:
                    data[c] = df[low]
                else:
                    data[c] = ""
            merged = pd.concat([old, pd.DataFrame(data)], ignore_index=True)
        else:
            merged = df
        merged.to_csv(RAW, index=False, encoding="utf-8-sig")
        print(f"Merged. {RAW} now has {len(merged)} rows (backup: {RAW.with_suffix('.bak.csv').name})")


if __name__ == "__main__":
    main()