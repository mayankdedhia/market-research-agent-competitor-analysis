"""Render only public briefing content. No scope, checkpoints or raw profiles."""

import hashlib
import io
import re
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory

from markdown_it import MarkdownIt

from .briefing import split_sources

CITATION_CSS = """
a:is([title^="Source "], [href^="#source-"]) {
  text-decoration:none !important; vertical-align:super; font-size:.78em;
  line-height:0; white-space:nowrap; font-weight:500;
}
"""


def manifest(files):
    return {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}


def html_report(draft):
    from plotly.offline import get_plotlyjs

    parser = MarkdownIt("commonmark", {"html": False}).enable("table")
    main, sources = split_sources(draft.markdown)
    body = parser.render(main)
    if sources:
        body += (
            "<details><summary>Sources</summary>"
            + parser.render(sources)
            + "</details>"
        )
    body = re.sub(r"<h3>Source (\d+)</h3>", r'<h3 id="source-\1">Source \1</h3>', body)
    scripts = ""
    if draft.views:
        scripts = "<script>" + get_plotlyjs() + "</script>"
    for i, view in enumerate(draft.views):
        chart = view.figure().to_html(
            full_html=False,
            include_plotlyjs=False,
            div_id=f"plot-{i}",
            config={"responsive": True, "displayModeBar": False},
        )
        caption = parser.render(f"**{view.kind}** · {view.caption}")
        if caption not in body:
            raise ValueError("Chart caption missing from the reviewed document.")
        body = body.replace(caption, caption + chart, 1)
    return (
        """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data: blob:; font-src data:">
<title>Competitor briefing</title>
<style>"""
        + CITATION_CSS
        + """
body{font:17px/1.55 system-ui;color:#183b39;margin:auto;padding:4%;max-width:1050px;overflow-wrap:anywhere}
h1,h2{font-family:Georgia,serif;line-height:1.2}h1{border-top:6px solid #14776b;padding-top:1em}
summary{cursor:pointer;font-weight:bold;color:#09665d}a{color:#09665d}table{display:block;overflow:auto;border-collapse:collapse}
td,th{text-align:left;vertical-align:top;min-width:7rem;padding:.6rem;border-bottom:1px solid #bed3cc}
th{overflow-wrap:normal}th,tr:nth-child(even){background:#edf5f2}
@media(max-width:720px){
thead{display:block;position:absolute;clip-path:inset(50%);height:1px;width:1px;overflow:hidden}
table,tbody,tr,td{display:block}tr{margin-bottom:1rem;border:1px solid #bed3cc}
td:first-child{font-weight:bold;background:#dceee8}
td:before{display:block;font-size:.85em;font-weight:600}
td:nth-child(2):before{content:"Pricing"}td:nth-child(3):before{content:"Core features"}
td:nth-child(4):before{content:"Key differentiators"}td:nth-child(5):before{content:"Limitations"}
td:nth-child(6):before{content:"Target audience"}
td:nth-child(7):before{content:"Why selected"}
table:not(:has(th:nth-child(6))) td:nth-child(2):before{content:"Quoted terms"}
table:not(:has(th:nth-child(6))) td:nth-child(3):before{content:"Monthly equivalent"}
table:not(:has(th:nth-child(6))) td:nth-child(4):before{content:"Evidence"}
table:not(:has(th:nth-child(6))) td:nth-child(5):before{content:"Checked / sources"}
}
</style>"""
        + scripts
        + "<main>"
        + body
        + "</main></html>"
    ).encode()


def archive(draft, *, tables=False):
    from plotly.io import write_images

    text = draft.markdown
    output = io.BytesIO()
    with (
        TemporaryDirectory() as root,
        zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as bundle,
    ):
        if draft.views and not tables:
            images = [Path(root) / f"chart-{i}.png" for i in range(len(draft.views))]
            try:
                write_images(
                    [v.figure() for v in draft.views],
                    images,
                    format="png",
                    width=950,
                    scale=1.5,
                )
            except Exception as exc:
                raise RuntimeError(
                    "Could not render the reviewed charts with Kaleido."
                ) from exc
            for i, (view, stream) in enumerate(zip(draft.views, images, strict=True)):
                path = f"assets/chart-{i}.png"
                data = stream.read_bytes()
                if not data.startswith(b"\x89PNG"):
                    raise ValueError("Invalid chart image")
                bundle.writestr(path, data)
                caption = f"**{view.kind}** · {view.caption}"
                text = text.replace(caption, caption + f"\n\n![{view.kind}]({path})", 1)
        bundle.writestr("brief.md", text)
    return output.getvalue()
