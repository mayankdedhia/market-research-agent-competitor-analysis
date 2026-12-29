"""Only the small, validated plotting series reach Plotly."""

from collections import Counter
from decimal import Decimal
from itertools import groupby

from pydantic import BaseModel, ConfigDict, Field

from .rates import chart_rates

PRICE, FEATURES, EVENTS = "Price bars", "Feature matrix", "Event timeline"
TERMS = ["region", "plan", "currency", "unit", "period", "billing", "observed"]


class PriceBar(BaseModel, frozen=True):
    vendor: str
    plan: str
    category: str
    billing: str


class View(BaseModel):
    model_config = ConfigDict(frozen=True)
    kind: str
    caption: str
    labels: tuple[str, ...]
    values: tuple[str, ...]

    price_axis: str = Field(default="", exclude_if=lambda value: not value)
    # Avoid changing the serialized approval digest of existing reports.
    bars: tuple[PriceBar, ...] = Field(default=(), exclude_if=lambda bars: not bars)

    def figure(self):
        import plotly.graph_objects as go

        if self.bars:
            return price_figure(self.bars, self.values, self.price_axis)
        height = 220
        if self.kind == PRICE:
            trace = go.Bar(
                x=[float(x) for x in self.values],
                y=self.labels,
                orientation="h",
                text=self.values,
                textposition="auto",
                marker_color="#14776b",
            )
        elif self.kind == EVENTS:
            trace = go.Scatter(
                x=self.values,
                y=self.labels,
                mode="markers",
                marker={"color": "#b75027", "size": 14},
            )
        else:
            groups = [set(group.split("|")) - {""} for group in self.values]
            counts = Counter(f for group in groups for f in group)
            features = sorted(counts, key=lambda f: (-counts[f], f))
            z = [[int(f in group) for group in groups] for f in features]
            # Keep saved reviews consistent with their original captions.
            legacy_dash = "A dash means unconfirmed." in self.caption
            documented = '<b style="color:#087044">✓</b>'
            missing = "—" if legacy_dash else '<b style="color:#895000">!</b>'
            trace = go.Heatmap(
                x=self.labels,
                y=[name.capitalize() for name in features],
                z=z,
                zmin=0,
                zmax=1,
                xgap=4,
                ygap=3,
                colorscale=["#edf3f1" if legacy_dash else "#fff1bd", "#dcf5e8"],
                showscale=False,
                text=[[documented if v else missing for v in row] for row in z],
                texttemplate="%{text}",
                textfont={"size": 18},
                customdata=[
                    [
                        "Documented in sources"
                        if v
                        else "Unconfirmed · No supporting evidence found"
                        for v in row
                    ]
                    for row in z
                ],
                hovertemplate="%{x} · %{y}<br>%{customdata}<extra></extra>",
            )
            height = 135 + 36 * len(features)
        fig = go.Figure(trace)
        fig.update_layout(
            height=height,
            margin={"l": 5, "r": 8, "t": 8, "b": 8},
            template="plotly_white",
            font_color="#143c38",
            dragmode=False,
        )
        fig.update_yaxes(automargin=True, autorange="reversed")
        fig.update_xaxes(automargin=True, nticks=3 if self.kind != FEATURES else None)
        if self.kind == FEATURES:
            fig.update_xaxes(
                side="top",
                tickfont_size=12,
                tickfont_weight=700,
                tickangle=0,
                ticklabelstandoff=7,
                showgrid=False,
                fixedrange=True,
            )
            fig.update_yaxes(ticklabelstandoff=7, showgrid=False, fixedrange=True)
            fig.update_layout(margin_t=78)
            fig.add_annotation(
                xref="paper",
                yref="paper",
                x=0.5,
                y=1,
                yshift=37,
                text=f"{documented}  Documented     {missing}  Unconfirmed",
                showarrow=False,
                yanchor="bottom",
                font_size=12,
            )
        return fig


def price_views(frame):
    basis = ["region", "currency", "unit", "period", "observed"]
    identity = ["name", "plan", "billing"]
    order = {"Entry": 0, "Advanced": 1, "Enterprise": 2, "Max": 3}
    for (region, currency, unit, period, when), rows in frame.groupby(basis):
        rows = rows.drop_duplicates([*identity, "amount"])
        rows = rows[~rows.duplicated(identity, keep=False)]
        if not (rows.groupby(["category", "billing"]).name.nunique() >= 2).any():
            continue
        refs = " ".join(dict.fromkeys(rows.cite))
        if len(rows[["plan", "billing"]].drop_duplicates()) == 1:
            low, high = min(map(Decimal, rows.amount)), max(map(Decimal, rows.amount))
            caption = f"{region} · {rows.plan.iloc[0].title()} · {currency} {low} to {high} per {unit} per {period}, {rows.billing.iloc[0]} billing · {when}"
            bars = ()
            labels = tuple(rows.name)
        else:
            rows = rows.assign(rank=rows.category.map(order).fillna(4)).sort_values(
                ["rank", "category", "name", "plan", "billing"]
            )
            bars = tuple(
                PriceBar(
                    vendor=r.name,
                    plan=r.plan.title(),
                    category=r.category,
                    billing=r.billing,
                )
                for r in rows.itertuples()
            )
            labels = tuple(f"{b.vendor} · {b.plan}" for b in bars)
            caption = f"{region} · {currency} per {unit} per {period} · {when}. Annual billing is shown as a monthly equivalent. Plans within a category may differ."
        notes = dict.fromkeys(
            f"{r.name} · {r.note}"
            for r in rows.fillna("").itertuples()
            if getattr(r, "note", "")
        )
        if notes:
            caption = caption.rstrip(".") + ". " + ". ".join(notes) + "."
        yield View(
            kind=PRICE,
            caption=f"{caption} {refs}",
            labels=labels,
            values=tuple(rows.amount),
            bars=bars,
            price_axis=f"{currency} per {unit} per {period}" if bars else "",
        )


