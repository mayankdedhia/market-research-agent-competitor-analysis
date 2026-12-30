"""Run with uv run streamlit run app.py."""

import io
import os
import re
import zipfile
from datetime import datetime
from pathlib import Path
from typing import get_args

import streamlit as st

from market_research import Research
from market_research.asana_ui import show_asana, show_coverage
from market_research.collection import BY_DOMAIN
from market_research.collection_ui import show_collection
from market_research.discovery_sample import replay
from market_research.discovery_ui import show_discovery
from market_research.intake import Chart, Display, PlanDraft
from market_research.live_discovery import ApprovedShortlist
from market_research.product_search import search_products, search_query
from market_research.reports import ACTIONS, RIVALS
from market_research.reports.briefing import split_sources
from market_research.reports.exports import CITATION_CSS, manifest
from market_research.worker import Workers

st.set_page_config(page_title="Competitor research", layout="wide")
st.html(
    """<style>"""
    + CITATION_CSS
    + """
.block-container {max-width:1120px;padding-top:3.5rem}
h1 {font-family:Georgia,serif!important;font-weight:normal!important;letter-spacing:-.035em}
.price {display:grid;grid-template-columns:7rem 1fr 2rem;align-items:center;gap:.7rem;margin:1.35rem 0}
.price i {background:#14776b;height:12px;border-radius:0 3px 3px 0}
.price div {background:#dceae6}
@media (max-width: 720px) {
  .block-container table, .block-container tbody {display:block;width:100%}
  .block-container thead {position:absolute;clip-path:inset(50%);width:1px;height:1px;overflow:hidden}
  .block-container tbody tr {display:block;margin-bottom:1rem;border:1px solid #c4d7d3}
  .block-container table tbody td {display:block;text-align:left!important;border:none;padding:.45rem .75rem}
  .block-container td:first-child {background:#edf3f1;font-weight:700}
  .block-container td::before {display:block;font-size:.85rem;color:#35625f;font-weight:600}
  .block-container td:nth-child(2)::before {content:"Pricing"}
  .block-container td:nth-child(3)::before {content:"Core features"}
  .block-container td:nth-child(4)::before {content:"Positioning"}
  .block-container td:nth-child(5)::before {content:"Recent news"}
  .block-container td:nth-child(6)::before {content:"Why selected"}
  .block-container td:nth-child(7)::before {content:"Target audience"}
  .block-container table:not(:has(th:nth-child(6))) td:nth-child(2)::before {content:"Quoted terms"}
  .block-container table:not(:has(th:nth-child(6))) td:nth-child(3)::before {content:"Monthly equivalent"}
  .block-container table:not(:has(th:nth-child(6))) td:nth-child(4)::before {content:"Evidence"}
  .block-container table:not(:has(th:nth-child(6))) td:nth-child(5)::before {content:"Checked / sources"}
}
</style>"""
)


DIRECTORY = Path(os.getenv("RESEARCH_DIR", Path(__file__).parent / "storage"))
SLOTS = int(os.getenv("RESEARCH_SLOTS", "3"))


@st.cache_resource(on_release=lambda pool: pool.close())
def worker_pool(directory, slots):
    return Workers(directory, slots)


def dispatch(key):
    worker_pool(DIRECTORY, SLOTS).wake.set()
    open_run(key)


def open_run(key):
    st.session_state.run = key
    st.rerun()


def update_field(name):
    state = st.session_state
    state.plan = state.plan.edit(**{name: state["field_" + name]})


def field_input(plan, name, label, widget=st.text_input, **kwargs):
    key = "field_" + name
    value = getattr(plan.spec, name)
    st.session_state[key] = list(value) if isinstance(value, tuple) else value
    widget(
        label,
        key=key,
        on_change=update_field,
        args=(name,),
        help=plan.origin(name),
        **kwargs,
    )


