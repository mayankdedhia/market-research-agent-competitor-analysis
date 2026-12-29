"""One bounded, extractive research agent per confirmed Asana competitor."""

import json
import re
from collections import Counter
from datetime import UTC, date, datetime
from email.utils import parsedate_to_datetime
from urllib.parse import quote

import httpx
from dotenv import dotenv_values

from .asana import PRODUCTS, SCOPE
from .evidence import (
    FIELDS,
    KINDS,
    PROMPT,
    confidence,
    critique,
    english_candidate,
    normalize,
    passages,
    selection_format,
    validate,
)
from .live import KEYS, MODEL, ROOT, Budget, complete, post
from .pricing import SEPARATE_TERMS, format_offer, reconcile
from .providers import ADAPTERS
from .reports import Draft

BY_DOMAIN = {p.domain: p for p in PRODUCTS}


def publication(value):
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value[:10])
    except (TypeError, ValueError):
        try:
            return parsedate_to_datetime(value).date()
        except (ValueError, TypeError, AttributeError, OverflowError):
            return None


def sources(data, kind, fit, today, provider="Tavily", rejected=None):
    adapter = ADAPTERS[provider]
    if rejected is None:
        rejected = Counter()
    if not isinstance(data.get("results"), list):
        raise ConnectionError
    for item in data["results"]:
        try:
            page = adapter.parse({"results": [item]})[0]
        except ConnectionError:
            rejected["invalid URL"] += 1
            continue
        url = page.url
        if url.scheme != "https" or (
            kind != "news"
            and url.host != fit.domain
            and not url.host.endswith("." + fit.domain)
        ):
            rejected["wrong domain or protocol"] += 1
            continue
        path = url.path.lower()
        locale = re.match(r"^/([a-z]{2})(?:-[a-z]{2,4})?/", path)
        if (locale and locale[1] != "en") or not english_candidate(
            page.excerpt or page.title
        ):
            rejected["locale or language mismatch"] += 1
            continue
        content = normalize(page.excerpt)
        title = normalize(page.title)[:130]
        if not re.search(
            r"\b" + re.escape(fit.name) + r"\b", title + " " + content, re.IGNORECASE
        ):
            rejected["missing product name"] += 1
            continue
        published = None
        if kind == "news":
            published = publication(
                item.get("published_date") or item.get("publishedDate")
            )
            if not published or not 0 <= (today - published).days < SCOPE.days:
                rejected["undated or outside window"] += 1
                continue
        # Center long pages on the first useful passage, preserving the source text.
        signal = {
            "pricing": r"\$\s*\d|USD\s*\d|contact sales",
            "product": r"\bteams?\b|features|sprints?",
            "news": re.escape(fit.name),
        }[kind]
        match = re.search(signal, content, re.IGNORECASE)
        start = max(0, match.start() - 180) if match else 0
        body = (title + " | " + content[start : start + 790]).strip(" |")
        priority = int("/en-us/" in path or "country=us" in str(url).lower()) + int(
            bool(match)
        )
        yield {
            "kind": kind,
            "text": body,
            "url": str(url).split("#")[0],
            "published": str(published) if published else None,
            "provider": provider,
            "priority": priority,
        }


QUERIES = {
    "pricing": (
        "pricing plans USD per user per month billed annually",
        "subscription rates USD monthly annual billing plans FAQ",
    ),
    "product": (
        "features software development teams benefits overview",
        "software team use cases target customers features",
    ),
    "news": ("product updates releases news", "announcements launches new features"),
}
PATHS = {"atlassian.com": "/software/jira", "monday.com": "/dev"}


def provider_for(env, kind, attempt):
    fallback = ("Context", "Exa") if kind == "product" else ("Exa", "Context")
    if kind == "news":
        fallback = ("Exa",)
    order = (*fallback, "Tavily") if attempt else ("Tavily", *fallback)
    return next((name for name in order if env.get(KEYS[name])), None)


