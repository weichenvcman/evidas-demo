# -*- coding: utf-8 -*-
"""Build the SQLite demo database from both financial workbooks + weekly prices."""
import os
import sqlite3
from datetime import datetime

import openpyxl

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
XLSX_10Y = os.path.join(DATA, "Vistry_FTSE100_2016-2025_10Y_weekly.xlsx")
XLSX_RAW = os.path.join(DATA, "FTSE100_21-25_FiD_STDv7_数据补齐1215.xlsx")
XLSX_PRICES_FTSE100 = os.path.join(DATA, "FTSE100_Weekly Share Prices YHSTD 261218.xlsx")
DB = os.path.join(BASE, "vistry_demo.db")

SCHEMA = """
DROP TABLE IF EXISTS financials;
DROP TABLE IF EXISTS weekly_prices;
DROP TABLE IF EXISTS index_membership;
DROP TABLE IF EXISTS companies;
DROP TABLE IF EXISTS data_sources;

CREATE TABLE companies (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    ticker TEXT,
    exchange TEXT,
    sector TEXT,
    currency TEXT,
    index_group TEXT
);

CREATE TABLE index_membership (
    company_id INTEGER NOT NULL,
    index_name TEXT NOT NULL,
    year INTEGER NOT NULL,
    note TEXT,
    PRIMARY KEY (company_id, index_name, year),
    FOREIGN KEY (company_id) REFERENCES companies(id)
);

CREATE TABLE financials (
    id INTEGER PRIMARY KEY,
    dataset TEXT NOT NULL,
    index_group TEXT NOT NULL,
    company_id INTEGER NOT NULL,
    year INTEGER NOT NULL,
    total_assets REAL,
    total_debt REAL,
    market_value REAL,
    revenue REAL,
    roe REAL,
    roa REAL,
    market_to_book REAL,
    current_ratio REAL,
    firm_age INTEGER,
    firm_size REAL,
    leverage REAL,
    market_growth REAL,
    total_equity REAL,
    total_liabilities REAL,
    current_assets REAL,
    current_liabilities REAL,
    noncurrent_assets REAL,
    noncurrent_liabilities REAL,
    cash REAL,
    ppe REAL,
    operating_profit REAL,
    profit_before_tax REAL,
    ebit REAL,
    ebitda REAL,
    interest_expense REAL,
    reporting_currency TEXT,
    amount_unit TEXT,
    market_value_currency TEXT,
    fy_end_month TEXT,
    net_income REAL,
    source_note TEXT,
    quality_note TEXT,
    UNIQUE (dataset, company_id, year),
    FOREIGN KEY (company_id) REFERENCES companies(id)
);

CREATE TABLE weekly_prices (
    id INTEGER PRIMARY KEY,
    company_id INTEGER NOT NULL,
    week_start TEXT NOT NULL,
    week_end TEXT NOT NULL,
    year INTEGER NOT NULL,
    open REAL,
    high REAL,
    low REAL,
    close REAL,
    volume INTEGER,
    weekly_return REAL,
    turnover_gbp_m REAL,
    partial_week TEXT,
    source TEXT,
    FOREIGN KEY (company_id) REFERENCES companies(id)
);

CREATE TABLE data_sources (
    id INTEGER PRIMARY KEY,
    label TEXT NOT NULL,
    url TEXT NOT NULL,
    note TEXT
);

CREATE INDEX idx_fin_dataset ON financials(dataset, year);
CREATE INDEX idx_week_year ON weekly_prices(year);
CREATE INDEX idx_membership ON index_membership(index_name, year, company_id);
"""

# Final-sheet column positions (A=1 ... AF=32)
FIELD_MAP = {
    "total_assets": 4, "total_debt": 5, "market_value": 6, "revenue": 7,
    "roe": 8, "roa": 9, "market_to_book": 10, "current_ratio": 11,
    "firm_age": 12, "firm_size": 13, "leverage": 14, "market_growth": 15,
    "total_equity": 16, "total_liabilities": 17, "current_assets": 18,
    "current_liabilities": 19, "noncurrent_assets": 20, "noncurrent_liabilities": 21,
    "cash": 22, "ppe": 23, "operating_profit": 24, "profit_before_tax": 25,
    "ebit": 26, "ebitda": 27, "interest_expense": 28, "reporting_currency": 29,
    "amount_unit": 30, "market_value_currency": 31, "fy_end_month": 32,
}


def get(ws, row, col):
    return ws.cell(row=row, column=col).value


