# -*- coding: utf-8 -*-
"""Replace FTSE 100 weekly prices with the 100-company YHSTD workbook.

The workbook contains weekly Open/Close only. High/Low/Volume and other
fields are stored as NULL; financial statements are NOT touched.
"""
import os
import sqlite3
from datetime import datetime

import openpyxl

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
DB = os.path.join(BASE, "vistry_demo.db")
XLSX = os.path.join(DATA, "FTSE100_Weekly Share Prices YHSTD 261218.xlsx")


def iso_date(value):
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d")
    return str(value)[:10]


def main():
    wb = openpyxl.load_workbook(XLSX, read_only=True, data_only=True)
    ws = wb[wb.sheetnames[0]]
    conn = sqlite3.connect(DB)
    try:
        companies = {
            row[0]: (row[1], row[2])
            for row in conn.execute("SELECT id, name, index_group FROM companies")
        }
        name_to_id = {name: cid for cid, (name, _group) in companies.items()}
        conn.execute(
            "DELETE FROM weekly_prices WHERE company_id IN "
            "(SELECT id FROM companies WHERE index_group='FTSE100')"
        )

        headers = [str(x or "").strip() for x in next(ws.iter_rows(values_only=True))]
        col = {name: i for i, name in enumerate(headers)}
        imported = 0
        seen_companies = set()
        for values in ws.iter_rows(min_row=2, values_only=True):
            company_name = values[col["Company Name"]]
            if not company_name:
                continue
            company_name = str(company_name).strip()
            cid = name_to_id.get(company_name)
            if cid is None:
                raise RuntimeError(f"company not found in DB: {company_name}")
            seen_companies.add(cid)
            ticker = values[col["Ticker"]]
            if ticker:
                conn.execute("UPDATE companies SET ticker=COALESCE(ticker, ?) WHERE id=?", (ticker, cid))
            week_start = values[col["Week_Start (Sun)"]]
            week_end = values[col["Week_End (Fri)"]]
            year = values[col["Year"]]
            if year is None and isinstance(week_start, datetime):
                year = week_start.year
            if not isinstance(week_start, datetime) or not isinstance(week_end, datetime):
                continue
            conn.execute(
                """INSERT INTO weekly_prices (
                    company_id, week_start, week_end, year, open, high, low, close, volume,
                    weekly_return, turnover_gbp_m, partial_week, source
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    cid,
                    iso_date(week_start),
                    iso_date(week_end),
                    int(year),
                    values[col["Open"]],
                    None,
                    None,
                    values[col["Close"]],
                    None,
                    None,
                    None,
                    "",
                    "FTSE100_Weekly Share Prices YHSTD 261218 · 雅虎财经",
                ),
            )
            imported += 1

        for cid in seen_companies:
            for year in range(2015, 2027):
                conn.execute(
                    "INSERT OR REPLACE INTO index_membership (company_id, index_name, year, note) "
                    "VALUES (?,?,?,?)",
                    (cid, "FTSE 100", year, "FTSE 100 member (YHSTD weekly sample)"),
                )
        conn.commit()
        print("FTSE100 companies imported:", len(seen_companies))
        print("weekly rows imported:", imported)
        print("weekly total:", conn.execute("SELECT COUNT(*) FROM weekly_prices").fetchone()[0])
        print("by index:", conn.execute(
            "SELECT c.index_group, COUNT(*) FROM weekly_prices w "
            "JOIN companies c ON c.id=w.company_id GROUP BY c.index_group ORDER BY c.index_group"
        ).fetchall())
        print("financial rows untouched:", conn.execute("SELECT COUNT(*) FROM financials").fetchone()[0])
    finally:
        conn.close()


if __name__ == "__main__":
    main()
