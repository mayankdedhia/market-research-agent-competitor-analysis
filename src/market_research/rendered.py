"""Operator-only Chromium capture for public SaaS pages. No browser in the web app."""

import argparse
import json
import os
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path

from .vendor_prices import vendor_url


def location(folder, url):
    return Path(folder) / (sha256(url.encode()).hexdigest() + ".json")


def capture_data(url, today):
    folder = os.getenv("RESEARCH_RENDERED_DIR")
    if not folder:
        return None
    try:
        path = location(folder, url)
        if path.stat().st_size > 4_000_000:
            return None
        data = json.loads(path.read_text())
        captured = datetime.fromisoformat(data["captured"])
        age = (datetime.now(UTC) - captured).total_seconds()
        if (
            captured.date() == today
            and 0 <= age < 1800
            and data["url"] == url
            and isinstance(data["html"], str)
        ):
            return data
    except (OSError, ValueError, TypeError, KeyError):
        return None
    return None


def snapshot(url, today):
    data = capture_data(url, today)
    return data["html"] if data else None


# Preserve text and structure, omit page scripts, form values and links.
VISIBLE = """() => {
 const copy = el => {
   if (el.nodeType === 3) return document.createTextNode(el.textContent);
   if (el.nodeType !== 1 || el.matches('script,style,iframe,form,svg,template,noscript,nav,footer,[hidden],[aria-hidden=true]')) return;
   const style = getComputedStyle(el);
   if (style.display === 'none' || style.visibility === 'hidden') return;
   const out = document.createElement(/^(H[1-6]|P|LI|TABLE|TR|TD|TH|ARTICLE|SECTION|SPAN|DEL|S|STRIKE)$/.test(el.tagName) ? el.tagName : 'div');
   for (const attr of ['colspan', 'rowspan']) {
     if (el.hasAttribute(attr)) out.setAttribute(attr, el.getAttribute(attr));
   }
   if (el.matches('[aria-selected=true],[aria-pressed=true],[data-framer-name=active]') &&
       /^(Monthly|Annual)$/i.test(el.innerText.trim())) out.setAttribute('aria-selected','true');
   for (const node of el.childNodes) {
     const child = copy(node);
     if (child) out.append(child);
   }
   if (out.hasChildNodes()) return out;
 };
 const title = document.createElement('title');
 title.textContent = document.title;
 const currency = document.createElement('span');
 for (const el of document.querySelectorAll('[role=combobox][aria-label=Currency]')) {
   if (el.getClientRects().length) {
     currency.setAttribute('aria-label','Currency');
     currency.textContent = el.innerText.trim();
     break;
   }
 }
 return title.outerHTML + currency.outerHTML + copy(document.body).outerHTML;
}"""


def capture(browser, url, folder, *, usd=False):
    url = vendor_url(url)
    page = browser.new_page(
        locale="en-US", service_workers="block", accept_downloads=False
    )
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=25000)
        page.wait_for_timeout(5000)
        if usd:
            selector = page.get_by_role("combobox", name="Currency", exact=True)
            if selector.inner_text().strip() != "US Dollar $":
                selector.click()
                page.get_by_role("option", name="US Dollar $", exact=True).click()
                page.wait_for_timeout(3500)
            if selector.inner_text().strip() != "US Dollar $":
                raise ValueError("US dollar selection could not be verified.")
        html = page.evaluate(VISIBLE)
        if vendor_url(page.url) != url:
            raise ValueError("Confirm the final vendor URL before capturing.")
        payload = json.dumps(
            {"url": url, "captured": datetime.now(UTC).isoformat(), "html": html}
        )
        if len(payload) > 4_000_000:
            raise ValueError("Rendered page too large.")
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        location(folder, url).write_text(payload)
    finally:
        page.close()


def main():
    from playwright.sync_api import sync_playwright

    parser = argparse.ArgumentParser(
        description="Render trusted public pricing URLs in fresh Chromium contexts."
    )
    parser.add_argument(
        "--usd",
        action="store_true",
        help="Select US Dollar in the page currency control before capture.",
    )
    parser.add_argument("urls", nargs="+")
    args = parser.parse_args()
    folder = os.getenv("RESEARCH_RENDERED_DIR")
    if not folder:
        parser.error("Set RESEARCH_RENDERED_DIR to a private local directory first.")
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        try:
            for url in args.urls:
                capture(browser, url, Path(folder), usd=args.usd)
        finally:
            browser.close()


if __name__ == "__main__":
    main()
