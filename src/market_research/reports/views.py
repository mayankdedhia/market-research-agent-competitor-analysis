"""Only the small, validated plotting series reach Plotly."""

from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from .rates import chart_rates

PRICE, FEATURES, EVENTS = "Price bars", "Feature matrix", "Event timeline"
TERMS = ["region", "plan", "currency", "unit", "period", "billing", "observed"]


class View(BaseModel):
    model_config = ConfigDict(frozen=True)
    kind: str
    caption: str
    labels: tuple[str, ...]
    values: tuple[str, ...]

    def figure(self):
        import plotly.graph_objects as go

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
            features = sorted(
                {f for group in self.values for f in group.split("|") if f}
            )
            z = [
                [int(f in group.split("|")) for group in self.values] for f in features
            ]
            trace = go.Heatmap(
                x=self.labels,
                y=features,
                z=z,
                zmin=0,
                zmax=1,
                xgap=2,
                ygap=2,
                colorscale=["#edf3f1", "#86cec0"],
                showscale=False,
                text=[["Cited" if v else "?" for v in row] for row in z],
                texttemplate="%{text}",
                hoverinfo="skip",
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
                for keys, rows in pd.DataFrame(offers).groupby(TERMS):
                    rows = rows.drop_duplicates(["name", "amount"])
                    rows = rows[~rows.name.duplicated(keep=False)]
                    if len(rows) < 2:
                        continue
                    region, plan, currency, unit, period, billing, when = keys
                    if plan == "entry paid":
                        views_note = (
                            "Lowest eligible entry prices. Features may differ. "
                        )
                    else:
                        views_note = ""
                    if "note" in rows:
                        notes = list(
                            dict.fromkeys(
                                f"{r.name} · {r.note}"
                                for r in rows.dropna(subset=["note"]).itertuples()
                                if r.note
                            )
                        )
                        if notes:
                            views_note += " · ".join(notes) + ". "
                    low, high = map(
                        str,
                        (
                            min(map(Decimal, rows.amount)),
                            max(map(Decimal, rows.amount)),
                        ),
                    )
                    views.append(
                        View(
                            kind=kind,
                            caption=views_note
                            + f"{region} · {plan.title()} · {currency} {low} to {high} per {unit} per {period}, {billing} billing · {when} "
                            + " ".join(rows.cite),
                            labels=tuple(rows.name),
                            values=tuple(rows.amount),
                        )
                    )
        elif kind == FEATURES and any(r["features"] for r in records):
            views.append(
                View(
                    kind=kind,
                    caption="Cited terms show what the sources mention. ? means unknown. "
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
