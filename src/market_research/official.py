"""Read public vendor plan inclusions and price cards. Never use discovery URLs for pricing."""

import json
import re
from decimal import Decimal
from urllib.parse import urlsplit

import httpx
from bs4 import BeautifulSoup
from playwright.sync_api import Error as BrowserError
from playwright.sync_api import sync_playwright

from .evidence import feature_names, semantic_gap
from .pricing import offers

URLS = {
    "asana.com": "https://asana.com/pricing",
    "atlassian.com": "https://www.atlassian.com/software/jira/pricing?country=US",
    "clickup.com": "https://clickup.com/pricing",
    "trello.com": "https://trello.com/en-US/pricing",
    "monday.com": "https://monday.com/dev/pricing",
    "wrike.com": "https://www.wrike.com/price/",
}
TEAM_SIZE = 10
NUMBER = r"(\d+(?:,\d{3})*(?:\.\d{1,2})?)"


def canonical(domain, url):
    if domain not in URLS:
        return False
    target = urlsplit(URLS[domain])
    actual = urlsplit(url)
    return (actual.scheme, actual.netloc, actual.path.rstrip("/")) == (
        "https",
        target.netloc,
        target.path.rstrip("/"),
    )


def record(domain, title, quote, rates):
    return {
        "url": URLS[domain],
        "title": title,
        "quote": quote,
        "published": None,
        "provider": "Official pricing page",
        "offers": rates,
    }


def rate(plan, amount, billing, *, unit="user", period="month", note=""):
    return {
        "plan": plan.lower(),
        "amount": str(Decimal(amount.replace(",", ""))),
        "currency": "USD",
        "billing": billing,
        "unit": unit,
        "period": period,
        "note": note,
    }


def jira_currency(soup):
    """Use product-specific structured currency, never a global USD string."""
    for script in soup.select('script[type="application/ld+json"]'):
        try:
            data = json.loads(script.get_text())
        except ValueError:
            continue
        if not isinstance(data, dict):
            continue
        nodes = data.get("@graph", [data])
        if not isinstance(nodes, list):
            continue
        for node in nodes:
            if not isinstance(node, dict) or node.get("name") != "Jira":
                continue
            items = node.get("offers", [])
            if not isinstance(items, list):
                continue
            for item in items:
                if (
                    isinstance(item, dict)
                    and isinstance(item.get("priceSpecification"), dict)
                    and item["priceSpecification"].get("priceCurrency") == "USD"
                    and isinstance(item.get("name"), str)
                ):
                    yield item.get("name")


def jira_cards(soup, title, currency):
    size = soup.select_one("#unit-count")
    mode = soup.select_one("input[name=billing][checked]")
    if not size or not mode or not size.get("value", "").isdigit():
        return
    users = int(size["value"])
    for plan in ("Free", "Enterprise"):
        heading = soup.select_one("#pricing-plan-title-" + plan)
        if heading and len(list(heading.parents)) >= 3:
            text = heading.parent.parent.parent.get_text(" ", strip=True)
            if (plan == "Free" and "Free forever" in text) or (
                plan == "Enterprise" and "contact sales" in text.lower()
            ):
                yield record("atlassian.com", title, text[:180], [])
    for plan in ("Standard", "Premium"):
        label = soup.select_one("#pricing-plan-title-" + plan)
        if not label or plan not in currency or len(list(label.parents)) < 3:
            continue
        text = label.parent.parent.parent.get_text(" ", strip=True)
        note = f"Calculator · {users} users"
        monthly = re.search(
            r"\$\s*" + NUMBER + r"\s*per user / month", text, re.IGNORECASE
        )
        annual = re.search(
            r"\$\s*"
            + NUMBER
            + r"\s*per year\s*User tier:\s*([\d,]+)\s*[-–]\s*([\d,]+)",
            text,
            re.IGNORECASE,
        )
        if monthly and mode.get("id") == "MONTHLY":
            price = rate(plan, monthly[1], "monthly", note=note)
        elif annual and mode.get("id") == "ANNUAL":
            if (
                not int(annual[2].replace(",", ""))
                <= users
                <= int(annual[3].replace(",", ""))
            ):
                continue
            price = rate(
                plan,
                annual[1],
                "annual",
                unit=f"team of {users}",
                period="year",
                note=f"User tier {annual[2]}–{annual[3]}",
            )
        else:
            continue
        yield record(
            "atlassian.com", title, f"{note} · {text} · priceCurrency USD", [price]
        )