def edit_fields(plan, saved):
    with st.container(border=True):
        left, right = st.columns(2)
        with left:
            field_input(plan, "target", "Company or product")
            if not plan.spec.is_sample:
                field_input(plan, "brand", "Brand")
                field_input(
                    plan,
                    "kind",
                    "Product type",
                    st.selectbox,
                    options=["", "Physical product", "SaaS subscription"],
                )
            field_input(plan, "market", "Market")
            field_input(plan, "geography", "Geography")
            field_input(plan, "focus", "Comparison focus")
            field_input(plan, "title", "Report title")
        with right:
            field_input(plan, "website", "Website (optional)")
            field_input(plan, "buyer", "Buyer")
            field_input(plan, "objective", "Objective")
            field_input(plan, "days", "News period in days", st.number_input, step=1)
        field_input(plan, "rivals", "Rival candidates to verify (comma-separated)")
        field_input(plan, "exclusions", "Exclusions (comma-separated)")
        field_input(plan, "instructions", "Public instructions")
        field_input(
            plan,
            "baseline",
            "Prior approved brief",
            st.selectbox,
            options=["", *saved],
            format_func=lambda k: k[:8] or "None",
        )
        st.text_area("Private notes · session only", key="private_notes")


def edit_statement(plan):
    text = st.text_area(
        "Keep the sentence structure and edit the details.",
        plan.spec.statement,
        height=180,
        key=f"statement_{plan.session_id}_{plan.revision}",
    )
    if text == plan.spec.statement:
        return False
    try:
        changes = plan.statement_changes(text)
        conflicts = [k for k in changes if plan.origin(k) != "Suggested"]
        if conflicts:
            st.warning(
                "Replace explicit fields or keep the current values? "
                + ", ".join(conflicts)
            )
        if st.button("Use statement changes"):
            st.session_state.plan = plan.edit(**changes)
            st.rerun()
    except ValueError as exc:
        st.warning(str(exc))
    if st.button("Keep current fields"):
        st.session_state.plan = plan.edit()
        st.rerun()
    return True


def product_results(plan, pending):
    query = search_query(plan.spec)
    st.subheader("Find competitor sources")
    st.caption(
        "One Tavily search uses provider credits. Only the query below is sent. Other brief settings and private notes stay local."
    )
    st.code(query, language=None)
    if st.button(
        "Search the web",
        type="primary",
        disabled=pending or bool(plan.spec.questions),
        key=plan.confirmation,
    ):
        st.session_state.pop("product_results", None)
        try:
            with st.spinner("Searching for alternatives…"):
                pages = search_products(query)
        except (ConnectionError, ValueError) as exc:
            st.error(str(exc))
            return
        st.session_state.product_results = (query, pages)
    previous, pages = st.session_state.get("product_results", (None, ()))
    if previous != query:
        return
    if "discovery_review" not in st.session_state:
        st.info(
            "This search returns links only. To approve competitors, review product identity above and choose Confirm scope and discover."
        )
    if not pages:
        st.info("No results. Try changing the market or geography in Edit fields.")
        return
    st.caption(
        "Search results may include the target itself. Review the sources to verify competitors."
    )
    for page in pages:
        with st.container(border=True):
            st.text(page.title or page.url.host)
            if page.excerpt:
                st.text(page.excerpt[:500])
            st.link_button("Open source", str(page.url))


def load_sample():
    st.session_state.request = "Canvasport"
    st.session_state.plan = PlanDraft.propose("Canvasport")
    st.session_state.pop("private_notes", None)


