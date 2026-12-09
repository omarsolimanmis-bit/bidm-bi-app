"""Executive BI dashboard for an online giftware retailer.

Data: UCI Machine Learning Repository, "Online Retail II" (dataset 502).
Cleaned with scripts/prepare_data.py into data/retail_sales.csv.

Run locally:  streamlit run app.py
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

APP_DIR = Path(__file__).resolve().parent
DATA_PATH = APP_DIR / "data" / "retail_sales.csv"

# ---------------------------------------------------------------- palette ---
BG = "#0b1220"
PANEL = "#111c2e"
GRID = "rgba(148, 163, 184, 0.16)"
TEXT = "#e6edf6"
MUTED = "#93a4bd"
TEAL = "#2dd4bf"
AMBER = "#fbbf24"
CORAL = "#fb7185"
VIOLET = "#a78bfa"
BLUE = "#60a5fa"
SERIES = [TEAL, AMBER, VIOLET, BLUE, CORAL, "#34d399", "#f472b6", "#facc15"]

WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

st.set_page_config(
    page_title="Retail BI Dashboard | Online Retail II",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="auto",
)

st.markdown(
    f"""
    <style>
      .block-container {{padding-top: 2.2rem; padding-bottom: 2rem; max-width: 1500px;}}
      #MainMenu, footer {{visibility: hidden;}}
      .hero {{background: linear-gradient(135deg, {PANEL} 0%, #0e1729 60%, #10233a 100%);
              border: 1px solid rgba(45,212,191,.25); border-radius: 16px;
              padding: 1.1rem 1.3rem; margin-bottom: 1.1rem;}}
      .hero h1 {{font-size: 1.55rem; margin: 0 0 .25rem 0; color: {TEXT}; letter-spacing: -.01em;}}
      .hero p {{margin: 0; color: {MUTED}; font-size: .88rem;}}
      .kpi {{background: {PANEL}; border: 1px solid rgba(148,163,184,.16);
             border-radius: 14px; padding: .85rem .95rem; height: 100%;}}
      .kpi .label {{color: {MUTED}; font-size: .74rem; letter-spacing: .06em;
                    text-transform: uppercase; margin-bottom: .3rem;}}
      .kpi .value {{color: {TEXT}; font-size: 1.42rem; font-weight: 650; line-height: 1.15;}}
      .kpi .delta {{font-size: .78rem; margin-top: .3rem; font-weight: 600;}}
      .up {{color: {TEAL};}}
      .down {{color: {CORAL};}}
      .flat {{color: {MUTED};}}
      .kpi .sub {{color: {MUTED}; font-size: .72rem; margin-top: .18rem;}}
      .insight {{background: rgba(45,212,191,.07); border-left: 3px solid {TEAL};
                 border-radius: 10px; padding: .8rem 1rem; color: {TEXT}; font-size: .9rem;}}
      .insight b {{color: {TEAL};}}
      @media (max-width: 640px) {{
        .hero h1 {{font-size: 1.2rem;}}
        .kpi .value {{font-size: 1.15rem;}}
        .block-container {{padding-left: .7rem; padding-right: .7rem;}}
      }}
    </style>
    """,
    unsafe_allow_html=True,
)


# ------------------------------------------------------------------ data ----
@st.cache_data(show_spinner="Loading retail fact table…")
def load_data(path: str = str(DATA_PATH)) -> pd.DataFrame:
    """Read the clean fact table once per session and derive time keys."""
    df = pd.read_csv(path, parse_dates=["invoice_datetime"])
    df["date"] = df["invoice_datetime"].dt.normalize()
    df["month"] = df["invoice_datetime"].dt.to_period("M").dt.to_timestamp()
    df["weekday"] = df["invoice_datetime"].dt.weekday
    df["hour"] = df["invoice_datetime"].dt.hour
    df["customer_id"] = df["customer_id"].astype("Int64")
    return df


def money(value: float) -> str:
    """Format a GBP amount compactly for KPI cards."""
    sign = "-" if value < 0 else ""
    value = abs(value)
    if value >= 1_000_000:
        return f"{sign}£{value / 1_000_000:.2f}M"
    if value >= 1_000:
        return f"{sign}£{value / 1_000:.1f}K"
    return f"{sign}£{value:,.0f}"


def pct_delta(current: float, previous: float) -> tuple[str, str]:
    """Return (text, css class) for a period-over-period change."""
    if previous in (0, None) or pd.isna(previous):
        return "no prior period", "flat"
    change = (current - previous) / abs(previous) * 100
    if abs(change) < 0.05:
        return "flat vs prior", "flat"
    arrow = "▲" if change > 0 else "▼"
    return f"{arrow} {change:+.1f}% vs prior", "up" if change > 0 else "down"


def kpi_card(label: str, value: str, delta_text: str, css: str, sub: str) -> str:
    return (
        f'<div class="kpi"><div class="label">{label}</div>'
        f'<div class="value">{value}</div>'
        f'<div class="delta {css}">{delta_text}</div>'
        f'<div class="sub">{sub}</div></div>'
    )


def base_layout(fig: go.Figure, height: int = 330, title: str = "") -> go.Figure:
    fig.update_layout(
        title=dict(text=title, font=dict(size=14, color=TEXT), x=0, xanchor="left",
                   y=0.98, yanchor="top"),
        height=height,
        margin=dict(l=8, r=8, t=58 if title else 16, b=8),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=TEXT, size=12),
        hoverlabel=dict(bgcolor=PANEL, font_color=TEXT, bordercolor="rgba(148,163,184,.3)"),
        legend=dict(orientation="h", yanchor="bottom", y=1.0, x=0, font=dict(size=11),
                    bgcolor="rgba(0,0,0,0)"),
    )
    fig.update_xaxes(gridcolor=GRID, zeroline=False, linecolor=GRID)
    fig.update_yaxes(gridcolor=GRID, zeroline=False, linecolor=GRID)
    return fig


raw = load_data()

# --------------------------------------------------------------- sidebar ----
with st.sidebar:
    st.markdown("### 🎛️ Filters")
    st.caption("Every card and chart reacts to these controls.")

    min_day = raw["date"].min().date()
    max_day = raw["date"].max().date()
    default_start = max(min_day, (pd.Timestamp(max_day) - pd.Timedelta(days=365)).date())
    picked = st.date_input(
        "Trading period",
        value=(default_start, max_day),
        min_value=min_day,
        max_value=max_day,
        format="DD/MM/YYYY",
    )
    if isinstance(picked, (list, tuple)):
        start_day, end_day = (picked[0], picked[-1]) if len(picked) > 1 else (picked[0], picked[0])
    else:
        start_day = end_day = picked

    regions = st.multiselect(
        "Region",
        options=sorted(raw["region"].unique()),
        default=sorted(raw["region"].unique()),
    )
    families = st.multiselect(
        "Product family",
        options=sorted(raw["product_family"].unique()),
        default=sorted(raw["product_family"].unique()),
    )
    segments = st.multiselect(
        "Customer segment",
        options=["Repeat", "One-time", "Guest"],
        default=["Repeat", "One-time", "Guest"],
    )

    scoped = raw[raw["region"].isin(regions)] if regions else raw.iloc[0:0]
    country_options = sorted(scoped["country"].unique())
    countries = st.multiselect(
        "Country (leave empty for all)",
        options=country_options,
        default=[],
        help="Narrows the view to specific ship-to countries inside the chosen regions.",
    )
    include_returns = st.toggle("Include cancellations & returns", value=True)

    st.divider()
    st.caption(
        "Source: UCI Machine Learning Repository, Online Retail II (dataset 502). "
        "1 Dec 2009 – 9 Dec 2011, UK online giftware retailer."
    )

# -------------------------------------------------------------- filtering ---
mask = (
    raw["date"].between(pd.Timestamp(start_day), pd.Timestamp(end_day))
    & raw["region"].isin(regions)
    & raw["product_family"].isin(families)
    & raw["segment"].isin(segments)
)
if countries:
    mask &= raw["country"].isin(countries)
if not include_returns:
    mask &= raw["is_return"] == 0

df = raw[mask]

st.markdown(
    f"""
    <div class="hero">
      <h1>Executive Retail Dashboard</h1>
      <p>Online Retail II · {start_day:%d %b %Y} → {end_day:%d %b %Y} ·
      {df['country'].nunique()} countries · {len(df):,} invoice-family rows</p>
    </div>
    """,
    unsafe_allow_html=True,
)

if df.empty:
    st.warning(
        "No rows match this combination of filters. Widen the trading period, "
        "add a region, a product family or a customer segment to see results again."
    )
    st.stop()

# --------------------------------------------------------- period compare ---
window_days = max((pd.Timestamp(end_day) - pd.Timestamp(start_day)).days, 1)
prev_end = pd.Timestamp(start_day) - pd.Timedelta(days=1)
prev_start = prev_end - pd.Timedelta(days=window_days)

prev_mask = (
    raw["date"].between(prev_start, prev_end)
    & raw["region"].isin(regions)
    & raw["product_family"].isin(families)
    & raw["segment"].isin(segments)
)
if countries:
    prev_mask &= raw["country"].isin(countries)
if not include_returns:
    prev_mask &= raw["is_return"] == 0
prev = raw[prev_mask]

sales = df[df["is_return"] == 0]
returns = df[df["is_return"] == 1]
prev_sales = prev[prev["is_return"] == 0]
prev_returns = prev[prev["is_return"] == 1]

revenue = float(sales["revenue"].sum())
prev_revenue = float(prev_sales["revenue"].sum())
orders = int(sales["invoice_id"].nunique())
prev_orders = int(prev_sales["invoice_id"].nunique())
customers = int(sales["customer_id"].nunique())
prev_customers = int(prev_sales["customer_id"].nunique())
aov = revenue / orders if orders else 0.0
prev_aov = prev_revenue / prev_orders if prev_orders else 0.0
return_value = float(abs(returns["revenue"].sum()))
prev_return_value = float(abs(prev_returns["revenue"].sum()))
return_rate = return_value / revenue * 100 if revenue else 0.0
prev_return_rate = prev_return_value / prev_revenue * 100 if prev_revenue else 0.0

# ------------------------------------------------------------------- KPIs ---
k1, k2, k3, k4, k5 = st.columns(5)
cards = [
    ("Net revenue", money(revenue), pct_delta(revenue, prev_revenue),
     f"prior period {money(prev_revenue)}"),
    ("Orders", f"{orders:,}", pct_delta(orders, prev_orders),
     f"prior period {prev_orders:,}"),
    ("Average order value", money(aov), pct_delta(aov, prev_aov),
     f"prior period {money(prev_aov)}"),
    ("Active customers", f"{customers:,}", pct_delta(customers, prev_customers),
     f"prior period {prev_customers:,}"),
    ("Return rate", f"{return_rate:.1f}%",
     (f"▲ {return_rate - prev_return_rate:+.1f} pts vs prior",
      "down" if return_rate > prev_return_rate else "up")
     if prev_revenue else ("no prior period", "flat"),
     f"returned value {money(return_value)}"),
]
for column, (label, value, delta, sub) in zip((k1, k2, k3, k4, k5), cards):
    delta_text, css = delta
    column.markdown(kpi_card(label, value, delta_text, css, sub), unsafe_allow_html=True)

st.write("")

# ----------------------------------------------------------------- charts ---
monthly = (
    df.groupby("month", as_index=False)
    .agg(revenue=("revenue", "sum"), orders=("invoice_id", "nunique"))
    .sort_values("month")
)
monthly["rolling"] = monthly["revenue"].rolling(3, min_periods=1).mean()

trend = go.Figure()
trend.add_trace(
    go.Bar(
        x=monthly["month"], y=monthly["revenue"], name="Revenue",
        marker=dict(color="rgba(45,212,191,.35)", line=dict(width=0)),
        hovertemplate="%{x|%b %Y}<br>Revenue £%{y:,.0f}<extra></extra>",
    )
)
period_avg = float(monthly["revenue"].mean()) if not monthly.empty else 0.0
trend.add_hline(
    y=period_avg, line_dash="dot", line_color="rgba(148,163,184,.65)", line_width=1.4,
    annotation_text=f"period average {money(period_avg)}",
    annotation_position="top left",
    annotation_font=dict(size=10, color=MUTED),
)
trend.add_trace(
    go.Scatter(
        x=monthly["month"], y=monthly["rolling"], name="3-month average",
        mode="lines+markers", line=dict(color=AMBER, width=2.6),
        marker=dict(size=5),
        hovertemplate="%{x|%b %Y}<br>3-mo avg £%{y:,.0f}<extra></extra>",
    )
)
base_layout(trend, 340, "Monthly revenue trend with 3-month average")

country_view = (
    df.groupby("country", as_index=False)
    .agg(revenue=("revenue", "sum"), orders=("invoice_id", "nunique"),
         customers=("customer_id", "nunique"))
    .sort_values("revenue", ascending=False)
)
country_view["aov"] = country_view["revenue"] / country_view["orders"].replace(0, pd.NA)
country_view["share"] = country_view["revenue"] / country_view["revenue"].sum() * 100
top_countries = country_view.head(10).sort_values("revenue")

comparison = go.Figure(
    go.Bar(
        x=top_countries["revenue"], y=top_countries["country"], orientation="h",
        marker=dict(
            color=top_countries["revenue"],
            colorscale=[[0, "#134e4a"], [1, TEAL]], showscale=False,
        ),
        text=[f"{s:.0f}%" for s in top_countries["share"]],
        textposition="outside", textfont=dict(color=MUTED, size=11),
        hovertemplate="%{y}<br>Revenue £%{x:,.0f}<extra></extra>",
    )
)
base_layout(comparison, 340, "Top 10 countries by revenue (share of filtered total)")

family_view = (
    df.groupby("product_family", as_index=False)
    .agg(revenue=("revenue", "sum"), orders=("invoice_id", "nunique"))
    .sort_values("revenue", ascending=False)
)
family_view["share"] = family_view["revenue"] / family_view["revenue"].sum() * 100

sunburst_data = df[df["revenue"] > 0]
drilldown = px.treemap(
    sunburst_data,
    path=["region", "country", "product_family"],
    values="revenue",
    color="revenue",
    color_continuous_scale=[[0, "#0f766e"], [0.6, TEAL], [1, AMBER]],
)
drilldown.update_traces(
    hovertemplate="%{label}<br>£%{value:,.0f}<extra></extra>",
    texttemplate="%{label}<br>£%{value:,.0f}",
    textfont=dict(size=11),
    marker=dict(line=dict(color="rgba(11,18,32,.85)", width=1.5)),
    pathbar=dict(visible=True, textfont=dict(size=11, color=TEXT)),
)
base_layout(drilldown, 430, "Revenue drilldown: region → country → product family (click a tile to zoom)")
drilldown.update_layout(coloraxis_showscale=False)

rel = country_view.dropna(subset=["aov"])
rel = rel[rel["orders"] >= 20].copy()
if rel.empty:
    rel = country_view.dropna(subset=["aov"]).copy()
rel = rel.sort_values("revenue", ascending=False)
label_top = set(rel.head(5)["country"])
bubble = go.Figure(
    go.Scatter(
        x=rel["aov"], y=rel["revenue"], mode="markers+text",
        text=[c if c in label_top else "" for c in rel["country"]],
        textposition="top center",
        textfont=dict(size=10, color=TEXT),
        marker=dict(
            size=(rel["customers"].fillna(1) ** 0.35) * 3.4,
            color=rel["customers"].fillna(0),
            colorscale=[[0, "#1e3a5f"], [1, TEAL]], showscale=False,
            line=dict(width=1, color="rgba(230,237,246,.35)"),
            opacity=0.85,
        ),
        hovertemplate="<b>%{text}</b><br>AOV £%{x:,.0f}<br>Revenue £%{y:,.0f}<extra></extra>",
    )
)
base_layout(bubble, 430, "Relationship: order value vs revenue (bubble = customers)")
bubble.update_xaxes(title="Average order value (£, log scale)", type="log")
bubble.update_yaxes(title="Revenue (£, log scale)", type="log")
bubble.add_annotation(
    text="Log scale: each axis step multiplies by 10, so small markets stay readable next to the UK.",
    xref="paper", yref="paper", x=0, y=-0.22, showarrow=False,
    font=dict(size=9, color=MUTED), xanchor="left",
)

heat = (
    df.assign(day=df["weekday"].map(dict(enumerate(WEEKDAYS))))
    .pivot_table(index="day", columns="hour", values="revenue", aggfunc="sum")
    .reindex(WEEKDAYS)
    .fillna(0)
)
heatmap = go.Figure(
    go.Heatmap(
        z=heat.values, x=[f"{h:02d}:00" for h in heat.columns], y=heat.index,
        colorscale=[[0, "#0b1220"], [0.45, "#0f766e"], [1, AMBER]],
        hovertemplate="%{y} %{x}<br>£%{z:,.0f}<extra></extra>",
        colorbar=dict(title="£", tickfont=dict(color=MUTED), outlinewidth=0),
    )
)
base_layout(heatmap, 340, "Trading pattern: revenue by weekday and hour")
heatmap.update_xaxes(title="Hour of invoice (local)")

st.markdown("#### Trend and market comparison")
left, right = st.columns([1.35, 1])
with left:
    st.plotly_chart(trend, width="stretch", config={"displayModeBar": False})
with right:
    st.plotly_chart(comparison, width="stretch", config={"displayModeBar": False})

st.markdown("#### Drilldown and the order-value relationship")
left, right = st.columns([1, 1])
with left:
    st.plotly_chart(drilldown, width="stretch", config={"displayModeBar": False})
with right:
    st.plotly_chart(bubble, width="stretch", config={"displayModeBar": False})

st.markdown("#### When the business trades")
st.plotly_chart(heatmap, width="stretch", config={"displayModeBar": False})
st.caption(
    "Invoice timestamps are local to the retailer. The final month in the window is partial "
    "(data ends 9 Dec 2011), so its bar and the trailing average sit low."
)

# ------------------------------------------------------------ top movers ---
cur_country = df[df["is_return"] == 0].groupby("country").agg(
    revenue=("revenue", "sum"), orders=("invoice_id", "nunique")
)
prev_country = prev[prev["is_return"] == 0].groupby("country").agg(
    revenue=("revenue", "sum"), orders=("invoice_id", "nunique")
)
movers = cur_country.join(prev_country, how="left", lsuffix="_now", rsuffix="_before")
movers = movers[movers["orders_now"] >= 10].copy()
movers["change_pct"] = (
    (movers["revenue_now"] - movers["revenue_before"]) / movers["revenue_before"].abs() * 100
)
movers = movers.dropna(subset=["change_pct"]).sort_values("change_pct", ascending=False)

st.markdown("#### Biggest movers vs the previous period")
if movers.empty:
    st.caption("Not enough matched orders in the previous period to rank markets yet.")
else:
    gains = movers.head(5)
    losses = movers.tail(5).sort_values("change_pct")
    g_col, l_col = st.columns(2)
    for column, table, heading in (
        (g_col, gains, "🟢 Gaining markets"),
        (l_col, losses, "🔴 Slipping markets"),
    ):
        with column:
            st.caption(heading)
            st.dataframe(
                table.rename(columns={
                    "revenue_now": "Revenue now", "revenue_before": "Revenue before",
                    "change_pct": "Change %",
                })[["Revenue now", "Revenue before", "Change %"]].round(1),
                width="stretch",
            )

# --------------------------------------------------------------- insights ---
insights: list[str] = []

if not family_view.empty:
    top_family = family_view.iloc[0]
    insights.append(
        f"<b>{top_family['product_family']}</b> is the revenue engine in this view: "
        f"{money(top_family['revenue'])} ({top_family['share']:.0f}% of the filtered total) "
        f"across {int(top_family['orders']):,} orders."
    )

if not country_view.empty:
    lead = country_view.iloc[0]
    insights.append(
        f"<b>{lead['country']}</b> leads with {money(lead['revenue'])} "
        f"({lead['share']:.0f}% share) and an average order value of {money(lead['aov'])}."
    )

if len(monthly) >= 2:
    ordered = monthly.sort_values("month")
    change = ordered["revenue"].iloc[-1] - ordered["revenue"].iloc[-2]
    direction = "grew" if change > 0 else "fell"
    insights.append(
        f"Revenue {direction} by {money(abs(change))} in the last month of the window "
        f"({ordered['month'].iloc[-2]:%b %Y} → {ordered['month'].iloc[-1]:%b %Y})."
    )

if return_rate > 4:
    worst = (
        returns.groupby("country")["revenue"].sum().abs()
        .div(sales.groupby("country")["revenue"].sum()).dropna()
        .sort_values(ascending=False)
    )
    if not worst.empty:
        insights.append(
            f"⚠️ <b>Return rate is {return_rate:.1f}%</b> of net revenue "
            f"({money(return_value)} returned). <b>{worst.index[0]}</b> has the highest "
            f"return share at {worst.iloc[0] * 100:.1f}% - worth a fulfilment and "
            f"product-quality check."
        )
else:
    insights.append(
        f"Return rate stays at {return_rate:.1f}% of net revenue, inside the 5% "
        f"service target for this window."
    )

if not include_returns:
    insights.append("Cancellations and returns are excluded from every figure above.")

st.markdown(
    '<div class="insight">💡 <b>What the numbers say</b><br>'
    + "<br>".join(f"• {line}" for line in insights)
    + "</div>",
    unsafe_allow_html=True,
)

st.write("")

# ------------------------------------------------------- table and export ---
with st.expander("📋 Inspect the filtered fact table"):
    st.caption(
        "One row per invoice × product family. Revenue, units and line counts are additive; "
        "orders and customers are counted on the stored keys."
    )
    st.dataframe(
        df.sort_values("invoice_datetime", ascending=False).head(500),
        width="stretch", hide_index=True,
    )

quality_cols = st.columns(4)
guest_share = (df["segment"] == "Guest").mean() * 100
quality_cols[0].caption(f"**Rows in view**\n\n{len(df):,} invoice-family rows")
quality_cols[1].caption(f"**Markets**\n\n{df['country'].nunique()} countries")
quality_cols[2].caption(f"**Guest orders**\n\n{guest_share:.0f}% of rows (no account)")
quality_cols[3].caption(f"**Cancellations**\n\n{len(returns):,} rows · {money(return_value)}")

st.download_button(
    "⬇️ Download the filtered data as CSV",
    data=df.to_csv(index=False).encode("utf-8"),
    file_name=f"retail_filtered_{start_day}_{end_day}.csv",
    mime="text/csv",
)

st.caption(
    "Built with Streamlit, Plotly and pandas · Data: UCI Online Retail II · "
    "Revenue in GBP, net of cancellations shown separately."
)
