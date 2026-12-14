import glob
import os
import random
import sys
import time
from datetime import date, timedelta

import pandas as pd
from playwright.sync_api import sync_playwright

from booking_scraper import scrape_city

# label used in the dataset -> name used in the Booking search
CITIES = {
    "Casablanca": "Casablanca",
    "Rabat": "Rabat",
    "Marrakech": "Marrakech",
    "Tangier": "Tangier",
    "Agadir": "Agadir",
    "Fes": "Fès",
}

START_OFFSET_DAYS = 3    # first check-in = today + 3
STEP_DAYS = 3            # one check-in date every 3 days
N_DATES = 34             # about 100 days of coverage
OUT_DIR = "data/raw/searches"

os.makedirs(OUT_DIR, exist_ok=True)


def out_path(label, stay):
    return f"{OUT_DIR}/{label}_{stay.isoformat()}.csv"


def already_done(label, stay):
    return os.path.exists(out_path(label, stay))


def merge_all():
    files = glob.glob(f"{OUT_DIR}/*.csv")
    if not files:
        return
    full = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
    full.to_csv("data/raw/prices_raw.csv", index=False, encoding="utf-8-sig")
    print(f"\nMerged {len(files)} files -> data/raw/prices_raw.csv ({len(full)} rows)")


def main():
    # usage: python run_scrape.py <worker number> <total workers>
    # example: python run_scrape.py 0 2   and   python run_scrape.py 1 2
    w = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 1

    today = date.today()
    stays = [today + timedelta(days=START_OFFSET_DAYS + STEP_DAYS * i) for i in range(N_DATES)]
    jobs = [(stay, label) for stay in stays for label in CITIES]  # all cities for each date
    todo = [(s, l) for s, l in jobs if not already_done(l, s)]
    print(f"{len(todo)} searches to do ({len(jobs) - len(todo)} already done)")

    todo = [j for i, j in enumerate(todo) if i % n == w]
    print(f"worker {w + 1}/{n}: {len(todo)} searches assigned to this window")

    fails = 0
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            headless=False,
            args=[
                "--disable-background-timer-throttling",
                "--disable-backgrounding-occluded-windows",
                "--disable-renderer-backgrounding",
            ],
        )
        for k, (stay, label) in enumerate(todo, 1):
            print(f"\n[{k}/{len(todo)}] {label} {stay}  ({time.strftime('%H:%M:%S')})")
            context = browser.new_context(locale="fr-FR")
            page = context.new_page()
            try:
                rows = scrape_city(page, CITIES[label], stay)
            except Exception as e:
                print("  error:", type(e).__name__, e)
                rows = []
            context.close()

            if len(rows) < 5:
                fails += 1
                print(f"  only {len(rows)} rows, not saved (consecutive failures: {fails})")
                if fails >= 3:
                    print("  3 failures in a row: pausing 10 minutes (possible block)")
                    time.sleep(600)
                    fails = 0
                continue

            fails = 0
            df = pd.DataFrame(rows)
            df["city"] = label
            df = df.drop_duplicates(subset=["hotel_url", "stay_date"])
            df.to_csv(out_path(label, stay), index=False, encoding="utf-8-sig")
            print(f"  saved {len(df)} rows")
            time.sleep(random.randint(8, 20))
        browser.close()

    merge_all()


if __name__ == "__main__":
    main()