def scope(service):
    state = st.session_state
    if "private_notes" in state:
        # Preserve the session widget value while the form is hidden.
        state.private_notes = state.private_notes
    st.title("Research competitors")
    if "plan" not in state:
        state.plan = PlanDraft.propose()
    plan = state.plan
    statement_key = f"statement_{plan.session_id}_{plan.revision}"
    unresolved = state.get(statement_key, plan.spec.statement) != plan.spec.statement
    query = st.text_input(
        "What would you like to research?",
        value=plan.query,
        key="request",
        disabled=unresolved,
        autocomplete="off",
        live=True,
        placeholder="Enter a product or company",
    )
    if not query.strip() and not unresolved:
        st.caption(
            "Enter a product to preview a web search, or try the fictional offline brief."
        )
        st.button("Try Canvasport sample", on_click=load_sample)
        return
    if query != plan.query:
        if plan.query:
            st.caption(
                "A new request replaces the current plan. Use Edit fields to refine it."
            )
        if st.button("Propose new plan"):
            state.pop("private_notes", None)
            state.plan = PlanDraft.propose(query)
            st.rerun()
        return
    mode = st.radio(
        "Plan editor",
        ["Preview", "Use a form · Edit fields", "Edit statement"],
        horizontal=True,
        label_visibility="collapsed",
        key="mode",
        disabled=unresolved,
    )
    spec = plan.spec
    # Render the user-supplied title literally, including Markdown image links.
    st.subheader(re.sub(r"([^\w\s])", r"\\\1", spec.title) or "Research plan")
    if spec.is_sample or mode == "Edit statement":
        st.text(spec.statement)
    else:
        st.info(
            "Approve three alternatives and collect evidence to prepare a brief, or run a single source search."
        )
    for origin in ("Provided", "Suggested", "Edited"):
        names = [
            k.replace("_", " ")
            for k, v in spec.model_dump(exclude={"audience", "stakeholders"}).items()
            if (v or k in plan.edited) and plan.origin(k) == origin
        ]
        if names:
            st.caption(origin + " · " + ", ".join(names))
    for question in spec.questions:
        st.warning(question)
    pending = False
    if mode.startswith("Use"):
        edit_fields(plan, service.baselines("Canvasport") if spec.is_sample else [])
    elif mode == "Edit statement":
        pending = edit_statement(plan)
    st.divider()
    if not spec.is_sample:
        show_discovery(plan, pending)
        if not pending and "custom_profiles" in state and "approved_shortlist" in state:
            st.subheader("Prepare a brief")
            st.caption(
                "Save the reviewed evidence and scope locally for 24 hours. No new provider calls. Choose readers and revise the recommendation in review. Approved files remain on this device."
            )
            display = st.radio(
                "Report display",
                get_args(Display),
                horizontal=True,
                key="custom_display",
            )
            charts = (
                st.multiselect(
                    "Requested charts",
                    ["Price bars", "Feature matrix", "Event timeline"],
                    key="custom_charts",
                )
                if display == "Choose charts"
                else ()
            )
            if st.button(
                "Create review draft",
                type="primary",
                disabled=display == "Choose charts" and not charts,
            ):
                key = service.enqueue_custom(
                    state.approved_shortlist,
                    state.custom_profiles,
                    display=display,
                    charts=charts,
                )
                state.pop("private_notes", None)
                dispatch(key)
        st.divider()
        product_results(plan, pending)
        return
    left, right = st.columns([1.1, 1], gap="large")
    with left:
        st.subheader("Confirm the scope")
        field_input(
            plan,
            "display",
            "Report display",
            st.radio,
            options=get_args(Display),
            horizontal=True,
            disabled=pending,
        )
        if spec.display == "Choose charts":
            field_input(
                plan,
                "charts",
                "Requested charts",
                st.multiselect,
                options=get_args(Chart),
                disabled=pending,
            )
        for name in ("website", "rivals", "instructions", "baseline"):
            value = getattr(spec, name)
            if value:
                st.text(
                    f"{name.title()} · "
                    + (", ".join(value) if isinstance(value, tuple) else value)
                )
        st.caption(
            "No public queries or external providers. Estimated time under 1 minute. Cost and spending cap $0. Local review expires in 24 hours. Approved briefs and scopes stay on this device."
        )
        st.caption(
            "Outline · Key finding, three-rival comparison, recommendation and linked evidence. Saving requires separate approval."
        )
        if st.button(
            "Confirm and start",
            type="primary",
            disabled=pending or bool(spec.questions),
            key=plan.confirmation,
        ):
            key = service.enqueue(plan, plan.confirmation)
            state.pop("private_notes", None)
            del state.plan
            dispatch(key)
    with right, st.container(border=True):
        st.subheader("Canvasport sample")
        st.write(
            "The news window, baseline and display apply to this fixed US example. Other scope choices stay in your plan."
        )
        st.caption("Synthetic data · USD per user per month, billed annually")
        for rival in RIVALS:
            if spec.display == "Automatic" or "Price bars" in spec.charts:
                st.html(
                    f'<div class="price"><span>{rival.name}</span><div><i style="display:block;width:{100 * rival.price / max(r.price for r in RIVALS)}%"></i></div><b>${rival.price}</b></div>'
                )
            else:
                st.text(f"{rival.name} · ${rival.price}")


def briefing(draft):
    rest, sources = split_sources(draft.markdown)
    for i, view in enumerate(draft.views):
        caption = f"**{view.kind}** · {view.caption}"
        before, _, rest = rest.partition(caption)
        st.markdown(before + caption)
        st.plotly_chart(
            view.figure(),
            key=f"chart-{draft.digest}-{i}",
            theme=None,
            config={"displayModeBar": False},
        )
    st.markdown(rest)
    if sources:
        with st.expander("Sources"):
            st.markdown(sources)


