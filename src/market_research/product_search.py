"""Interactive product discovery, independent of the two fixed brief datasets."""

import os

import httpx
from dotenv import dotenv_values

from .live import ROOT, post
from .providers import ADAPTERS


def search_query(spec):
    terms = [spec.target, "competitors and alternatives"]
    if spec.market != "the same product category":
        terms.append(spec.market)
    if spec.geography != "worldwide":
        terms.append(spec.geography)
    if spec.rivals:
        terms.append(spec.rivals)
    terms.extend(
        f'-"{name.strip()}"' for name in spec.exclusions.split(",") if name.strip()
    )
    return " ".join(terms)


def search_products(query):
    key = os.getenv("TAVILY_API_KEY") or dotenv_values(
        ROOT / ".env", interpolate=False
    ).get("TAVILY_API_KEY")
    if not key:
        raise ValueError("Set TAVILY_API_KEY in week3/.env to search the web.")
    adapter = ADAPTERS["Tavily"]
    with httpx.Client(timeout=15) as client:
        data = post(
            client, adapter.endpoint, key, adapter.payload(query), retry_transport=False
        )
    return adapter.parse(data)
