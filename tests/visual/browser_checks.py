"""Opt-in Playwright suite. See docs/visual_testing.md."""

import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

import pytest
from PIL import Image, ImageChops
from playwright.sync_api import expect, sync_playwright

from market_research import Research
from market_research.intake import PlanDraft

ROOT = Path(__file__).resolve().parents[2]
BASELINES = Path(__file__).parent / "baselines"
RESULTS = ROOT / "visual-results"


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as pw:
        engine = pw.chromium.launch()
        yield engine
        engine.close()


@pytest.fixture
def server(tmp_path):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    # Never consume local credentials in browser journeys.
    entry = tmp_path / "offline.py"
    entry.write_text(
        "import runpy, market_research.collection as collection\n"
        "collection.dotenv_values = lambda *args, **kwargs: {'OPENROUTER_TEST_BUDGET_USD': '1.00'}\n"
        "runpy.run_path('app.py', run_name='__main__')\n"
    )
    app = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "streamlit",
            "run",
            str(entry),
            "--server.headless=true",
            "--server.address=127.0.0.1",
            f"--server.port={port}",
            "--server.fileWatcherType=none",
        ],
        cwd=ROOT,
        env={**os.environ, "RESEARCH_DIR": str(tmp_path)},
    )
    try:
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            if app.poll() is not None:
                pytest.fail("Streamlit exited during startup")
            try:
                with urlopen(url + "/_stcore/health", timeout=1) as response:
                    if response.read() == b"ok":
                        break
            except (URLError, TimeoutError):
                time.sleep(0.1)
        else:
            pytest.fail("Streamlit startup timed out")
        yield url
    finally:
        app.terminate()
        app.wait(timeout=10)


def compare(actual, baseline):
    assert baseline.exists(), f"Missing baseline {baseline}"
    with Image.open(actual) as a, Image.open(baseline) as b:
        assert a.size == b.size, (
            f"{actual.name} changed dimensions from {b.size} to {a.size}"
        )
        diff = ImageChops.difference(a.convert("RGB"), b.convert("RGB"))
    red, green, blue = diff.split()
    mask = ImageChops.lighter(red, ImageChops.lighter(green, blue)).point(
        lambda v: 255 if v > 24 else 0
    )
    fraction = mask.histogram()[255] / (mask.width * mask.height)
    if fraction > 0.001:
        mask.save(actual.with_suffix(".diff.png"))
        pytest.fail(f"{actual.name}: {fraction:.3%} changed pixels exceeds 0.1%")


def capture(page, name):
    main = page.get_by_test_id("stMainBlockContainer")
    page.mouse.move(1, 1)
    page.evaluate("document.fonts.ready")
    page.get_by_test_id("stMain").evaluate("el => el.scrollTop = 0")
    expect(page.get_by_test_id("stException")).to_have_count(0)
    assert main.evaluate("el => el.scrollWidth <= el.clientWidth + 1"), (
        "Page overflows horizontally"
    )
    for selector in [".price", "button", "h1", "h2", "h3"]:
        assert main.locator(selector).evaluate_all(
            "els => els.every(el => el.scrollWidth <= el.clientWidth + 1)"
        ), f"Clipped {selector}"
    actual = RESULTS / f"{name}.png"
    baseline = BASELINES / actual.name
    # Streamlit scrolls inside a fixed-height shell. Expand only for the PNG
    # so the evidence and controls below the fold are captured too.
    viewport = page.viewport_size
    page.set_viewport_size(
        {**viewport, "height": int(main.bounding_box()["height"]) + 80}
    )
    try:
        main.screenshot(
            path=actual,
            animations="disabled",
            caret="hide",
            style='[data-testid="stHeader"] {visibility: hidden !important}',
            mask=[main.get_by_text("/3 sample records ·", exact=False)],
            mask_color="#e5eeeb",
        )
    finally:
        page.set_viewport_size(viewport)
    if os.getenv("UPDATE_VISUALS") == "1" and not os.getenv("CI"):
        baseline.write_bytes(actual.read_bytes())
    else:
        compare(actual, baseline)


