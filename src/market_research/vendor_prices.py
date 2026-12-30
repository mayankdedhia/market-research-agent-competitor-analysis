"""Static, user-confirmed vendor pages. Validate every URL before connecting."""

import ipaddress
import json
import re
import socket
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from urllib.parse import quote_plus

import httpx
from bs4 import BeautifulSoup
from pydantic import HttpUrl

from .evidence import normalize
from .pricing import offers


def vendor_url(value):
    url = HttpUrl(value)
    if (
        url.scheme != "https"
        or url.port != 443
        or url.username
        or url.password
        or "." not in url.host
        or url.fragment
    ):
        raise ValueError(
            "Use a public HTTPS vendor page without credentials or fragment."
        )
    return str(url)


def read_html(value):
    url = httpx.URL(vendor_url(value))
    # Pin the public address for this connection while preserving TLS hostname checks.
    addresses = socket.getaddrinfo(url.raw_host.decode(), 443, type=socket.SOCK_STREAM)
    ips = [ipaddress.ip_address(row[4][0]) for row in addresses]
    if not ips or any(not ip.is_global or ip.is_multicast for ip in ips):
        raise ValueError("Non-public address")
    ip = min(ips, key=lambda ip: ip.version)
    with (
        httpx.Client(timeout=10, trust_env=False, follow_redirects=False) as client,
        client.stream(
            "GET",
            url.copy_with(host=str(ip)),
            headers={"Host": url.raw_host.decode(), "Accept": "text/html"},
            extensions={"sni_hostname": url.raw_host.decode()},
        ) as response,
    ):
        response.raise_for_status()
        if "text/html" not in response.headers.get("content-type", ""):
            raise ValueError("Expected HTML")
        body = bytearray()
        for chunk in response.iter_bytes(chunk_size=65536):
            if len(body) + len(chunk) > 4_000_000:
                raise ValueError("Page too large")
            body.extend(chunk)
        return body.decode(response.encoding or "utf-8", errors="replace")


def matches(name, text):
    tokens = re.findall(r"\w+", name.casefold())
    return bool(
        tokens
        and re.search(
            r"(?<!\w)" + r"[\W_]+".join(map(re.escape, tokens)) + r"(?!\w)",
            text.casefold(),
        )
    )


def nodes(value):
    if isinstance(value, list):
        for item in value:
            yield from nodes(item)
    elif isinstance(value, dict):
        yield value
        for key in ("@graph", "hasVariant", "mainEntity"):
            if key in value:
                yield from nodes(value[key])


def product_identity(name, label, brand, soup):
    if matches(name, label) or matches(name, f"{brand} {label}"):
        return True
    # Some stores use "Smart" as a descriptor between the brand and product.
    if (
        brand
        and matches(name, re.sub(r"\bSmart\s+", "", label, flags=re.IGNORECASE))
        and matches(brand, name)
    ):
        return True
    # A generic schema label can be disambiguated by a labelled model and brand.
    if brand and matches(label, name) and matches(brand, name):
        return matches(
            f"Brand {brand} Item Name {name[len(brand) :].strip()}",
            normalize(soup.get_text(" ")),
        ) and name.lower().startswith(brand.lower() + " ")
    return False


def cartmax_discount(soup, today):
    """Read a single automatic, one-unit INR rule without executing storefront JS."""
    meta = config = None
    decoder = json.JSONDecoder()
    try:
        for script in soup.select("script:not([src])"):
            text = script.get_text()
            if match := re.search(r"window\.cartMax_meta\s*=\s*\{\s*config:\s*", text):
                config, _ = decoder.raw_decode(text, match.end())
            if "ShopifyAnalytics" in text and (
                match := re.search(r"\bvar meta\s*=\s*", text)
            ):
                meta, _ = decoder.raw_decode(text, match.end())
        if not config or not meta:
            return None
        product = meta["product"]
        product_id = product["id"]
        if (
            config["other"]["currency"] != "INR"
            or config["other"]["country"] != "IN"
            or meta["page"]["resourceId"] != product_id
        ):
            return None
        (check,) = [
            c
            for c in config["config_check"]
            if product_id in c["trigger"] and product_id not in c["exclusion"]
        ]
        campaign = config["configs"][str(check["config_id"])]
        rules = campaign["rules"]
        settings = rules["settings"]
        if (
            campaign.get("ab_test_configs")
            or rules.get("market_list", {}).get("status")
            or rules["product_trigger"]["specific_products"].get("variants_exclusion")
            or any(x["status"] for x in rules.get("product_exclusion", {}).values())
            or not settings["discount"]["id"].startswith(
                "gid://shopify/DiscountAutomaticNode/"
            )
            or settings["enable_price_tail"] != 1
            or settings["price_tail_mode"] != 4
        ):
            return None
        start = settings["offer_active_start"]
        end = settings["offer_active_end"]
        if (start and datetime.fromtimestamp(start, UTC).date() > today) or (
            end and datetime.fromtimestamp(end, UTC).date() < today
        ):
            return None
        (rule,) = [
            r
            for r in settings["discount_rules"]
            if r["quantity"] == 1 and r["is_default"] == 1
        ]
        pct = rule["percentage"]
        if (
            rule["apply_discount"] != 1
            or rule["is_percentage"] != 1
            or rule.get("quantity_get")
            or type(pct) not in (int, float)
            or not 0 < pct < 100
        ):
            return None
        variants = {v["name"]: v["price"] for v in product["variants"]}
        return variants, {
            "product_id": product_id,
            "config_id": check["config_id"],
            "quantity": 1,
            "percentage": pct,
        }
    except (
        KeyError,
        TypeError,
        AttributeError,
        ValueError,
        OverflowError,
        OSError,
        RecursionError,
    ):
        # Optional or ambiguous campaigns cannot invalidate the underlying offer.
        return None


