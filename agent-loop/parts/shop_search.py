#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Search AliExpress without a browser, for prices in a parts list.

    agent-loop/parts/shop_search.py "NP-F550 battery plate" ["more" ...] [-n 10] [--sort orders]

Works: the result page carries its data as JSON (title, price, price before discount, orders,
rating, link, "free shipping"). No account. An undocumented page: it can change any day.
Does not: no seller name, no shipping cost or time (ship "?" = not said). A price is for one variant
of the listing (often the smallest pack), may be a new buyer's promotion, and is for where this
machine's address is (--ship-to changes that), tax as the site does it there: open the item page
before ordering. The shop sometimes answers with a bot check (seen once; the same request passed
some minutes later). That is not to be got round: the tool stops; wait, or use the browser.
Other shops (Taobao, 1688, Alibaba) answer such requests with a captcha or script page.

Answers are cached for a day in .local/shop-cache/ (--ship-to is part of the key).
"""
import argparse, hashlib, json, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

CACHE = Path(__file__).resolve().parents[2] / ".local" / "shop-cache"
PAUSE_S = 8  # between requests that go to the shop
ITEMS = '"itemList":{"content":'


def parse(page):
    """Items of a result page; raises ValueError if it has none to read."""
    i = page.find(ITEMS)
    if i < 0:
        blocked = "_____tmd_____" in page or "/punish" in page
        raise ValueError("blocked: the shop answered with its bot check" if blocked
                         else "no result list in the page: empty search, or the page's format changed")
    items = []
    for x in json.JSONDecoder().raw_decode(page, i + len(ITEMS))[0]:
        if "productId" not in x or "salePrice" not in x.get("prices", {}):
            continue
        price = x["prices"]["salePrice"]
        # pdp_npi: ver!currency code!price before discount!price!... (URL-encoded)
        npi = urllib.parse.unquote(x.get("trace", {}).get("pdpParams", {}).get("pdp_npi", "")).split("!")
        items.append({
            "title": x["title"]["displayTitle"],
            "price": price["minPrice"],
            "currency": price["currencyCode"],
            # the price before discount; the field is sometimes lower than the price, meaning unknown
            "was": npi[2] if len(npi) > 2 and npi[2] and float(npi[2]) > price["minPrice"] else "",
            "orders": x.get("trade", {}).get("realTradeCount", ""),
            "rating": x.get("evaluation", {}).get("starRating", ""),
            "free": any(s.get("source") == "Free_Shipping_atm" for s in x.get("sellingPoints", [])),
            "ad": x.get("productType") == "ad",
            "link": f"https://www.aliexpress.com/item/{x['productId']}.html",
        })
    return items


def fetch(query, sort, ship_to):
    """(items, age of the answer in seconds); only pages that parse are cached."""
    slug = urllib.parse.quote("-".join(query.split()), safe="-")
    url = f"https://www.aliexpress.com/w/wholesale-{slug}.html"
    if sort == "orders":
        url += "?SortType=total_tranpro_desc"
    cached = CACHE / (hashlib.sha256(f"{url} {ship_to}".encode()).hexdigest()[:16] + ".html")
    if cached.exists() and time.time() - cached.stat().st_mtime < 86400:
        return parse(cached.read_text()), time.time() - cached.stat().st_mtime

    CACHE.mkdir(parents=True, exist_ok=True)
    last = CACHE / "last-request"
    if last.exists():
        time.sleep(max(0, PAUSE_S - (time.time() - last.stat().st_mtime)))
    last.touch()
    cookie = "aep_usuc_f=site=glo&c_tp=USD&b_locale=en_US" + (f"&region={ship_to}" if ship_to else "")
    request = urllib.request.Request(url, headers={"User-Agent": "parts-search/1.0", "Cookie": cookie})
    with urllib.request.urlopen(request, timeout=30) as answer:
        page = answer.read().decode("utf-8", "replace")
    items = parse(page)
    cached.write_text(page)
    return items, 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("query", nargs="+")
    ap.add_argument("-n", type=int, default=10, help="rows per query")
    ap.add_argument("--sort", choices=["match", "orders"], default="match")
    ap.add_argument("--ship-to", metavar="CC", help="country code, e.g. DE; default: the shop's guess")
    args = ap.parse_args()
    for query in args.query:
        try:
            items, age = fetch(query, args.sort, args.ship_to)
        except (ValueError, urllib.error.URLError, TimeoutError) as e:
            # stop at once: more requests after a block only make it worse
            sys.exit(f"{query!r}: {e}. Nothing more was requested; use a browser.")
        print(f"\n## {query}  ({len(items)} results, fetched {age / 3600:.1f} h ago)")
        print(f"{'price':>8} {'cur':3} {'was':>8} {'orders':>6} {'stars':>5} {'ship':4} {'title':60} link")
        for x in items[:args.n]:
            title = "".join(c for c in x["title"] if c.isprintable())  # a seller's text
            print(f"{x['price']:8.2f} {x['currency']:3} {x['was']:>8} {x['orders']:>6} {x['rating']:>5} "
                  f"{'free' if x['free'] else '?':4} {title[:60]:60} {x['link']}{' (ad)' if x['ad'] else ''}")


if __name__ == "__main__":
    main()
