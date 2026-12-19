# -*- coding: utf-8 -*-
"""Evidas — a tiny SQLite-backed demo (standard library only)."""
import csv
import io
import json
import os
import re
import secrets
import shutil
import sqlite3
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

BASE = os.path.dirname(os.path.abspath(__file__))
BUNDLED_DB = os.path.join(BASE, "vistry_demo.db")
DB = os.environ.get("EV_DB_PATH") or BUNDLED_DB
if DB != BUNDLED_DB and not os.path.exists(DB):
    os.makedirs(os.path.dirname(os.path.abspath(DB)), exist_ok=True)
    shutil.copy2(BUNDLED_DB, DB)
TEMPLATES = os.path.join(BASE, "templates")
STATIC = os.path.join(BASE, "static")
HOST = os.environ.get("DEMO_HOST", "0.0.0.0" if os.environ.get("PORT") else "127.0.0.1")
PORT = int(os.environ.get("DEMO_PORT") or os.environ.get("PORT") or "8765")
CONTACT_EMAIL = "evidas@vcmanconsulting.com"
ADMIN_KEY = os.environ.get("EV_ADMIN_KEY", "evidas-admin")
UNLOCK_PRICE = float(os.environ.get("EV_UNLOCK_PRICE", "50"))

# Metric catalogue. The key is the actual SQLite column name.
FIN_METRICS = [
    {"key": "revenue", "label": "营业收入", "group": "利润表", "unit": "£m", "format": "money1"},
    {"key": "operating_profit", "label": "营业利润", "group": "利润表", "unit": "£m", "format": "money1"},
    {"key": "profit_before_tax", "label": "税前利润", "group": "利润表", "unit": "£m", "format": "money1"},
    {"key": "net_income", "label": "净利润", "group": "利润表", "unit": "£m", "format": "money1"},
    {"key": "ebitda", "label": "EBITDA", "group": "利润表", "unit": "£m", "format": "money1"},
    {"key": "interest_expense", "label": "利息费用", "group": "利润表", "unit": "£m", "format": "money1"},
    {"key": "total_assets", "label": "总资产", "group": "资产负债表", "unit": "£m", "format": "money1"},
    {"key": "total_equity", "label": "净资产", "group": "资产负债表", "unit": "£m", "format": "money1"},
    {"key": "total_liabilities", "label": "总负债", "group": "资产负债表", "unit": "£m", "format": "money1"},
    {"key": "current_assets", "label": "流动资产", "group": "资产负债表", "unit": "£m", "format": "money1"},
    {"key": "current_liabilities", "label": "流动负债", "group": "资产负债表", "unit": "£m", "format": "money1"},
    {"key": "cash", "label": "现金", "group": "资产负债表", "unit": "£m", "format": "money1"},
    {"key": "ppe", "label": "PP&E", "group": "资产负债表", "unit": "£m", "format": "money1"},
    {"key": "total_debt", "label": "总债务", "group": "资产负债表", "unit": "£m", "format": "money1"},
    {"key": "market_value", "label": "市值", "group": "市场与比率", "unit": "£m", "format": "money1"},
    {"key": "roe", "label": "ROE", "group": "市场与比率", "unit": "%", "format": "pct"},
    {"key": "roa", "label": "ROA", "group": "市场与比率", "unit": "%", "format": "pct"},
    {"key": "market_to_book", "label": "市净率", "group": "市场与比率", "unit": "x", "format": "x"},
    {"key": "current_ratio", "label": "流动比率", "group": "市场与比率", "unit": "x", "format": "x"},
    {"key": "leverage", "label": "杠杆率", "group": "市场与比率", "unit": "%", "format": "pct100"},
    {"key": "firm_size", "label": "公司规模 ln(资产)", "group": "市场与比率", "unit": "", "format": "num5"},
    {"key": "firm_age", "label": "公司年龄", "group": "市场与比率", "unit": "年", "format": "age"},
]

WEEKLY_METRICS = [
    {"key": "close", "label": "收盘价", "group": "价格", "unit": "GBX", "format": "price"},
    {"key": "open", "label": "开盘价", "group": "价格", "unit": "GBX", "format": "price"},
    {"key": "high", "label": "最高价", "group": "价格", "unit": "GBX", "format": "price"},
    {"key": "low", "label": "最低价", "group": "价格", "unit": "GBX", "format": "price"},
    {"key": "volume", "label": "成交量", "group": "成交与收益", "unit": "股", "format": "int"},
    {"key": "weekly_return", "label": "周收益率", "group": "成交与收益", "unit": "%", "format": "pct100"},
    {"key": "turnover_gbp_m", "label": "成交额", "group": "成交与收益", "unit": "£m", "format": "money2"},
]

FIN_DEFAULT = ["revenue", "operating_profit", "profit_before_tax", "net_income",
               "total_assets", "total_equity", "roe", "roa"]
WEEKLY_DEFAULT = ["close", "open"]


def q1(qs, key, default=None):
    v = qs.get(key)
    return v[0] if v else default


def db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn


def init_contact_table():
    conn = db()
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
    conn.close()


