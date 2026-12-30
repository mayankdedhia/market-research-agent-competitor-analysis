"""Only the small, validated plotting series reach Plotly."""

from collections import Counter
from decimal import Decimal
from itertools import groupby

from pydantic import BaseModel, ConfigDict, Field

from .rates import chart_rates

PRICE, FEATURES, EVENTS = "Price bars", "Feature matrix", "Event timeline"
SHARE = "Market share"
MIN_TIMELINE_EVENTS = 5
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

        if self.kind == SHARE:
            fig = go.Figure(
                go.Pie(
                    labels=self.labels,
                    values=[int(value) for value in self.values],
                    sort=False,
                    direction="clockwise",
                    rotation=25,
                    marker={
                        "colors": [
                            "#09665d",
                            "#e18a38",
                            "#4266ab",
                            "#965582",
                            "#d7e2e1",
                        ],
                        "line": {"color": "white", "width": 1},
                    },
                    textinfo="none",
                    hovertemplate="%{label}<br>%{value:,} records<extra></extra>",
                )
            )
            fig.update_layout(
                height=370,
                template="plotly_white",
                font_color="#143c38",
                margin={"l": 5, "r": 5, "t": 5, "b": 5},
                legend={
                    "orientation": "h",
                    "x": 0.5,
                    "xanchor": "center",
                    "y": -0.04,
                    "yanchor": "top",
                    "itemclick": False,
                    "itemdoubleclick": False,
                },
            )
            return fig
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
                colorscale=["rgba(0,0,0,0)"] * 2,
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
        if self.kind == PRICE and self.price_axis:
            fig.update_xaxes(title_text=self.price_axis)
            fig.update_layout(height=max(240, 95 + 38 * len(self.labels)))
        if self.kind == FEATURES:
            # Leave room for Plotly to rotate longer headers on narrow screens.
            # Keep full names for hover text and omit shared category words on the axis.
            headers = list(self.labels)
            while (
                all(" " in name for name in headers)
                and len({name.rsplit(" ", 1)[1] for name in headers}) == 1
            ):
                headers = [name.rsplit(" ", 1)[0] for name in headers]
            if headers != list(self.labels):
                fig.update_xaxes(
                    tickmode="array", tickvals=self.labels, ticktext=headers
                )
            longest = max(map(len, headers))
            extra = 48 if len(self.labels) >= 4 and longest > 7 else 0
            if longest > 13:
                extra = max(extra, 6 * longest)
            fig.update_xaxes(
                side="top",
                tickfont_size=12,
                tickfont_weight=700,
                autotickangles=[0, -45],
                ticklabelstandoff=7,
                showgrid=False,
                fixedrange=True,
            )
            fig.update_yaxes(ticklabelstandoff=7, showgrid=False, fixedrange=True)
            fig.update_layout(margin_t=78 + extra, height=height + extra)
            fig.add_annotation(
                xref="paper",
                yref="paper",
                x=0.5,
                y=1,
                yshift=37 + extra,
                text=f"{documented}  Documented     {missing}  Unconfirmed",
                showarrow=False,
                yanchor="bottom",
                font_size=12,
            )
        return fig


def price_views(frame, reference=()):
    import pandas as pd

    basis = ["region", "currency", "unit", "period", "observed"]
    identity = ["name", "plan", "billing"]
    order = {"Entry": 0, "Advanced": 1, "Enterprise": 2, "Max": 3}
    for (region, currency, unit, period, when), rows in frame.groupby(basis):
        # Keep competitor snapshots separate. Label the reference date explicitly.
        matched = [
            r
            for r in reference
            if (r["region"], r["currency"], r["unit"], r["period"])
            == (region, currency, unit, period)
        ]
        if matched:
            rows = pd.concat([pd.DataFrame(matched), rows], ignore_index=True)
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
        if matched and matched[0]["observed"] != when:
            caption = caption.replace(
                str(when),
                f"competitors checked {when}, {matched[0]['name']} reference checked {matched[0]['observed']}",
            )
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


def share_view(target, records):
    """Use a single denominator and include every unlisted product in the remainder."""
    snapshot = (target or {}).get("market_share")
    if not snapshot:
        return None
    total = snapshot["total"]
    counts = snapshot["counts"]
    names = [row["name"] for row in [target, *records]]
    if total <= 0 or any(counts.get(name, 0) <= 0 for name in names):
        return None
    values = [counts[name] for name in names]
    remainder = total - sum(values)
    if remainder < 0:
        return None
    if remainder:
        names.append("Other tools")
        values.append(remainder)
    labels = tuple(
        f"{name} · {count / total:.2%}"
        for name, count in zip(names, values, strict=True)
    )
    return View(
        kind=SHARE,
        labels=labels,
        values=tuple(map(str, values)),
        caption=f"{snapshot['scope']} {total:,} records · Checked {snapshot['observed']} {snapshot['cite']}",
    )


def select_views(spec, records, *, target=None):
    if spec.display == "Tables only":
        return [], []
    import pandas as pd

    order = (
        [EVENTS, FEATURES, PRICE]
        if spec.audience in ("Executive", "Analyst")
        else [PRICE, FEATURES, EVENTS]
    )
    comparison = [target, *records] if target else records
    requested = spec.charts or [*order, SHARE]
    views = []
    omissions = []
    for kind in dict.fromkeys(requested):
        before = len(views)
        if kind == SHARE:
            if share := share_view(target, records):
                views.append(share)
            continue
        if kind == PRICE:
            offers = list(chart_rates(records))
            if offers:
                if target and not target["offers"]:
                    omissions.append(
                        f"{target['name']} has no verified paid rate for the chart."
                    )
                views.extend(
                    price_views(
                        pd.DataFrame(offers),
                        list(chart_rates([target])) if target else [],
                    )
                )
        elif kind == FEATURES and any(r["features"] for r in comparison):
            views.append(
                View(
                    kind=kind,
                    caption="A green ✓ marks a feature mentioned in the sources. An amber ! marks an unconfirmed feature. Availability may vary by plan. "
                    + " ".join(r["feature_refs"] for r in comparison),
                    labels=tuple(r["name"] for r in comparison),
                    values=tuple("|".join(r["features"]) for r in comparison),
                )
            )
        elif kind == EVENTS:
            events = []
            for row in comparison:
                if row.get("events"):
                    events.extend(
                        (date, row["name"], ref) for date, ref in row["events"]
                    )
                elif row.get("event_date"):
                    events.append((row["event_date"], row["name"], row["event_refs"]))
            if len(events) < MIN_TIMELINE_EVENTS:
                if spec.charts:
                    omissions.append(
                        f"{EVENTS} skipped. At least {MIN_TIMELINE_EVENTS} dated events are required. Found {len(events)}."
                    )
                continue
            events.sort()
            views.append(
                View(
                    kind=kind,
                    caption=f"{len(events)} dated events in the review window. "
                    + " ".join(dict.fromkeys(e[2] for e in events)),
                    labels=tuple(e[1] for e in events),
                    values=tuple(e[0] for e in events),
                )
            )
        if before == len(views):
            reason = {
                PRICE: "Fewer than two eligible offers share a comparable tier, date, region, currency, unit and billing commitment.",
                FEATURES: "No supported capability terms.",
            }.get(
                kind,
                "This briefing supports prices, feature mentions, market share and dated events.",
            )
            omissions.append(f"{kind} skipped. {reason}")
    return views, omissions