def clickup_cards(soup, title):
    for label in soup.select("h3"):
        plan = label.get_text(strip=True)
        if plan not in {
            "Free Forever",
            "Core",
            "Unlimited",
            "Business",
            "Enterprise",
            "MAX",
        }:
            continue
        card = label.find_parent("header") or label.parent
        text = card.get_text(" ", strip=True)
        if (
            plan == "Enterprise"
            and "contact sales" in text.lower()
            or plan == "Free Forever"
            and re.search(r"\$\s*0\b", text)
        ):
            yield record("clickup.com", title, text, [])
            continue
        # The struck-through regular price is not evidence for the other cycle.
        for crossed in card.select("del,s"):
            crossed.decompose()
        clean = card.get_text(" ", strip=True)
        match = re.search(
            r"(?<!\w)\$\s*"
            + NUMBER
            + r"\s*(?:USD\s*)?(?:per )?user\s*/\s*mo(?:nth)?\s*·?\s*billed (monthly|yearly)",
            clean,
            re.IGNORECASE,
        )
        if match and not re.search(
            r"\b(?:CAD|AUD|NZD|SGD|HKD|MXN)\b", text, re.IGNORECASE
        ):
            billing = "annual" if match[2].lower() == "yearly" else "monthly"
            note = "" if "USD" in clean else "USD inferred from US view"
            yield record(
                "clickup.com", title, text, [rate(plan, match[1], billing, note=note)]
            )


def plan_labels(soup):
    """Read explicit plan inclusions, skipping navigation, FAQs and trial-only rows."""
    for listing in soup.select("main ul"):
        heading = listing.parent.find(["h2", "h3"])
        if heading and re.fullmatch(
            r"Includes|Included in Free|Everything (?:in|from) (?:Free|Standard|Premium), plus",
            heading.get_text(" ", strip=True).rstrip(":"),
            re.IGNORECASE,
        ):
            for item in listing.find_all("li", recursive=False):
                yield next(item.stripped_strings, "")
    for table in soup.select("main table"):
        rows = iter(table.select("tr"))
        header = next(rows, None)
        if not header:
            continue
        columns = [cell.get_text(" ", strip=True) for cell in header.select("th,td")]
        plans = columns[1:]
        if "Free" not in plans or "Enterprise" not in plans:
            continue
        for row in rows:
            cells = row.find_all(["th", "td"], recursive=False)
            if len(cells) != len(columns):
                continue
            for plan, cell in zip(plans, cells[1:], strict=True):
                value = cell.get_text(" ", strip=True).removeprefix(plan + " ")
                if re.fullmatch(
                    r"True|Included|checked|Unlimited|[1-9][0-9,]* automation steps? per .+",
                    value,
                    re.IGNORECASE,
                ):
                    yield next(cells[0].stripped_strings, "")
                    break


def included_features(soup):
    seen = set()
    labels = []
    for label in plan_labels(soup):
        if (
            len(label) > 80
            or re.search(
                r"\b(?:no|not|excluded|unavailable|trial)\b", label, re.IGNORECASE
            )
            or semantic_gap("Core features", label)
        ):
            continue
        names = feature_names(label)
        if names - seen:
            labels.append(label)
            seen.update(names)
    return labels


def asana_cards(soup, title):
    """Read the US plan cards, including alternate monthly terms on mobile cards."""
    seen = set()
    for heading in soup.select("h3"):
        plan = heading.get_text(strip=True)
        if plan not in {"Personal", "Starter", "Advanced"}:
            continue
        card = heading.parent.parent
        text = card.get_text(" ", strip=True)
        if not text.startswith(plan) or len(card.select("h3")) != 1:
            continue
        quote = text.split("Sign up")[0].strip()
        if quote in seen or re.search(
            r"\b(?:CAD|AUD|NZD|SGD|HKD|MXN|EUR|GBP|INR)\b", quote
        ):
            continue
        seen.add(quote)
        prices = []
        note = "USD inferred from US view"
        match = re.search(
            rf"(?:^| )\$\s*{NUMBER} Per user, per month billed annually(?:\. \$\s*{NUMBER} billed monthly)?",
            quote,
            re.IGNORECASE,
        )
        if match and plan != "Personal":
            prices.append(rate(plan, match[1], "annual", note=note))
            if match[2]:
                prices.append(rate(plan, match[2], "monthly", note=note))
        elif plan != "Personal" or "Free forever" not in quote:
            continue
        if plan == "Personal" and (limit := re.search(r"\b(\d+) users\b", text)):
            quote += " · " + limit[0]
        item = record("asana.com", title, quote, prices)
        item["feature_labels"] = [
            li.get_text(" ", strip=True) for li in card.select("li")
        ]
        yield item


