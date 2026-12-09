"""Build the standalone, mobile-friendly Plotly report published on GitHub Pages.

Reads data/retail_sales.csv (the same clean table the Streamlit app uses) and
writes index.html at the repo root: KPI cards, six interactive Plotly figures
and a written read-out, in one self-contained file.

Run:  python scripts/build_report.py
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import plotly.io as pio

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "retail_sales.csv"
OUT = ROOT / "index.html"

TEAL, AMBER, CORAL, VIOLET, BLUE = "#2dd4bf", "#fbbf24", "#fb7185", "#a78bfa", "#60a5fa"
TEXT, MUTED, GRID = "#e6edf6", "#93a4bd", "rgba(148,163,184,0.16)"
WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def money(value: float) -> str:
    sign = "-" if value < 0 else ""
    value = abs(value)
    if value >= 1_000_000:
        return f"{sign}£{value / 1_000_000:.2f}M"
    if value >= 1_000:
        return f"{sign}£{value / 1_000:.1f}K"
    return f"{sign}£{value:,.0f}"


def style(fig: go.Figure, height: int = 360, title: str = "") -> go.Figure:
    fig.update_layout(
        title=dict(text=title, font=dict(size=15, color=TEXT), x=0, xanchor="left",
                   y=0.98, yanchor="top"),
        height=height,
        margin=dict(l=10, r=10, t=54 if title else 16, b=10),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=TEXT, size=12, family="Inter, Segoe UI, system-ui, sans-serif"),
        hoverlabel=dict(bgcolor="#111c2e", font_color=TEXT,
                        bordercolor="rgba(148,163,184,.3)"),
        legend=dict(orientation="h", yanchor="bottom", y=1.0, x=0, font=dict(size=11),
                    bgcolor="rgba(0,0,0,0)"),
        autosize=True,
    )
    fig.update_xaxes(gridcolor=GRID, zeroline=False, linecolor=GRID)
    fig.update_yaxes(gridcolor=GRID, zeroline=False, linecolor=GRID)
    return fig


def fig_html(fig: go.Figure, div_id: str) -> str:
    return pio.to_html(fig, include_plotlyjs=False, full_html=False,
                       div_id=div_id, config={"displayModeBar": False, "responsive": True})


def main() -> int:
    df = pd.read_csv(DATA, parse_dates=["invoice_datetime"])
    df["month"] = df["invoice_datetime"].dt.to_period("M").dt.to_timestamp()
    df["weekday"] = df["invoice_datetime"].dt.weekday
    df["hour"] = df["invoice_datetime"].dt.hour

    sales = df[df["is_return"] == 0]
    returns = df[df["is_return"] == 1]
    revenue = sales["revenue"].sum()
    orders = sales["invoice_id"].nunique()
    customers = sales["customer_id"].nunique()
    aov = revenue / orders
    return_rate = abs(returns["revenue"].sum()) / revenue * 100

    family = (df.groupby("product_family", as_index=False)
              .agg(revenue=("revenue", "sum"), orders=("invoice_id", "nunique"))
              .sort_values("revenue", ascending=False))
    family["share"] = family["revenue"] / family["revenue"].sum() * 100

    country = (df.groupby("country", as_index=False)
               .agg(revenue=("revenue", "sum"), orders=("invoice_id", "nunique"),
                    customers=("customer_id", "nunique"))
               .sort_values("revenue", ascending=False))
    country["aov"] = country["revenue"] / country["orders"]
    country["share"] = country["revenue"] / country["revenue"].sum() * 100
    country["return_rate"] = (
        returns.groupby("country")["revenue"].sum().abs()
        .div(sales.groupby("country")["revenue"].sum()).fillna(0) * 100
    ).reindex(country["country"]).values

    monthly = (df.groupby("month", as_index=False)
               .agg(revenue=("revenue", "sum"), orders=("invoice_id", "nunique"))
               .sort_values("month"))
    monthly["rolling"] = monthly["revenue"].rolling(3, min_periods=1).mean()

    # 1. trend ---------------------------------------------------------------
    trend = go.Figure()
    trend.add_trace(go.Bar(x=monthly["month"], y=monthly["revenue"], name="Revenue",
                           marker=dict(color="rgba(45,212,191,.38)"),
                           hovertemplate="%{x|%b %Y}<br>£%{y:,.0f}<extra></extra>"))
    trend.add_trace(go.Scatter(x=monthly["month"], y=monthly["rolling"], name="3-month average",
                               mode="lines+markers", line=dict(color=AMBER, width=2.6),
                               marker=dict(size=5),
                               hovertemplate="%{x|%b %Y}<br>£%{y:,.0f}<extra></extra>"))
    style(trend, 380, "Monthly revenue and 3-month average (GBP)")

    # 2. country comparison --------------------------------------------------
    top = country.head(10).sort_values("revenue")
    comparison = go.Figure(go.Bar(
        x=top["revenue"], y=top["country"], orientation="h",
        marker=dict(color=top["revenue"], colorscale=[[0, "#134e4a"], [1, TEAL]],
                    showscale=False),
        text=[f"{s:.0f}%" for s in top["share"]], textposition="outside",
        textfont=dict(color=MUTED, size=11),
        hovertemplate="%{y}<br>£%{x:,.0f}<extra></extra>"))
    style(comparison, 380, "Top 10 countries by revenue (share of total)")

    # 3. product families ----------------------------------------------------
    fam_fig = go.Figure(go.Bar(
        x=family["revenue"], y=family["product_family"], orientation="h",
        marker=dict(color=family["revenue"],
                    colorscale=[[0, "#1e3a5f"], [1, AMBER]], showscale=False),
        text=[f"{s:.0f}%" for s in family["share"]], textposition="outside",
        textfont=dict(color=MUTED, size=11),
        hovertemplate="%{y}<br>£%{x:,.0f}<extra></extra>"))
    fam_fig.update_yaxes(autorange="reversed")
    style(fam_fig, 400, "Revenue by product family")

    # 4. drilldown sunburst --------------------------------------------------
    drill = px.treemap(df[df["revenue"] > 0], path=["region", "country", "product_family"],
                       values="revenue", color="revenue",
                       color_continuous_scale=[[0, "#0f766e"], [0.6, TEAL], [1, AMBER]])
    drill.update_traces(hovertemplate="%{label}<br>£%{value:,.0f}<extra></extra>",
                        texttemplate="%{label}<br>£%{value:,.0f}", textfont=dict(size=11),
                        marker=dict(line=dict(color="rgba(11,18,32,.85)", width=1.5)),
                        pathbar=dict(visible=True, textfont=dict(size=11, color=TEXT)))
    style(drill, 460, "Drilldown: region → country → product family (click to zoom)")
    drill.update_layout(coloraxis_showscale=False)

    # 5. relationship bubble -------------------------------------------------
    rel = country[country["orders"] >= 20].dropna(subset=["aov"]).sort_values("revenue", ascending=False)
    label_top = set(rel.head(5)["country"])
    bubble = go.Figure(go.Scatter(
        x=rel["aov"], y=rel["revenue"], mode="markers+text",
        text=[c if c in label_top else "" for c in rel["country"]],
        textposition="top center", textfont=dict(size=10, color=TEXT),
        marker=dict(size=(rel["customers"].fillna(1) ** 0.35) * 3.6,
                    color=rel["customers"], colorscale=[[0, "#1e3a5f"], [1, TEAL]],
                    showscale=False, opacity=.85,
                    line=dict(width=1, color="rgba(230,237,246,.35)")),
        hovertemplate="<b>%{text}</b><br>AOV £%{x:,.0f}<br>Revenue £%{y:,.0f}<extra></extra>"))
    style(bubble, 400, "Relationship: order value vs revenue (bubble = customers)")
    bubble.update_xaxes(title="Average order value (£, log scale)", type="log")
    bubble.update_yaxes(title="Revenue (£, log scale)", type="log")
    bubble.add_annotation(
        text="Log scale on both axes, so small markets separate from the UK.",
        xref="paper", yref="paper", x=0, y=-0.2, showarrow=False,
        font=dict(size=9, color=MUTED), xanchor="left")

    # 6. trading pattern -----------------------------------------------------
    heat = (df.assign(day=df["weekday"].map(dict(enumerate(WEEKDAYS))))
            .pivot_table(index="day", columns="hour", values="revenue", aggfunc="sum")
            .reindex(WEEKDAYS).fillna(0))
    heatmap = go.Figure(go.Heatmap(
        z=heat.values, x=[f"{h:02d}:00" for h in heat.columns], y=heat.index,
        colorscale=[[0, "#0b1220"], [0.45, "#0f766e"], [1, AMBER]],
        hovertemplate="%{y} %{x}<br>£%{z:,.0f}<extra></extra>",
        colorbar=dict(title="£", tickfont=dict(color=MUTED), outlinewidth=0)))
    style(heatmap, 360, "Revenue by weekday and hour of invoice")
    heatmap.update_xaxes(title="Hour")

    # read-out ---------------------------------------------------------------
    best_month = monthly.loc[monthly["revenue"].idxmax()]
    worst_month = monthly.loc[monthly["revenue"].idxmin()]
    uk_share = country.iloc[0]["share"]
    top_family = family.iloc[0]
    peak_day = heat.sum(axis=1).idxmax()
    peak_hour = int(heat.sum(axis=0).idxmax())

    insights = f"""
      <ul>
        <li><b>{top_family['product_family']}</b> is the largest category at
            {money(top_family['revenue'])} ({top_family['share']:.0f}% of revenue) across
            {int(top_family['orders']):,} orders.</li>
        <li><b>{country.iloc[0]['country']}</b> alone carries {uk_share:.0f}% of revenue;
            the next nine markets together add {(country.head(10)['share'].sum() - uk_share):.0f}%.</li>
        <li>Revenue peaks in <b>{best_month['month']:%B %Y}</b> at {money(best_month['revenue'])}
            and bottoms in <b>{worst_month['month']:%B %Y}</b> at {money(worst_month['revenue'])},
            a {best_month['revenue'] / worst_month['revenue']:.1f}x swing that rewards seasonal
            stock planning.</li>
        <li>Trading concentrates on <b>{peak_day}</b> around <b>{peak_hour:02d}:00</b>; returns run at
            <b>{return_rate:.1f}%</b> of net revenue ({money(abs(returns['revenue'].sum()))}).</li>
      </ul>
    """

    cards = [
        ("Net revenue", money(revenue), "1 Dec 2009 – 9 Dec 2011"),
        ("Orders", f"{orders:,}", "unique invoices"),
        ("Average order value", money(aov), "revenue ÷ orders"),
        ("Active customers", f"{customers:,}", "identified accounts"),
        ("Return rate", f"{return_rate:.1f}%", money(abs(returns["revenue"].sum())) + " returned"),
        ("Top market", f"{uk_share:.0f}%", country.iloc[0]["country"]),
    ]
    card_html = "".join(
        f'<div class="card"><div class="label">{label}</div>'
        f'<div class="value">{value}</div><div class="sub">{sub}</div></div>'
        for label, value, sub in cards
    )

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Online Retail II · Executive BI Report</title>
<script src="https://cdn.plot.ly/plotly-2.35.2.min.js" charset="utf-8"></script>
<style>
  :root {{ --bg:#0b1220; --panel:#111c2e; --text:#e6edf6; --muted:#93a4bd; --teal:#2dd4bf; }}
  * {{ box-sizing: border-box; }}
  body {{ margin:0; background:var(--bg); color:var(--text);
          font-family: Inter, "Segoe UI", system-ui, -apple-system, sans-serif;
          -webkit-font-smoothing: antialiased; }}
  .wrap {{ max-width: 1240px; margin: 0 auto; padding: 28px 18px 60px; }}
  header.hero {{ background: linear-gradient(135deg,#111c2e,#0e1729 60%,#10233a);
                 border:1px solid rgba(45,212,191,.25); border-radius:18px;
                 padding:26px 24px; }}
  header.hero h1 {{ margin:0 0 8px; font-size:1.9rem; letter-spacing:-.02em; }}
  header.hero p {{ margin:0; color:var(--muted); font-size:.95rem; max-width:70ch; line-height:1.5; }}
  .tag {{ display:inline-block; margin-top:14px; padding:5px 11px; border-radius:999px;
          background:rgba(45,212,191,.12); color:var(--teal); font-size:.76rem;
          letter-spacing:.04em; text-transform:uppercase; }}
  .cards {{ display:grid; grid-template-columns:repeat(6,1fr); gap:12px; margin:20px 0 8px; }}
  .card {{ background:var(--panel); border:1px solid rgba(148,163,184,.16);
           border-radius:14px; padding:14px 16px; }}
  .card .label {{ color:var(--muted); font-size:.72rem; text-transform:uppercase;
                  letter-spacing:.06em; }}
  .card .value {{ font-size:1.5rem; font-weight:650; margin-top:6px; }}
  .card .sub {{ color:var(--muted); font-size:.74rem; margin-top:4px; }}
  section {{ background:var(--panel); border:1px solid rgba(148,163,184,.14);
             border-radius:16px; padding:10px 12px 4px; margin-top:16px; }}
  .grid2 {{ display:grid; grid-template-columns:1fr 1fr; gap:16px; }}
  .grid2 section {{ margin-top:0; }}
  .readout {{ margin-top:16px; background:rgba(45,212,191,.06);
              border-left:3px solid var(--teal); border-radius:14px; padding:18px 22px; }}
  .readout h2 {{ margin:0 0 10px; font-size:1.05rem; color:var(--teal); }}
  .readout ul {{ margin:0; padding-left:18px; color:var(--text); line-height:1.65; font-size:.92rem; }}
  .readout li {{ margin-bottom:8px; }}
  footer {{ margin-top:26px; color:var(--muted); font-size:.8rem; line-height:1.6; }}
  footer a {{ color:var(--teal); }}
  @media (max-width: 980px) {{
    .cards {{ grid-template-columns:repeat(2,1fr); }}
    .grid2 {{ grid-template-columns:1fr; }}
    header.hero h1 {{ font-size:1.4rem; }}
  }}
</style>
</head>
<body>
<div class="wrap">
  <header class="hero">
    <h1>Online Retail II · Executive BI Report</h1>
    <p>Two years of invoice-level trading for a UK online giftware retailer, cleaned and
       reshaped into an analysis-ready fact table. Six interactive views cover trend,
       market comparison, category mix, drilldown, the order-value relationship and the
       weekly trading rhythm. Hover, zoom and click any chart.</p>
    <span class="tag">1 Dec 2009 – 9 Dec 2011 · GBP · 43 markets</span>
  </header>

  <div class="cards">{card_html}</div>

  <section>{fig_html(trend, "fig-trend")}</section>
  <div class="grid2">
    <section>{fig_html(comparison, "fig-country")}</section>
    <section>{fig_html(fam_fig, "fig-family")}</section>
  </div>
  <div class="grid2">
    <section>{fig_html(drill, "fig-drill")}</section>
    <section>{fig_html(bubble, "fig-bubble")}</section>
  </div>
  <section>{fig_html(heatmap, "fig-heat")}</section>

  <div class="readout">
    <h2>What the data says</h2>
    {insights}
  </div>

  <footer>
    <p><b>Source:</b> UCI Machine Learning Repository, dataset 502
    <a href="https://archive.ics.uci.edu/dataset/502/online+retail+ii">Online Retail II</a>
    (Chen, D. 2012). Cleaned with <code>scripts/prepare_data.py</code>: non-positive prices,
    zero quantities, missing descriptions and non-merchandise codes removed; cancellations kept
    and flagged; product families derived from item descriptions.</p>
    <p><b>Companion app:</b> the full Streamlit dashboard in <code>app.py</code> adds date,
    region, product-family, country and customer-segment filters with live KPI deltas and a
    filtered CSV export.</p>
  </footer>
</div>
</body>
</html>
"""
    OUT.write_text(html, encoding="utf-8")
    print(f"Wrote {OUT} ({OUT.stat().st_size / 1024:.0f} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
