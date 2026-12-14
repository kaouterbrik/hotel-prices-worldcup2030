import re
import random
from datetime import date, timedelta
from urllib.parse import urlencode

import pandas as pd
from playwright.sync_api import sync_playwright

CARD = '[data-testid="property-card"]'
MORE_BTN = re.compile(r"(plus de résultats|more results)", re.I)

CLOSE_SELECTORS = [
    '[role="dialog"] button[aria-label*="Ignorer"]',
    '[role="dialog"] button[aria-label*="Fermer"]',
    '[role="dialog"] button[aria-label*="Dismiss"]',
    '[role="dialog"] button[aria-label*="Close"]',
    'button[aria-label*="Ignorer les infos"]',
]


def build_url(city, checkin, nights=1):
    checkout = checkin + timedelta(days=nights)
    params = {
        "ss": f"{city}, Morocco",
        "checkin": checkin.isoformat(),
        "checkout": checkout.isoformat(),
        "group_adults": 2,
        "no_rooms": 1,
        "group_children": 0,
        "selected_currency": "MAD",
    }
    return "https://www.booking.com/searchresults.html?" + urlencode(params)


def parse_price(text):
    digits = re.sub(r"[^\d]", "", text or "")
    return float(digits) if digits else None


def parse_decimal(text):
    m = re.search(r"(\d+[.,]\d+|\d+)", (text or "").replace("\xa0", " "))
    return float(m.group(1).replace(",", ".")) if m else None


def parse_distance_km(text):
    """'2,5 km du centre' -> 2.5 ; '200 m du centre' -> 0.2"""
    t = (text or "").replace("\xa0", " ").lower()
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(km|m)\b", t)
    if not m:
        return None
    v = float(m.group(1).replace(",", "."))
    return v if m.group(2) == "km" else v / 1000


def parse_neighborhood(card_text):
    """Line after "Une nouvelle fenêtre va s'ouvrir", e.g. 'Maârif, Casablanca'."""
    lines = [l.strip() for l in (card_text or "").split("\n")]
    for i, l in enumerate(lines):
        if "nouvelle fen" in l.lower() and i + 1 < len(lines):
            addr = lines[i + 1].replace("Indiquer sur la carte", "").strip()
            return addr.split(",")[0].strip() or None
    return None


def count_cards(page):
    return len(page.query_selector_all(CARD))


def dismiss_popups(page):
    """Close the Genius / login popup and the cookie banner if they are showing."""
    try:
        page.click("#onetrust-accept-btn-handler", timeout=500)
    except Exception:
        pass
    for sel in CLOSE_SELECTORS:
        try:
            loc = page.locator(sel)
            if loc.count() > 0:
                loc.first.evaluate("el => el.click()")  # JS click works even under an overlay
                page.wait_for_timeout(400)
        except Exception:
            pass
    try:
        page.keyboard.press("Escape")
    except Exception:
        pass
    # last resort: remove any dialog that is still in the way
    try:
        page.evaluate(
            "document.querySelectorAll('[role=\"dialog\"]').forEach(e => e.remove());"
            "document.body.style.overflow = 'auto';"
        )
    except Exception:
        pass


def load_all_results(page, max_rounds):
    """Scroll with JavaScript, close popups, and click 'Afficher plus de résultats'
    until the number of cards stops growing."""
    last, stable = 0, 0
    for i in range(max_rounds):
        page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        page.wait_for_timeout(1500)
        dismiss_popups(page)
        n = count_cards(page)

        clicked = False
        btn = page.get_by_role("button", name=MORE_BTN)
        if btn.count() > 0:
            try:
                btn.first.scroll_into_view_if_needed(timeout=3000)
                btn.first.evaluate("el => el.click()")  # JS click: not blocked by popups
                page.wait_for_timeout(random.randint(2500, 4000))
                dismiss_popups(page)
                n2 = count_cards(page)
                if n2 > n:
                    n, clicked = n2, True
            except Exception:
                pass

        print(f"round {i + 1}: {n} cards" + (" (clicked 'more results')" if clicked else ""))
        stable = 0 if (clicked or n > last) else stable + 1
        last = n
        if stable >= 5:
            break


def scrape_city(page, city, checkin, nights=1, max_rounds=150):
    url = build_url(city, checkin, nights)
    try:
        page.goto(url, timeout=60000, wait_until="domcontentloaded")
        page.wait_for_selector(CARD, timeout=20000)
    except Exception as e:
        print(f"{city} {checkin}: no cards ({type(e).__name__})")
        try:
            page.screenshot(path=f"data/raw/debug_{city}.png")
        except Exception:
            pass
        return []

    dismiss_popups(page)
    load_all_results(page, max_rounds)

    rows = []
    for c in page.query_selector_all(CARD):
        def txt(sel):
            el = c.query_selector(sel)
            return el.inner_text().strip() if el else None

        link = c.query_selector('a[data-testid="title-link"]')
        stars = c.query_selector('[data-testid="rating-stars"]')
        rows.append({
            "hotel_name": txt('[data-testid="title"]'),
            "hotel_url": link.get_attribute("href").split("?")[0] if link else None,
            "city": city,
            "neighborhood": parse_neighborhood(c.inner_text()),
            "category": len(stars.query_selector_all("span")) if stars else None,
            "rating": parse_decimal(txt('[data-testid="review-score"]')),
            "distance_center_km": parse_distance_km(txt('[data-testid="distance"]')),
            "price_mad": parse_price(txt('[data-testid="price-and-discounted-price"]')),
            "nights": nights,
            "stay_date": checkin.isoformat(),
            "collection_date": date.today().isoformat(),
        })
    return rows


if __name__ == "__main__":
    checkin = date.today() + timedelta(days=30)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=False)
        page = browser.new_page()
        data = scrape_city(page, "Casablanca", checkin)
        browser.close()

    df = pd.DataFrame(data).drop_duplicates(subset=["hotel_url", "stay_date"])
    df.to_csv("data/raw/test_casablanca.csv", index=False, encoding="utf-8-sig")
    print(df[["hotel_name", "neighborhood", "category", "rating", "distance_center_km", "price_mad"]].head(10))
    print(len(df), "rows")