def parse(domain, html, currency=None):
    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.get_text(strip=True) if soup.title else "Official pricing"
    if domain == "asana.com":
        cards = list(asana_cards(soup, title))
        labels = dict.fromkeys(
            label for c in cards for label in c.pop("feature_labels")
        )
        if cards:
            cards[0]["feature_labels"] = [
                label
                for label in labels
                if len(label) <= 80
                and not semantic_gap("Core features", label)
                and not re.search(
                    r"\b(?:trial|not|no|excluded|unavailable)\b", label, re.IGNORECASE
                )
            ]
        return cards
    cards = price_cards(domain, soup, title, currency)
    labels = included_features(soup)
    if cards and labels:
        cards[0]["feature_labels"] = labels
    return cards


def price_cards(domain, soup, title, currency):
    if domain == "atlassian.com":
        return list(
            jira_cards(
                soup, title, set(jira_currency(soup)) if currency is None else currency
            )
        )
    if domain == "clickup.com":
        return list(clickup_cards(soup, title))
    records = []
    for heading in soup.select("h2,h3"):
        plan = heading.get_text(strip=True)
        if not heading.parent.parent or not re.fullmatch(
            r"Free|Standard|Premium|Enterprise|Basic|Pro|Team|Business|Pinnacle|Apex",
            plan,
            re.IGNORECASE,
        ):
            continue
        card = heading.parent.parent.get_text(" ", strip=True)
        if not card.startswith(plan):
            continue
        excerpt = re.split(
            r"See what's included|Add enterprise|Get more|Add AI|Capture your", card
        )[0][:260].strip()
        rates = [] if plan.lower() == "free" else list(offers(excerpt))
        if (
            rates
            or "contact sales" in excerpt.lower()
            or "free for up to" in excerpt.lower()
        ):
            records.append(record(domain, title, excerpt, rates))
    return records


def interactive(domain, diagnostics):
    """Use isolated public pages for the team calculator and the billing toggle."""
    records = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(timeout=7000)
        page = browser.new_page(locale="en-US", accept_downloads=False)
        page.set_default_timeout(6000)
        page.route(
            "**/*",
            lambda route: (
                route.abort()
                if route.request.resource_type in {"media", "image", "font"}
                else route.continue_()
            ),
        )
        try:
            page.goto(URLS[domain], wait_until="domcontentloaded", timeout=12000)
            if not canonical(domain, page.url):
                return []
            if domain == "clickup.com":
                records = parse(domain, page.content())
                page.get_by_role("button", name="Monthly", exact=True).first.click()
                page.locator("article header").filter(
                    has_text="billed monthly"
                ).first.wait_for()
                if canonical(domain, page.url):
                    records.extend(parse(domain, page.content()))
            else:
                soup = BeautifulSoup(page.content(), "html.parser")
                currency = set(jira_currency(soup))
                count = page.locator("#unit-count")
                count.fill(str(TEAM_SIZE))
                count.press("Tab")
                # Wait for the calculator to confirm the requested tier before reading monthly rates.
                page.locator("label[for=ANNUAL]").click()
                page.get_by_text(
                    re.compile(r"User tier:\s*1\s*[-–]\s*10$")
                ).first.wait_for()
                for cycle in ("ANNUAL", "MONTHLY"):
                    if cycle == "MONTHLY":
                        page.locator("label[for=MONTHLY]").click()
                        page.get_by_text(
                            "per user / month", exact=True
                        ).first.wait_for()
                    if not canonical(domain, page.url) or count.input_value() != str(
                        TEAM_SIZE
                    ):
                        break
                    # HTML serialization may retain the initial input attributes.
                    html = page.evaluate("""() => {
                        const copy=document.documentElement.cloneNode(true);
                        copy.querySelector('#unit-count').setAttribute('value',document.querySelector('#unit-count').value);
                        for(const el of copy.querySelectorAll('input[name=billing]'))
                            el.toggleAttribute('checked',document.getElementById(el.id).checked);
                        return copy.outerHTML;
                    }""")
                    records.extend(parse(domain, html, currency))
        except BrowserError:
            diagnostics.append("Pricing · interactive controls unavailable")
        finally:
            browser.close()
    return records


def fetch(client, domain, diagnostics):
    records = []
    if domain in {"atlassian.com", "clickup.com"}:
        try:
            records = interactive(domain, diagnostics)
        except BrowserError:
            diagnostics.append("Pricing · Chromium unavailable, reading static page")
    if not any(r["offers"] for r in records):
        try:
            response = client.get(
                URLS[domain],
                headers={"Accept-Language": "en-US"},
                follow_redirects=False,
            )
            response.raise_for_status()
            records = parse(domain, response.text)
        except httpx.HTTPError as exc:
            raise ConnectionError("Official pricing page unavailable") from exc
    unique = {r["quote"]: r for r in records}
    diagnostics.append(f"Official pricing page · {len(unique)} plan excerpts")
    return list(unique.values())