@pytest.mark.parametrize(
    "device,width,height", [("desktop", 1440, 960), ("mobile", 390, 844)]
)
def test_brief(browser, server, device, width, height):
    RESULTS.mkdir(exist_ok=True)
    for old in RESULTS.glob(f"{device}-*.png"):
        if not old.stem.endswith(("-dashboard", "-progress")):
            old.unlink()
    page = browser.new_page(
        viewport={"width": width, "height": height},
        reduced_motion="reduce",
        locale="en-US",
    )
    page.set_default_timeout(12000)
    try:
        page.goto(server)
        page.get_by_role("button", name="Try Canvasport sample").click()
        expect(page.get_by_text("Proofharbor", exact=True)).to_be_visible(timeout=20000)
        capture(page, device + "-plan")
        request = page.get_by_role("textbox", name="What would you like to research?")
        request.fill("Mercury competitors")
        request.press("Enter")
        page.get_by_role("button", name="Propose new plan").click()
        start = page.get_by_role("button", name="Search the web")
        expect(page.get_by_text("Which Mercury", exact=False)).to_be_visible()
        expect(start).to_be_disabled()
        page.get_by_text("Use a form · Edit fields", exact=True).click()
        website = page.get_by_role("textbox", name="Website (optional)")
        expect(website).to_be_visible()
        capture(page, device + "-fields")
        website.fill("https://mercury.example")
        website.press("Enter")
        expect(start).to_be_enabled()
        page.get_by_text("Edit statement", exact=True).click()
        statement = page.get_by_role(
            "textbox", name="Keep the sentence structure", exact=False
        )
        expect(statement).to_be_visible()
        capture(page, device + "-statement")
        request.fill("Canvasport")
        request.press("Enter")
        page.get_by_role("button", name="Propose new plan").click()
        expect(
            page.get_by_role("heading", name="Canvasport competitor brief")
        ).to_be_visible()
        expect(page.get_by_text("Who will read this brief?")).to_have_count(0)
        page.get_by_role("button", name="Confirm and start").click()
        approve = page.get_by_role("button", name="Approve and save")
        expect(approve).to_be_enabled()
        expect(page.get_by_text("Change readers", exact=True)).to_have_count(0)
        capture(page, device + "-review")
        page.get_by_text("Sources", exact=True).click()
        for i in range(1, 4):
            link = page.locator(f'a[href="#source-{i}"]').first
            expect(link).to_have_text(f"[{i}]")
            expect(link).to_have_css("text-decoration-line", "none")
            expect(link).to_have_css("vertical-align", "super")
            link.click()
            expect(page.locator(f"#source-{i}")).to_be_in_viewport()
        page.get_by_text("See scores and selection evidence").click()
        expect(page.get_by_text("Kiteframe · 10/10")).to_be_visible()
        page.get_by_test_id("stRadio").get_by_text("Proofharbor", exact=True).click()
        expect(approve).to_be_disabled()
        capture(page, device + "-shortlist")
        editor = page.get_by_role("textbox", name="Suggested next step")
        note = "Ask five studios about review delays."
        editor.fill(note)
        editor.press("Tab")
        expect(approve).to_be_disabled()
        page.get_by_role("button", name="Apply revision").click()
        expect(page.get_by_text(note, exact=True).first).to_be_visible()
        approve.click()
        download = page.get_by_text("Download Markdown", exact=True)
        expect(download).to_be_visible()
        capture(page, device + "-approved")
        with page.expect_download() as event:
            download.click()
        report = event.value.path().read_text()
        assert "Inkpad" in report and "Proofharbor" not in report
        assert note in report and "Executive · Version 2" in report
        for i in range(1, 4):
            assert f"(#source-{i})" in report and f"### Source {i}" in report
    except BaseException:
        page.screenshot(path=RESULTS / f"{device}-failure.png")
        raise
    finally:
        page.context.close()


@pytest.mark.parametrize(
    "device,width,height", [("desktop", 1440, 960), ("mobile", 390, 844)]
)
def test_dashboard(browser, server, tmp_path, device, width, height):
    RESULTS.mkdir(exist_ok=True)
    # Hold all slots before Streamlit starts so the fourth request stays queued.
    with Research(tmp_path) as desk:
        for region in ["India", "Canada", "Japan"]:
            plan = PlanDraft.propose(target="Canvasport", geography=region)
            desk.enqueue(plan, plan.confirmation)
            assert desk.claim()
    page = browser.new_page(
        viewport={"width": width, "height": height},
        reduced_motion="reduce",
        locale="en-US",
    )
    try:
        page.goto(server)
        page.get_by_role("button", name="Try Canvasport sample").click()
        page.get_by_role("button", name="Confirm and start").click()
        expect(page.get_by_text("Queued · #1", exact=False)).to_be_visible()
        expect(page.get_by_text("0/3 sample records", exact=False)).to_be_visible()
        capture(page, device + "-progress")
        page.get_by_role("button", name="All requests").click()
        expect(
            page.get_by_text("3 of 3 active · 1 queued", exact=False)
        ).to_be_visible()
        expect(page.get_by_role("button", name="Cancel request")).to_have_count(4)
        capture(page, device + "-dashboard")
        page.get_by_role("button", name="Cancel request").first.click()
        expect(page.get_by_text("Cancelled", exact=True)).to_be_visible()
        page.get_by_role("button", name="Review brief").click(timeout=10000)
        expect(page.get_by_role("button", name="Approve and save")).to_be_enabled()
    except BaseException:
        page.screenshot(path=RESULTS / f"{device}-dashboard-failure.png")
        raise
    finally:
        page.context.close()