def preview_files(service, draft):
    formats = st.multiselect(
        "Include with Markdown",
        ["HTML", "ZIP", "Tables ZIP"],
        key="formats-" + draft.digest,
        help="HTML includes interactive charts. ZIP includes PNG charts. Tables ZIP contains only the text and tables.",
    )
    if not formats:
        return manifest({"brief.md": draft.markdown.encode()})
    if "ZIP" in formats and "Tables ZIP" in formats:
        st.warning("Choose one ZIP format.")
        return None
    key = "preview-" + draft.digest
    if st.button("Preview selected files"):
        st.session_state.pop(key, None)
        try:
            files = service.preview(draft, formats)
        except (RuntimeError, ValueError, OSError):
            st.warning(
                "Preview failed. Check Chrome for PNG rendering or select Tables ZIP and preview again."
            )
            return None
        st.session_state[key] = (formats, manifest(files))
    selected, hashes = st.session_state.get(key, ([], {}))
    if formats != selected:
        return None
    files = service.previewed(draft)
    if manifest(files) != hashes:
        st.warning("Files changed. Preview again.")
        return None
    for name, data in files.items():
        if name.endswith(".html"):
            st.iframe(data.decode(), height=520, alt="Standalone briefing preview")
        if name.endswith(".zip"):
            with (
                zipfile.ZipFile(io.BytesIO(data)) as bundle,
                st.expander(name + " · Preview contents", expanded=True),
            ):
                st.code(
                    bundle.read("brief.md").decode(),
                    language="markdown",
                    height=220,
                )
                for path in bundle.namelist():
                    if path.endswith(".png"):
                        st.image(bundle.read(path), caption=path)
    return hashes


def review(service, key):
    draft = service.review(key)
    if (profiles := service.profiles(key)) and not service.scope(key).kind:
        show_coverage(profiles)
    elif profiles and st.toggle("Update product URLs", key="refresh_" + key):
        st.caption(
            "Reuse this shortlist. Collection uses provider credits and creates a separate draft when saved. The original stays unchanged."
        )
        approved = ApprovedShortlist.from_profiles(service.scope(key), profiles)
        updated = show_collection(approved, key, saved=profiles)
        if updated and st.button("Create updated draft", type="primary"):
            dispatch(service.enqueue_custom(approved, updated))
        return
    if (
        profiles
        and service.scope(key).kind
        and any(p.get("diagnostics") for p in profiles.values())
    ):
        with st.expander("Review collection checks and rejected evidence"):
            for name, profile in profiles.items():
                st.text(name)
                for entry in profile.get("diagnostics", []):
                    st.text(entry)
    briefing(draft)
    st.divider()
    domains = None if service.progress(key) else sample_selection(draft, key)
    st.subheader("Review your recommendation")
    edit = st.text_area(
        "Suggested next step", draft.action, key=f"{key}_{draft.version}", max_chars=400
    )
    with st.expander("Change readers"):
        audience = st.selectbox(
            "Primary reader",
            list(ACTIONS),
            index=list(ACTIONS).index(draft.audience),
            key="reader-" + draft.digest,
        )
        others = st.multiselect(
            "Additional sections",
            [a for a in ACTIONS if a != audience],
            default=[a for a in draft.stakeholders if a != audience],
            key="others-" + draft.digest + audience,
        )
        st.caption(
            "Changing the primary reader refreshes the suggested action unless you enter an edit."
        )
    changed = (
        audience != draft.audience
        or tuple(others) != draft.stakeholders
        or edit.strip() != draft.action
        or (domains is not None and domains != draft.domains)
    )
    if changed:
        st.caption("Apply your edits to preview the new version before approval.")
    reviewed = None if changed else preview_files(service, draft)
    with st.container(horizontal=True):
        if st.button(
            "Apply revision",
            key=f"revise-{key}-{draft.digest}",
            disabled=not changed or not edit.strip(),
        ):
            service.respond(
                draft,
                "revise",
                edit,
                domains=domains,
                audience=audience,
                stakeholders=others,
            )
            dispatch(key)
        if st.button(
            "Approve and save",
            type="primary",
            key=f"approve-{key}-{draft.digest}",
            disabled=changed or not reviewed,
        ):
            service.respond(draft, "approve", reviewed=reviewed)
            dispatch(key)
        if st.button("Reject draft", key=f"reject-{key}-{draft.digest}"):
            service.respond(draft, "reject")
            dispatch(None)


