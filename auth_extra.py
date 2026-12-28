"""Đăng nhập Google và quên mật khẩu qua Gmail."""
import os
import secrets
import smtplib
from email.message import EmailMessage

from authlib.integrations.flask_client import OAuth
from dotenv import load_dotenv
from flask import flash, redirect, render_template, request, session, url_for
from itsdangerous import BadData, URLSafeTimedSerializer
from werkzeug.security import generate_password_hash

from database import create_default_categories, get_db

load_dotenv()  # đọc file .env


def send_mail(to, subject, body):
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = os.environ["MAIL_USERNAME"], to, subject
    msg.set_content(body)
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=15) as smtp:
        smtp.login(os.environ["MAIL_USERNAME"], os.environ["MAIL_PASSWORD"])
        smtp.send_message(msg)


def init_auth(app):
    # Bảng mới lưu liên kết Google, không đụng tới 4 bảng cũ
    with app.app_context():
        with get_db() as db:
            db.execute("CREATE TABLE IF NOT EXISTS google_accounts ("
                       "google_sub TEXT PRIMARY KEY, "
                       "user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE)")

    oauth = OAuth(app)
    oauth.register(
        "google",
        client_id=os.environ.get("GOOGLE_CLIENT_ID"),
        client_secret=os.environ.get("GOOGLE_CLIENT_SECRET"),
        server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
        client_kwargs={"scope": "openid email profile"},
    )
    signer = URLSafeTimedSerializer(app.secret_key, salt="reset-password")
    base_url = os.environ.get("BASE_URL", "http://127.0.0.1:5000")

    @app.route("/login/google")
    def google_login():
        if not os.environ.get("GOOGLE_CLIENT_ID"):
            flash("Chưa cấu hình đăng nhập Google.", "warning")
            return redirect(url_for("login"))
        return oauth.google.authorize_redirect(base_url + url_for("google_callback"))

    @app.route("/login/google/callback")
    def google_callback():
        try:
            info = oauth.google.authorize_access_token()["userinfo"]
        except Exception:
            flash("Đăng nhập Google không thành công.", "danger")
            return redirect(url_for("login"))
        if not info.get("email_verified"):
            flash("Email Google chưa được xác minh.", "danger")
            return redirect(url_for("login"))

        db, email = get_db(), info["email"].lower()
        user = db.execute("SELECT u.* FROM users u JOIN google_accounts g "
                          "ON g.user_id = u.id WHERE g.google_sub = ?", (info["sub"],)).fetchone()
        if not user:
            with db:
                old = db.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
                random_hash = generate_password_hash(secrets.token_urlsafe(32))
                if old:
                    # Email lúc đăng ký chưa được xác minh, nên hủy mật khẩu cũ cho an toàn
                    uid = old["id"]
                    db.execute("UPDATE users SET password_hash = ? WHERE id = ?", (random_hash, uid))
                    flash("Đã liên kết Google. Muốn dùng mật khẩu, hãy chọn Quên mật khẩu.", "info")
                else:
                    name = email
                    uid = db.execute(
                        "INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)",
                        (name, email, random_hash)).lastrowid
                    create_default_categories(db, uid)
                db.execute("INSERT INTO google_accounts VALUES (?, ?)", (info["sub"], uid))
            user = db.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()

        session.clear()
        session["user_id"], session["username"] = user["id"], user["username"]
        return redirect(url_for("dashboard"))

    @app.route("/forgot", methods=["GET", "POST"])
    def forgot():
        if request.method == "POST":
            user = get_db().execute("SELECT * FROM users WHERE email = ?",
                                    (request.form.get("email", "").strip(),)).fetchone()
            if user:
                # Kèm đuôi mật khẩu cũ: đổi xong thì link hết dùng được
                token = signer.dumps([user["id"], user["password_hash"][-16:]])
                link = base_url + url_for("reset", token=token)
                try:
                    send_mail(user["email"], "Đặt lại mật khẩu - Sổ Chi Tiêu",
                              f"Tên đăng nhập: {user['username']}\n"
                              f"Bấm vào link để đặt lại mật khẩu (hạn 30 phút):\n{link}")
                except Exception:
                    app.logger.exception("Gửi mail thất bại")
            # Luôn báo giống nhau để không lộ email nào đã đăng ký
            flash("Nếu email đã đăng ký, bạn sẽ nhận được thư hướng dẫn.", "info")
            return redirect(url_for("login"))
        return render_template("forgot.html")

    @app.route("/reset/<token>", methods=["GET", "POST"])
    def reset(token):
        db = get_db()
        try:
            uid, tail = signer.loads(token, max_age=1800)
        except BadData:
            uid, tail = None, None
        user = db.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
        if not user or user["password_hash"][-16:] != tail:
            flash("Link không hợp lệ hoặc đã hết hạn.", "danger")
            return redirect(url_for("forgot"))
        if request.method == "POST":
            password = request.form.get("password", "")
            if len(password) < 6 or password != request.form.get("confirm"):
                flash("Mật khẩu cần ít nhất 6 ký tự và phải khớp nhau.", "danger")
            else:
                with db:
                    db.execute("UPDATE users SET password_hash = ? WHERE id = ?",
                               (generate_password_hash(password), uid))
                session.clear()
                flash("Đã đổi mật khẩu. Hãy đăng nhập.", "success")
                return redirect(url_for("login"))
        return render_template("reset.html")