def search(client, env, fit, kind, attempt, today, diagnostics, fields):
    provider = provider_for(env, kind, attempt)
    if not provider:
        raise ConnectionError
    adapter = ADAPTERS[provider]
    query = QUERIES[kind][attempt]
    if (
        attempt
        and kind == "product"
        and ("Positioning" in fields) != ("Core features" in fields)
    ):
        query = (
            "target audience customer benefits overview"
            if "Positioning" in fields
            else "features capabilities software development sprints"
        )
    if kind != "news":
        path = PATHS.get(fit.domain, "") if not attempt else ""
        query = f"site:{fit.domain}{path} {query}"
    else:
        query += f" last {SCOPE.days} days"
    payload = adapter.payload(f'"{fit.name}" {query} US English')
    if provider == "Tavily":
        payload.update(max_results=5, search_depth="basic")
        if kind == "news":
            payload.update(topic="news", days=SCOPE.days)
        else:
            payload.update(include_domains=[fit.domain])
    elif provider == "Exa":
        payload.update(numResults=5, contents={"text": {"maxCharacters": 1800}})
        if kind != "news":
            payload["includeDomains"] = [fit.domain]
    else:
        payload["index"]["highlights"] = {"maxCharacters": 1800}
    data = post(
        client, adapter.endpoint, env[KEYS[provider]], payload, retry_transport=False
    )
    rejected = Counter()
    unique = {p["url"]: p for p in sources(data, kind, fit, today, provider, rejected)}
    ranked = sorted(unique.values(), key=lambda p: p["priority"], reverse=True)
    summary = f"{provider} · {kind} · {len(data['results'])} results · {min(3, len(ranked))} selected"
    for reason, count in rejected.items():
        summary += f" · {count} {reason}"
    diagnostics.append(summary)
    return ranked[:3]


def extract(client, env, budget, fit, pages, fields, diagnostics):
    context = [
        {"id": i, "kind": p["kind"], "passages": passages(p["text"])}
        for i, p in enumerate(pages)
    ]

    # Keep every category represented under the shared model input limit.
    def encode():
        return json.dumps(
            {"product": fit.name, "requested_fields": fields, "pages": context},
            ensure_ascii=False,
        )

    while len(encode().encode()) > 10400:
        longest = max(context, key=lambda p: len(json.dumps(p["passages"])))
        longest["passages"].pop()
    raw = complete(
        client,
        env["OPENROUTER_API_KEY"],
        budget,
        PROMPT,
        encode(),
        retry_transport=False,
        response_format=selection_format(fields),
    )
    shown = [
        {**page, "shown": row["passages"]}
        for page, row in zip(pages, context, strict=True)
    ]
    return validate(json.loads(raw), shown, fields, diagnostics)


