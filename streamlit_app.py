# -*- coding: utf-8 -*-
"""Evidas — Streamlit version of the SQLite data demo.

Run locally:
    streamlit run streamlit_app.py

Deploy on Streamlit Community Cloud with:
    streamlit_app.py + requirements.txt + evidas_demo.db + static/evidas-logo.png
"""
from pathlib import Path
import base64
import re
import sqlite3
from datetime import datetime, timezone

import pandas as pd
import streamlit as st

BASE = Path(__file__).resolve().parent


def _valid_db(path):
    """A DB is usable only if it contains the financials table."""
    if not path.exists():
        return False
    try:
        conn = sqlite3.connect(path)
        ok = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='financials'"
        ).fetchone() is not None
        conn.close()
        return ok
    except Exception:
        return False


DB = next(
    (
        p
        for p in (
            BASE / "vistry_demo.db",
            BASE / "evidas_demo.db",
            Path.cwd() / "vistry_demo.db",
            Path.cwd() / "evidas_demo.db",
        )
        if _valid_db(p)
    ),
    BASE / "vistry_demo.db",
)
LOGO = next(
    (
        p
        for p in (
            BASE / "static" / "evidas-logo.png",
            BASE / "evidas-logo.png",
            Path.cwd() / "static" / "evidas-logo.png",
            Path.cwd() / "evidas-logo.png",
        )
        if p.exists()
    ),
    BASE / "static" / "evidas-logo.png",
)
CONTACT_EMAIL = "evidas@vcmanconsulting.com"

# Metric catalogue (keys are SQLite column names).
FIN_METRICS = [
    {"key": "revenue", "label": "营业收入", "unit": "£m", "format": "money1"},
    {"key": "operating_profit", "label": "营业利润", "unit": "£m", "format": "money1"},
    {"key": "profit_before_tax", "label": "税前利润", "unit": "£m", "format": "money1"},
    {"key": "net_income", "label": "净利润", "unit": "£m", "format": "money1"},
    {"key": "ebitda", "label": "EBITDA", "unit": "£m", "format": "money1"},
    {"key": "interest_expense", "label": "利息费用", "unit": "£m", "format": "money1"},
    {"key": "total_assets", "label": "总资产", "unit": "£m", "format": "money1"},
    {"key": "total_equity", "label": "净资产", "unit": "£m", "format": "money1"},
    {"key": "total_liabilities", "label": "总负债", "unit": "£m", "format": "money1"},
    {"key": "current_assets", "label": "流动资产", "unit": "£m", "format": "money1"},
    {"key": "current_liabilities", "label": "流动负债", "unit": "£m", "format": "money1"},
    {"key": "cash", "label": "现金", "unit": "£m", "format": "money1"},
    {"key": "ppe", "label": "PP&E", "unit": "£m", "format": "money1"},
    {"key": "total_debt", "label": "总债务", "unit": "£m", "format": "money1"},
    {"key": "market_value", "label": "市值", "unit": "£m", "format": "money1"},
    {"key": "roe", "label": "ROE", "unit": "%", "format": "pct"},
    {"key": "roa", "label": "ROA", "unit": "%", "format": "pct"},
    {"key": "market_to_book", "label": "市净率", "unit": "x", "format": "x"},
    {"key": "current_ratio", "label": "流动比率", "unit": "x", "format": "x"},
    {"key": "leverage", "label": "杠杆率", "unit": "%", "format": "pct100"},
    {"key": "firm_size", "label": "公司规模 ln(资产)", "unit": "", "format": "num5"},
    {"key": "firm_age", "label": "公司年龄", "unit": "年", "format": "age"},
]

WEEKLY_METRICS = [
    {"key": "close", "label": "收盘价", "unit": "GBX", "format": "price"},
    {"key": "open", "label": "开盘价", "unit": "GBX", "format": "price"},
    {"key": "high", "label": "最高价", "unit": "GBX", "format": "price"},
    {"key": "low", "label": "最低价", "unit": "GBX", "format": "price"},
    {"key": "volume", "label": "成交量", "unit": "股", "format": "int"},
    {"key": "weekly_return", "label": "周收益率", "unit": "%", "format": "pct100"},
    {"key": "turnover_gbp_m", "label": "成交额", "unit": "£m", "format": "money2"},
]

