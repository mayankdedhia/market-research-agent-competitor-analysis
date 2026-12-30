"""Bounded, parallel evidence collection for one approved custom comparison."""

import os
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime
from threading import Event
from urllib.parse import urlsplit

import httpx
from bs4 import BeautifulSoup
from dotenv import dotenv_values

from .collection import extract, provider_for, publication
from .discovery import identity
from .evidence import KINDS, normalize
from .live import KEYS, ROOT, post
from .live_discovery import ApprovedShortlist, india_product, settings
from .product_features import descriptions
from .providers import ADAPTERS
from .rendered import capture_data
from .subscriptions import plan_evidence, review_sources
from .vendor_prices import (
    amazon_listing,
    amazon_price,
    amazon_search_url,
    amazon_url,
    matches,
    price_records,
    read_html,
    vendor_url,
)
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
    return approved.product_names


def vendors_for(approved, urls):
    names = products(approved)
    if len(urls) != len(names):
        raise ValueError("Review a vendor page for each selected product.")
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
        if spec.kind == "Physical product":
            if vendor.url:
                return f"site:{vendor.domain}/products/ {vendor.name}"
            return f"{vendor.name} {spec.geography} official product inurl:products"
        return f"{base} official website product pricing"
    terms = "features specifications limits compatibility intended users"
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
        if page.url.scheme != "https":
            continue
        if kind == "vendor" and spec.kind == "Physical product":
            if not product_link(vendor, str(page.url), page.title):
                continue
        elif not matches(vendor.name, page.title + " " + page.excerpt):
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


def product_link(vendor, url, title):
    """Loose title and slug matching for suggestions only, never evidence."""
    try:
        parts = urlsplit(vendor_url(url.split("#")[0]))
    except ValueError:
        return False
    host = identity(url)
    if vendor.url and host != vendor.domain and not host.endswith("." + vendor.domain):
        return False
    if parts.path in ("", "/") or any(
        host == d or host.endswith("." + d)
        for d in (
            "amazon.in",
            "amazon.com",
            "flipkart.com",
            "shopsy.in",
            "tradeindia.com",
            "indiamart.com",
            "youtube.com",
            "facebook.com",
            "instagram.com",
        )
    ):
        return False
    words = re.findall(r"\w+", vendor.name.casefold())
    text = f"{host} {parts.path} {title}".casefold()
    return bool(words) and all(matches(word, text) for word in words)


def find_pages(approved):
    env = dotenv_values(ROOT / ".env", interpolate=False) | dict(os.environ)

    selections = {m.name: m.selection for m in approved.rivals}

    def find(name):
        spec = approved.spec
        vendor = Vendor(name, spec.website if name == spec.target else "")
        try:
            rows = lookup(env, spec, vendor, "vendor")
        except (OSError, ValueError):
            rows = []
        if spec.kind == "Physical product":
            source = selections.get(name)
            if source and product_link(vendor, source["url"], source["title"]):
                rows.insert(0, source)
            rows.sort(key=lambda r: "/products/" not in urlsplit(r["url"]).path)
        return list({r["url"]: r for r in rows}.values())

    with ThreadPoolExecutor(max_workers=4) as pool:
        return dict(
            zip(products(approved), pool.map(find, products(approved)), strict=True)
        )


def product_page(vendor, html):
    soup = BeautifulSoup(html, "html.parser")
    title = normalize(soup.title.get_text(" ")) if soup.title else ""
    main = soup.find("main") or soup
    for tag in main.select(
        "script, style, nav, footer, noscript, template, aside, [hidden]"
    ):
        tag.decompose()
    heading = main.find("h1")
    if heading:
        title = normalize(title + " " + heading.get_text(" "))
    text = descriptions(main)
    if not matches(vendor.name, title):
        details = normalize(main.get_text(" "))
        brand, _, model = vendor.name.partition(" ")
        labelled = model and matches(f"Brand {brand} Item Name {model}", details)
        if not labelled and not (matches(brand, title) and matches(vendor.name, text)):
            return None
        title = vendor.name
    if not text.strip(" |"):
        return None
    return {
        "kind": "product",
        "url": vendor.url,
        "title": title[:160],
        "text": text,
        "published": None,
        "provider": "Confirmed product page",
    }


