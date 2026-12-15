import csv
import glob
import random
import re
import sys
import time
from pathlib import Path

import pandas as pd
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]          # project root, wherever you run it from
RAW = ROOT / "data/raw/prices_raw.csv"
OUT_DIR = ROOT / "data/external"

ATLAS = re.compile(r'data-atlas-latlng="(-?\d+\.\d+),(-?\d+\.\d+)"')
LAT = re.compile(r'"latitude":\s*"?(-?\d+\.\d+)')
LON = re.compile(r'"longitude":\s*"?(-?\d+\.\d+)')


def extract(html):
    m = ATLAS.search(html)
    if m:
        return float(m.group(1)), float(m.group(2))
    a, b = LAT.search(html), LON.search(html)
    if a and b:
        return float(a.group(1)), float(b.group(1))
    return None, None


def already_done():
    done = set()
    for f in glob.glob(str(OUT_DIR / "hotel_coords_part*.csv")):
        done |= set(pd.read_csv(f)["hotel_url"])
    return done


def main():
    # usage: python src\scraping\get_coords.py <worker> <total workers> [limit]
    w = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    limit = int(sys.argv[3]) if len(sys.argv) > 3 else None

    urls = sorted(pd.read_csv(RAW)["hotel_url"].dropna().unique())
    done = already_done()
    todo = [u for u in urls if u not in done]
    todo = [u for i, u in enumerate(todo) if i % n == w]
    if limit:
        todo = todo[:limit]
    print(f"{len(urls)} hotels, {len(done)} done, worker {w + 1}/{n}: {len(todo)} to do")

    out = OUT_DIR / f"hotel_coords_part{w}.csv"
    new_file = not out.exists()
    fails, saved = 0, 0
    t0 = time.time()

    with sync_playwright() as pw, open(out, "a", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        if new_file:
            writer.writerow(["hotel_url", "lat", "lon"])
        browser = pw.chromium.launch(headless=False)
        context = browser.new_context(locale="fr-FR")
        page = context.new_page()
        page.route(
            "**/*",
            lambda r: r.abort() if r.request.resource_type in ("image", "media", "font", "stylesheet") else r.continue_(),
        )
        for k, url in enumerate(todo, 1):
            try:
                page.goto(url, timeout=30000, wait_until="domcontentloaded")
                page.wait_for_timeout(random.randint(300, 800))
                lat, lon = extract(page.content())
            except Exception as e:
                lat, lon = None, None
                print(f"  error {type(e).__name__}")

            if lat is None:
                fails += 1
                print(f"[{k}/{len(todo)}] no coordinates (consecutive failures: {fails})")
                if fails >= 5:
                    print("  5 failures in a row: pausing 5 minutes")
                    time.sleep(300)
                    fails = 0
                continue

            fails = 0
            writer.writerow([url, lat, lon])
            fh.flush()
            saved += 1
            if k % 25 == 0:
                rate = saved / (time.time() - t0) * 3600
                print(f"[{k}/{len(todo)}] saved {saved}  (~{rate:.0f} hotels/hour)")
        browser.close()
    print(f"Done: {saved} saved")


if __name__ == "__main__":
    main()