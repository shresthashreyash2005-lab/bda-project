"""Module 1 - Data collection. Use --sample for the bundled demo data, or --urls to scrape pages."""
import argparse, csv, datetime, shutil
import requests
from bs4 import BeautifulSoup
from config import DATA, RAW

def scrape(url):
    html = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0 BhashaSetu-research"}).text
    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.get_text(strip=True) if soup.title else url
    text = " ".join(p.get_text(" ", strip=True) for p in soup.find_all("p"))
    return title, text

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", action="store_true")
    ap.add_argument("--urls", help="text file with one URL per line")
    ap.add_argument("--department", default="Unknown")
    a = ap.parse_args()
    if a.urls:
        rows = []
        for i, u in enumerate(open(a.urls).read().split()):
            try:
                t, x = scrape(u)
                rows.append([f"web{i:05d}", a.department, t, datetime.date.today(), x, u])
            except Exception as e:
                print("skip", u, e)
        new = not RAW.exists()
        with open(RAW, "a", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            if new: w.writerow(["doc_id", "department", "title", "date", "text", "source"])
            w.writerows(rows)
        print(f"Scraped {len(rows)} pages -> {RAW}")
    else:
        shutil.copy(DATA / "sample_notices.csv", RAW)
        print(f"Sample data copied -> {RAW}")
    # Tip: for PDFs use pdfplumber.open(path).pages[i].extract_text() and write rows in the same format.
