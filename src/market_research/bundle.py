"""Confirm a bundled service against an edition matrix and a billing table."""

import argparse
import json
import os
import re
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit

from bs4 import BeautifulSoup

from .evidence import audience_segments, normalize
from .rendered import location
from .subscriptions import market_currency, matches
from .vendor_prices import read_html, vendor_url


def tables(soup):
    for table in soup.select("table"):
        if table.select_one("table,[rowspan],[colspan],del,s,strike"):
            continue
        rows = [
            [normalize(cell.get_text(" ")) for cell in row.select("th,td")]
            for row in table.select("tr")
        ]
        if len(rows) > 1 and all(len(r) == len(rows[0]) for r in rows):
            yield table, rows


def bundle_rates(name, url, today, html, bundle, geography):
    if market_currency(geography) != "USD" or name != bundle["product"]:
        return []
    source = vendor_url(bundle["url"])
    suite, edition = bundle["suite"], bundle["edition"]
    if (
        urlsplit(source).hostname != urlsplit(url).hostname
        or source == url
        or not suite
        or not edition
    ):
        return []
    pricing = BeautifulSoup(html, "html.parser")
    inclusion = BeautifulSoup(bundle["html"], "html.parser")
    for soup in (pricing, inclusion):
        for node in soup.select("script,style,template,[hidden],[aria-hidden=true]"):
            node.decompose()
        if not soup.title or not matches(suite, soup.title.get_text(" ")):
            return []
    # A product name in navigation does not establish inclusion in an edition.
    proof = None
    for table, rows in tables(inclusion):
        heading = table.find_previous(["h2", "h3", "h4"])
        if (
            not heading
            or normalize(heading.get_text(" ")) != name
            or rows[0].count(edition) != 1
        ):
            continue
        idx = rows[0].index(edition)
        for row in rows[1:]:
            if idx > 0 and row[0] and row[idx] in ("✔", "✓", "Included", "Yes"):
                proof = {
                    "title": normalize(inclusion.title.get_text(" ")),
                    "url": source,
                    "quote": f"{name} · {edition} · {row[0]} · {row[idx]}",
                }
                break
    if not proof:
        return []
    results = []
    for _, rows in tables(pricing):
        for i, heading in enumerate(rows[0][1:], 1):
            if heading not in ("Annual/Fixed-Term Plan", "Annual Plan"):
                continue
            for row in rows[1:]:
                if row[0] != "Monthly payment":
                    continue
                match = re.findall(
                    r"(?:^|(?<= per user) )"
                    + re.escape(edition)
                    + r": \$(\d+(?:\.\d{1,2})?) USD per user\b",
                    row[i],
                )
                if len(match) != 1 or re.search(
                    r"discount|trial|introductory|first \d|\boff\b",
                    row[i],
                    re.IGNORECASE,
                ):
                    continue
                plan = f"{suite} {edition}"
                results.append(
                    {
                        "provider": "Official pricing page",
                        "url": url,
                        "observed": str(today),
                        "published": None,
                        "title": normalize(pricing.title.get_text(" ")),
                        "quote": f"{heading} · {row[0]} · {edition}: ${match[0]} USD per user",
                        "inclusion": proof,
                        "offers": [
                            {
                                "amount": match[0],
                                "plan": plan,
                                "variant": plan,
                                "unit": "user",
                                "currency": "USD",
                                "period": "month",
                                "billing": "monthly",
                                "note": f"Suite price including {name} · annual commitment",
                            }
                        ],
                    }
                )
    return results if len(results) == 1 else []


def guide_page(product, pricing_url, bundle):
    """Keep the audience heading attached to an explicit product use in the guide."""
    guide = bundle.get("guide")
    if not guide or bundle["product"] != product:
        return None
    url = vendor_url(guide["url"])
    if urlsplit(url).hostname != urlsplit(pricing_url).hostname:
        return None
    soup = BeautifulSoup(guide["html"], "html.parser")
    for tag in soup.select(
        "nav,footer,script,style,aside,template,[hidden],[aria-hidden=true],[data-nosnippet]"
    ):
        tag.decompose()
    article = soup.find("article") or soup.find("main")
    if (
        not article
        or not soup.title
        or not matches(bundle["suite"], soup.title.get_text(" "))
    ):
        return None
    title = normalize(soup.title.get_text(" "))
    headings = article.find_all("h1")
    if len(headings) != 1:
        return None
    heading = normalize(headings[0].get_text(" "))
    if not audience_segments(heading) or heading not in title:
        return None
    for para in article.select("p"):
        text = normalize(para.get_text(" "))
        if (
            matches(product, text)
            and len((heading + " " + text).split()) <= 38
            and re.search(
                r"\b(?:use|using|set up|make the most of|work with)\b",
                text,
                re.IGNORECASE,
            )
            and not re.search(
                r"\b(?:cannot|without|unavailable|except|exclude|unsupported|disable)\b|[?]",
                text,
                re.IGNORECASE,
            )
        ):
            return {
                "kind": "product",
                "provider": "Confirmed audience guide",
                "url": url,
                "title": title,
                "text": f"{heading} · {text}",
                "published": None,
            }
    return None


def main():
    parser = argparse.ArgumentParser(
        description="Check a USD bundle price against two official pages on the same host."
    )
    for key in ("product", "suite", "edition", "pricing", "inclusion"):
        parser.add_argument("--" + key, required=True)
    parser.add_argument(
        "--guide", help="Optional official audience guide on the same host"
    )
    args = parser.parse_args()
    folder = os.getenv("RESEARCH_RENDERED_DIR")
    if not folder:
        parser.error("Set RESEARCH_RENDERED_DIR to a private local directory first.")
    url = vendor_url(args.pricing)
    source = vendor_url(args.inclusion)
    if urlsplit(source).hostname != urlsplit(url).hostname:
        parser.error("Both pages must have the same hostname.")

    def evidence(page):
        soup = BeautifulSoup(read_html(page), "html.parser")
        return "".join(str(t) for t in soup.select("title,h2,h3,h4,table"))

    html = evidence(url)
    bundle = {
        "product": args.product,
        "suite": args.suite,
        "edition": args.edition,
        "url": source,
        "html": evidence(source),
    }
    if args.guide:
        guide = vendor_url(args.guide)
        if urlsplit(guide).hostname != urlsplit(url).hostname:
            parser.error("Use a guide on the pricing host.")
        soup = BeautifulSoup(read_html(guide), "html.parser")
        article = soup.find("article") or soup.find("main")
        if not article or not soup.title:
            parser.error("No guide article found.")
        bundle["guide"] = {"url": guide, "html": str(soup.title) + str(article)}
        if not guide_page(args.product, url, bundle):
            parser.error("Could not confirm the product and audience in the guide.")
    now = datetime.now(UTC)
    rows = bundle_rates(args.product, url, now.date(), html, bundle, "United States")
    if not rows:
        parser.error("No unique annual USD price with confirmed product inclusion.")
    payload = json.dumps(
        {"url": url, "captured": now.isoformat(), "html": html, "bundle": bundle}
    )
    if len(payload) > 4_000_000:
        parser.error("Evidence exceeds the capture limit.")
    Path(folder).mkdir(parents=True, exist_ok=True, mode=0o700)
    location(folder, url).write_text(payload)
    print(rows[0]["quote"], rows[0]["inclusion"]["quote"], sep="\n")


if __name__ == "__main__":
    main()
