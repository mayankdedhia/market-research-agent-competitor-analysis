"""Keep SaaS rates and cited passages inside one identified plan."""

import re
from urllib.parse import urlsplit

from bs4 import BeautifulSoup

from .evidence import normalize
from .pricing import offers

HEADINGS = "h1,h2,h3,h4,[itemprop=name]"
PRICE = re.compile(
    r"(?:\b(?:USD|INR|GBP|EUR|CAD|AUD)\b\s*\$?|[₹€£$])\s*(?=\d)", re.IGNORECASE
)
TIERS = re.compile(
    r"(?:free|basic|starter|team|business|enterprise|standard|pro|professional|premium|plus|growth|studio|gold|silver|essentials|advanced|ultimate)(?: plus)?",
    re.IGNORECASE,
)


def matches(name, text):
    tokens = re.findall(r"\w+", name.casefold())
    return bool(
        tokens
        and re.search(
            r"(?<!\w)" + r"[\W_]+".join(map(re.escape, tokens)) + r"(?!\w)",
            text.casefold(),
        )
    )


def market_currency(geography):
    return {
        "us": "USD",
        "usa": "USD",
        "united states": "USD",
        "united states of america": "USD",
        "india": "INR",
        "uk": "GBP",
        "united kingdom": "GBP",
        "canada": "CAD",
        "australia": "AUD",
    }.get(geography.strip().casefold())


def cards(soup, name):
    for tag in soup.select(
        "script,style,nav,footer,template,noscript,[hidden],[aria-hidden=true]"
    ):
        tag.decompose()
    title = " ".join(t.get_text(" ", strip=True) for t in soup.select("title,h1"))
    for heading in soup.select(HEADINGS):
        plan = normalize(heading.get_text(" ", strip=True))
        if (
            not plan
            or len(plan) > 65
            or not (
                plan.casefold().startswith(name.casefold())
                and matches(name, plan)
                or (matches(name, title) and TIERS.fullmatch(plan))
            )
        ):
            continue
        # Stop before crossing a sibling plan, including another product's card.
        best = None
        for card in heading.parents:
            if card.name in ("body", "html", "[document]"):
                break
            quote = normalize(card.get_text(" ", strip=True))
            if len(quote) > 1500 or not quote.startswith(plan):
                break
            if any(
                h is not heading
                and not re.fullmatch(
                    r"(?:plan highlights|features|included benefits|popular apps and services included):?",
                    normalize(h.get_text(" ", strip=True)),
                    re.IGNORECASE,
                )
                for h in card.select(HEADINGS)
            ):
                break
            if len(quote) > len(plan):
                best = card
            if card.name in ("article", "section", "th", "td"):
                break
        if best and not re.search(
            r"\b(?:add[- ]on|additional features|requires (?:a |an )?(?:paid |base )?subscription)\b",
            best.get_text(" ", strip=True),
            re.IGNORECASE,
        ):
            yield plan, best


def columns(soup, name):
    """Pair table cells with their own column heading, never a neighboring tier."""
    title = normalize(soup.title.get_text(" ")) if soup.title else ""
    for table in soup.select("table"):
        if table.select_one("[colspan],[rowspan],table"):
            continue
        rows = [
            [normalize(c.get_text(" ")) for c in row.select("td,th")]
            for row in table.select("tr")
        ]
        if len(rows) < 2 or any(len(r) != len(rows[0]) for r in rows):
            continue
        for i, plan in enumerate(rows[0][1:], 1):
            if not plan or len(plan) > 65:
                continue
            branded = matches(name, plan) and plan.casefold().startswith(
                name.casefold()
            )
            short = name.partition(" ")[2]
            if branded or (
                matches(name, title)
                and (
                    TIERS.fullmatch(plan)
                    or (matches(short, plan) and matches(plan, title))
                )
            ):
                for row in rows[1:]:
                    if row[i] and row[0]:
                        yield plan, row[0], row[i]