def sample_selection(draft, key):
    shortlist = replay()
    options = {c.fit.domain: c.fit.name for c in shortlist.ranked}
    st.subheader("Review the shortlist")
    st.caption(
        "Choose three of four fictional products for the Canvasport sample. Scores measure fit for US creative teams."
    )
    with st.expander("See scores and selection evidence"):
        for candidate in shortlist.ranked:
            fit = candidate.fit
            st.markdown(f"**{fit.name} · {candidate.score}/10**")
            st.write(
                f"Product {fit.substitution}/4 · {fit.product_reason}. Buyer {fit.buyer}/3 · {fit.buyer_reason}. Region {fit.geography}/2 · {fit.region_reason}. Independent source {len(candidate.sources) - 1}/1."
            )
            st.caption(
                "Synthetic sources · "
                + " · ".join(f"`{source}`" for source in candidate.sources)
            )
    omitted = next(domain for domain in options if domain not in draft.domains)
    exclude = st.radio(
        "Leave out of the brief",
        list(options),
        horizontal=True,
        index=list(options).index(omitted),
        format_func=options.get,
        key=f"omit-{key}-{draft.version}",
    )
    domains = tuple(domain for domain in options if domain != exclude)
    st.caption("Selected · " + " · ".join(options[d] for d in domains))
    return domains


STAGES = {
    "queued": "Queued",
    "running": "Checking sample records",
    "review": "Awaiting review",
    "cancelled": "Cancelled",
    "failed": "Stopped",
}


def request_card(service, job, position=0):
    key, status = job["id"], job["status"]
    spec = service.scope(key)
    with st.container(border=True):
        progress = service.progress(key)
        stage = (
            "Researching products"
            if progress and status == "running"
            else STAGES[status]
        )
        if status == "queued":
            stage += f" · #{position}"
        if status == "running" and job["completed"] == (len(progress) or 3):
            stage = "Updating review"
        st.badge(stage, color="green" if status == "review" else "gray")
        if spec:
            st.text(f"{spec.target} · {spec.geography}")
        expires = datetime.fromtimestamp(job["expires"]).strftime("%d %b %H:%M")
        if progress:
            st.caption(
                f"{key[:8]} · {job['completed']}/{len(progress)} products · Expires {expires}"
            )
            for domain, step in progress.items():
                if spec and spec.kind:
                    st.text(f"{domain} · {step.capitalize()}")
                else:
                    st.write(f"**{BY_DOMAIN[domain].name}** · {step.capitalize()}")
        else:
            st.caption(
                f"{key[:8]} · {job['completed']}/3 sample records · {job['seconds']:.1f}s active · $0 spent · Expires {expires}"
            )
        with st.container(horizontal=True):
            if status == "review" and st.button("Review brief", key="open-" + key):
                open_run(key)
            if status == "failed" and st.button(
                "Retry", key="retry-" + key, disabled=job["seconds"] >= 600
            ):
                service.retry(key)
                dispatch(key)
            if status != "cancelled" and st.button(
                "Cancel request", key="cancel-" + key
            ):
                service.cancel(key)
                open_run("dashboard")


def dashboard(service, jobs, saved):
    st.title("Research dashboard")
    running = sum(j["status"] == "running" for j in jobs)
    queued = sum(j["status"] == "queued" for j in jobs)
    reviews = sum(j["status"] == "review" for j in jobs)
    st.caption(
        f"{running} of {SLOTS} active · {queued} queued · {reviews} awaiting review"
    )
    if not jobs:
        st.info("No open requests. Confirm a plan to start a Canvasport sample.")
    position = 0
    for job in jobs:
        if job["status"] == "queued":
            position += 1
        request_card(service, job, position)
    st.subheader("Approved briefs")
    if not saved:
        st.caption("Approved samples will appear here.")
    for item in saved:
        spec = service.scope(item)
        if spec:
            st.text(f"{spec.target} · {spec.geography}")
        if st.button(
            f"Open brief · {item[:8]}"
            if spec and spec.kind
            else f"Open Asana · {item[:8]}"
            if service.progress(item)
            else f"Open sample · {item[:8]}",
            key="saved-" + item,
        ):
            open_run(item)
    if st.button("Plan a brief", type="primary"):
        open_run(None)