def init_account_tables():
    conn = db()
    conn.execute(
        """CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            email TEXT,
            role TEXT NOT NULL DEFAULT 'user',
            balance REAL NOT NULL DEFAULT 0,
            created_at TEXT
        )"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS download_tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            dataset TEXT NOT NULL,
            index_label TEXT,
            company TEXT,
            year_from INTEGER,
            year_to INTEGER,
            metrics TEXT,
            row_count INTEGER,
            file_name TEXT,
            status TEXT DEFAULT 'completed',
            progress INTEGER DEFAULT 100,
            scope TEXT,
            unlock_key TEXT
        )"""
    )
    cols = [r[1] for r in conn.execute("PRAGMA table_info(download_tasks)")]
    if "progress" not in cols:
        conn.execute("ALTER TABLE download_tasks ADD COLUMN progress INTEGER DEFAULT 100")
    if "scope" not in cols:
        conn.execute("ALTER TABLE download_tasks ADD COLUMN scope TEXT")
    if "unlock_key" not in cols:
        conn.execute("ALTER TABLE download_tasks ADD COLUMN unlock_key TEXT")
    conn.execute(
        """CREATE TABLE IF NOT EXISTS unlocks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            unlock_key TEXT NOT NULL UNIQUE,
            scope TEXT NOT NULL,
            dataset TEXT,
            amount REAL NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        )"""
    )
    now = datetime.now(timezone.utc).isoformat()
    conn.execute(
        "INSERT OR IGNORE INTO users (id, name, email, role, balance, created_at) VALUES (?,?,?,?,?,?)",
        (1, "赵三", "evidas@vcmanconsulting.com", "user", 1000.0, now),
    )
    conn.execute(
        "INSERT OR IGNORE INTO users (id, name, email, role, balance, created_at) VALUES (?,?,?,?,?,?)",
        (2, "管理员", "admin@vcmanconsulting.com", "admin", 0.0, now),
    )
    conn.execute(
        "INSERT OR IGNORE INTO users (id, name, email, role, balance, created_at) VALUES (?,?,?,?,?,?)",
        (3, "客户A", "client-a@evidas.local", "user", 2000.0, now),
    )
    conn.execute(
        "INSERT OR IGNORE INTO users (id, name, email, role, balance, created_at) VALUES (?,?,?,?,?,?)",
        (4, "客户B", "client-b@evidas.local", "user", 2000.0, now),
    )
    conn.commit()
    conn.close()


def allowed_indexes(conn):
    return [r[0] for r in conn.execute("SELECT DISTINCT index_name FROM index_membership ORDER BY index_name")]


def company_exists(conn, cid):
    return conn.execute("SELECT 1 FROM companies WHERE id=?", (cid,)).fetchone() is not None


def validate_week_companies(company):
    if company == "all":
        raise ValueError("股价行情请选择 1–3 家公司")
    if isinstance(company, (list, tuple)) and len(company) > 3:
        raise ValueError("股价行情请选择 1–3 家公司")


def company_key(company):
    if company == "all":
        return "all"
    if isinstance(company, (list, tuple)):
        return ",".join(str(x) for x in sorted(company))
    return str(company)


def parse_company_value(raw_company, conn, allow_all=True):
    if allow_all and str(raw_company) == "all":
        return "all"
    if allow_all and "," in str(raw_company):
        ids = sorted({int(x) for x in str(raw_company).split(",") if x.strip()})
        if not ids:
            raise ValueError("未知公司")
        for cid in ids:
            if not company_exists(conn, cid):
                raise ValueError("未知公司")
        return ids if len(ids) > 1 else ids[0]
    company = int(raw_company)
    if not company_exists(conn, company):
        raise ValueError("未知公司")
    return company


def query_scope(dataset, index, company, year_from, year_to, metrics):
    # Unlock is charged once per data range; changing metrics does not re-charge.
    return "|".join([
        str(dataset),
        str(index),
        company_key(company),
        str(int(year_from)),
        str(int(year_to)),
    ])


def get_user(conn, user_id):
    user = conn.execute(
        "SELECT id, name, email, role, balance, created_at FROM users WHERE id=?",
        (user_id,),
    ).fetchone()
    if not user:
        raise ValueError("用户不存在")
    return user


def _scope_company_ids(value):
    if value == "all":
        return None
    return {int(x) for x in str(value).split(",") if x.strip()}


def scope_covers(unlocked_scope, requested_scope):
    """Unlock a larger range covers any requested sub-range inside it."""
    try:
        u_dataset, u_index, u_company, u_from, u_to = str(unlocked_scope).split("|")
        r_dataset, r_index, r_company, r_from, r_to = str(requested_scope).split("|")
        if u_dataset != r_dataset:
            return False
        if u_index != "all" and u_index != r_index:
            return False
        if u_company != "all":
            if r_company == "all":
                return False
            if not _scope_company_ids(r_company).issubset(_scope_company_ids(u_company)):
                return False
        return int(u_from) <= int(r_from) and int(u_to) >= int(r_to)
    except (TypeError, ValueError):
        return False


def find_covering_unlock(conn, user_id, scope):
    parts = str(scope).split("|")
    if len(parts) != 5:
        return None
    dataset = parts[0]
    rows = conn.execute(
        "SELECT unlock_key, scope FROM unlocks WHERE user_id=? AND dataset=? ORDER BY id DESC",
        (user_id, dataset),
    ).fetchall()
    for row in rows:
        if scope_covers(row["scope"], scope):
            return row
    return None