def quotes(soup, name):
    for plan, card in cards(soup, name):
        if not card.select_one("del,s,strike"):
            yield plan, normalize(card.get_text(" ", strip=True))
    for plan, label, value in columns(soup, name):
        if label.casefold() in ("price", "pricing", "cost"):
            yield plan, f"{plan} {label} {value}"


def subscriptions(soup, name, url, geography):
    currency = market_currency(geography)
    us_page = currency == "USD" and "en-us" in urlsplit(url).path.lower().split("/")
    seen = set()
    # Inspect currency declarations only after hidden alternatives have been removed.
    candidates = list(quotes(soup, name))
    text = normalize(soup.get_text(" ", strip=True))
    control = soup.select_one('[aria-label="Currency"]')
    selected = normalize(control.get_text(" ")) if control else ""
    declaration = re.search(
        r"\ball prices (?:are )?(?:in )?\$?USD\b", text, re.IGNORECASE
    )
    explicit_usd = selected == "US Dollar $" or bool(declaration)
    foreign = bool(re.search(r"₹|€|£|\b(?:INR|GBP|CAD|AUD|EUR)\b", text)) or bool(
        selected and selected != "US Dollar $"
    )
    monthly = {
        normalize(t.get_text(" ")).lower() for t in soup.select("[aria-selected=true]")
    } == {"monthly"}
    for plan, quote in candidates:
        description = quote[len(plan) :]
        markers = list(PRICE.finditer(description))
        if len(markers) != 1 or re.search(
            r"\b(?:introductory|discount|first \d+|minimum|starting at|regular price|save \d+|normally)\b|% off",
            description,
            re.IGNORECASE,
        ):
            continue
        marker = markers[0]
        code = marker[0].strip().upper()
        if code == "$" and foreign:
            continue
        inferred = code == "$" and not explicit_usd
        if inferred and (
            not us_page or re.search(r"\b[A-Z]{1,3}\s*$", description[: marker.start()])
        ):
            continue
        code = {"₹": "INR", "£": "GBP", "€": "EUR", "$": "USD"}.get(
            code, code.rstrip("$").strip()
        )
        if currency and code != currency:
            continue
        # Do not interpret quantities from feature lists or button footnotes as rates.
        terms = re.split(
            r"\b(?:buy now|try for free|plan highlights|annual subscription|start trial)\b",
            description[marker.end() :],
            maxsplit=1,
            flags=re.IGNORECASE,
        )[0].strip(" (")
        terms = re.sub(r"(?<=\d),(?=\d{3}\b)", "", terms)
        terms = re.sub(
            r"\bpaid yearly\b", "billed annually", terms, flags=re.IGNORECASE
        )
        if re.search(r"\bfrom\s*$", description[: marker.start()], re.IGNORECASE):
            continue
        terms = re.sub(
            r"^(\d+(?:\.\d+)?)\s+(user|seat|host|member)(?=\s*/)",
            r"\1 per \2",
            terms,
            flags=re.IGNORECASE,
        )
        # A one-host plan is a host rate only if the vendor explicitly labels
        # the comparison prices per host and the selected view is monthly.
        single_host = (
            monthly
            and explicit_usd
            and code == "USD"
            and re.search(r"\bmonthly price per host\b", text, re.IGNORECASE)
            and re.match(r"^\d+(?:\.\d{1,2})? per month 1 host\b", terms, re.IGNORECASE)
        )
        if single_host:
            terms = terms.split()[0] + " per host per month billed monthly"
        host = bool(re.search(r"\bhost\b", terms, re.IGNORECASE))
        if host and re.search(
            r"\b(?:user|member|seat|person)s?\b", terms, re.IGNORECASE
        ):
            continue
        rates = list(
            offers("Pro USD " + re.sub(r"\bhost\b", "seat", terms, flags=re.IGNORECASE))
        )
        if len(rates) != 1 or rates[0].get("gaps") or rates[0]["plan"] != "pro":
            continue
        rate = rates[0] | {"plan": plan, "variant": plan, "currency": code}
        if host:
            rate["unit"] = "host"
        if single_host:
            rate["note"] = "1 host" + (
                " · excludes VAT"
                if re.search(r"excl\. VAT", text, re.IGNORECASE)
                else ""
            )
            quote += " · Monthly price per host"
        if explicit_usd and marker[0].strip() == "$":
            quote += " · " + (declaration[0] if declaration else selected)
        if inferred:
            rate["note"] = "USD inferred from US vendor page"
        key = tuple(rate.items())
        if key not in seen:
            seen.add(key)
            yield quote, rate


