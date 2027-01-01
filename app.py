"""Ứng dụng Quản lý Chi tiêu Cá nhân."""
import os
import secrets
import sqlite3
from datetime import date
from functools import wraps

from flask import (Flask, abort, flash, redirect, render_template, request,
                   session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

from database import close_db, create_default_categories, get_db, init_db

app = Flask(__name__)
init_db()
app.teardown_appcontext(close_db)


def load_secret_key():
    """Lấy khóa bí mật từ biến môi trường, hoặc tự sinh và lưu trong instance/."""
    if os.environ.get("SECRET_KEY"):
        return os.environ["SECRET_KEY"]
    path = os.path.join(app.root_path, "instance", "secret_key")
    if not os.path.exists(path):
        with open(path, "w") as f:
            f.write(secrets.token_hex(32))
    with open(path) as f:
        return f.read()


app.secret_key = load_secret_key()


# ---------- Bảo mật ----------
def csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(16)
    return session["csrf_token"]


app.jinja_env.globals["csrf_token"] = csrf_token


@app.before_request
def check_csrf():
    """Mọi form POST phải gửi kèm csrf_token."""
    if request.method == "POST":
        token = session.get("csrf_token")
        if not token or request.form.get("csrf_token") != token:
            abort(400, "Phiên làm việc đã hết hạn, hãy tải lại trang.")


def login_required(view):
    """Đặt dưới @app.route để chặn người chưa đăng nhập."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Vui lòng đăng nhập để tiếp tục.", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


# ---------- Xác thực ----------
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm", "")

        if len(username) < 3:
            flash("Tên đăng nhập cần ít nhất 3 ký tự.", "danger")
        elif "@" not in email:
            flash("Email không hợp lệ.", "danger")
        elif len(password) < 6:
            flash("Mật khẩu cần ít nhất 6 ký tự.", "danger")
        elif password != confirm:
            flash("Mật khẩu nhập lại không khớp.", "danger")
        else:
            db = get_db()
            try:
                # "with db": tạo user và danh mục cùng lúc, lỗi thì hủy cả hai
                with db:
                    cur = db.execute(
                        "INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)",
                        (username, email, generate_password_hash(password)),
                    )
                    create_default_categories(db, cur.lastrowid)
            except sqlite3.IntegrityError:
                flash("Tên đăng nhập hoặc email đã được sử dụng.", "danger")
            else:
                flash("Đăng ký thành công. Hãy đăng nhập.", "success")
                return redirect(url_for("login"))
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        user = get_db().execute(
            "SELECT * FROM users WHERE username = ?", (username,)
        ).fetchone()
        if user and check_password_hash(user["password_hash"], request.form.get("password", "")):
            session.clear()
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            flash("Đăng nhập thành công.", "success")
            return redirect(url_for("dashboard"))
        flash("Sai tên đăng nhập hoặc mật khẩu.", "danger")
    return render_template("login.html")


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    session.clear()
    flash("Bạn đã đăng xuất.", "success")
    return redirect(url_for("login"))


# ---------- Trang bên trong ----------
@app.route("/")
@login_required
def dashboard():
    db, uid = get_db(), session["user_id"]
    today = date.today()
    month = today.strftime("%Y-%m")

    categories = db.execute(
        "SELECT name, type FROM categories WHERE user_id = ? ORDER BY id", (uid,)
    ).fetchall()
    # Tổng thu, tổng chi của tháng hiện tại
    totals = dict(db.execute(
        "SELECT type, SUM(amount) FROM transactions "
        "WHERE user_id = ? AND substr(date, 1, 7) = ? GROUP BY type", (uid, month)
    ).fetchall())
    # 5 giao dịch mới nhất
    recent = db.execute(
        "SELECT t.amount, t.type, t.date, t.note, c.name FROM transactions t "
        "JOIN categories c ON c.id = t.category_id "
        "WHERE t.user_id = ? ORDER BY t.date DESC, t.id DESC LIMIT 5", (uid,)
    ).fetchall()

    return render_template(
        "dashboard.html", categories=categories, recent=recent,
        income=totals.get("income", 0), expense=totals.get("expense", 0),
        month=today.strftime("%m/%Y"),
    )


# ---------- Giao dịch & Danh mục (Thành viên 2) ----------
from transactions import init_transactions
init_transactions(app, login_required)


# TODO Thành viên 2: hạn mức
@app.route("/budgets")
@login_required
def budgets():
    return render_template("coming_soon.html", title="Hạn mức")


# TODO Thành viên 3: thống kê
@app.route("/statistics")
@login_required
def statistics():
    return render_template("coming_soon.html", title="Thống kê")

from auth_extra import init_auth
init_auth(app)

if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")