def collect(domain, update):
    fit = BY_DOMAIN[domain]
    today = datetime.now(UTC).date()
    env = dotenv_values(ROOT / ".env", interpolate=False)
    evidence, issues = {}, []
    profile = {"observed": str(today), "evidence": evidence, "issues": issues}
    diagnostics = profile["diagnostics"] = []
    profile["support"] = {}
    try:
        if (
            not any(env.get(key) for key in KEYS.values())
            or env.get("OPENROUTER_MODEL", MODEL) != MODEL
            or not all(
                env.get(k)
                for k in (
                    "OPENROUTER_API_KEY",
                    "OPENROUTER_TEST_BUDGET_USD",
                )
            )
        ):
            raise ValueError
        budget = Budget(
            ROOT / "storage" / "openrouter-tests.sqlite",
            env["OPENROUTER_TEST_BUDGET_USD"],
        )
    except (ValueError, ArithmeticError):
        profile["observed"] = None
        issues.append(
            "Check search provider and OpenRouter credentials, model and spending cap."
        )
        profile["confidence"] = confidence(profile)
        return profile

    # Share the two-attempt allowance with transport failures. Completed fields
    # never get overwritten by the follow-up, even on a shared product page.
    fields = list(FIELDS)
    prices = {}
    pricing_issues = []
    unavailable = set()
    cached = []
    with httpx.Client(timeout=10) as client:
        for attempt in range(2):
            pages = cached
            cached = []
            retained = {page["kind"] for page in pages}
            for kind in dict.fromkeys(KINDS[field] for field in fields):
                if kind in retained:
                    continue
                update(("retrying " if attempt else "") + kind)
                try:
                    pages.extend(
                        search(
                            client, env, fit, kind, attempt, today, diagnostics, fields
                        )
                    )
                    unavailable.discard(kind)
                except (OSError, ValueError):
                    diagnostics.append(
                        f"{provider_for(env, kind, attempt) or 'No provider'} · {kind} · search unavailable"
                    )
                    unavailable.add(kind)
            if not pages:
                diagnostics.append("No eligible pages for extraction")
                continue
            update("checking evidence")
            try:
                result = extract(client, env, budget, fit, pages, fields, diagnostics)
            except RuntimeError:
                issues.append("Check the model spending cap before further collection.")
                break
            except (OSError, ValueError, TypeError, ArithmeticError) as exc:
                if isinstance(exc, OSError):
                    diagnostics.append("Model request failed")
                elif isinstance(exc, json.JSONDecodeError):
                    diagnostics.append("Invalid model JSON")
                else:
                    diagnostics.append("Invalid model input, response or usage")

                cached = pages
                if attempt:
                    issues.append(
                        "Evidence extraction failed. Check the model response."
                    )
                continue
            for field in fields:
                if field not in result:
                    continue
                if field == "Pricing":
                    for item in result[field]:
                        prices[(item["url"], item["quote"])] = item
                    entries = list(prices.values())
                    pricing_issues = [
                        issue for issue in reconcile(entries) if issue != SEPARATE_TERMS
                    ]
                    evidence[field] = entries[0]
                    profile["prices"] = entries
                else:
                    evidence[field] = result[field][0]
                    profile["support"][field] = result[field]
            profile["pricing_issues"] = pricing_issues
            fields = [
                field
                for field, status in critique(profile).items()
                if status != "Cited"
            ]
            if fields and not attempt:
                diagnostics.append(
                    "Critic requested a second pass for " + ", ".join(fields)
                )
            if not fields:
                break
    issues.extend(f"Search unavailable for {kind}." for kind in sorted(unavailable))
    issues.extend(pricing_issues)
    profile["confidence"] = confidence(profile)
    return profile


def escape(value):
    return re.sub(r"([^\w\s])", r"\\\1", value)


def findings(
    key,
    profiles,
    version=1,
    action="Check plan terms and evidence gaps before comparing vendors.",
):
    lines = [
        "# Asana alternatives",
        f"US · Small software teams · Version {version}",
        "Search excerpts matched to sources. Confirm meaning and billing terms before comparing prices.",
    ]
    if any(p.get("confidence") for p in profiles.values()):
        lines.append(
            "Evidence confidence ranges from 0 (missing) to 3 (matching details across pages). Pages can share a publisher."
        )
    for domain, profile in profiles.items():
        lines.append(f"## {BY_DOMAIN[domain].name}")
        if profile["observed"]:
            lines.append(f"Checked {profile['observed']} UTC")
        lines.extend(profile["issues"])
        for field in FIELDS:
            item = profile["evidence"].get(field)
            rating = profile.get("confidence", {}).get(field)
            heading = f"**{field}**"
            if rating:
                heading += f" · {rating['score']}/3 · {rating['reason']}"
            if field == "Pricing" and profile.get("prices"):
                lines.append(heading)
                for index, price in enumerate(profile["prices"], 1):
                    url = quote(price["url"], safe=":/?&=%+._-")
                    for offer in price.get("offers", []):
                        lines.append(f"- {format_offer(offer)} [Source {index}]({url})")
                    lines.append(
                        f"- {escape(price['quote'])} [Source {index} excerpt]({url})"
                    )
                continue
            if item:
                excerpts = []
                for citation in profile.get("support", {}).get(field, [item]):
                    url = quote(citation["url"], safe=":/?&=%+._-")
                    when = citation["published"] or "Official page"
                    excerpts.append(f"{escape(citation['quote'])} [{when}]({url})")
                value = " · ".join(excerpts)
            elif field == "Recent news":
                value = f"No verified news found in the last {SCOPE.days} days."
            else:
                value = "Missing evidence"
            lines.append(heading + ("\n\n" if rating else " · ") + value)
    lines.extend(["## Suggested next step", action])
    return Draft(
        run_id=key,
        version=version,
        audience=SCOPE.audience,
        action=action,
        markdown="\n\n".join(lines),
        domains=tuple(profiles),
    )