FIN_DEFAULT = [
    "revenue", "operating_profit", "profit_before_tax", "net_income",
    "total_assets", "total_equity", "roe", "roa",
]
WEEKLY_DEFAULT = ["close", "volume", "weekly_return"]

PAGES = ["财务数据", "股价行情", "个人中心", "联系我们"]
PAGE_QUERY = {
    "financials": "财务数据",
    "prices": "股价行情",
    "account": "个人中心",
    "contact": "联系我们",
}


st.set_page_config(
    page_title="Evidas",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
    :root {
      --navy: #16324f;
      --navy-2: #1f4e78;
      --teal: #2a9d8f;
      --ink: #1d2939;
      --muted: #667085;
      --line: #e4e7ec;
    }
    html, body, [class*="css"] {
      font-family: "Segoe UI", "Microsoft YaHei", -apple-system, BlinkMacSystemFont, sans-serif;
    }
    .stApp { background: #f6f8fb !important; color: #1d2939; }
    header[data-testid="stHeader"] { display: none; }
    [data-testid="stSidebar"] { display: none !important; }
    .block-container {
      max-width: 1800px;
      padding-top: 0.7rem;
      padding-bottom: 2rem;
    }
    [data-testid="stSidebar"] .block-container {
      padding-top: 1.2rem;
    }
    .ev-topbar {
      display: flex; align-items: center; justify-content: space-between;
      gap: 16px; padding: 14px 22px; margin-bottom: 10px;
      border-radius: 0 0 14px 14px;
      background: linear-gradient(100deg, #f7fcfb 0%, #e8f8f4 15%, #b7e2dd 35%, #5aa7aa 60%, #2a6a83 82%, #16324f 100%);
      box-shadow: 0 8px 24px rgba(16, 24, 40, 0.16);
    }
    .ev-brand img { height: 38px; width: auto; display: block; }
    .ev-actions { display: flex; align-items: center; gap: 12px; }
    .ev-btn {
      display: inline-block; padding: 8px 14px; border-radius: 999px;
      background: rgba(15, 42, 63, 0.78); color: #fff !important;
      text-decoration: none !important; font-size: 12.5px; font-weight: 700;
      border: 1px solid rgba(255,255,255,0.18);
    }
    .ev-account {
      display: inline-flex; align-items: center; gap: 8px;
      color: #fff !important; text-decoration: none !important;
      font-size: 13px; font-weight: 700;
    }
    .ev-avatar {
      width: 32px; height: 32px; border-radius: 50%;
      display: inline-grid; place-items: center;
      background: linear-gradient(145deg, #f8d8b8, #d9a06b);
      color: #5b3a1e; font-size: 13px; font-weight: 800;
      box-shadow: 0 2px 8px rgba(0,0,0,0.18);
    }
    .ev-breadcrumb {
      margin: 0 0 14px 3px; color: #667085; font-size: 12px;
    }
    .ev-breadcrumb span { color: #98a2b3; margin: 0 6px; }
    .ev-breadcrumb strong { color: #344054; }
    .side-title { font-size: 18px; font-weight: 800; color: var(--navy); }
    .side-sub { margin: 4px 0 14px; color: var(--muted); font-size: 11.5px; }
    .side-group {
      color: var(--navy); font-size: 14px; font-weight: 700;
      padding: 8px 4px 4px;
    }
    .side-current {
      margin: 16px 0 4px; padding: 10px 12px;
      background: #f6f9f8; border: 1px solid #eef2f1; border-radius: 8px;
      color: #667085; font-size: 11.5px;
    }
    [data-testid="stSidebar"] div[role="radiogroup"] label {
      padding: 8px 10px; border-radius: 8px; margin: 1px 0;
      border-left: 3px solid transparent;
    }
    [data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) {
      background: #eef8f6; border-left-color: var(--teal);
    }
    [data-testid="stSidebar"] div[role="radiogroup"] label p {
      font-size: 13px; color: var(--ink);
    }
    .result-title { font-size: 18px; font-weight: 800; color: var(--navy); margin-bottom: 4px; }
    .result-summary { color: var(--muted); font-size: 12.5px; line-height: 1.6; margin-bottom: 10px; }
    .panel-hint { color: var(--muted); font-size: 11.5px; line-height: 1.6; }
    .ev-footer {
      margin-top: 24px; padding-top: 12px; border-top: 1px solid var(--line);
      color: var(--muted); font-size: 11.5px; line-height: 1.8;
    }
    .ev-footer a { color: #0b6e66; font-weight: 700; text-decoration: none; }
    .account-card {
      display: flex; align-items: center; gap: 16px;
      padding: 20px; background: #fff; border: 1px solid var(--line);
      border-radius: 14px;
    }
    .account-avatar {
      width: 58px; height: 58px; border-radius: 50%;
      display: grid; place-items: center; flex: 0 0 auto;
      background: linear-gradient(145deg, #f8d8b8, #d9a06b);
      color: #5b3a1e; font-size: 22px; font-weight: 800;
    }
    .account-card h3 { margin: 0; font-size: 24px; color: var(--navy); }
    .account-card p { margin: 5px 0 0; color: var(--muted); font-size: 13px; }
    .domain-nav {
      position: sticky; top: 16px;
      background: #fff; border: 1px solid rgba(228, 231, 236, 0.9);
      border-radius: 14px; box-shadow: 0 6px 22px rgba(16, 24, 40, 0.06);
      overflow: hidden; margin-bottom: 18px;
    }
    .domain-head { padding: 18px 20px 12px; border-bottom: 1px solid var(--line); }
    .domain-head h2 { margin: 0; font-size: 18px; color: var(--navy); }
    .domain-head p { margin: 4px 0 0; font-size: 11.5px; color: var(--muted); }
    .domain-nav details { border: 0; }
    .domain-nav summary {
      list-style: none; cursor: pointer;
      display: flex; align-items: center; justify-content: space-between;
      padding: 10px 20px; color: var(--navy);
      font-size: 14px; font-weight: 700;
    }
    .domain-nav summary::-webkit-details-marker { display: none; }
    .nav-chev { color: #667085; font-size: 16px; line-height: 1; transform: rotate(-90deg); }
    .domain-nav details[open] .nav-chev { transform: rotate(0deg); }
    .nav-items { list-style: none; margin: 0; padding: 0 0 6px; }
    .nav-item {
      display: block; position: relative;
      color: #475467; text-decoration: none;
      padding: 9px 10px 9px 28px; font-size: 13px;
      border-left: 3px solid transparent;
    }
    .nav-item::before {
      content: ""; position: absolute; left: 14px; top: 50%;
      width: 4px; height: 4px; border-radius: 50%;
      background: #cbd5e1; transform: translateY(-50%);
    }
    .nav-item:hover { background: #f6faf9; color: var(--navy); }
    .nav-item.active {
      background: #eef8f6; border-left-color: var(--teal);
      color: var(--navy); font-weight: 700;
    }
    .nav-item.active::before { background: var(--teal); }
    .nav-item.placeholder { color: #98a2b3; cursor: default; }
    .nav-item.placeholder:hover { background: transparent; color: #98a2b3; }
    .nav-subitems { list-style: none; margin: 0 0 4px; padding: 0; }
    .nav-subitem {
      display: block; margin-left: 28px; padding: 6px 8px;
      color: #667085; text-decoration: none; font-size: 12px;
      border-radius: 6px;
    }
    .nav-subitem:hover { color: var(--navy); background: #f6faf9; }
    .nav-subitem.active { color: var(--teal); background: #f2fbf9; font-weight: 700; }
    .domain-current {
      margin: 8px 16px 0; padding: 10px 12px;
      background: #f6f9f8; border: 1px solid #eef2f1; border-radius: 8px;
      color: #667085; font-size: 11.5px;
    }
    .domain-account {
      display: flex; align-items: center; gap: 8px;
      padding: 14px 20px 16px; margin-top: 8px;
      border-top: 1px solid var(--line);
      color: #344054; text-decoration: none; font-size: 13px; font-weight: 600;
    }
    .domain-account:hover, .domain-account.active { color: var(--teal); }
    .domain-account svg { width: 17px; height: 17px; fill: currentColor; }

    @media (max-width: 900px) {
      .block-container { padding-left: 1rem; padding-right: 1rem; }
      div[data-testid="stHorizontalBlock"] { flex-wrap: wrap; }
      div[data-testid="stColumn"] { min-width: 100%; }
      .ev-topbar { padding: 12px 14px; flex-wrap: wrap; }
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def render_topbar():
    image = ""
    if LOGO.exists():
        encoded = base64.b64encode(LOGO.read_bytes()).decode("ascii")
        image = f'<img src="data:image/png;base64,{encoded}" alt="Evidas">'
    st.markdown(
        f"""
        <div class="ev-topbar">
          <div class="ev-brand">{image}</div>
          <div class="ev-actions">
            <a class="ev-btn" href="?page=contact">联系我们</a>
            <a class="ev-account" href="?page=account"><span class="ev-avatar">赵</span><span>赵三</span></a>
          </div>
        </div>
        <div class="ev-breadcrumb">数据库<span>/</span>商科<span>/</span><strong>市场数据</strong></div>
        """,
        unsafe_allow_html=True,
    )


def render_footer():
    st.markdown(
        f"""
        <div class="ev-footer">
          数据来源：Vistry / Bovis Homes 年报与业绩公告 · CNBC 周线接口 · StockAnalysis · Companies House<br>
          更多需求：<a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_nav(active_page):
    market_active = "active" if active_page in ("财务数据", "股价行情") else ""
    fin_active = "active" if active_page == "财务数据" else ""
    price_active = "active" if active_page == "股价行情" else ""
    account_active = "active" if active_page == "个人中心" else ""
    st.markdown(
        f"""
        <div class="domain-nav">
          <div class="domain-head">
            <h2>领域导航</h2>
            <p>领域 / 子领域</p>
          </div>

          <details open>
            <summary><span>商科</span><span class="nav-chev">⌄</span></summary>
            <ul class="nav-items">
              <li><span class="nav-item placeholder">宏观数据</span></li>
              <li>
                <a class="nav-item {market_active}" href="?page=financials">市场数据</a>
                <ul class="nav-subitems">
                  <li><a class="nav-subitem {fin_active}" href="?page=financials">财务数据</a></li>
                  <li><a class="nav-subitem {price_active}" href="?page=prices">股价行情</a></li>
                </ul>
              </li>
            </ul>
          </details>

          <details open>
            <summary><span>营销数据</span><span class="nav-chev">⌄</span></summary>
            <ul class="nav-items">
              <li><span class="nav-item placeholder">百度指数</span></li>
              <li><span class="nav-item placeholder">微信指数</span></li>
              <li><span class="nav-item placeholder">抖音指数</span></li>
            </ul>
          </details>

          <details>
            <summary><span>生命科学/医学</span><span class="nav-chev">⌄</span></summary>
            <ul class="nav-items">
              <li><span class="nav-item placeholder">暂未接入</span></li>
            </ul>
          </details>

          <details>
            <summary><span>工程学/物理学</span><span class="nav-chev">⌄</span></summary>
            <ul class="nav-items">
              <li><span class="nav-item placeholder">暂未接入</span></li>
            </ul>
          </details>

          <details>
            <summary><span>其他</span><span class="nav-chev">⌄</span></summary>
            <ul class="nav-items">
              <li><span class="nav-item placeholder">暂未接入</span></li>
            </ul>
          </details>

          <div class="domain-current">当前：商科 / 市场数据</div>
          <a class="domain-account {account_active}" href="?page=account">
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8Zm0 2c-4.4 0-8 2.2-8 5v1h16v-1c0-2.8-3.6-5-8-5Z"/></svg>
            个人中心
          </a>
        </div>
        """,
        unsafe_allow_html=True,
    )


@st.cache_data(ttl=300)
def load_financials():
    conn = sqlite3.connect(DB)
    try:
        return pd.read_sql_query(
            """
            SELECT f.*, c.name AS company_name
            FROM financials f
            JOIN companies c ON c.id = f.company_id
            ORDER BY c.name, f.year
            """,
            conn,
        )
    finally:
        conn.close()


@st.cache_data(ttl=300)
def load_weekly():
    conn = sqlite3.connect(DB)
    try:
        return pd.read_sql_query(
            """
            SELECT w.*, c.name AS company_name
            FROM weekly_prices w
            JOIN companies c ON c.id = w.company_id
            ORDER BY w.week_start
            """,
            conn,
        )
    finally:
        conn.close()


@st.cache_data(ttl=300)
def load_membership():
    conn = sqlite3.connect(DB)
    try:
        return pd.read_sql_query(
            "SELECT company_id, index_name, year FROM index_membership",
            conn,
        )
    finally:
        conn.close()


def ensure_contact_table():
    conn = sqlite3.connect(DB)
    try:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS contact_requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                name TEXT,
                email TEXT,
                message TEXT NOT NULL,
                source_page TEXT,
                user_agent TEXT,
                status TEXT DEFAULT 'new'
            )"""
        )
        conn.commit()
    finally:
        conn.close()


def fmt_value(value, fmt):
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return "n/a"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    if pd.isna(number):
        return "n/a"
    if fmt == "money1":
        return f"{number:,.1f}"
    if fmt == "money2":
        return f"{number:,.2f}"
    if fmt == "price":
        return f"{number:,.2f}"
    if fmt == "int":
        return f"{number:,.0f}"
    if fmt == "pct":
        return f"{number:.2f}%"
    if fmt == "pct100":
        return f"{number * 100:.2f}%"
    if fmt == "x":
        return f"{number:.2f}x"
    if fmt == "age":
        return f"{number:.0f} 年"
    if fmt == "num5":
        return f"{number:.5f}"
    return str(value)


def fin_source_label(dataset):
    return "Vistry 10Y" if dataset == "10y" else "FTSE100_21-25"


def page_financials():
    df = load_financials()
    left, right = st.columns([0.9, 2.4], gap="large")

    with left:
        with st.container(border=True):
            st.markdown('<div class="result-title">财务数据</div>', unsafe_allow_html=True)
            st.caption("FTSE 100 / FTSE 250 · 年度面板")

            index_label = st.selectbox(
                "指数", ["FTSE 100", "FTSE 250"], index=1, key="fin_index"
            )
            index_key = index_label.replace(" ", "")
            if index_label == "FTSE 100":
                st.warning("FTSE100 数据集已升级为 v7 数据补齐1215（已核验）；空值已补齐，但源文件无净利润字段，净利润显示 n/a。")
            index_df = df[df["index_group"] == index_key]

            company_options = sorted(index_df["company_name"].dropna().unique())
            companies = st.multiselect(
                "公司（可多选；不选=全部公司）",
                company_options,
                default=[],
                placeholder="全部公司",
                key=f"fin_companies_{index_key}",
            )
            if companies:
                selected_df = index_df[index_df["company_name"].isin(companies)]
            else:
                selected_df = index_df

            years = sorted(int(y) for y in index_df["year"].unique())
            ycol1, ycol2 = st.columns(2)
            year_from = ycol1.selectbox(
                "起始年份", years, index=0, key=f"fin_yf_{index_key}"
            )
            year_to = ycol2.selectbox(
                "结束年份", years, index=len(years) - 1, key=f"fin_yt_{index_key}"
            )
            if year_from > year_to:
                year_from, year_to = year_to, year_from

            label_to_metric = {m["label"]: m for m in FIN_METRICS}
            default_labels = [
                label_to_metric[k]["label"] for k in FIN_DEFAULT if k in label_to_metric
            ]
            selected_labels = st.multiselect(
                "财务指标",
                list(label_to_metric.keys()),
                default=default_labels,
                key="fin_metrics",
            )
            metrics = [label_to_metric[label] for label in selected_labels]

            st.markdown(
                '<p class="panel-hint">FTSE 250 = Vistry 10 年面板；FTSE 100 = v7 数据补齐1215（100 家公司 / 500 行，已核验）。公司不选即全部公司，可多选。</p>',
                unsafe_allow_html=True,
            )

    sub = selected_df[
        (selected_df["year"] >= year_from) & (selected_df["year"] <= year_to)
    ].sort_values(["company_name", "year"])

    with right:
        with st.container(border=True):
            st.markdown('<div class="result-title">财务数据</div>', unsafe_allow_html=True)
            if not companies:
                company_text = f"全部公司（{int(sub['company_name'].nunique())} 家）"
            elif len(companies) == 1:
                company_text = companies[0]
            else:
                company_text = f"{len(companies)} 家公司（已选）"
            st.markdown(
                f'<div class="result-summary">{company_text} · {index_label} · {year_from}–{year_to} · 共 {len(sub)} 行 / {len(metrics)} 个指标</div>',
                unsafe_allow_html=True,
            )

            if not metrics:
                st.warning("请至少选择一个财务指标。")
            elif sub.empty:
                st.info("没有匹配的数据，请调整指数、公司、年份或指标。")
            else:
                show_company = len(companies) != 1
                display = pd.DataFrame()
                if show_company:
                    display["公司"] = sub["company_name"].values
                display["年份"] = sub["year"].astype(int).values
                for metric in metrics:
                    label = metric["label"] + (f" ({metric['unit']})" if metric["unit"] else "")
                    display[label] = [fmt_value(v, metric["format"]) for v in sub[metric["key"]]]
                display["来源"] = [fin_source_label(x) for x in sub["dataset"]]

                st.dataframe(display, hide_index=True, height=560)

                csv_df = pd.DataFrame()
                csv_df["Company"] = sub["company_name"].values
                csv_df["Year"] = sub["year"].astype(int).values
                for metric in metrics:
                    csv_df[metric["label"]] = sub[metric["key"]].values
                csv_df["Source"] = [fin_source_label(x) for x in sub["dataset"]]
                st.download_button(
                    "导出 CSV",
                    data=csv_df.to_csv(index=False).encode("utf-8-sig"),
                    file_name=f"evidas_financials_{index_key.lower()}.csv",
                    mime="text/csv",
                    key="fin_download",
                )


def page_prices():
    df = load_weekly()
    membership = load_membership()
    left, right = st.columns([0.9, 2.4], gap="large")

    with left:
        with st.container(border=True):
            st.markdown('<div class="result-title">股价行情</div>', unsafe_allow_html=True)
            st.caption("Sheet2 · Weekly Prices · 周线 OHLCV")

            index_label = st.selectbox(
                "指数", ["全部指数", "FTSE 100", "FTSE 250"], index=0, key="price_index"
            )
            company_options = sorted(df["company_name"].dropna().unique())
            company = st.selectbox("公司", company_options, key="price_company")
            company_df = df[df["company_name"] == company].copy()

            if index_label != "全部指数":
                company_id = int(company_df["company_id"].iloc[0])
                allowed = membership[
                    (membership["company_id"] == company_id)
                    & (membership["index_name"] == index_label)
                ]["year"]
                company_df = company_df[company_df["year"].isin(allowed)]
                if company_df.empty:
                    st.warning(f"{company} 在 {index_label} 下没有可用的周线数据。")

            years = sorted(int(y) for y in company_df["year"].unique())
            if years:
                ycol1, ycol2 = st.columns(2)
                year_from = ycol1.selectbox(
                    "起始年份", years, index=0,
                    key=f"price_yf_{index_label}_{company}",
                )
                year_to = ycol2.selectbox(
                    "结束年份", years, index=len(years) - 1,
                    key=f"price_yt_{index_label}_{company}",
                )
                if year_from > year_to:
                    year_from, year_to = year_to, year_from
            else:
                year_from, year_to = 2015, 2026

            label_to_metric = {m["label"]: m for m in WEEKLY_METRICS}
            default_labels = [
                label_to_metric[k]["label"] for k in WEEKLY_DEFAULT if k in label_to_metric
            ]
            selected_labels = st.multiselect(
                "行情指标",
                list(label_to_metric.keys()),
                default=default_labels,
                key="price_metrics",
            )
            metrics = [label_to_metric[label] for label in selected_labels]
            st.markdown(
                '<p class="panel-hint">按周所在年份的指数成员资格过滤；价格单位 GBX，CNBC adjusted 口径。</p>',
                unsafe_allow_html=True,
            )

    sub = company_df[
        (company_df["year"] >= year_from) & (company_df["year"] <= year_to)
    ].copy()

    with right:
        with st.container(border=True):
            st.markdown('<div class="result-title">股价行情</div>', unsafe_allow_html=True)
            st.markdown(
                f'<div class="result-summary">{company} · {index_label} · {year_from}–{year_to} · 共 {len(sub)} 周 / {len(metrics)} 个指标</div>',
                unsafe_allow_html=True,
            )

            if not metrics:
                st.warning("请至少选择一个行情指标。")
            elif sub.empty:
                st.info("没有匹配的周线数据，请调整指数、公司或年份。")
            else:
                display = pd.DataFrame()
                display["周起始"] = sub["week_start"].astype(str).values
                display["周结束"] = sub["week_end"].astype(str).values
                display["未完成周"] = sub["partial_week"].fillna("").values
                for metric in metrics:
                    label = metric["label"] + (f" ({metric['unit']})" if metric["unit"] else "")
                    display[label] = [fmt_value(v, metric["format"]) for v in sub[metric["key"]]]
                display["来源"] = "CNBC"

                st.dataframe(display, hide_index=True, height=560)

                csv_df = pd.DataFrame()
                csv_df["Week start"] = sub["week_start"].astype(str).values
                csv_df["Week end"] = sub["week_end"].astype(str).values
                csv_df["Partial week"] = sub["partial_week"].fillna("").values
                for metric in metrics:
                    csv_df[metric["label"]] = sub[metric["key"]].values
                csv_df["Source"] = "CNBC"
                st.download_button(
                    "导出 CSV",
                    data=csv_df.to_csv(index=False).encode("utf-8-sig"),
                    file_name="evidas_weekly.csv",
                    mime="text/csv",
                    key="price_download",
                )


def page_contact():
    ensure_contact_table()
    st.markdown("## 联系我们")
    st.write("需要扩展公司范围、补充指标、调整年份或导出指定格式？在下面提交需求。")
    st.markdown(
        f'如有更多需求，可直接发邮件：<a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a>',
        unsafe_allow_html=True,
    )

    with st.form("contact_form"):
        col1, col2 = st.columns(2)
        name = col1.text_input("姓名 / 公司（选填）", max_chars=120)
        email = col2.text_input("邮箱（选填，便于回复）", max_chars=200)
        message = st.text_area("需求描述 *", height=220, max_chars=5000)
        submitted = st.form_submit_button("提交需求", type="primary")

    if submitted:
        message = message.strip()
        email = email.strip()
        if not message:
            st.error("请填写需求描述。")
        elif email and not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
            st.error("邮箱格式不正确，请检查。")
        else:
            conn = sqlite3.connect(DB)
            try:
                conn.execute(
                    "INSERT INTO contact_requests (created_at, name, email, message, source_page, user_agent) "
                    "VALUES (?,?,?,?,?,?)",
                    (
                        datetime.now(timezone.utc).isoformat(),
                        name.strip() or None,
                        email or None,
                        message,
                        "streamlit",
                        "streamlit",
                    ),
                )
                conn.commit()
            finally:
                conn.close()
            st.success("已收到你的需求，我们会尽快通过邮箱联系你。")

    st.caption("Demo 模式：提交会写入当前 SQLite；在 Streamlit Cloud 重新部署或重启后可能重置。")
    st.link_button("直接发邮件", f"mailto:{CONTACT_EMAIL}")


def page_account():
    fin = load_financials()
    weekly = load_weekly()
    st.markdown("## 个人中心")
    st.markdown(
        """
        <div class="account-card">
          <div class="account-avatar">赵</div>
          <div>
            <h3>赵三</h3>
            <p>数据分析师 · Evidas</p>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.write("")
    c1, c2, c3 = st.columns(3)
    c1.metric("FTSE 100 公司", int(fin[fin["index_group"] == "FTSE100"]["company_name"].nunique()))
    c2.metric("FTSE 250 公司", int(fin[fin["index_group"] == "FTSE250"]["company_name"].nunique()))
    c3.metric("周线数据", len(weekly))

    st.markdown("#### 账号信息")
    st.write(
        """
        - 账号邮箱：evidas@vcmanconsulting.com
        - 所属领域：商科 / 市场数据
        - 数据权限：FTSE 100 · FTSE 250 · 周线行情
        - 账号类型：Demo 体验账号
        """
    )
    if st.button("退出登录"):
        st.toast("Demo 模式：暂未接入真实登录，当前账号仍为 赵三")
    st.caption("Demo 模式，账号信息为示例；暂未接入真实登录。")


# Read topbar navigation from the query string (e.g. ?page=contact).
page_query = st.query_params.get("page")
if page_query in PAGE_QUERY:
    st.session_state["nav"] = PAGE_QUERY[page_query]
    st.query_params.clear()
st.session_state.setdefault("nav", "财务数据")

render_topbar()

active_page = st.session_state.get("nav", "财务数据")
nav_col, content_col = st.columns([1.0, 3.9], gap="large")
with nav_col:
    render_nav(active_page)

with content_col:
    if active_page == "财务数据":
        page_financials()
    elif active_page == "股价行情":
        page_prices()
    elif active_page == "个人中心":
        page_account()
    else:
        page_contact()

render_footer()