def price_figure(bars, values, axis):
    import plotly.graph_objects as go

    symbol = "$" if axis.startswith("USD ") else ""
    palette = ["#14776b", "#4165aa", "#b75027", "#8054a3"]
    colors = {
        name: palette[i % len(palette)]
        for i, name in enumerate(sorted({b.vendor for b in bars}))
    }
    fig = go.Figure()
    ticks, positions = {}, []
    y = 0
    for category, points in groupby(bars, key=lambda b: b.category):
        ticks[y] = f"<b>{category.upper()}</b>"
        fig.add_hline(y=y, line_color="#d2e2df", line_width=1)
        y += 1.15
        for (vendor, plan), group in groupby(points, key=lambda b: (b.vendor, b.plan)):
            count = len(list(group))
            ticks[y + (count - 1) / 2] = f"<b>{vendor}</b><br>{plan}"
            positions.extend(y + i for i in range(count))
            y += count + 0.65
    fig.add_bar(
        x=list(map(float, values)),
        y=positions,
        orientation="h",
        width=0.8,
        marker_color=[colors[b.vendor] for b in bars],
        marker_pattern_shape=["/" if b.billing == "annual" else "" for b in bars],
        text=[
            (
                f"<b>{symbol}{Decimal(v):.2f}/mo avg.</b><br>billed annually"
                if b.billing == "annual"
                else f"<b>{symbol}{Decimal(v):.2f}/mo</b><br>billed monthly"
            )
            for b, v in zip(bars, values, strict=True)
        ],
        textposition="outside",
        outsidetextfont={"size": 12, "color": "#143c38"},
        textangle=0,
        cliponaxis=False,
        customdata=[f"{b.vendor} · {b.plan}" for b in bars],
        hovertemplate="%{customdata}<br>%{text}<extra></extra>",
    )
    fig.update_layout(
        height=int(36 * y) + 48,
        margin={"l": 5, "r": 120, "t": 8, "b": 12},
        template="plotly_white",
        font_color="#143c38",
        dragmode=False,
    )
    fig.update_yaxes(
        tickvals=list(ticks),
        ticktext=list(ticks.values()),
        ticklabelstandoff=9,
        range=[y - 0.6, -0.7],
        automargin=True,
        showgrid=False,
    )
    fig.update_xaxes(title_text=axis, rangemode="tozero", nticks=4, automargin=True)
    return fig


def select_views(spec, records):
    if spec.display == "Tables only":
        return [], []
    import pandas as pd

    order = (
        [EVENTS, FEATURES, PRICE]
        if spec.audience in ("Executive", "Analyst")
        else [PRICE, FEATURES, EVENTS]
    )
    requested = spec.charts or order
    views = []
    omissions = []
    for kind in dict.fromkeys(requested):
        before = len(views)
        if kind == PRICE:
            offers = list(chart_rates(records))
            if offers:
                views.extend(price_views(pd.DataFrame(offers)))
        elif kind == FEATURES and any(r["features"] for r in records):
            views.append(
                View(
                    kind=kind,
                    caption="A green ✓ marks a feature mentioned in the sources. A yellow ! marks an unconfirmed feature. Availability may vary by plan. "
                    + " ".join(r["feature_refs"] for r in records),
                    labels=tuple(r["name"] for r in records),
                    values=tuple("|".join(r["features"]) for r in records),
                )
            )
        elif kind == EVENTS:
            events = sorted(
                (r["event_date"], r["name"], r["event_refs"])
                for r in records
                if r["event_date"]
            )
            if events:
                views.append(
                    View(
                        kind=kind,
                        caption="Latest dated item per product in the review window. "
                        + " ".join(e[2] for e in events),
                        labels=tuple(e[1] for e in events),
                        values=tuple(e[0] for e in events),
                    )
                )
        if before == len(views):
            reason = {
                PRICE: "Fewer than two eligible offers share a comparable tier, date, region, currency, unit and billing commitment.",
                EVENTS: "No dated developments in this window.",
                FEATURES: "No supported capability terms.",
            }.get(
                kind,
                "This briefing supports prices, feature mentions and dated events only.",
            )
            omissions.append(f"{kind} skipped. {reason}")
    return views, omissions