@pytest.mark.parametrize(
    "device,width,height", [("desktop", 1440, 960), ("mobile", 390, 844)]
)
def test_asana(browser, server, device, width, height):
    RESULTS.mkdir(exist_ok=True)
    page = browser.new_page(
        viewport={"width": width, "height": height},
        reduced_motion="reduce",
        locale="en-US",
    )
    page.set_default_timeout(8000)
    try:
        page.goto(server)
        page.get_by_role("button", name="Try Canvasport sample").click()
        expect(page.get_by_text("Proofharbor", exact=True)).to_be_visible(timeout=20000)
        if device == "mobile":
            page.get_by_test_id("stExpandSidebarButton").click()
        page.get_by_role("button", name="Asana discovery").click()
        expect(page.get_by_text("Asana alternatives", exact=True)).to_be_visible()
        if device == "mobile" and page.get_by_test_id("stSidebar").is_visible():
            page.mouse.click(width - 8, height / 2)
        confirm = page.get_by_role("button", name="Confirm shortlist")
        expect(confirm).to_be_disabled()
        for name in ("Jira", "ClickUp", "Trello"):
            page.get_by_test_id("stCheckbox").get_by_text(name, exact=True).click()
        expect(confirm).to_be_enabled()
        capture(page, device + "-asana")
        confirm.click()
        expect(page.get_by_role("button", name="Approve and save")).to_be_visible(
            timeout=15000
        )
        expect(page.get_by_text("Missing evidence", exact=False).first).to_be_visible()
        expect(page.get_by_text("Evidence coverage", exact=True)).to_be_visible()
        expect(page.locator(".evidence-grid .missing")).to_have_count(20)
        expect(page.locator(".evidence-grid .missing b")).to_have_count(0)
        capture(page, device + "-coverage")
    finally:
        page.context.close()


def test_offline_exports(browser, tmp_path, monkeypatch):
    from io import BytesIO
    from zipfile import ZipFile

    from market_research.reports.exports import manifest

    RESULTS.mkdir(exist_ok=True)
    # Use the same local Chromium installation for Kaleido and Playwright.
    with browser.new_context() as context:
        page = context.new_page()
        cache = (
            Path.home()
            / ("Library/Caches" if sys.platform == "darwin" else ".cache")
            / "ms-playwright"
        )
        shells = list(cache.glob("chromium_headless_shell-*/**/chrome-headless-shell"))
        if shells:
            monkeypatch.setenv("BROWSER_PATH", str(max(shells)))
        with Research(tmp_path) as service:
            draft = service.start("Founder", consent=True)
            files = service.preview(draft, ["HTML", "ZIP"])
            service.respond(draft, "approve", reviewed=manifest(files))
            service.execute(service.claim())
            report = tmp_path / "brief.html"
            report.write_bytes(service.download(draft.run_id, "brief.html"))
            with ZipFile(
                BytesIO(service.download(draft.run_id, "brief.zip"))
            ) as bundle:
                for i in range(3):
                    name = f"assets/chart-{i}.png"
                    assert name.encode() in bundle.read("brief.md")
                    Image.open(BytesIO(bundle.read(name))).verify()
        external = []
        page.route(
            "https://**",
            lambda route: (external.append(route.request.url), route.abort()),
        )
        context.set_offline(True)
        for width in (1440, 390):
            page.set_viewport_size({"width": width, "height": 900})
            page.goto(report.as_uri())
            expect(page.locator(".js-plotly-plot .main-svg:first-child")).to_have_count(
                3
            )
            expect(page.locator(".pielayer .slice")).to_have_count(5)
            expect(page.locator("table")).to_have_count(1)
            for table in page.locator("table").all():
                expect(table.locator("tbody tr")).to_have_count(4)
            expect(page.locator("#source-1")).to_be_hidden()
            page.locator("summary").click()
            expect(page.locator("#source-1")).to_be_visible()
            ref = page.locator('a[href="#source-1"]').first
            expect(ref).to_have_text("[1]")
            expect(ref).to_have_css("text-decoration-line", "none")
            expect(ref).to_have_css("vertical-align", "super")
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            page.screenshot(path=RESULTS / f"offline-{width}.png", full_page=True)
        assert not external


def test_research_prompt(browser, server):
    page = browser.new_page()
    try:
        page.goto(server)
        request = page.get_by_role("textbox", name="What would you like to research?")
        sample = page.get_by_role("button", name="Try Canvasport sample")
        propose = page.get_by_role("button", name="Propose new plan")
        expect(request).to_have_value("")
        expect(sample).to_be_visible()
        request.fill("Eylys Eye Massager in India")
        expect(sample).to_be_hidden()
        expect(propose).to_be_visible()
        request.clear()
        expect(sample).to_be_visible()
        expect(propose).to_be_hidden()
        sample.click()
        expect(request).to_have_value("Canvasport")
        expect(sample).to_be_hidden()
        page.get_by_role("button", name="New research").click()
        expect(request).to_have_value("")
        expect(sample).to_be_visible()
    finally:
        page.close()
