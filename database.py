"""Kết nối SQLite và khởi tạo cơ sở dữ liệu."""
import sqlite3
import unicodedata
from pathlib import Path

from flask import g


def normalize_vi(text):
    """Chuyển chuỗi về chữ thường và bỏ dấu tiếng Việt (kể cả đ/Đ)."""
    if text is None:
        return ""
    s = str(text).lower().replace("đ", "d")
    s = unicodedata.normalize("NFD", s)
    return "".join(ch for ch in s if unicodedata.category(ch) != "Mn")

DB_PATH = Path(__file__).parent / "instance" / "chi_tieu.db"

# Số tiền lưu kiểu INTEGER (đồng Việt Nam) để không bị sai số thập phân
SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT NOT NULL UNIQUE COLLATE NOCASE,
    email         TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    created_at    TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);
CREATE TABLE IF NOT EXISTS categories (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name    TEXT NOT NULL,
    type    TEXT NOT NULL CHECK (type IN ('income', 'expense')),
    UNIQUE (user_id, name, type),
    UNIQUE (id, user_id)
);
CREATE TABLE IF NOT EXISTS transactions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    category_id INTEGER NOT NULL,
    amount      INTEGER NOT NULL CHECK (amount > 0),
    type        TEXT NOT NULL CHECK (type IN ('income', 'expense')),
    date        TEXT NOT NULL,          -- dạng YYYY-MM-DD
    note        TEXT DEFAULT '',
    -- danh mục phải thuộc đúng người dùng
    FOREIGN KEY (category_id, user_id) REFERENCES categories(id, user_id)
);
CREATE TABLE IF NOT EXISTS budgets (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id      INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    category_id  INTEGER NOT NULL,
    amount_limit INTEGER NOT NULL CHECK (amount_limit > 0),
    month_year   TEXT NOT NULL,         -- dạng YYYY-MM
    UNIQUE (user_id, category_id, month_year),
    FOREIGN KEY (category_id, user_id) REFERENCES categories(id, user_id)
);
"""

DEFAULT_CATEGORIES = [
    ("Ăn uống", "expense"), ("Di chuyển", "expense"), ("Giải trí", "expense"),
    ("Mua sắm", "expense"), ("Hóa đơn", "expense"), ("Khác", "expense"),
    ("Lương", "income"), ("Thưởng", "income"), ("Thu nhập khác", "income"),
]


def get_db():
    """Mỗi request dùng chung một kết nối."""
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row      # lấy cột theo tên: row["name"]
        g.db.execute("PRAGMA foreign_keys = ON")
        g.db.create_function("vn_normalize", 1, normalize_vi)
    return g.db


def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    """Tạo các bảng nếu chưa có."""
    DB_PATH.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.executescript(SCHEMA)
    conn.close()


def create_default_categories(db, user_id):
    """Thêm danh mục mẫu cho user mới (nơi gọi sẽ commit)."""
    db.executemany(
        "INSERT INTO categories (user_id, name, type) VALUES (?, ?, ?)",
        [(user_id, name, kind) for name, kind in DEFAULT_CATEGORIES],
    )