def physical(soup, name, today, *, include_unavailable=False):
    campaign = cartmax_discount(soup, today)
    for script in soup.select('script[type="application/ld+json"]'):
        try:
            root = json.loads(script.get_text(), parse_float=Decimal)
        except (ValueError, RecursionError):
            continue
        for item in nodes(root):
            label = item.get("name")
            if item.get("@type") != "Product" or not isinstance(label, str):
                continue
            brand = item.get("brand", "")
            if isinstance(brand, dict):
                brand = brand.get("name", "")
            if not product_identity(
                name, label, brand if isinstance(brand, str) else "", soup
            ):
                continue
            for offer in nodes(item.get("offers")):
                if (
                    offer.get("@type") != "Offer"
                    or offer.get("priceSpecification")
                    or offer.get("eligibleQuantity")
                    or offer.get("billingDuration")
                    or offer.get("billingIncrement")
                ):
                    continue
                currency = str(offer.get("priceCurrency", "")).upper()
                amount = str(offer.get("price", ""))
                status = str(offer.get("availability", "")).split("/")[-1]
                unavailable = status in ("OutOfStock", "SoldOut")
                if (
                    status
                    and status not in ("InStock", "LimitedAvailability")
                    and not (unavailable and include_unavailable)
                ):
                    continue
                if str(offer.get("priceValidUntil", today))[:10] < str(today) or str(
                    offer.get("validFrom", today)
                )[:10] > str(today):
                    continue
                if (
                    not re.fullmatch("[A-Z]{3}", currency)
                    or not re.fullmatch(r"\d+(?:\.\d{1,2})?", amount)
                    or Decimal(amount) <= 0
                ):
                    continue
                variant = str(
                    offer.get("sku") or offer.get("name") or item.get("sku") or label
                )
                if re.search(
                    r"\b(subscription|monthly|rental|installment|per month)\b",
                    f"{label} {variant} {offer.get('name', '')}",
                    re.IGNORECASE,
                ):
                    continue
                discount = {}
                note = {}
                if campaign and not unavailable and currency == "INR":
                    variants, rule = campaign
                    base = Decimal(amount)
                    if variants.get(label) == base * 100:
                        pct = Decimal(str(rule["percentage"]))
                        # This storefront configuration displays whole rupees.
                        sale = (base * (100 - pct) / 100).quantize(
                            Decimal(1), rounding=ROUND_HALF_UP
                        )
                        if 0 < sale < base:
                            amount = str(sale)
                            discount = {
                                "automatic_discount": rule,
                                "display_price": amount,
                            }
                            note = {
                                "note": f"{pct}% off one item · regular price INR {base}"
                            }
                quote = json.dumps(
                    {
                        **discount,
                        **{k: item[k] for k in ("name", "sku") if k in item},
                        "offers": {
                            k: offer[k]
                            for k in (
                                "name",
                                "sku",
                                "price",
                                "priceCurrency",
                                "availability",
                                "priceValidUntil",
                            )
                            if k in offer
                        },
                    },
                    ensure_ascii=False,
                    default=str,
                )
                yield (
                    quote,
                    {
                        "plan": label,
                        "variant": variant,
                        "amount": amount,
                        "currency": currency,
                        "unit": "item",
                        "period": None,
                        "billing": "one-time",
                        **note,
                        **({"unavailable": True} if unavailable else {}),
                    },
                )


def subscriptions(soup, name):
    if not matches(name, soup.get_text(" ", strip=True)):
        return
    for tag in soup.select("del,s,strike"):
        tag.decompose()
    for heading in soup.select("h1,h2,h3,h4,[itemprop=name]"):
        plan = normalize(heading.get_text(" ", strip=True))
        if not plan or len(plan) > 65:
            continue
        for card in heading.parents:
            quote = normalize(card.get_text(" ", strip=True))
            if len(quote) > 650 or len(card.select("h1,h2,h3,h4,[itemprop=name]")) > 1:
                break
            if not quote.startswith(plan):
                continue
            description = quote[len(plan) :]
            currencies = re.findall(
                r"(?:\b(?:USD|INR|GBP|EUR|CAD|AUD)\b|₹|€|£)\s*(?=\d)",
                description,
                re.IGNORECASE,
            )
            if not currencies:
                continue
            # Reuse the term parser with a placeholder tier and restore source labels.
            if len(currencies) != 1:
                break
            marker = currencies[0]
            code = marker.strip().upper()
            currency = {"₹": "INR", "£": "GBP", "€": "EUR"}.get(code, code)
            text = description.replace(marker, "USD ", 1)
            text = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text)
            rates = list(offers("Pro " + text))
            if (
                len(rates) == 1
                and not rates[0].get("gaps")
                and rates[0]["plan"] == "pro"
            ):
                yield (
                    quote,
                    rates[0] | {"plan": plan, "variant": plan, "currency": currency},
                )
                break