def has_unlock(conn, user_id, scope, unlock_key=None):
    # Paid access is tied to the data range; a larger unlocked range covers its subsets.
    parts = str(scope).split("|")
    if len(parts) != 5:
        return False
    dataset, index, company, year_from, year_to = parts
    rows = conn.execute(
        "SELECT scope FROM unlocks WHERE user_id=? AND dataset=? ORDER BY id DESC",
        (user_id, dataset),
    ).fetchall()
    if not rows:
        return False
    if company == "all":
        if any(scope_covers(row["scope"], scope) for row in rows):
            return True
        company_ids = data_company_ids(conn, dataset, index, year_from, year_to)
        if not company_ids:
            return True
        return all(
            any(
                scope_covers(row["scope"], "|".join([dataset, index, str(cid), year_from, year_to]))
                for row in rows
            )
            for cid in company_ids
        )
    for cid in _scope_company_ids(company):
        required = "|".join([dataset, index, str(cid), year_from, year_to])
        if not any(scope_covers(row["scope"], required) for row in rows):
            return False
    return True


def data_company_ids(conn, dataset, index, year_from, year_to):
    if dataset == "financials":
        sql = "SELECT DISTINCT f.company_id FROM financials f WHERE f.year BETWEEN ? AND ?"
        params = [int(year_from), int(year_to)]
        if index != "all":
            sql += " AND f.index_group = ?"
            params.append(str(index).replace(" ", ""))
        return [row[0] for row in conn.execute(sql, params).fetchall()]
    if dataset == "weekly":
        where, params = build_week_where(index, "all", int(year_from), int(year_to))
        sql = (
            "SELECT DISTINCT w.company_id FROM weekly_prices w "
            f"JOIN companies c ON c.id = w.company_id {where}"
        )
        return [row[0] for row in conn.execute(sql, params).fetchall()]
    return []


def count_scope_rows(conn, dataset, index, company, year_from, year_to, metrics):
    if dataset == "weekly":
        _, count_sql, params = build_week_sql(index, company, year_from, year_to, metrics, 50, 0)
        return conn.execute(count_sql, params[:-2]).fetchone()[0]
    sql, params = build_fin_sql(index, company, year_from, year_to, metrics)
    return len(conn.execute(sql, params).fetchall())


def ensure_unlocked_task(conn, user_id, scope, unlock_key, dataset, index_label, company,
                         year_from, year_to, metrics, row_count):
    existing = conn.execute(
        "SELECT id, status, row_count FROM download_tasks WHERE user_id=? AND scope=? ORDER BY id DESC LIMIT 1",
        (user_id, scope),
    ).fetchone()
    if existing:
        if existing["status"] == "unlocked" and not existing["row_count"]:
            conn.execute(
                "UPDATE download_tasks SET row_count=? WHERE id=?",
                (row_count, existing["id"]),
            )
        return
    conn.execute(
        "INSERT INTO download_tasks (user_id, created_at, dataset, index_label, company, "
        "year_from, year_to, metrics, row_count, file_name, status, progress, scope, unlock_key) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            user_id, datetime.now(timezone.utc).isoformat(), dataset, index_label, company,
            year_from, year_to, ", ".join(m["label"] for m in metrics), row_count,
            None, "unlocked", 0, scope, unlock_key,
        ),
    )


def metric_map(metrics):
    return {m["key"]: m for m in metrics}


def pick_metrics(conn, raw, catalogue, defaults):
    chosen = [x.strip() for x in (raw or "").split(",") if x.strip()]
    valid = metric_map(catalogue)
    chosen = [x for x in chosen if x in valid]
    if not chosen:
        chosen = list(defaults)
    return [valid[x] for x in chosen]


def parse_common(qs, conn, allow_all_company=False):
    index = q1(qs, "index", "all")
    raw_company = q1(qs, "company", "1")
    company = parse_company_value(raw_company, conn, allow_all=allow_all_company)
    year_from = int(q1(qs, "year_from", "2016"))
    year_to = int(q1(qs, "year_to", "2025"))

    if index != "all" and index not in allowed_indexes(conn):
        raise ValueError("未知指数")
    if year_from > year_to:
        year_from, year_to = year_to, year_from
    if isinstance(company, int) and not company_exists(conn, company):
        raise ValueError("未知公司")
    return index, company, year_from, year_to


def build_week_where(index, company, year_from, year_to):
    clauses = ["w.year BETWEEN ? AND ?"]
    params = [year_from, year_to]
    if company == "all":
        pass
    elif isinstance(company, (list, tuple)):
        ids = sorted({int(x) for x in company})
        clauses.append(f"c.id IN ({','.join('?' for _ in ids)})")
        params.extend(ids)
    else:
        clauses.append("c.id = ?")
        params.append(company)
    if index != "all":
        clauses.append("c.index_group = ?")
        params.append(str(index).replace(" ", ""))
    return "WHERE " + " AND ".join(clauses), params


