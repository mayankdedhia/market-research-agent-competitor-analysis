"""Bounded, parallel evidence collection for one approved custom comparison."""

import os
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime
from threading import Event

import httpx
from dotenv import dotenv_values

from .collection import extract, provider_for, publication
from .discovery import identity
from .evidence import KINDS, normalize
from .live import KEYS, ROOT, post
from .live_discovery import ApprovedShortlist, settings
from .providers import ADAPTERS
from .vendor_prices import matches, price_records, read_html, vendor_url
from .verification import FIELDS as REVIEW_FIELDS
from .verification import (
    check_selections,
    reconcile_prices,
    summarize,
)

FIELDS = REVIEW_FIELDS[1:]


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


def query(spec, vendor, kind, retry_fields=()):
    base = f'"{vendor.name}" {spec.market} {spec.geography}'
    if kind == "news":
        terms = (
            "press releases product changes"
            if retry_fields
            else "launches updates announcements"
        )
        return f"{base} {terms} last {spec.days} days"
    if kind == "vendor":
        return f"{base} official website product pricing"
    terms = "features benefits"
    if retry_fields:
        terms = " ".join(
            t
            for f, t in (
                ("Core features", "specifications capabilities"),
                ("Positioning", "intended audience use cases"),
            )
            if f in retry_fields
        )
    return f"site:{vendor.domain} {base} {terms} for {spec.buyer}"


def lookup(env, spec, vendor, kind, retry_fields=()):
    provider = provider_for(env, kind, bool(retry_fields))
    if not provider:
        raise ConnectionError("Search provider unavailable")
    adapter = ADAPTERS[provider]
    payload = adapter.payload(query(spec, vendor, kind, retry_fields))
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


def collect_custom(approved, urls, *, retry=False):
    vendors = vendors_for(approved, urls)
    spec = approved.spec
    today = datetime.now(UTC).date()
    env, budget = settings()
    budget_blocked = Event()
    profiles = {
        v.name: {
            "observed": str(today),
            "name": v.name,
            "website": v.url,
            "support": {},
            "prices": [],
            "issues": [],
            "diagnostics": [],
            "conflicts": {},
            "opposing": {},
            "retried": (),
        }
        for v in vendors
    }

    def prices(v):
        rows = price_records(v.name, spec.kind, v.url, today, read_html(v.url))
        if spec.geography.casefold() == "india":
            rows = [r for r in rows if r["offers"][0]["currency"] == "INR"]
        return rows

    def select(v, pages, fields):
        if budget_blocked.is_set():
            return {}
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

    # One search per unresolved category and one selection per product per pass.
    # A second pass requires explicit approval and cannot replace supported fields.
    with ThreadPoolExecutor(max_workers=8) as pool:
        for attempt in range(2 if retry else 1):
            tasks = {}
            requested = {}
            for v in vendors:
                profile = profiles[v.name]
                fields = summarize(profile)
                if budget_blocked.is_set():
                    fields = tuple(f for f in fields if f == "Pricing")
                if not fields:
                    continue
                requested[v] = fields
                if attempt:
                    profile["retried"] = fields
                    profile["diagnostics"].append("Retry · " + ", ".join(fields))
                for kind in dict.fromkeys(KINDS[f] for f in fields):
                    if kind == "pricing":
                        tasks[v, kind] = pool.submit(prices, v)
                    else:
                        tasks[v, kind] = pool.submit(
                            lookup, env, spec, v, kind, fields if attempt else ()
                        )

            pending = {}
            for v, fields in requested.items():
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
                        profile["diagnostics"].append(
                            f"{kind.title()} search unavailable."
                        )
                if pages:
                    selectable = [
                        f for f in fields if any(p["kind"] == KINDS[f] for p in pages)
                    ]
                    pending[v] = (
                        pages,
                        selectable,
                        pool.submit(select, v, pages, selectable),
                    )

            for v in requested:
                profile = profiles[v.name]
                if (v, "pricing") in tasks:
                    try:
                        reconcile_prices(profile, tasks[v, "pricing"].result())
                    except (
                        httpx.HTTPError,
                        OSError,
                        ValueError,
                        LookupError,
                        RecursionError,
                    ):
                        profile["diagnostics"].append(
                            "Vendor page unavailable or unreadable."
                        )
                if v in pending:
                    pages, selectable, task = pending[v]
                    try:
                        result = task.result()
                    except (RuntimeError, ArithmeticError):
                        budget_blocked.set()
                        profile["diagnostics"].append(
                            "Selection stopped. Check model budget and metering."
                        )
                        result = {}
                    except (OSError, ValueError, TypeError):
                        profile["diagnostics"].append("Passage selection failed.")
                        result = {}
                    check_selections(
                        profile, v, pages, result, selectable, tuple(profiles)
                    )

    for profile in profiles.values():
        missing = summarize(profile)
        profile.pop("opposing")
        if not profile["website"]:
            profile["issues"].append(
                "No vendor page confirmed. Pricing and product evidence skipped."
            )
        elif profile["status"]["Pricing"] == "Missing":
            profile["issues"].append(
                "No complete official price for the requested market."
            )
        if budget_blocked.is_set() and any(f != "Pricing" for f in missing):
            profile["issues"].append(
                "Model budget or metering blocked further selection."
            )
    return profiles