def plan_evidence(vendor, html):
    soup = BeautifulSoup(html, "html.parser")
    excerpts = []
    for plan, card in cards(soup, vendor.name):
        for item in card.select("p,li,div:not(:has(*))"):
            line = normalize(item.get_text(" ", strip=True))
            if (
                8 <= len(line) <= 180
                and not PRICE.search(line)
                and not item.select_one(HEADINGS)
                and len(line.split()) <= 25
            ):
                excerpts.append(f"{plan} · {line}")
    for plan, label, value in columns(soup, vendor.name):
        if (
            label.casefold()
            in (
                "best for",
                "ideal for",
                "meeting duration",
                "meeting capacity",
                "video meetings",
                "cloud storage",
            )
            and len(value) <= 130
        ):
            excerpts.append(f"{plan} · {label} · {value}")
    provider = "Confirmed plan card"
    if (
        not excerpts
        and soup.title
        and matches(vendor.name, soup.title.get_text(" "))
        and not soup.select_one("table")
        and not PRICE.search(soup.get_text(" ", strip=True))
    ):
        # Only standalone capability statements. A product overview cannot establish a tier limit.
        provider = "Confirmed product overview"
        for p in soup.select("p"):
            line = normalize(p.get_text(" ", strip=True))
            if (
                8 <= len(line) <= 190
                and len(line.split()) <= 25
                and not re.search(
                    r"\b(?:we|our|I|my|testimonial|guides?|tutorials?|tips|hardware|up to|limited|premium|free|trial|plan|requires?)\b|[0-9?]",
                    line,
                    re.IGNORECASE,
                )
            ):
                excerpts.append(line)
    if not excerpts:
        return None
    return {
        "kind": "product",
        "provider": provider,
        "url": vendor.url,
        "title": vendor.name,
        "published": None,
        "text": " | ".join(dict.fromkeys(excerpts))[:6000],
    }


def review_sources(profile, geography):
    """Exclude mismatched locale snippets and release indexes without an event."""
    currency = market_currency(geography)
    support = profile["support"]
    for field in ("Core features", "Positioning", "Limitations", "Recent news"):
        accepted = []
        for row in support.get(field, []):
            path = urlsplit(row["url"]).path.casefold()
            locale = re.match(r"^/(?:intl/)?[a-z]{2}[-_]([a-z]{2})/", path)
            if field == "Recent news":
                if re.search(
                    r"\b(?:release domains|rollout pace|extended rollout)\b",
                    row["quote"],
                    re.IGNORECASE,
                ) and re.search(
                    r"\b(?:release notes|updates|rollout schedule)\b",
                    row["quote"],
                    re.IGNORECASE,
                ):
                    profile["diagnostics"].append(
                        "Rejected rollout metadata without a specific product change."
                    )
                    continue
            elif currency == "USD" and (
                (locale and locale[1] != "us")
                or re.match(r"^/(?:ja|de|fr|es|it|zh|ko|pt)/", path)
            ):
                profile["diagnostics"].append(f"{field} · excluded non-US locale.")
                continue
            accepted.append(row)
        if accepted:
            support[field] = accepted
        else:
            support.pop(field, None)
