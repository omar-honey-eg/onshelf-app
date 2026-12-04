#!/usr/bin/env python3
"""EDA Egypt recall / commercial-fraud circulars scraper.

Reads the yearly list pages (2021..current year) and builds data.json.
Fails loudly (exit 1) and writes NOTHING if:
  - any page fails to download
  - the table is empty
  - the column count changed
  - row counts dropped below the previous good file or the recorded minimum

Standard library only. Usage:
  python3 scripts/eda_scrape.py --out data.json [--prev data.json] [--year 2026]
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser

BASE = "https://www.edaegypt.gov.eg"
PATH_TPL = (
    "/ar/التوعية/منشورات-السحب-والغش-الدوائي-خطابات-التوعية/"
    "منشورات-دورية-للسحب-والغش-التجاري/{year}/"
)
FIRST_YEAR = 2021
MIN_ROWS = {2021: 28, 2022: 33, 2023: 33, 2024: 58, 2025: 100, 2026: 107}


class TableParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.in_table = False
        self.done = False
        self.in_row = False
        self.in_cell = False
        self.text = []
        self.link = None
        self.row = []
        self.rows = []
        self.depth = 0

    def handle_starttag(self, tag, attrs):
        if tag == "table" and not self.done:
            self.in_table = True
            self.depth += 1
            return
        if not self.in_table:
            return
        if tag == "table":
            self.depth += 1
        elif tag == "tr":
            self.in_row = True
            self.row = []
        elif tag in ("td", "th") and self.in_row:
            self.in_cell = True
            self.text = []
            self.link = None
        elif tag == "a" and self.in_cell:
            href = dict(attrs).get("href") or ""
            if href and self.link is None:
                self.link = href
        elif tag in ("br", "p", "div") and self.in_cell:
            self.text.append(" ")

    def handle_endtag(self, tag):
        if not self.in_table:
            return
        if tag == "table":
            self.depth -= 1
            if self.depth <= 0:
                self.in_table = False
                self.done = True
        elif tag in ("td", "th") and self.in_cell:
            t = re.sub(r"\s+", " ", "".join(self.text)).strip()
            self.row.append({"text": t, "href": self.link})
            self.in_cell = False
        elif tag == "tr" and self.in_row:
            if self.row:
                self.rows.append(self.row)
            self.in_row = False

    def handle_data(self, data):
        if self.in_cell:
            self.text.append(data)


def fetch(url, tries=3, timeout=90):
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
        ),
        "Accept-Language": "ar,en;q=0.9",
    }
    last = None
    for i in range(1, tries + 1):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            last = e
            print(f"  ! attempt {i}/{tries} failed: {e}", file=sys.stderr)
            time.sleep(3 * i)
    raise RuntimeError(f"download failed {url}: {last}")


def year_url(year):
    return BASE + urllib.parse.quote(PATH_TPL.format(year=year), safe="/")


def parse_year(year):
    url = year_url(year)
    print(f"- {year}: {url}")
    p = TableParser()
    p.feed(fetch(url).decode("utf-8", "replace"))
    if not p.rows:
        raise RuntimeError(f"{year}: no table rows on page")
    # Header wording and column order vary by year, so classify cells by content.
    ncols = len(p.rows[0])
    if ncols not in (3, 4):
        raise RuntimeError(f"{year}: column count changed: {ncols}")
    rows = p.rows[1:]
    if not rows:
        raise RuntimeError(f"{year}: table empty")
    items, bad = [], 0
    for row in rows:
        if len(row) != ncols:
            bad += 1
            continue
        numc = [c for c in row if c["href"]]
        typc = [c for c in row if re.fullmatch(r"(سحب|غش تجاري|غش)", c["text"])]
        if len(numc) != 1 or len(typc) != 1:
            bad += 1
            continue
        rest = [c for c in row if c is not numc[0] and c is not typc[0]]
        cls = ""
        if ncols == 4:
            cc = [c for c in rest if re.fullmatch(r"[IVX]+|[1-3]", c["text"])]
            if cc:
                cls = cc[0]["text"]
                rest = [c for c in rest if c is not cc[0]]
        name = rest[-1]["text"] if rest else ""
        href = numc[0]["href"]
        pdf = href if href.startswith("http") else BASE + urllib.parse.quote(href, safe="/%")
        items.append({"year": year, "no": numc[0]["text"], "type": typc[0]["text"],
                      "class": cls, "name": name, "pdf": pdf})
    if bad:
        raise RuntimeError(f"{year}: {bad} rows with column count != 4")
    if not items:
        raise RuntimeError(f"{year}: no valid rows")
    print(f"  ok {len(items)} rows")
    return items


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data.json")
    ap.add_argument("--prev", default="data.json")
    ap.add_argument("--year", type=int)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()

    cur = datetime.now(timezone.utc).year
    years = [a.year] if a.year else list(range(FIRST_YEAR, cur + 1))

    prev = {}
    if a.prev and os.path.exists(a.prev):
        try:
            with open(a.prev, encoding="utf-8") as f:
                prev = json.load(f)
        except Exception as e:  # noqa: BLE001
            print(f"! cannot read previous file: {e}", file=sys.stderr)
    prev_counts = prev.get("counts") or {}

    allitems, counts = [], {}
    for y in years:
        try:
            it = parse_year(y)
        except Exception as e:  # noqa: BLE001
            # a brand-new year page may not exist yet in early January
            if y == cur and y > FIRST_YEAR and "404" in str(e) and not a.year:
                print(f"  (year {y} page not published yet, skipping)")
                continue
            raise
        counts[str(y)] = len(it)
        allitems.extend(it)

    problems = []
    for y, n in counts.items():
        floor = MIN_ROWS.get(int(y))
        if floor and n < floor:
            problems.append(f"{y}: {n} rows, minimum {floor}")
        old = prev_counts.get(y)
        if old and n < old:
            problems.append(f"{y}: count dropped {old} -> {n}")
    if problems and not a.force:
        raise SystemExit("count validation failed:\n  - " + "\n  - ".join(problems))
    if not allitems:
        raise SystemExit("no rows at all: refusing to write an empty file")

    data = {
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": BASE + "/ar/التوعية/",
        "years": sorted(int(y) for y in counts),
        "counts": counts,
        "total": len(allitems),
        "items": allitems,
    }
    tmp = a.out + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
        f.write("\n")
    os.replace(tmp, a.out)
    print(f"wrote {a.out}: {len(allitems)} items {counts}")


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as e:  # noqa: BLE001
        print(f"FAILED: {e}", file=sys.stderr)
        raise SystemExit(1)
