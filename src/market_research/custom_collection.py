"""Bounded, parallel evidence collection for one approved custom comparison."""

import os
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime

import httpx
from dotenv import dotenv_values

from .collection import extract, provider_for, publication
from .discovery import identity
from .evidence import normalize
from .live import KEYS, ROOT, post
from .live_discovery import ApprovedShortlist, settings
from .providers import ADAPTERS
from .vendor_prices import matches, price_records, read_html, vendor_url

FIELDS = ("Core features", "Positioning", "Recent news")


@dataclass(frozen=True)
class Vendor:
    name: str
    url: str

    @property
    def domain(self):
        return identity(self.url)


def products(approved: ApprovedShortlist):
    names = (approved.spec.target, *(m.name for m in approved.rivals))
    if len(names) != 4 or len(set(names)) != 4 or approved.spec.is_sample:
        raise ValueError("Approve three distinct competitors first.")
    return names


def vendors_for(approved, urls):
    names = products(approved)
    if len(urls) != 4:
        raise ValueError("Review all four vendor pages.")
    vendors = tuple(
        Vendor(n, vendor_url(u) if u else "") for n, u in zip(names, urls, strict=True)
    )
    domains = [v.domain for v in vendors if v.url]
    if len(set(domains)) != len(domains):
        raise ValueError("Use distinct vendor domains.")
    if (
        approved.spec.website
        and vendors[0].url
        and vendors[0].domain != identity(approved.spec.website)
    ):
        raise ValueError("Use the target website from the approved scope.")
    return vendors


def query(spec, vendor, kind):
    base = f'"{vendor.name}" {spec.market} {spec.geography}'
    if kind == "news":
        return f"{base} launches updates announcements last {spec.days} days"
    if kind == "vendor":
        return f"{base} official website product pricing"
    return f"site:{vendor.domain} {base} features benefits for {spec.buyer}"


def lookup(env, spec, vendor, kind):
    provider = provider_for(env, kind, 0)
    if not provider:
        raise ConnectionError("Search provider unavailable")
    adapter = ADAPTERS[provider]
    payload = adapter.payload(query(spec, vendor, kind))
    if provider == "Tavily":
        payload.update(max_results=5, search_depth="basic")
        if kind == "news":
            payload.update(topic="news", days=spec.days)
    elif provider == "Exa":
        payload.update(numResults=5, contents={"text": {"maxCharacters": 1800}})
    else:
        payload["index"]["highlights"] = {"maxCharacters": 1800}
    with httpx.Client(timeout=15) as client:
        data = post(
            client,
            adapter.endpoint,
            env[KEYS[provider]],
            payload,
            retry_transport=False,
        )
    if not isinstance(data.get("results"), list):
        raise ConnectionError("Invalid provider response")
    results = []
    seen = set()
    for row in data["results"][:5]:
        try:
            page = adapter.parse({"results": [row]})[0]
        except ConnectionError:
            continue
        if page.url.scheme != "https" or not matches(
            vendor.name, page.title + " " + page.excerpt
        ):
            continue
        if kind == "product" and not (
            page.url.host == vendor.domain
            or page.url.host.endswith("." + vendor.domain)
        ):
            continue
        url = str(page.url).split("#")[0]
        if url in seen:
            continue
        seen.add(url)
        published = (
            publication(row.get("published_date") or row.get("publishedDate"))
            if kind == "news"
            else None
        )
        results.append(
            {
                "kind": kind,
                "title": normalize(page.title)[:160],
                "text": normalize(page.excerpt)[:1600],
                "url": url,
                "published": str(published) if published else None,
                "provider": provider,
            }
        )
    return results


def find_pages(approved):
    env = dotenv_values(ROOT / ".env", interpolate=False) | dict(os.environ)

    def find(name):
        try:
            return lookup(env, approved.spec, Vendor(name, ""), "vendor")
        except (OSError, ValueError):
            return []

    with ThreadPoolExecutor(max_workers=4) as pool:
        return dict(
            zip(products(approved), pool.map(find, products(approved)), strict=True)
        )


def collect_custom(approved, urls):
    vendors = vendors_for(approved, urls)
    spec = approved.spec
    today = datetime.now(UTC).date()
    env, budget = settings()
    profiles = {
        v.name: {
            "observed": str(today),
            "name": v.name,
            "website": v.url,
            "evidence": {},
            "support": {},
            "prices": [],
            "issues": [],
            "diagnostics": [],
        }
        for v in vendors
    }

    def prices(v):
        rows = price_records(v.name, spec.kind, v.url, today, read_html(v.url))
        if spec.geography.casefold() == "india":
            rows = [r for r in rows if r["offers"][0]["currency"] == "INR"]
        return rows

    def select(v, pages):
        fields = [
            field
            for field in FIELDS
            if any(
                p["kind"] == ("news" if field == "Recent news" else "product")
                for p in pages
            )
        ]
        with httpx.Client(timeout=20) as client:
            return extract(
                client,
                env,
                budget,
                v,
                pages,
                fields,
                profiles[v.name]["diagnostics"],
                custom=True,
            )

    with ThreadPoolExecutor(max_workers=8) as pool:
        tasks = {}
        for v in vendors:
            if v.url:
                tasks[v, "pricing"] = pool.submit(prices, v)
                tasks[v, "product"] = pool.submit(lookup, env, spec, v, "product")
            else:
                profiles[v.name]["issues"].append(
                    "No vendor page confirmed. Pricing and product evidence skipped."
                )
            tasks[v, "news"] = pool.submit(lookup, env, spec, v, "news")
        pending = {}
        for v in vendors:
            profile = profiles[v.name]
            pages = []
            for kind in ("product", "news"):
                if (v, kind) not in tasks:
                    continue
                try:
                    rows = tasks[v, kind].result()
                    if kind == "news":
                        rows = [
                            r
                            for r in rows
                            if r["published"]
                            and 0
                            <= (today - publication(r["published"])).days
                            < spec.days
                        ]
                    pages.extend(rows[:3])
                except (OSError, ValueError, TypeError):
                    profile["issues"].append(f"{kind.title()} search unavailable.")
            if pages:
                pending[v] = pool.submit(select, v, pages)
        for v in vendors:
            profile = profiles[v.name]
            if v.url:
                try:
                    profile["prices"] = tasks[v, "pricing"].result()
                except (
                    httpx.HTTPError,
                    OSError,
                    ValueError,
                    LookupError,
                    RecursionError,
                ):
                    profile["issues"].append("Vendor page unavailable or unreadable.")
                if profile["prices"]:
                    profile["support"]["Pricing"] = profile["prices"]
                else:
                    profile["issues"].append(
                        "No complete official price for the requested market."
                    )
            if v in pending:
                try:
                    profile["support"].update(pending[v].result())
                except (OSError, ValueError, RuntimeError, TypeError, ArithmeticError):
                    profile["issues"].append(
                        "Passage selection failed. Check the model or remaining budget."
                    )
            profile["evidence"] = {
                field: items[0] for field, items in profile["support"].items()
            }
    return profiles