def list_week_companies(conn, index, company, year_from, year_to):
    where, params = build_week_where(index, company, year_from, year_to)
    return conn.execute(
        "SELECT DISTINCT c.id, c.name FROM weekly_prices w "
        "JOIN companies c ON c.id = w.company_id "
        f"{where} ORDER BY c.name",
        params,
    ).fetchall()


def build_week_chart_sql(index, company, year_from, year_to):
    where, params = build_week_where(index, company, year_from, year_to)
    sql = (
        "SELECT w.week_start, w.open, w.close "
        "FROM weekly_prices w JOIN companies c ON c.id = w.company_id "
        f"{where} ORDER BY w.week_start"
    )
    return sql, params


def build_fin_sql(index, company, year_from, year_to, metrics):
    cols = ", ".join(f"f.{m['key']}" for m in metrics)
    sql = (
        f"SELECT f.year, f.dataset, c.name AS company_name, {cols}, f.source_note, f.quality_note "
        "FROM financials f JOIN companies c ON c.id = f.company_id "
        "WHERE f.year BETWEEN ? AND ?"
    )
    params = [year_from, year_to]
    if company != "all":
        if isinstance(company, (list, tuple)):
            ids = sorted({int(x) for x in company})
            placeholders = ",".join("?" for _ in ids)
            sql += f" AND c.id IN ({placeholders})"
            params.extend(ids)
        else:
            sql += " AND c.id = ?"
            params.append(company)
    if index != "all":
        sql += " AND f.index_group = ?"
        params.append(index.replace(" ", ""))
    sql += " ORDER BY c.name, f.year"
    return sql, params


def build_week_sql(index, company, year_from, year_to, metrics, limit=None, offset=None):
    cols = ", ".join(f"w.{m['key']}" for m in metrics)
    where, params = build_week_where(index, company, year_from, year_to)
    count_sql = f"SELECT COUNT(*) FROM weekly_prices w JOIN companies c ON c.id = w.company_id {where}"
    sql = (
        f"SELECT w.week_start, w.week_end, w.year, c.name AS company_name, {cols}, "
        f"w.partial_week, w.source "
        f"FROM weekly_prices w JOIN companies c ON c.id = w.company_id {where} "
        "ORDER BY w.week_start, c.name"
    )
    if limit is not None:
        sql += " LIMIT ? OFFSET ?"
        params = params + [limit, offset]
    return sql, count_sql, params