def price_sources(approved, urls, amazon_urls):
    names = products(approved)
    official = list(urls)
    if len(official) != len(names):
        raise ValueError("Review a vendor page for each selected product.")
    marketplace = {}
    for i, name in enumerate(names):
        link = (amazon_urls or {}).get(name, "")
        if identity(official[i]) == "amazon.in":
            if link:
                raise ValueError("Use one Amazon.in product link per product.")
            link, official[i] = official[i], ""
        if link:
            if (
                approved.spec.kind != "Physical product"
                or approved.spec.geography.casefold() != "india"
            ):
                raise ValueError(
                    "Amazon.in pricing requires a physical product in India."
                )
            marketplace[name] = amazon_url(link)
    if len(set(marketplace.values())) != len(marketplace):
        raise ValueError("Choose distinct Amazon.in products.")
    return vendors_for(approved, official), marketplace


def single_product(url, html):
    """Only a unique same-origin storefront product path, never a redirect."""
    if urlsplit(url).path != "/":
        return None
    soup = BeautifulSoup(html, "html.parser")
    paths = {
        a["href"]
        for a in soup.select("a[href]")
        if re.fullmatch(r"/products/[a-zA-Z0-9_-]+", a["href"])
    }
    if len(paths) == 1:
        return urlsplit(url)._replace(path=paths.pop(), query="").geturl()
    return None


def check_missing_amazon_price(profile, today):
    """Check one unique listing after the official price checks have finished."""
    name = profile["name"]
    try:
        search = read_html(amazon_search_url(name))
        url = amazon_listing(name, search)
        row = amazon_price(name, url, today, read_html(url))
    except ValueError as exc:
        issue = str(exc)
        if not issue.startswith("Amazon.in"):
            issue = "Amazon.in search or product page could not be verified."
    except (httpx.HTTPError, OSError, LookupError, RecursionError):
        issue = "Amazon.in search or product page unavailable."
    else:
        profile["amazon_url"] = url
        reconcile_prices(profile, [row])
        profile["diagnostics"].append(f"Amazon.in · verified active offer at {url}")
        return
    profile["diagnostics"].append(issue)
    profile["issues"].append(issue)


def subscription_page(vendor, today, geography):
    """Read one confirmed page or a fresh operator capture, including bundle proof."""
    data = capture_data(vendor.url, today)
    html = data["html"] if data else read_html(vendor.url)
    if data and "bundle" in data:
        from .bundle import bundle_rates, guide_page

        rows = bundle_rates(
            vendor.name, vendor.url, today, html, data["bundle"], geography
        )
        page = guide_page(vendor.name, vendor.url, data["bundle"]) if rows else None
        return rows, page, vendor.url, True
    rows = price_records(
        vendor.name, "SaaS subscription", vendor.url, today, html, geography=geography
    )
    return rows, plan_evidence(vendor, html), vendor.url, bool(data)


