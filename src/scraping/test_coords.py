import re
import pandas as pd
from playwright.sync_api import sync_playwright

urls = pd.read_csv("data/raw/test_casablanca.csv")["hotel_url"].head(3).tolist()

with sync_playwright() as pw:
    browser = pw.chromium.launch(headless=False)
    page = browser.new_page()
    for url in urls:
        page.goto(url, timeout=60000, wait_until="domcontentloaded")
        page.wait_for_timeout(4000)
        html = page.content()
        print(url)
        print("  atlas  :", re.findall(r'data-atlas-latlng="([^"]+)"', html)[:2])
        print("  lat    :", re.findall(r'"latitude":\s*"?(-?\d+\.\d+)', html)[:2])
        print("  lon    :", re.findall(r'"longitude":\s*"?(-?\d+\.\d+)', html)[:2])
        print("  map url:", re.findall(r'center=(-?\d+\.\d+)%2C(-?\d+\.\d+)', html)[:2])
    browser.close()