class Handler(BaseHTTPRequestHandler):
    server_version = "VistryDemo/1.0"

    def log_message(self, fmt, *args):
        print("[demo]", fmt % args)

    # ---------- helpers ----------
    def send_json(self, obj, status=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def send_file(self, path, ctype):
        try:
            with open(path, "rb") as f:
                body = f.read()
        except FileNotFoundError:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def send_csv(self, text, filename):
        body = ("\ufeff" + text).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/csv; charset=utf-8")
        self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    # ---------- routes ----------
    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)
        try:
            if path == "/":
                self.send_file(os.path.join(TEMPLATES, "index.html"), "text/html; charset=utf-8")
            elif path == "/contact":
                self.send_file(os.path.join(TEMPLATES, "contact.html"), "text/html; charset=utf-8")
            elif path == "/account":
                self.send_file(os.path.join(TEMPLATES, "account.html"), "text/html; charset=utf-8")
            elif path.startswith("/static/"):
                name = os.path.basename(path)
                if name.endswith(".css"):
                    ctype = "text/css; charset=utf-8"
                elif name.endswith(".js"):
                    ctype = "application/javascript; charset=utf-8"
                elif name.endswith(".png"):
                    ctype = "image/png"
                elif name.endswith((".jpg", ".jpeg")):
                    ctype = "image/jpeg"
                elif name.endswith(".svg"):
                    ctype = "image/svg+xml"
                else:
                    ctype = "application/octet-stream"
                self.send_file(os.path.join(STATIC, name), ctype)
            elif path == "/api/meta":
                self.api_meta()
            elif path == "/healthz":
                self.send_json({"ok": True})
            elif path == "/api/financials":
                self.api_financials(qs)
            elif path == "/api/weekly":
                self.api_weekly(qs)
            elif path == "/api/export":
                self.api_export(qs)
            elif path == "/api/account":
                self.api_account(qs)
            elif path == "/favicon.ico":
                self.send_response(204)
                self.end_headers()
            else:
                self.send_error(404)
        except ValueError as e:
            self.send_json({"error": str(e)}, 400)
        except Exception as e:  # pragma: no cover - demo safety net
            self.send_json({"error": f"服务器错误: {e}"}, 500)

    def do_POST(self):
        parsed = urlparse(self.path)
        try:
            if parsed.path == "/api/contact":
                self.api_contact()
            elif parsed.path == "/api/admin/users":
                self.api_admin_users()
            elif parsed.path == "/api/unlock":
                self.api_unlock()
            else:
                self.send_error(404)
        except ValueError as e:
            self.send_json({"error": str(e)}, 400)
        except Exception as e:  # pragma: no cover - demo safety net
            self.send_json({"error": f"服务器错误: {e}"}, 500)

    def api_contact(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0 or length > 20000:
            raise ValueError("请求内容为空或过大")
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
        except Exception:
            raise ValueError("请求格式不正确")

        name = str(data.get("name", "") or "").strip()[:120]
        email = str(data.get("email", "") or "").strip()[:200]
        message = str(data.get("message", "") or "").strip()
        if not message:
            raise ValueError("请填写需求描述")
        if len(message) > 5000:
            raise ValueError("需求描述最多 5000 字")
        if email and not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
            raise ValueError("邮箱格式不正确")

        created = datetime.now(timezone.utc).isoformat()
        conn = db()
        try:
            cur = conn.execute(
                "INSERT INTO contact_requests (created_at, name, email, message, source_page, user_agent) "
                "VALUES (?,?,?,?,?,?)",
                (created, name or None, email or None, message, "contact",
                 (self.headers.get("User-Agent", "") or "")[:300]),
            )
            conn.commit()
            rid = cur.lastrowid
        finally:
            conn.close()

        self.send_json({"ok": True, "id": rid, "email": CONTACT_EMAIL}, 201)

    def api_account(self, qs):
        user_id = int(q1(qs, "user_id", "1"))
        is_admin = q1(qs, "admin_key", "") == ADMIN_KEY
        conn = db()
        try:
            user = conn.execute(
                "SELECT id, name, email, role, balance, created_at FROM users WHERE id=?",
                (user_id,),
            ).fetchone()
            if not user:
                raise ValueError("用户不存在")
            tasks = [dict(r) for r in conn.execute(
                "SELECT id, created_at, dataset, index_label, company, year_from, year_to, "
                "metrics, row_count, file_name, status, progress FROM download_tasks "
                "WHERE user_id=? ORDER BY id DESC LIMIT 100",
                (user_id,),
            )]
            summary = conn.execute(
                "SELECT COUNT(*), COALESCE(SUM(CASE WHEN status IN ('downloaded','completed') "
                "THEN row_count ELSE 0 END), 0) FROM download_tasks WHERE user_id=?",
                (user_id,),
            ).fetchone()
            users = []
            if is_admin:
                users = [dict(r) for r in conn.execute(
                    "SELECT id, name, email, role, balance, created_at FROM users ORDER BY id"
                )]
        finally:
            conn.close()
        self.send_json({
            "user": dict(user),
            "download_count": summary[0],
            "download_rows": summary[1],
            "tasks": tasks,
            "is_admin": is_admin,
            "users": users,
        })

    def api_admin_users(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0 or length > 20000:
            raise ValueError("请求内容为空或过大")
        try:
            data = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception:
            raise ValueError("请求格式不正确")
        if data.get("admin_key", "") != ADMIN_KEY:
            raise ValueError("无管理员权限")
        try:
            user_id = int(data.get("user_id"))
            balance = float(data.get("balance"))
        except (TypeError, ValueError):
            raise ValueError("用户或余额格式不正确")
        role = str(data.get("role", "user"))
        if role not in ("user", "admin"):
            raise ValueError("权限组只能是 user 或 admin")
        if balance != balance or balance < 0 or balance > 1_000_000_000:
            raise ValueError("余额范围不正确")

        conn = db()
        try:
            cur = conn.execute(
                "UPDATE users SET role=?, balance=? WHERE id=?",
                (role, balance, user_id),
            )
            conn.commit()
            if cur.rowcount == 0:
                raise ValueError("用户不存在")
            user = conn.execute(
                "SELECT id, name, email, role, balance, created_at FROM users WHERE id=?",
                (user_id,),
            ).fetchone()
        finally:
            conn.close()
        self.send_json({"ok": True, "user": dict(user)}, 200)

    def api_unlock(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0 or length > 20000:
            raise ValueError("请求内容为空或过大")
        try:
            data = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception:
            raise ValueError("请求格式不正确")
        try:
            user_id = int(data.get("user_id", 1))
            year_from = int(data.get("year_from", 2016))
            year_to = int(data.get("year_to", 2025))
        except (TypeError, ValueError):
            raise ValueError("解锁参数格式不正确")
        dataset = str(data.get("dataset", "financials"))
        if dataset not in ("financials", "weekly"):
            raise ValueError("未知数据集")
        index = str(data.get("index", "all"))
        if year_from > year_to:
            year_from, year_to = year_to, year_from

        conn = db()
        try:
            user = get_user(conn, user_id)
            if index != "all" and index not in allowed_indexes(conn):
                raise ValueError("未知指数")
            raw_company = data.get("company", "all")
            company = parse_company_value(str(raw_company), conn, allow_all=True)
            if dataset == "weekly":
                validate_week_companies(company)
                metrics = pick_metrics(conn, data.get("metrics", ""), WEEKLY_METRICS, WEEKLY_DEFAULT)
            else:
                metrics = pick_metrics(conn, data.get("metrics", ""), FIN_METRICS, FIN_DEFAULT)
            scope = query_scope(dataset, index, company, year_from, year_to, metrics)
            idx_label = "全部指数" if index == "all" else index
            if company == "all":
                company_label = "全部公司"
            elif isinstance(company, (list, tuple)):
                names = [
                    conn.execute("SELECT name FROM companies WHERE id=?", (cid,)).fetchone()[0]
                    for cid in company
                ]
                company_label = ", ".join(names)
            else:
                company_label = conn.execute("SELECT name FROM companies WHERE id=?", (company,)).fetchone()[0]
            total_rows = count_scope_rows(conn, dataset, index, company, year_from, year_to, metrics)

            if user["role"] == "admin":
                self.send_json({
                    "ok": True, "admin": True, "unlock_key": None,
                    "price": 0, "balance": user["balance"], "scope": scope,
                }, 200)
                return

            existing = find_covering_unlock(conn, user_id, scope)
            if existing:
                if existing["scope"] == scope:
                    ensure_unlocked_task(
                        conn, user_id, scope, existing["unlock_key"], dataset, idx_label,
                        company_label, year_from, year_to, metrics, total_rows,
                    )
                    conn.commit()
                self.send_json({
                    "ok": True, "admin": False, "unlock_key": existing["unlock_key"],
                    "price": 0, "balance": user["balance"], "scope": scope,
                }, 200)
                return

            if has_unlock(conn, user_id, scope):
                key_row = conn.execute(
                    "SELECT unlock_key FROM unlocks WHERE user_id=? AND dataset=? ORDER BY id DESC LIMIT 1",
                    (user_id, dataset),
                ).fetchone()
                self.send_json({
                    "ok": True, "admin": False,
                    "unlock_key": key_row["unlock_key"] if key_row else None,
                    "price": 0, "balance": user["balance"], "scope": scope,
                }, 200)
                return

            if float(user["balance"]) < UNLOCK_PRICE:
                raise ValueError("账户余额不足，请联系管理员充值")
            new_balance = float(user["balance"]) - UNLOCK_PRICE
            unlock_key = secrets.token_urlsafe(24)
            conn.execute(
                "UPDATE users SET balance=? WHERE id=?",
                (new_balance, user_id),
            )
            conn.execute(
                "INSERT INTO unlocks (user_id, unlock_key, scope, dataset, amount, created_at) "
                "VALUES (?,?,?,?,?,?)",
                (
                    user_id, unlock_key, scope, dataset, UNLOCK_PRICE,
                    datetime.now(timezone.utc).isoformat(),
                ),
            )
            ensure_unlocked_task(
                conn, user_id, scope, unlock_key, dataset, idx_label,
                company_label, year_from, year_to, metrics, total_rows,
            )
            conn.commit()
        finally:
            conn.close()
        self.send_json({
            "ok": True, "admin": False, "unlock_key": unlock_key,
            "price": UNLOCK_PRICE, "balance": new_balance, "scope": scope,
        }, 200)

    def api_meta(self):
        conn = db()
        try:
            companies = [dict(r) for r in conn.execute(
                "SELECT id, name, ticker, exchange, sector, currency, index_group FROM companies ORDER BY name"
            )]
            companies_by_index = {}
            for c in companies:
                companies_by_index.setdefault(c.get("index_group") or "", []).append(c)
            price_companies = [dict(r) for r in conn.execute(
                "SELECT DISTINCT c.id, c.name, c.ticker, c.index_group FROM companies c "
                "JOIN weekly_prices w ON w.company_id = c.id ORDER BY c.name"
            )]
            indexes = allowed_indexes(conn)
            index_years = {
                r[0]: [r[1], r[2]]
                for r in conn.execute(
                    "SELECT index_group, MIN(year), MAX(year) FROM financials GROUP BY index_group"
                )
            }
            fin_min, fin_max = conn.execute("SELECT MIN(year), MAX(year) FROM financials").fetchone()
            week_min, week_max = conn.execute("SELECT MIN(year), MAX(year) FROM weekly_prices").fetchone()
            sources = [dict(r) for r in conn.execute("SELECT label, url, note FROM data_sources ORDER BY id")]
        finally:
            conn.close()
        self.send_json({
            "companies": companies,
            "companies_by_index": companies_by_index,
            "price_companies": price_companies,
            "indexes": indexes,
            "index_years": index_years,
            "fin_years": [fin_min, fin_max],
            "weekly_years": [week_min, week_max],
            "fin_metrics": FIN_METRICS,
            "weekly_metrics": WEEKLY_METRICS,
            "fin_default": FIN_DEFAULT,
            "weekly_default": WEEKLY_DEFAULT,
            "sources": sources,
        })

    def api_financials(self, qs):
        conn = db()
        try:
            index, company, yf, yt = parse_common(qs, conn, allow_all_company=True)
            metrics = pick_metrics(conn, q1(qs, "metrics", ""), FIN_METRICS, FIN_DEFAULT)
            user_id = int(q1(qs, "user_id", "1"))
            unlock_key = q1(qs, "unlock_key", "")
            user = get_user(conn, user_id)
            scope = query_scope("financials", index, company, yf, yt, metrics)
            is_admin = user["role"] == "admin"
            unlocked = is_admin or has_unlock(conn, user_id, scope, unlock_key)
            sql, params = build_fin_sql(index, company, yf, yt, metrics)
            rows = conn.execute(sql, params).fetchall()
            if company == "all":
                company_name = "全部公司"
            elif isinstance(company, (list, tuple)):
                company_name = f"{len(company)} 家公司（已选）"
            else:
                company_name = conn.execute("SELECT name FROM companies WHERE id=?", (company,)).fetchone()[0]
        finally:
            conn.close()

        locked = (not unlocked) and len(rows) > 1
        visible_rows = rows[:1] if locked else rows
        out = []
        for r in visible_rows:
            out.append({
                "year": r["year"],
                "company_name": r["company_name"],
                "values": {m["key"]: r[m["key"]] for m in metrics},
                "source_note": r["source_note"],
                "quality_note": r["quality_note"],
                "source_label": "Vistry 10Y" if r["dataset"] == "10y" else "FTSE100_21-25",
            })
        self.send_json({
            "dataset": "financials",
            "index": index,
            "index_label": "全部指数" if index == "all" else index,
            "company_name": company_name,
            "company_all": company == "all",
            "company_count": (
                len({r["company_name"] for r in rows}) if company == "all"
                else (len(company) if isinstance(company, (list, tuple)) else 1)
            ),
            "year_from": yf,
            "year_to": yt,
            "columns": metrics,
            "rows": out,
            "count": len(rows),
            "total_rows": len(rows),
            "visible_count": len(out),
            "locked": locked,
            "unlocked": unlocked,
            "is_admin": is_admin,
            "balance": user["balance"],
            "unlock_price": UNLOCK_PRICE,
            "sql": sql,
            "params": params,
        })

    def api_weekly(self, qs):
        conn = db()
        try:
            index, company, yf, yt = parse_common(qs, conn, allow_all_company=True)
            validate_week_companies(company)
            metrics = pick_metrics(conn, q1(qs, "metrics", ""), WEEKLY_METRICS, WEEKLY_DEFAULT)
            user_id = int(q1(qs, "user_id", "1"))
            unlock_key = q1(qs, "unlock_key", "")
            user = get_user(conn, user_id)
            scope = query_scope("weekly", index, company, yf, yt, metrics)
            is_admin = user["role"] == "admin"
            unlocked = is_admin or has_unlock(conn, user_id, scope, unlock_key)
            page = max(1, int(q1(qs, "page", "1")))
            page_size = max(10, min(200, int(q1(qs, "page_size", "50"))))
            offset = (page - 1) * page_size
            sql, count_sql, params = build_week_sql(index, company, yf, yt, metrics, page_size, offset)
            count_params = params[:-2]
            total = conn.execute(count_sql, count_params).fetchone()[0]
            rows = conn.execute(sql, params).fetchall()
            company_rows = list_week_companies(conn, index, company, yf, yt)
            if company == "all":
                company_name = "全部公司"
            elif isinstance(company, (list, tuple)):
                company_name = f"{len(company)} 家公司（已选）"
            else:
                company_name = conn.execute("SELECT name FROM companies WHERE id=?", (company,)).fetchone()[0]
            chart = []
            chart_series = []
            if unlocked:
                for crow in company_rows:
                    chart_sql, chart_params = build_week_chart_sql(index, crow["id"], yf, yt)
                    points = [
                        {
                            "week_start": r["week_start"],
                            "open": r["open"],
                            "close": r["close"],
                        }
                        for r in conn.execute(chart_sql, chart_params).fetchall()
                    ]
                    if points:
                        chart_series.append({
                            "company_id": crow["id"],
                            "company_name": crow["name"],
                            "points": points,
                        })
                        if not chart:
                            chart = points
        finally:
            conn.close()

        locked = (not unlocked) and total > 1
        visible_rows = rows[:1] if locked else rows
        pages = max(1, (total + page_size - 1) // page_size)
        out = []
        for r in visible_rows:
            out.append({
                "week_start": r["week_start"],
                "week_end": r["week_end"],
                "year": r["year"],
                "company_name": r["company_name"],
                "values": {m["key"]: r[m["key"]] for m in metrics},
                "partial_week": r["partial_week"],
                "source": r["source"],
                "source_label": (
                    "雅虎财经" if ("Yahoo" in str(r["source"] or "") or "雅虎财经" in str(r["source"] or ""))
                    else ("LSEG" if "LSEG" in str(r["source"] or "") else "CNBC")
                ),
            })
        self.send_json({
            "dataset": "weekly",
            "index": index,
            "index_label": "全部指数" if index == "all" else index,
            "company_name": company_name,
            "company_all": company == "all",
            "company_count": len(company_rows),
            "year_from": yf,
            "year_to": yt,
            "columns": metrics,
            "rows": out,
            "total": total,
            "total_rows": total,
            "visible_count": len(out),
            "locked": locked,
            "unlocked": unlocked,
            "is_admin": is_admin,
            "balance": user["balance"],
            "unlock_price": UNLOCK_PRICE,
            "page": page,
            "page_size": page_size,
            "pages": pages,
            "chart": chart,
            "chart_series": chart_series,
            "sql": sql,
            "params": params,
        })

    def log_download(self, conn, dataset, index_label, company, year_from, year_to,
                     metrics, row_count, file_name, user_id=1, scope=None, unlock_key=None):
        existing = None
        if scope:
            existing = conn.execute(
                "SELECT id FROM download_tasks WHERE user_id=? AND scope=? ORDER BY id DESC LIMIT 1",
                (user_id, scope),
            ).fetchone()
        if existing:
            conn.execute(
                "UPDATE download_tasks SET dataset=?, index_label=?, company=?, year_from=?, "
                "year_to=?, metrics=?, row_count=?, file_name=?, status='downloaded', "
                "progress=100, unlock_key=COALESCE(?, unlock_key) WHERE id=?",
                (
                    dataset, index_label, company, year_from, year_to,
                    ", ".join(m["label"] for m in metrics), row_count, file_name,
                    unlock_key, existing["id"],
                ),
            )
        else:
            conn.execute(
                "INSERT INTO download_tasks (user_id, created_at, dataset, index_label, company, "
                "year_from, year_to, metrics, row_count, file_name, status, progress, scope, unlock_key) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    user_id,
                    datetime.now(timezone.utc).isoformat(),
                    dataset,
                    index_label,
                    company,
                    year_from,
                    year_to,
                    ", ".join(m["label"] for m in metrics),
                    row_count,
                    file_name,
                    "downloaded",
                    100,
                    scope,
                    unlock_key,
                ),
            )
        conn.commit()

    def api_export(self, qs):
        dataset = q1(qs, "dataset", "financials")
        conn = db()
        try:
            index, company, yf, yt = parse_common(qs, conn, allow_all_company=True)
            if dataset == "weekly":
                validate_week_companies(company)
            user_id = int(q1(qs, "user_id", "1"))
            unlock_key = q1(qs, "unlock_key", "") or None
            user = get_user(conn, user_id)
            idx_label = "全部指数" if index == "all" else index
            if dataset == "weekly":
                metrics = pick_metrics(conn, q1(qs, "metrics", ""), WEEKLY_METRICS, WEEKLY_DEFAULT)
                scope = query_scope("weekly", index, company, yf, yt, metrics)
                if user["role"] != "admin" and not has_unlock(conn, user_id, scope, unlock_key):
                    self.send_json({"error": "付费解锁后才能下载 CSV"}, 402)
                    return
                sql, _, params = build_week_sql(index, company, yf, yt, metrics)
                rows = conn.execute(sql, params).fetchall()
                if company == "all":
                    company_label = "全部公司"
                elif isinstance(company, (list, tuple)):
                    names = [
                        conn.execute("SELECT name FROM companies WHERE id=?", (cid,)).fetchone()[0]
                        for cid in company
                    ]
                    company_label = ", ".join(names)
                else:
                    company_label = conn.execute("SELECT name FROM companies WHERE id=?", (company,)).fetchone()[0]
                buf = io.StringIO()
                w = csv.writer(buf)
                w.writerow(["Company", "Week start", "Week end", "Partial week"] + [m["label"] for m in metrics] + ["Source"])
                for r in rows:
                    w.writerow([r["company_name"], r["week_start"], r["week_end"], r["partial_week"]] + [r[m["key"]] for m in metrics] + [r["source"]])
                self.log_download(
                    conn, "weekly", idx_label, company_label, yf, yt, metrics,
                    len(rows), "vistry_weekly.csv", user_id, scope, unlock_key,
                )
                payload, filename = buf.getvalue(), "vistry_weekly.csv"
            else:
                metrics = pick_metrics(conn, q1(qs, "metrics", ""), FIN_METRICS, FIN_DEFAULT)
                scope = query_scope("financials", index, company, yf, yt, metrics)
                if user["role"] != "admin" and not has_unlock(conn, user_id, scope, unlock_key):
                    self.send_json({"error": "付费解锁后才能下载 CSV"}, 402)
                    return
                sql, params = build_fin_sql(index, company, yf, yt, metrics)
                rows = conn.execute(sql, params).fetchall()
                if company == "all":
                    company_label = "全部公司"
                elif isinstance(company, (list, tuple)):
                    names = [
                        conn.execute("SELECT name FROM companies WHERE id=?", (cid,)).fetchone()[0]
                        for cid in company
                    ]
                    company_label = ", ".join(names)
                else:
                    company_label = conn.execute("SELECT name FROM companies WHERE id=?", (company,)).fetchone()[0]
                buf = io.StringIO()
                w = csv.writer(buf)
                w.writerow(["Index", "Company", "Year"] + [m["label"] for m in metrics] + ["Source note"])
                for r in rows:
                    w.writerow([idx_label, r["company_name"], r["year"]] + [r[m["key"]] for m in metrics] + [r["source_note"]])
                self.log_download(
                    conn, "financials", idx_label, company_label, yf, yt, metrics,
                    len(rows), "vistry_financials.csv", user_id, scope, unlock_key,
                )
                payload, filename = buf.getvalue(), "vistry_financials.csv"
            self.send_csv(payload, filename)
        finally:
            conn.close()


if __name__ == "__main__":
    if not os.path.exists(DB):
        raise SystemExit(f"Database not found: {DB}. Run seed.py first.")
    init_contact_table()
    init_account_tables()
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"Evidas listening on {HOST}:{PORT}")
    print(f"Local: http://127.0.0.1:{PORT}/")
    if HOST == "0.0.0.0":
        print(f"LAN: use http://<this-PC-LAN-IP>:{PORT}/ from other devices")
    print(f"Database: {DB}")
    server.serve_forever()