def collect_custom(
    approved,
    urls,
    *,
    retry=False,
    amazon_urls=None,
    resolve_homepages=False,
    search_amazon=False,
):
    vendors, marketplace = price_sources(approved, urls, amazon_urls)
    spec = approved.spec
    today = datetime.now(UTC).date()
    env, budget = settings()
    budget_blocked = Event()
    profiles = {
        v.name: {
            "observed": str(today),
            "name": v.name,
            "website": v.url,
            "amazon_url": marketplace.get(v.name, ""),
            "unavailable_prices": [],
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

    direct = {}

    def prices(v):
        if spec.kind == "SaaS subscription":
            return subscription_page(v, today, spec.geography)
        html = read_html(v.url)
        rows = price_records(
            v.name,
            spec.kind,
            v.url,
            today,
            html,
            include_unavailable=True,
            geography=spec.geography,
        )
        if resolve_homepages and spec.kind == "Physical product" and not rows:
            product_url = single_product(v.url, html)
            if product_url:
                html = read_html(product_url)
                v = Vendor(v.name, product_url)
                rows = price_records(
                    v.name, spec.kind, v.url, today, html, include_unavailable=True
                )
        if spec.geography.casefold() == "india":
            rows = [r for r in rows if r["offers"][0]["currency"] == "INR"]
        return rows, product_page(v, html), v.url, False

    def amazon(v):
        url = marketplace[v.name]
        html = read_html(url)
        try:
            return amazon_price(v.name, url, today, html), ""
        except ValueError as exc:
            return None, str(exc)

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
                        if v.url:
                            tasks[v, kind] = pool.submit(prices, v)
                        if v.name in marketplace:
                            tasks[v, "amazon"] = pool.submit(amazon, v)
                    else:
                        tasks[v, kind] = pool.submit(
                            lookup, env, spec, v, kind, fields if attempt else ()
                        )

            pending = {}
            for v, fields in requested.items():
                profile = profiles[v.name]
                if (v, "pricing") in tasks:
                    try:
                        rates, page, source, rendered = tasks[v, "pricing"].result()
                        if rendered:
                            profile["diagnostics"].append(
                                "Used a local capture of the confirmed pricing URL."
                            )
                        if spec.kind == "SaaS subscription" and not rates:
                            profile["diagnostics"].append(
                                "No unambiguous subscription for this market. Check the plan, currency, unit, billing cycle and any introductory terms."
                            )
                        profile["website"] = source
                        reconcile_prices(profile, rates)
                        if page and spec.kind == "SaaS subscription":
                            check_selections(
                                profile,
                                v,
                                [page],
                                {},
                                ("Core features", "Positioning"),
                                tuple(profiles),
                            )
                        elif page:
                            direct[v] = page
                            profile["diagnostics"].append(
                                f"Official product page · {len(page['text'])} characters selected."
                            )
                        elif spec.kind == "Physical product":
                            profile["diagnostics"].append(
                                "No matching product identity or readable description on the official page."
                            )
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
                if (v, "amazon") in tasks:
                    try:
                        record, issue = tasks[v, "amazon"].result()
                        if record:
                            reconcile_prices(profile, [record])
                        else:
                            profile["diagnostics"].append(issue)
                    except (
                        httpx.HTTPError,
                        OSError,
                        ValueError,
                        LookupError,
                        RecursionError,
                    ):
                        profile["diagnostics"].append(
                            "Amazon.in page unavailable or unreadable."
                        )
                pages = []
                if v in direct and any(KINDS[f] == "product" for f in fields):
                    pages.append(direct[v])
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
                if spec.kind == "SaaS subscription":
                    review_sources(profile, spec.geography)

        if search_amazon and india_product(spec):
            # Run once, after retries. Never override an explicit marketplace choice.
            missing_prices = [
                p
                for p in profiles.values()
                if p["website"]
                and not p["amazon_url"]
                and not p["prices"]
                and not p["conflicts"].get("Pricing")
            ]
            list(
                pool.map(
                    check_missing_amazon_price,
                    missing_prices,
                    [today] * len(missing_prices),
                )
            )

    for profile in profiles.values():
        missing = summarize(profile)
        profile.pop("opposing")
        if not profile["website"]:
            profile["issues"].append(
                "No official page confirmed. Official product evidence skipped."
            )
        if profile["status"]["Pricing"] == "Missing":
            if profile["unavailable_prices"]:
                profile["issues"].append(
                    "The official listing is sold out. Its price is shown for reference only."
                )
            else:
                profile["issues"].append(
                    "No matching purchase price found. Check the exact product page and selected variant."
                )
        if profile["amazon_url"] and not any(
            r["provider"] == "Amazon.in" for r in profile["prices"]
        ):
            profile["issues"].extend(
                dict.fromkeys(
                    d for d in profile["diagnostics"] if d.startswith("Amazon.in")
                )
            )
        if budget_blocked.is_set() and any(f != "Pricing" for f in missing):
            profile["issues"].append(
                "Model budget or metering blocked further selection."
            )
    return profiles
