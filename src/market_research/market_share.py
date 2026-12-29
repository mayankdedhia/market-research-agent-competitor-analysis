"""One category snapshot per run. Never combine individual vendor estimates."""

import re
from decimal import Decimal

import httpx
from bs4 import BeautifulSoup

URL = "https://technographics.6sense.com/project-collaboration"
TITLE = "6sense · Project Collaboration · estimated market share"
# A suite-wide figure (e.g. monday.com) cannot be attributed to one of its products.
NAMES = {
    "JIRA Software": "Jira",
    "Asana": "Asana",
    "Trello": "Trello",
    "ClickUp": "ClickUp",
    "Wrike": "Wrike",
    "SmartSuite": "SmartSuite",
    "monday dev": "monday dev",
}


def parse_share(html, observed):
    soup = BeautifulSoup(html, "html.parser")
    heading = soup.find("h1")
    if not heading or heading.get_text(strip=True) != "Project Collaboration":
        raise ValueError("Unexpected category")
    totals = re.search(
        r"([\d,]+) Technologies Tracked ([\d,]+) Companies Tracked",
        " ".join(soup.stripped_strings),
    )
    if not totals:
        raise ValueError("Category totals unavailable")
    size, total = (int(v.replace(",", "")) for v in totals.groups())
    if total <= 0:
        raise ValueError("Empty category")
    for table in soup.select("table"):
        rows = table.select("tr")
        if not rows or [c.get_text(strip=True) for c in rows[0].select("th")] != [
            "Ranking",
            "Technology",
            "Customers",
            "Market share(Est.)(%)",
        ]:
            continue
        counts = {}
        for tr in rows[1:]:
            _, name, number, pct = [
                td.get_text(" ", strip=True) for td in tr.select("td")
            ]
            count = int(number.replace(",", ""))
            if (
                not name
                or name in counts
                or count < 0
                or not re.fullmatch(r"\d+(?:\.\d+)?", pct)
                or abs(Decimal(pct) - Decimal(count) * 100 / total) > Decimal("0.005")
            ):
                raise ValueError("Inconsistent category row")
            counts[name] = count
        if len(counts) != size or sum(counts.values()) != total:
            raise ValueError("Incomplete category")
        return {
            "observed": observed,
            "total": total,
            "counts": {NAMES[k]: v for k, v in counts.items() if k in NAMES},
        }
    raise ValueError("Category table unavailable")


def collect_share(client, profile):
    try:
        response = client.get(URL, follow_redirects=False)
        response.raise_for_status()
        profile["market_share"] = parse_share(response.text, profile["observed"])
    except (httpx.HTTPError, ValueError, OSError):
        profile["diagnostics"].append("6sense · Comparable market share unavailable")
