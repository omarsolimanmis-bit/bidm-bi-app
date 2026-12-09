# Online Retail II · Executive BI Dashboard

**Live app:** https://bidm-bi-app-82ujpshdvm3apo7rapp7sjw.streamlit.app/
**Live report (GitHub Pages):** https://omarsolimanmis-bit.github.io/bidm-bi-app/
**Repository:** https://github.com/omarsolimanmis-bit/bidm-bi-app

![Dashboard](assets/dashboard.png)

An interactive business-intelligence dashboard built on two years of real invoice-level trading
data from a UK online giftware retailer: Streamlit + Plotly for the app, plus a standalone
Plotly report for GitHub Pages.

---

## Table of contents

- [What this project answers](#what-this-project-answers)
- [Assignment compliance](#assignment-compliance)
- [Dataset](#dataset)
- [Dashboard features](#dashboard-features)
- [Screenshots](#screenshots)
- [Run it locally](#run-it-locally)
- [Repository layout](#repository-layout)
- [Deploy](#deploy)
- [Three business recommendations](#three-business-recommendations)
- [Quality checklist](#quality-checklist)

## What this project answers

An executive opening this dashboard can answer, in three clicks:

- How is revenue trending, and is the last period better or worse than the one before it?
- Which markets and product families carry the business, and how concentrated is it?
- Where is the money leaking through cancellations and returns, and in which market?
- When do customers actually buy, by weekday and hour, so staffing and campaigns follow demand?
- Which markets are gaining or slipping right now, against the previous equal-length period?

## Assignment compliance

| Assignment requirement | Where it is met |
| --- | --- |
| Real business dataset (Kaggle / Maven / retail), stored in `data/` | UCI "Online Retail II", `data/retail_sales.csv`, 228,369 rows, built by `scripts/prepare_data.py` |
| Loaded through a relative path with `@st.cache_data` | `load_data()` in `app.py`, resolved from `Path(__file__).parent` |
| At least 3 sidebar filters | Six: trading period, region, product family, customer segment, country, returns toggle |
| Empty-state handling | `if df.empty:` renders a warning and calls `st.stop()`, so no filter combination can produce a traceback |
| 3–5 KPI metric cards with deltas or targets | Five cards, each with a delta against the equal-length preceding period and its prior value |
| 3+ interactive Plotly visuals (trend, comparison, relationship/drilldown) | Five: monthly trend + 3-month average + period-average line; top-10 country comparison; region → country → family treemap drilldown; AOV vs revenue bubble; weekday × hour heatmap |
| Automated insight callout | Insight block computed from the live filter selection (leading family and share, leading market and AOV, last-month movement, return-rate warning above 4%) |
| Filtered CSV download | `st.download_button` exports exactly the rows behind the current filters |
| `requirements.txt`, `.gitignore`, custom theme | All present; `.gitignore` blocks `.venv/`, `__pycache__/` and `.env`; theme in `.streamlit/config.toml` |
| Polished `README.md` with live link, screenshot, 3 recommendations | This file |
| Live public URL or standalone Plotly HTML report | `index.html` for GitHub Pages, built by `scripts/build_report.py`; Streamlit Cloud link above once deployed |

## Dataset

**UCI Machine Learning Repository, dataset 502, "Online Retail II"** (Daqing Chen, 2012).
<https://archive.ics.uci.edu/dataset/502/online+retail+ii>
Raw workbook: <https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip>

Real transaction records from a registered UK non-store online retailer, 1 December 2009 to
9 December 2011, covering 43 ship-to countries. The raw workbook holds 1,067,371 invoice lines
and is 45 MB, so it is **not** committed. `scripts/prepare_data.py` rebuilds the committed table
from it:

```bash
python scripts/prepare_data.py --download          # fetches the UCI zip, then cleans it
python scripts/prepare_data.py --raw path/to/online_retail_II.xlsx
```

Cleaning rules, all in the script and none hidden in a notebook:

1. Drop lines with a non-positive price (free items, bad-debt write-offs).
2. Drop lines with zero quantity.
3. Drop lines with no item description.
4. Drop non-merchandise stock codes: postage, carriage, discounts, bank charges, samples,
   Amazon fees, manual adjustments.
5. Keep cancellations and flag them with `is_return = 1`, with negative quantity and revenue
   intact, so return value stays measurable instead of silently vanishing.
6. Label each row with a customer-level `segment`: `Guest` (no customer id), `One-time`
   (one invoice in the window), `Repeat` (two or more).
7. Group the 43 countries into `region`: United Kingdom, Europe, Rest of World.
8. Derive `product_family` from the item description with a documented keyword map, because
   UCI publishes no category field.

**Granularity:** one row per invoice × product family, 228,369 rows, 22 MB. That keeps every
dimension the dashboard filters on while staying light enough to clone and deploy in seconds.
Revenue, units and line counts are additive; orders and customers are counted with `nunique()`
on the stored keys, so they stay exact rather than being summed across dimensions.

| Column | Type | Meaning |
| --- | --- | --- |
| `invoice_id` | int | Invoice number, cancellations stripped of their `C` prefix |
| `invoice_datetime` | datetime | Invoice timestamp, local to the retailer |
| `customer_id` | int (nullable) | Customer account; null for guest orders |
| `segment` | text | `Guest` / `One-time` / `Repeat` |
| `region`, `country` | text | Ship-to geography |
| `product_family` | text | Derived merchandise family |
| `is_return` | 0/1 | Cancellation flag |
| `units`, `revenue`, `lines` | numeric | Quantity, GBP revenue, invoice lines in the group |

## Dashboard features

- **Six filters** in the sidebar, all cross-filtering the KPIs, the five charts, the movers table,
  the insight block and the CSV export.
- **Five KPI cards** with period-over-period deltas: net revenue, orders, average order value,
  active customers, return rate. The comparison window is the equal-length period immediately
  before the selected one, so a 30-day selection compares with the previous 30 days.
- **Five interactive Plotly visuals**, one per analytical job: trend, comparison, drilldown,
  relationship and trading pattern. Every chart has hover detail, zoom, legend toggling and a
  mobile-safe responsive layout.
- **Biggest movers** table: the five gaining and five slipping markets against the previous
  period, with a minimum order count so a single invoice cannot top the list.
- **Automated insight callout** written from the filtered slice, including a return-rate alert
  that fires above 4% and names the market with the worst return share.
- **Filtered CSV download** plus an inspectable table of the rows behind it.
- **Data-quality strip**: rows in view, markets, guest-order share and cancellation value.

## Screenshots

| Desktop | Mobile (430 px) |
| --- | --- |
| ![Desktop](assets/dashboard.png) | ![Mobile](assets/dashboard-mobile.png) |

The standalone Plotly report: ![Report](assets/report.png)

## Run it locally

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
streamlit run app.py
```

The app opens on <http://localhost:8501>. It reads `data/retail_sales.csv` through
`Path(__file__).parent`, so there are no absolute paths anywhere and it behaves the same on
Windows, macOS, Linux and Streamlit Cloud.

Rebuild the static report after any data change:

```bash
python scripts/build_report.py    # rewrites index.html
```

## Repository layout

```
bidm-bi-app/
├── app.py                    # Streamlit dashboard
├── index.html                # standalone Plotly report for GitHub Pages
├── requirements.txt
├── .gitignore                # blocks .venv/, __pycache__/, .env
├── .streamlit/config.toml    # custom theme
├── data/retail_sales.csv     # clean fact table (22 MB)
├── scripts/
│   ├── prepare_data.py       # raw UCI workbook → clean fact table
│   └── build_report.py       # fact table → index.html
├── assets/                   # dashboard screenshots
└── README.md
```

## Deploy

**Streamlit Community Cloud** (full app): <https://share.streamlit.io> → New app → pick this
repo, branch `main`, file `app.py` → Deploy. Every push to `main` redeploys automatically.

**GitHub Pages** (static report): Settings → Pages → Source: *Deploy from a branch* →
`main` / `/ (root)`. The report goes live at `https://<username>.github.io/bidm-bi-app/`.

## Three business recommendations

1. **Protect the UK core, but stop treating it as the whole business.** The UK carries roughly
   86% of revenue, so any fulfilment, pricing or returns problem there is a company-level
   problem. At the same time the next nine markets, led by EIRE, the Netherlands and Germany,
   already deliver six figures each on a small order base. Fund one targeted campaign per
   market with localized shipping thresholds rather than a single UK-first plan.
2. **Treat returns as a margin line, not a service footnote.** Cancellations and returns run at
   about 3.6% of net revenue across the window and concentrate in a handful of markets. Add a
   return-reason field at the point of cancellation, then fix the top two reasons in the worst
   market before the next peak season; each point of return rate recovered is roughly £190K of
   revenue that stays booked.
3. **Schedule staffing, stock drops and email sends to the observed trading rhythm.** Orders
   cluster on weekdays in business hours, with a Thursday peak, and collapse at weekends. Move
   campaign sends and live-chat cover into the Thursday 10:00–15:00 band, and use the weekend
   for batch work instead of paid acquisition that lands when nobody is buying.

## Quality checklist

- No hardcoded local paths: every file is resolved from `Path(__file__).parent`.
- No `.venv/`, `__pycache__/` or `.env` in the repo; `.gitignore` blocks all three.
- The sidebar starts collapsed on small screens, the layout falls back to one column under
  640 px, and the mobile screenshot above is the real 430 px render.
- App verified locally: starts clean and renders five figures, five KPI cards, the movers table
  and the insight block with no exceptions.
- README carries the live links, desktop and mobile screenshots, and the three recommendations
  above.