@st.fragment(run_every=1)
def watch(snapshot):
    # Fragment reruns outlive the service connection used by the full page.
    with Research(DIRECTORY, slots=SLOTS) as desk:
        if job_snapshot(desk, desk.jobs()) != snapshot:
            st.rerun()


def job_snapshot(service, jobs):
    return [
        (j["id"], j["status"], j["completed"], service.progress(j["id"])) for j in jobs
    ]


def main(service):
    jobs, saved = service.jobs(), service.saved()
    pending = [j["id"] for j in jobs if j["status"] == "review"]
    key = st.session_state.get("run")
    with st.sidebar:
        st.header("Research desk")
        if st.button("New research", width="stretch"):
            for name in (
                "plan",
                "mode",
                "private_notes",
                "product_results",
                "discovery_review",
                "approved_shortlist",
                "collection_urls",
                "custom_profiles",
                "vendor_options",
                "identity_question",
            ):
                st.session_state.pop(name, None)
            # Reset the mounted browser input as well as the server-side plan.
            st.session_state.request = ""
            open_run(None)
        if st.button("Dashboard", width="stretch"):
            open_run("dashboard")
        if st.button("Asana discovery", width="stretch"):
            open_run("asana")
        for label, ids in [("Awaiting review", pending), ("Approved briefs", saved)]:
            st.subheader(label)
            if not ids:
                st.caption("None yet")
            for item in ids:
                spec = service.scope(item)
                label = spec.target if spec else "Canvasport"
                if st.button(
                    f"{label} · {item[:6]}",
                    key=item,
                    width="stretch",
                ):
                    open_run(item)
    if key == "dashboard" or any(j["status"] in ("queued", "running") for j in jobs):
        watch(job_snapshot(service, jobs))
    if key == "asana":
        show_asana(service, dispatch)
        return
    public = bool(key and service.progress(key))
    custom = public and service.scope(key).kind
    if custom:
        st.badge("Custom research", color="blue")
    elif public:
        st.badge("Public research · Asana", color="blue")
    elif not key:
        if st.session_state.get("plan") and st.session_state.plan.spec.is_sample:
            st.badge("Offline demonstration · Synthetic data", color="green")
    elif key != "dashboard" or not any(
        service.progress(k) for k in [*saved, *(j["id"] for j in jobs)]
    ):
        st.badge("Offline demonstration · Synthetic data", color="green")
    if key == "dashboard":
        dashboard(service, jobs, saved)
    elif key in saved:
        body = service.download(key)
        st.download_button(
            "Download Markdown",
            body,
            f"comparison-{key[:8]}.md"
            if custom
            else f"asana-{key[:8]}.md"
            if public
            else f"canvasport-{key[:6]}.md",
            "text/markdown",
            type="primary",
        )
        if public and not custom:
            show_coverage(service.profiles(key))
        for name in service.digests(key):
            if name != "brief.md":
                st.download_button(
                    "Download " + name, service.download(key, name), name
                )
        if snapshot := service.approved(key):
            briefing(snapshot)
        else:
            st.markdown(body.decode())
    elif key in pending:
        review(service, key)
    elif key:
        st.title("Request progress")
        for job in jobs:
            if job["id"] == key:
                queued = [j["id"] for j in jobs if j["status"] == "queued"]
                request_card(
                    service, job, queued.index(key) + 1 if key in queued else 0
                )
                break
        else:
            st.info("This request has closed or expired.")
        if st.button("All requests"):
            open_run("dashboard")
    else:
        scope(service)


with Research(DIRECTORY, slots=SLOTS) as service:
    # Streamlit can reload imported modules while retaining the cached pool.
    # Release its old threads before letting a new worker claim a request.
    pool = worker_pool(DIRECTORY, SLOTS)
    if getattr(pool, "research_class", None) is not Research:
        worker_pool.clear(DIRECTORY, SLOTS)
        worker_pool(DIRECTORY, SLOTS)
    try:
        main(service)
    except ValueError as exc:
        st.warning(str(exc))
        if st.button("Reload dashboard"):
            open_run("dashboard")
