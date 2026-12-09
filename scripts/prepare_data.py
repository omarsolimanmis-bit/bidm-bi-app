"""
Build the clean BI dataset from the UCI "Online Retail II" raw workbook.

Source
------
UCI Machine Learning Repository, dataset 502 "Online Retail II"
https://archive.ics.uci.edu/dataset/502/online+retail+ii
Raw file: https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip

The raw workbook is ~45 MB and holds 1,067,371 invoice lines for a UK online
giftware retailer (01 Dec 2009 - 09 Dec 2011). It is NOT committed to the repo.
This script turns it into `data/retail_sales.csv`, the clean, analysis
ready table the dashboard loads.

Cleaning rules (each one is also listed in the README):
  1. Drop lines with a non-positive price (free items, bad debt adjustments).
  2. Drop lines with zero quantity.
  3. Drop lines with no item description.
  4. Drop non-product stock codes (postage, discounts, bank charges, samples,
     Amazon fees, manual adjustments) - they are not merchandise sales.
  5. Cancellations (invoice starting with "C") are kept and flagged with
     `is_return = 1`, with their negative quantity and revenue intact.
  6. `segment` is a customer-level label: "Guest" (no customer id),
     "One-time" (1 invoice in the window) or "Repeat" (2+ invoices).
  7. `region` groups the 40+ ship-to countries into United Kingdom, Europe
     and Rest of World.
  8. `product_family` is derived from the item description with the documented
     keyword map below, because UCI publishes no category field.

Run:  python scripts/prepare_data.py --raw /path/to/online_retail_II.xlsx
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "retail_sales.csv"

RAW_URL = "https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip"

# Non-merchandise stock codes: postage, carriage, discounts, fees, samples.
NON_PRODUCT_CODES = {
    "POST", "D", "M", "C2", "DOT", "CRUK", "PADS", "BANK CHARGES",
    "B", "S", "AMAZONFEE", "gift_0001_20", "gift_0001_40",
    "gift_0001_50", "gift_0001_30", "gift_0001_10", "ADJUST",
    "ADJUST2", "SP1002", "TEST001", "TEST002",
}

# Keyword map: first match wins, so the specific families are listed first.
FAMILY_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("Christmas & Seasonal", ("CHRISTMAS", "XMAS", "ADVENT", "SANTA", "REINDEER",
                              "SNOWMAN", "NOEL", "MISTLETOE", "HOLLY")),
    ("Bags & Luggage", ("BAG", "LUNCH BAG", "BACKPACK", "SUITCASE", "TROLLEY",
                        "PURSE", "WASHBAG", "TOTE", "SHOULDER")),
    ("Kitchen & Dining", ("MUG", "TEACUP", "CUP", "PLATE", "BOWL", "JUG", "TEAPOT",
                          "CUTLERY", "CAKE", "BAKING", "JAR", "BOTTLE", "CORKSCREW",
                          "KITCHEN", "COOKIE", "EGG", "TEA ", "COFFEE", "MILK",
                          "CHOPSTICK", "APRON", "OVEN", "PANTRY", "STORAGE JAR",
                          "SPOON", "FORKS", "KNIFE", "MASHER", "WHISK", "GRATER")),
    ("Lighting & Candles", ("CANDLE", "T-LIGHT", "TEALIGHT", "LANTERN", "LAMP",
                            "LIGHT", "HOLDER", "NIGHTLIGHT", "BULB")),
    ("Textiles & Soft Furnishings", ("CUSHION", "COVER", "THROW", "BLANKET", "TOWEL",
                                     "TEA TOWEL", "APRON FABRIC", "QUILT", "DUVET",
                                     "PILLOW", "RUG", "MAT", "FABRIC", "BUNTING")),
    ("Garden & Outdoor", ("GARDEN", "PLANT", "FLOWER", "SEED", "WATERING", "BIRD",
                          "HANGING BASKET", "PICNIC", "PARASOL", "WIND CHIME",
                          "GREENHOUSE", "PLANTER")),
    ("Toys & Games", ("TOY", "GAME", "PUZZLE", "DOLL", "TEDDY", "PLAYHOUSE",
                      "SKIPPING", "BALL", "KITE", "BALLOON", "CHILDRENS", "CHILDREN",
                      "BABY", "ROUNDERS", "DOMINO", "SOLDIER", "SOLDIERS")),
    ("Stationery & Party", ("CARD", "NOTEBOOK", "PEN ", "PENCIL", "PAPER", "ENVELOPE",
                            "WRAP", "STICKER", "JOURNAL", "DIARY", "PARTY", "RIBBON",
                            "GIFT TAG", "CHALKBOARD", "BOOKMARK")),
    ("Jewellery & Accessories", ("NECKLACE", "BRACELET", "EARRING", "RING", "BROOCH",
                                 "HAIR", "SCARF", "GLOVE", "HAT ", "UMBRELLA",
                                 "KEYRING", "KEY RING", "MIRROR COMPACT", "WATCH",
                                 "SUNGLASS", "WALLET", "JEWEL")),
    ("Home Decor & Furniture", ("DECORATION", "ORNAMENT", "FRAME", "MIRROR", "CLOCK",
                                "SIGN", "HOOK", "SHELF", "STOOL", "CHAIR", "TABLE",
                                "DRAWER", "BOX", "TIN ", "DOORSTOP", "HANGER",
                                "WALL ART", "PHOTO", "VASE", "STATUE", "FIGURINE")),
]

EUROPE = {
    "EIRE", "Germany", "France", "Netherlands", "Spain", "Switzerland", "Portugal",
    "Belgium", "Italy", "Austria", "Sweden", "Denmark", "Norway", "Finland",
    "Poland", "Greece", "Iceland", "Cyprus", "Malta", "Lithuania", "Czech Republic",
    "European Community", "Channel Islands", "Isle of Man", "Luxembourg", "Hungary",
    "Slovenia", "Slovakia", "Estonia", "Latvia", "Romania", "Bulgaria", "Croatia",
}


def read_raw(raw_path: Path) -> pd.DataFrame:
    sheets = pd.read_excel(raw_path, sheet_name=None)
    frames = []
    for name, frame in sheets.items():
        frame = frame.copy()
        frame["source_sheet"] = name
        frames.append(frame)
    df = pd.concat(frames, ignore_index=True)
    df.columns = [str(c).strip().lower().replace(" ", "_") for c in df.columns]
    df = df.rename(columns={
        "stockcode": "stock_code",
        "invoicedate": "invoice_datetime",
        "customer_id": "customer_id",
    })
    return df


def assign_family(description: str) -> str:
    text = f" {description} "
    for family, keywords in FAMILY_RULES:
        for keyword in keywords:
            if keyword in text:
                return family
    return "Other / Gifts"


def clean(df: pd.DataFrame) -> pd.DataFrame:
    df = df.dropna(subset=["description"]).copy()
    df["description"] = df["description"].astype(str).str.strip().str.upper()
    df["stock_code"] = df["stock_code"].astype(str).str.strip()
    df["invoice"] = df["invoice"].astype(str).str.strip()

    df = df[~df["stock_code"].isin(NON_PRODUCT_CODES)]
    df = df[df["price"] > 0]
    df = df[df["quantity"] != 0]
    df = df[df["description"] != ""]

    df["is_return"] = df["invoice"].str.startswith("C").astype(int)
    df["invoice_id"] = df["invoice"].str.lstrip("C").astype(int)
    df["invoice_datetime"] = pd.to_datetime(df["invoice_datetime"])
    df["revenue"] = (df["quantity"] * df["price"]).round(2)

    df["product_family"] = df["description"].map(assign_family)
    df["region"] = df["country"].map(
        lambda c: "United Kingdom" if c == "United Kingdom"
        else ("Europe" if c in EUROPE else "Rest of World")
    )

    # Customer-level segment (Guest / One-time / Repeat).
    invoices_per_customer = (
        df.loc[df["customer_id"].notna()]
        .groupby("customer_id")["invoice_id"]
        .nunique()
    )
    repeat_customers = set(invoices_per_customer[invoices_per_customer > 1].index)
    df["segment"] = "Guest"
    known = df["customer_id"].notna()
    df.loc[known, "segment"] = "One-time"
    df.loc[df["customer_id"].isin(repeat_customers), "segment"] = "Repeat"

    df["customer_id"] = df["customer_id"].astype("Int64")

    cols = [
        "invoice_id", "invoice_datetime", "stock_code", "description",
        "product_family", "region", "country", "segment", "customer_id",
        "quantity", "price", "revenue", "is_return",
    ]
    df = df[cols].sort_values("invoice_datetime").reset_index(drop=True)
    return df


def aggregate(df: pd.DataFrame) -> pd.DataFrame:
    """Collapse invoice lines to one row per invoice x product family.

    A full line-level table is ~1.06M rows / 142 MB, far too heavy for a GitHub
    repo or Streamlit Cloud. This fact table keeps every dimension the
    dashboard filters on (date, customer, country, segment, family) and every
    measure it reports, while staying small enough to clone in seconds.
    Revenue, units and line counts stay additive; orders and customers are
    counted with nunique() on the stored keys, so they are exact rather than
    summed.
    """
    keys = [
        "invoice_id", "invoice_datetime", "customer_id", "segment",
        "region", "country", "product_family", "is_return",
    ]
    fact = (
        df.groupby(keys, dropna=False)
        .agg(
            units=("quantity", "sum"),
            revenue=("revenue", "sum"),
            lines=("quantity", "size"),
        )
        .reset_index()
    )
    fact["revenue"] = fact["revenue"].round(2)
    return fact.sort_values("invoice_datetime").reset_index(drop=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, help="Path to online_retail_II.xlsx")
    parser.add_argument("--download", action="store_true",
                        help="Download the raw workbook from UCI first")
    args = parser.parse_args()

    raw_path = args.raw
    if args.download or raw_path is None:
        import io
        import urllib.request
        import zipfile

        print(f"Downloading {RAW_URL} ...")
        blob = urllib.request.urlopen(RAW_URL).read()
        with zipfile.ZipFile(io.BytesIO(blob)) as zf:
            name = zf.namelist()[0]
            tmp = ROOT / "data" / "_raw_online_retail_II.xlsx"
            tmp.parent.mkdir(parents=True, exist_ok=True)
            with open(tmp, "wb") as fh:
                fh.write(zf.read(name))
        raw_path = tmp

    print(f"Reading {raw_path} ...")
    raw = read_raw(Path(raw_path))
    print(f"Raw rows: {len(raw):,}")

    clean_df = clean(raw)
    clean_df = aggregate(clean_df)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    clean_df.to_csv(OUT, index=False, float_format="%.2f")

    size_mb = OUT.stat().st_size / 1e6
    print(f"Clean rows: {len(clean_df):,}")
    print(f"Window: {clean_df.invoice_datetime.min()} -> {clean_df.invoice_datetime.max()}")
    print(f"Revenue: GBP {clean_df.revenue.sum():,.0f}")
    print(f"Wrote {OUT} ({size_mb:.1f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