def amazon_url(value):
    url = HttpUrl(vendor_url(value))
    if url.host not in ("www.amazon.in", "amazon.in"):
        raise ValueError("Expected Amazon.in")
    match = re.search(r"/(?:dp|gp/product)/([a-zA-Z0-9]{10})(?:/|$)", url.path)
    if not match:
        raise ValueError("Use a direct Amazon.in product link.")
    return "https://www.amazon.in/dp/" + match[1].upper()


def amazon_search_url(name):
    return "https://www.amazon.in/s?k=" + quote_plus(name)


def amazon_cards(html):
    soup = BeautifulSoup(html, "html.parser")
    for card in soup.select('[data-component-type="s-search-result"][data-asin]'):
        asin = card["data-asin"]
        title = " ".join(h.get_text(" ", strip=True) for h in card.select("h2"))
        if re.fullmatch("[A-Z0-9]{10}", asin):
            yield asin, normalize(title)


def amazon_listing(name, html):
    """Use search cards for identity only. Prices require a separate detail read."""
    asins = {asin for asin, title in amazon_cards(html) if matches(name, title)}
    if not asins:
        raise ValueError(
            "Amazon.in search found no matching model. Add a direct product link to check a specific listing."
        )
    if len(asins) > 1:
        raise ValueError(
            "Amazon.in returned multiple matching products. Add the exact variant link."
        )
    return amazon_url("https://www.amazon.in/dp/" + asins.pop())


def amazon_price(name, url, today, html):
    """Read the selected ASIN's purchase price, never MRP or recommendations."""
    url = amazon_url(url)
    asin = url.rsplit("/", 1)[1]
    soup = BeautifulSoup(html, "html.parser")
    selected = soup.select_one("#ASIN")
    if selected and selected.get("value") != asin:
        raise ValueError(
            f"Amazon.in returned a different variant ({selected.get('value')}). Verify the selected product link."
        )
    title = next(
        (
            normalize(t.get_text(" "))
            for t in (soup.select("#productTitle") or soup.select("title"))
            if matches(name, t.get_text(" "))
        ),
        "",
    )
    if not title:
        raise ValueError("Amazon.in did not return the requested model.")
    availability = soup.select_one("#availability")
    stock = normalize(availability.get_text(" ")) if availability else ""
    cart = soup.select_one(
        '#add-to-cart-button:not([disabled]):not([hidden]):not([aria-disabled="true"])'
    )
    if re.search(
        r"unavailable|out of stock|not in stock|sold out", stock, re.IGNORECASE
    ) or not (cart or re.search(r"\bin stock\b", stock, re.IGNORECASE)):
        raise ValueError("Amazon.in did not show an active offer.")
    for selector in ("#corePrice_feature_div", "#corePriceDisplay_desktop_feature_div"):
        amounts = set()
        for node in soup.select(selector + " .a-price:not(.a-text-price) .a-offscreen"):
            value = normalize(node.get_text()).replace(",", "")
            if re.fullmatch(r"₹\s*\d+(?:\.\d{1,2})?", value):
                amounts.add(Decimal(value[1:].strip()))
        if amounts:
            break
    if len(amounts) != 1 or min(amounts) <= 0:
        raise ValueError("Amazon.in did not show one unambiguous INR purchase price.")
    amount = str(amounts.pop())
    return {
        "url": url,
        "observed": str(today),
        "title": title,
        "provider": "Amazon.in",
        "published": None,
        "quote": json.dumps(
            {
                "ASIN": asin,
                "title": title,
                "INR": amount,
                "availability": stock or "Add to Cart",
            },
            ensure_ascii=False,
        ),
        "offers": [
            {
                "plan": name,
                "variant": f"Amazon.in · {asin}",
                "currency": "INR",
                "amount": amount,
                "unit": "item",
                "billing": "one-time",
                "period": None,
            }
        ],
    }


def price_records(name, kind, url, today, html, *, include_unavailable=False):
    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.get_text(" ", strip=True) if soup.title else name
    rows = (
        physical(soup, name, today, include_unavailable=include_unavailable)
        if kind == "Physical product"
        else subscriptions(soup, name)
    )
    unique = {}
    for quote, rate in rows:
        unique[quote] = {
            "url": url,
            "observed": str(today),
            "title": title,
            "quote": quote,
            "provider": "Official pricing page",
            "published": None,
            "offers": [rate],
        }
    return list(unique.values())
