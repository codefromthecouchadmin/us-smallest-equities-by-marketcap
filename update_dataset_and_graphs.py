#!/usr/bin/env python3
import csv
import io
import json
import os
import re
import urllib.request
from datetime import datetime, timezone

import matplotlib.pyplot as plt
import yfinance as yf

ROOT = os.path.dirname(os.path.abspath(__file__))
CSV_PATH = os.path.join(ROOT, "us-smallest-market-cap-100.csv")
GRAPH_DIR = os.path.join(ROOT, "graphs")
META_PATH = os.path.join(ROOT, "last_update.json")

NASDAQ_URL = "https://api.nasdaq.com/api/screener/stocks?tableonly=true&limit=10000&download=true"
HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "Accept": "application/json, text/plain, */*",
    "Origin": "https://www.nasdaq.com",
    "Referer": "https://www.nasdaq.com/",
}


def parse_mc(v):
    s = str(v or "").strip()
    if not s or s.lower() in {"n/a", "na", "--"}:
        return None
    s = s.replace("$", "").replace(",", "").upper()
    mult = 1
    if s.endswith("K"):
        mult, s = 1e3, s[:-1]
    elif s.endswith("M"):
        mult, s = 1e6, s[:-1]
    elif s.endswith("B"):
        mult, s = 1e9, s[:-1]
    elif s.endswith("T"):
        mult, s = 1e12, s[:-1]
    try:
        return float(s) * mult
    except Exception:
        return None


def fetch_smallest_100():
    req = urllib.request.Request(NASDAQ_URL, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=45) as r:
        payload = json.loads(r.read().decode())
    rows = payload["data"]["rows"]

    bad_name = re.compile(r"(warrant|unit|right|depositary|preferred|etf|fund|trust|notes?)", re.I)
    bad_symbol = re.compile(r"\.|\^|/|-$")

    out = []
    for row in rows:
        country = (row.get("country") or "").strip()
        if country and country != "United States":
            continue
        sym = (row.get("symbol") or "").strip()
        name = (row.get("name") or "").strip()
        if not sym or bad_symbol.search(sym):
            continue
        if bad_name.search(name):
            continue
        if sym.endswith(("W", "R", "U")) and len(sym) >= 4:
            continue

        mc = parse_mc(row.get("marketCap"))
        if mc is None or mc <= 0:
            continue

        out.append(
            {
                "symbol": sym,
                "name": name,
                "exchange": row.get("exchange"),
                "country": country or "United States",
                "market_cap_raw": row.get("marketCap"),
                "market_cap": mc,
                "last_sale": row.get("lastsale"),
                "net_change": row.get("netchange"),
                "pct_change": row.get("pctchange"),
                "ipoyear": row.get("ipoyear"),
            }
        )

    out.sort(key=lambda x: x["market_cap"])
    return out[:100]


def write_csv(rows):
    with open(CSV_PATH, "w", newline="") as f:
        w = csv.DictWriter(
            f,
            fieldnames=[
                "rank",
                "symbol",
                "name",
                "exchange",
                "country",
                "market_cap_raw",
                "market_cap",
                "last_sale",
                "net_change",
                "pct_change",
                "ipoyear",
            ],
        )
        w.writeheader()
        for i, row in enumerate(rows, 1):
            w.writerow({"rank": i, **row})


def generate_graph(symbol):
    os.makedirs(GRAPH_DIR, exist_ok=True)
    df = yf.download(symbol, period="3mo", interval="1d", progress=False, auto_adjust=False)
    if df is None or df.empty:
        return False

    close = df["Close"].dropna()
    if close.empty:
        return False

    plt.figure(figsize=(8, 4.5))
    plt.plot(close.index, close.values, linewidth=2)
    plt.title(f"{symbol} - 90 Day Trailing Close")
    plt.xlabel("Date")
    plt.ylabel("Price")
    plt.grid(alpha=0.25)
    plt.tight_layout()
    out_path = os.path.join(GRAPH_DIR, f"{symbol}.png")
    plt.savefig(out_path, dpi=130)
    plt.close()
    return True


def read_symbols_from_csv():
    symbols = []
    with open(CSV_PATH, newline="") as f:
        for row in csv.DictReader(f):
            s = (row.get("symbol") or "").strip()
            if s:
                symbols.append(s)
    return symbols


def main():
    rows = fetch_smallest_100()
    write_csv(rows)

    symbols = read_symbols_from_csv()
    ok = 0
    failed = []
    for sym in symbols:
        if generate_graph(sym):
            ok += 1
        else:
            failed.append(sym)

    meta = {
        "updated_at_utc": datetime.now(timezone.utc).isoformat(),
        "symbol_count": len(symbols),
        "graphs_generated": ok,
        "graphs_failed": failed,
    }
    with open(META_PATH, "w") as f:
        json.dump(meta, f, indent=2)

    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