def iso_date(v):
    if isinstance(v, datetime):
        return v.date().isoformat()
    if hasattr(v, "isoformat"):
        return v.isoformat()
    return str(v)


def insert_financial(cur, ws, row, company_id, dataset, index_group, net_col=None, note_col=None,
                     quality_note="", default_note=""):
    rec = {k: get(ws, row, col) for k, col in FIELD_MAP.items()}
    year = int(get(ws, row, 3))
    net_income = get(ws, row, net_col) if net_col else None
    source_note = get(ws, row, note_col) if note_col else default_note
    cur.execute(
        """INSERT INTO financials (
            dataset, index_group, company_id, year, total_assets, total_debt, market_value, revenue,
            roe, roa, market_to_book, current_ratio, firm_age, firm_size, leverage,
            market_growth, total_equity, total_liabilities, current_assets,
            current_liabilities, noncurrent_assets, noncurrent_liabilities, cash, ppe,
            operating_profit, profit_before_tax, ebit, ebitda, interest_expense,
            reporting_currency, amount_unit, market_value_currency, fy_end_month,
            net_income, source_note, quality_note
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            dataset, index_group, company_id, year,
            rec["total_assets"], rec["total_debt"], rec["market_value"], rec["revenue"],
            rec["roe"], rec["roa"], rec["market_to_book"], rec["current_ratio"],
            rec["firm_age"], rec["firm_size"], rec["leverage"], rec["market_growth"],
            rec["total_equity"], rec["total_liabilities"], rec["current_assets"],
            rec["current_liabilities"], rec["noncurrent_assets"], rec["noncurrent_liabilities"],
            rec["cash"], rec["ppe"], rec["operating_profit"], rec["profit_before_tax"],
            rec["ebit"], rec["ebitda"], rec["interest_expense"], rec["reporting_currency"],
            rec["amount_unit"], rec["market_value_currency"], rec["fy_end_month"],
            net_income, source_note, quality_note,
        ),
    )


def main():
    for path in (XLSX_10Y, XLSX_RAW):
        if not os.path.exists(path):
            raise SystemExit(f"Workbook not found: {path}")

    wb10 = openpyxl.load_workbook(XLSX_10Y, data_only=True)
    wbraw = openpyxl.load_workbook(XLSX_RAW, data_only=True)

    conn = sqlite3.connect(DB)
    cur = conn.cursor()
    cur.executescript(SCHEMA)

    cur.execute(
        "INSERT INTO companies (id, name, ticker, exchange, sector, currency, index_group) VALUES (?,?,?,?,?,?,?)",
        (1, "Vistry Group PLC", "VTY.L", "London Stock Exchange", "Homebuilding", "GBP", "FTSE250"),
    )

    # Annual index membership (used by the weekly price module)
    for year in range(2015, 2027):
        if year <= 2021:
            idx, note = "FTSE 250", "FTSE 250 member"
        elif year <= 2024:
            idx, note = "FTSE 100", "Promoted to FTSE 100 in Jun-2022; removed in Dec-2024"
        else:
            idx, note = "FTSE 250", "FTSE 250 member (demoted from FTSE 100 in Dec-2024)"
        cur.execute(
            "INSERT INTO index_membership (company_id, index_name, year, note) VALUES (?,?,?,?)",
            (1, idx, year, note),
        )

    # 10-year corrected panel — treated as the FTSE 250 dataset
    fs = wb10["Final"]
    for r in range(2, 12):
        insert_financial(cur, fs, r, 1, "10y", "FTSE250", net_col=33, note_col=34, quality_note="修正版")

    # FTSE100_21-25_FiD_STDv7_数据补齐1215.xlsx — 100 companies x 5 years, gaps filled
    raw = wbraw["Final"]
    name_to_id = {}
    for r in range(2, raw.max_row + 1):
        name = get(raw, r, 1)
        year = get(raw, r, 3)
        if not name or year is None:
            continue
        name = str(name).strip()
        if name not in name_to_id:
            cur.execute(
                "INSERT INTO companies (name, ticker, exchange, sector, currency, index_group) VALUES (?,?,?,?,?,?)",
                (name, None, "London Stock Exchange", get(raw, r, 2), "GBP", "FTSE100"),
            )
            name_to_id[name] = cur.lastrowid
        insert_financial(
            cur, raw, r, name_to_id[name], "ftse100_21_25", "FTSE100",
            net_col=None, note_col=None,
            quality_note="FTSE100 v7 数据补齐1215（已核验）",
            default_note="FTSE100_21-25_FiD_STDv7_数据补齐1215.xlsx · Final 表；已补齐空值并核验。",
        )

    # Weekly prices: 10Y workbook, Weekly Prices!A2:L624
    wp = wb10["Weekly Prices"]
    n_week = 0
    for r in range(2, wp.max_row + 1):
        ws_date = get(wp, r, 1)
        if ws_date is None or not isinstance(ws_date, datetime):
            continue
        vals = [get(wp, r, c) for c in range(1, 13)]
        cur.execute(
            """INSERT INTO weekly_prices (
                company_id, week_start, week_end, year, open, high, low, close, volume,
                weekly_return, turnover_gbp_m, partial_week, source
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                1, iso_date(vals[0]), iso_date(vals[1]), int(vals[2]), vals[3], vals[4],
                vals[5], vals[6], vals[7], vals[8], vals[9], vals[10] or "",
                "Sheet2 · " + (vals[11] or "CNBC VTY-GB weekly adjusted"),
            ),
        )
        n_week += 1

    # FTSE100 100-company weekly prices: YHSTD 261218 (Open/Close only)
    wb2 = openpyxl.load_workbook(XLSX_PRICES_FTSE100, read_only=True, data_only=True)
    ws2 = wb2[wb2.sheetnames[0]]
    seen_week_companies = set()
    for r in range(2, ws2.max_row + 1):
        company_name = get(ws2, r, 1)
        if not company_name:
            continue
        company_name = str(company_name).strip()
        cid = name_to_id.get(company_name)
        if not cid:
            continue
        ws_date = get(ws2, r, 3)
        if not isinstance(ws_date, datetime):
            continue
        if cid not in seen_week_companies:
            seen_week_companies.add(cid)
            ticker = get(ws2, r, 2)
            if ticker:
                cur.execute("UPDATE companies SET ticker=COALESCE(ticker, ?) WHERE id=?", (ticker, cid))
            for year in range(2015, 2027):
                cur.execute(
                    "INSERT OR REPLACE INTO index_membership (company_id, index_name, year, note) "
                    "VALUES (?,?,?,?)",
                    (cid, "FTSE 100", year, "FTSE 100 member (YHSTD weekly sample)"),
                )
        cur.execute(
            """INSERT INTO weekly_prices (
                company_id, week_start, week_end, year, open, high, low, close, volume,
                weekly_return, turnover_gbp_m, partial_week, source
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                cid, iso_date(ws_date), iso_date(get(ws2, r, 4)), int(get(ws2, r, 5)),
                get(ws2, r, 7), None, None, get(ws2, r, 8), None, None, None, "",
                "FTSE100_Weekly Share Prices YHSTD 261218 · 雅虎财经",
            ),
        )
        n_week += 1

    sources = [
        ("Vistry annual reports & results", "https://www.vistry.co.uk/investors/results-reports-presentations",
         "FY2016-FY2025 financial statements and results releases"),
        ("CNBC weekly chart API", "https://ts-api.cnbc.com/harmony/app/charts/5Y.json?symbol=VTY-GB",
         "Weekly adjusted OHLCV for VTY-GB, 2015-2026"),
        ("雅虎财经", "https://finance.yahoo.com/",
         "FTSE100 100 companies weekly Open/Close, 2015-2026"),
        ("StockAnalysis", "https://stockanalysis.com/quote/lon/VTY/financials/",
         "Net income, market cap, total debt, ratios"),
        ("Traderfox 10-year summary", "https://markets.traderfox.com/aktien/4858445-bovis-homes-group-plc/fundamental",
         "10-year revenue / EBIT / net profit summary"),
        ("Companies House", "https://find-and-update.company-information.service.gov.uk/company/00306718",
         "Incorporated 1935; group history from 1885"),
        ("Vistry history", "https://www.vistry.co.uk/about-us/history",
         "1885 founding date and corporate history"),
    ]
    cur.executemany(
        "INSERT INTO data_sources (label, url, note) VALUES (?,?,?)", sources
    )

    conn.commit()

    for table in ("companies", "financials", "weekly_prices", "index_membership", "data_sources"):
        n = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        print(f"{table}: {n}")
    for grp in ("FTSE250", "FTSE100"):
        n = conn.execute("SELECT COUNT(*) FROM financials WHERE index_group=?", (grp,)).fetchone()[0]
        print(f"financials[{grp}]: {n}")

    conn.close()
    print(f"database: {DB}")
    print(f"weekly rows imported: {n_week}")


if __name__ == "__main__":
    main()
