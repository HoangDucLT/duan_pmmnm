"""Nghiệp vụ giao dịch thu/chi và quản lý danh mục (Giai đoạn 2/3)."""
import sqlite3
from datetime import date, datetime

from flask import flash, redirect, render_template, request, session, url_for

from database import get_db, normalize_vi

MAX_AMOUNT = 999_999_999_999  # Giới hạn an toàn (< 1 triệu tỷ VNĐ)
VALID_TYPES = ("income", "expense")
CATEGORY_ICONS = {
    "Ăn uống": "cup-hot",
    "Di chuyển": "bus-front",
    "Giải trí": "controller",
    "Mua sắm": "bag",
    "Hóa đơn": "receipt",
    "Lương": "cash-stack",
    "Thưởng": "gift",
    "Thu nhập khác": "piggy-bank",
}


def format_vnd(amount):
    """Định dạng số nguyên VNĐ theo kiểu Việt Nam: 150000 -> '150.000 ₫'."""
    value = int(amount or 0)
    return f"{value:,}".replace(",", ".") + " ₫"


def _parse_date(value):
    """Kiểm tra chuỗi ngày dạng YYYY-MM-DD, hợp lệ thì trả về chính nó."""
    if not value:
        return ""
    try:
        datetime.strptime(value, "%Y-%m-%d")
        return value
    except ValueError:
        return None


def _escape_like(text):
    """Escape ký tự đại diện SQL LIKE để tìm kiếm chuỗi nguyên văn."""
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def build_filter_query(user_id, args):
    """Xây dựng điều kiện WHERE tham số hóa từ query params (tái sử dụng cho Thống kê/Báo cáo).

    Trả về tuple: (where_sql, params, filters_dict, warnings_list)
    """
    conditions = ["t.user_id = ?"]
    params = [user_id]
    warnings = []

    raw_start = args.get("start_date", "").strip()
    raw_end = args.get("end_date", "").strip()
    raw_type = args.get("type", "").strip()
    raw_cat = args.get("category_id", "").strip()
    raw_note_status = args.get("note_status", "").strip()
    raw_q = args.get("q", "").strip()

    start_date = _parse_date(raw_start)
    if start_date is None:
        warnings.append("Ngày bắt đầu không hợp lệ nên đã được bỏ qua.")
        start_date = ""
    elif start_date:
        conditions.append("t.date >= ?")
        params.append(start_date)

    end_date = _parse_date(raw_end)
    if end_date is None:
        warnings.append("Ngày kết thúc không hợp lệ nên đã được bỏ qua.")
        end_date = ""
    elif end_date:
        conditions.append("t.date <= ?")
        params.append(end_date)

    if start_date and end_date and start_date > end_date:
        warnings.append("Từ ngày lớn hơn Đến ngày, vui lòng kiểm tra lại khoảng thời gian.")

    tx_type = raw_type if raw_type in VALID_TYPES else ""
    if tx_type:
        conditions.append("t.type = ?")
        params.append(tx_type)

    category_id = ""
    if raw_cat:
        try:
            cat_int = int(raw_cat)
            if cat_int > 0:
                conditions.append("t.category_id = ?")
                params.append(cat_int)
                category_id = str(cat_int)
        except ValueError:
            warnings.append("Danh mục lọc không hợp lệ nên đã được bỏ qua.")

    note_status = raw_note_status if raw_note_status in ("has", "empty") else ""
    if note_status == "has":
        conditions.append("TRIM(COALESCE(t.note, '')) != ''")
    elif note_status == "empty":
        conditions.append("TRIM(COALESCE(t.note, '')) = ''")

    if raw_q:
        # Tìm thông minh: ghi chú + tên danh mục (chữ thường, không dấu) + số tiền (nếu nhập số)
        like_q = f"%{_escape_like(normalize_vi(raw_q))}%"
        or_clauses = [
            "vn_normalize(COALESCE(t.note, '')) LIKE ? ESCAPE '\\'",
            "vn_normalize(c.name) LIKE ? ESCAPE '\\'",
        ]
        params.extend([like_q, like_q])

        cleaned_num = raw_q.replace(".", "").replace(",", "").replace(" ", "")
        if cleaned_num.isdigit():
            or_clauses.append("CAST(t.amount AS TEXT) LIKE ?")
            params.append(f"%{cleaned_num}%")

        conditions.append("(" + " OR ".join(or_clauses) + ")")

    filters = {
        "start_date": start_date,
        "end_date": end_date,
        "type": tx_type,
        "category_id": category_id,
        "note_status": note_status,
        "q": raw_q,
    }
    has_filters = any(filters.values())
    filters["has_filters"] = has_filters

    return " AND ".join(conditions), params, filters, warnings


def _validate_transaction_form(db, user_id, form):
    """Kiểm tra dữ liệu thêm/sửa giao dịch. Trả về (data_dict, error_msg)."""
    tx_type = form.get("type", "").strip()
    raw_cat = form.get("category_id", "").strip()
    raw_amount = form.get("amount", "").strip()
    raw_scale = form.get("amount_scale", "1").strip()
    scale = 1000 if raw_scale == "1000" else 1
    raw_date = form.get("date", "").strip()
    note = form.get("note", "").strip()[:255]

    data = {
        "type": tx_type if tx_type in VALID_TYPES else "expense",
        "category_id": raw_cat,
        "amount": raw_amount,
        "amount_scale": str(scale),
        "date": raw_date or date.today().isoformat(),
        "note": note,
    }

    if tx_type not in VALID_TYPES:
        return data, "Loại giao dịch không hợp lệ."

    try:
        category_id = int(raw_cat)
    except ValueError:
        return data, "Vui lòng chọn danh mục hợp lệ."

    category = db.execute(
        "SELECT id, type FROM categories WHERE id = ? AND user_id = ?",
        (category_id, user_id),
    ).fetchone()
    if not category:
        return data, "Danh mục không tồn tại hoặc không thuộc tài khoản của bạn."
    if category["type"] != tx_type:
        return data, "Danh mục không khớp với loại giao dịch Thu/Chi đã chọn."

    # Cho phép người dùng nhập kèm dấu chấm/phẩy/khoảng trắng (vd: 150.000 hoặc 50 với scale=1000)
    cleaned_amount = raw_amount.replace(".", "").replace(",", "").replace(" ", "")
    if not cleaned_amount.isdigit():
        return data, "Số tiền phải là số nguyên dương."
    amount = int(cleaned_amount) * scale
    if amount <= 0:
        return data, "Số tiền phải lớn hơn 0."
    if amount > MAX_AMOUNT:
        return data, "Số tiền vượt quá giới hạn cho phép."

    parsed_date = _parse_date(raw_date)
    if not parsed_date:
        return data, "Ngày giao dịch không hợp lệ (định dạng YYYY-MM-DD)."

    return {
        "type": tx_type,
        "category_id": category_id,
        "amount": amount,
        "date": parsed_date,
        "note": note,
    }, None


def _get_user_categories(db, user_id):
    return db.execute(
        "SELECT id, name, type FROM categories WHERE user_id = ? ORDER BY type, id",
        (user_id,),
    ).fetchall()


def init_transactions(app, login_required):
    """Đăng ký các route giao dịch và danh mục lên app Flask (giữ nguyên tên endpoint)."""
    app.jinja_env.filters["vnd"] = format_vnd
    app.jinja_env.globals["category_icons"] = CATEGORY_ICONS

    @app.route("/transactions")
    @login_required
    def transactions():
        db, uid = get_db(), session["user_id"]
        where_sql, params, filters, warnings = build_filter_query(uid, request.args)
        for msg in warnings:
            flash(msg, "warning")

        rows = db.execute(
            f"""
            SELECT t.id, t.category_id, t.amount, t.type, t.date, t.note,
                   c.name AS category_name
            FROM transactions t
            JOIN categories c ON c.id = t.category_id AND c.user_id = t.user_id
            WHERE {where_sql}
            ORDER BY t.date DESC, t.id DESC
            """,
            params,
        ).fetchall()

        # Tính tổng thu, tổng chi, số dư theo đúng kết quả bộ lọc hiện tại
        # JOIN categories để dùng chung where_sql khi lọc theo tên danh mục (c.name)
        totals = dict(db.execute(
            f"""
            SELECT t.type, COALESCE(SUM(t.amount), 0)
            FROM transactions t
            JOIN categories c ON c.id = t.category_id AND c.user_id = t.user_id
            WHERE {where_sql}
            GROUP BY t.type
            """,
            params,
        ).fetchall())

        summary = {
            "income": totals.get("income", 0),
            "expense": totals.get("expense", 0),
            "count": len(rows),
        }
        summary["balance"] = summary["income"] - summary["expense"]

        categories = _get_user_categories(db, uid)
        return render_template(
            "transactions.html",
            transactions=rows,
            categories=categories,
            filters=filters,
            summary=summary,
        )

    @app.route("/transactions/new", methods=["GET", "POST"])
    @login_required
    def transaction_new():
        db, uid = get_db(), session["user_id"]
        categories = _get_user_categories(db, uid)

        if request.method == "POST":
            data, error = _validate_transaction_form(db, uid, request.form)
            if error:
                flash(error, "danger")
                return render_template(
                    "transaction_form.html",
                    mode="create",
                    categories=categories,
                    form_data=data,
                )
            with db:
                db.execute(
                    """
                    INSERT INTO transactions (user_id, category_id, amount, type, date, note)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (uid, data["category_id"], data["amount"], data["type"], data["date"], data["note"]),
                )
            flash("Đã thêm giao dịch mới.", "success")
            return redirect(url_for("transactions"))

        default_type = request.args.get("type", "expense")
        if default_type not in VALID_TYPES:
            default_type = "expense"
        form_data = {
            "type": default_type,
            "category_id": "",
            "amount": "",
            "amount_scale": "1000",
            "date": date.today().isoformat(),
            "note": "",
        }
        return render_template(
            "transaction_form.html",
            mode="create",
            categories=categories,
            form_data=form_data,
        )

    @app.route("/transactions/<int:tx_id>/edit", methods=["GET", "POST"])
    @login_required
    def transaction_edit(tx_id):
        db, uid = get_db(), session["user_id"]
        tx = db.execute(
            """
            SELECT id, category_id, amount, type, date, note
            FROM transactions
            WHERE id = ? AND user_id = ?
            """,
            (tx_id, uid),
        ).fetchone()
        if not tx:
            flash("Không tìm thấy giao dịch hoặc bạn không có quyền chỉnh sửa.", "danger")
            return redirect(url_for("transactions"))

        categories = _get_user_categories(db, uid)

        if request.method == "POST":
            data, error = _validate_transaction_form(db, uid, request.form)
            if error:
                flash(error, "danger")
                return render_template(
                    "transaction_form.html",
                    mode="edit",
                    tx_id=tx_id,
                    categories=categories,
                    form_data=data,
                )
            with db:
                db.execute(
                    """
                    UPDATE transactions
                    SET category_id = ?, amount = ?, type = ?, date = ?, note = ?
                    WHERE id = ? AND user_id = ?
                    """,
                    (data["category_id"], data["amount"], data["type"], data["date"], data["note"], tx_id, uid),
                )
            flash("Đã cập nhật giao dịch.", "success")
            return redirect(url_for("transactions"))

        # Nếu số tiền chia hết cho 1.000 thì tách sẵn đuôi .000 để người dùng sửa nhanh
        if tx["amount"] % 1000 == 0:
            display_amount = str(tx["amount"] // 1000)
            amount_scale = "1000"
        else:
            display_amount = str(tx["amount"])
            amount_scale = "1"

        form_data = {
            "type": tx["type"],
            "category_id": str(tx["category_id"]),
            "amount": display_amount,
            "amount_scale": amount_scale,
            "date": tx["date"],
            "note": tx["note"] or "",
        }
        return render_template(
            "transaction_form.html",
            mode="edit",
            tx_id=tx_id,
            categories=categories,
            form_data=form_data,
        )

    @app.route("/transactions/<int:tx_id>/delete", methods=["POST"])
    @login_required
    def transaction_delete(tx_id):
        db, uid = get_db(), session["user_id"]
        with db:
            cur = db.execute(
                "DELETE FROM transactions WHERE id = ? AND user_id = ?",
                (tx_id, uid),
            )
        if cur.rowcount == 0:
            flash("Không tìm thấy giao dịch hoặc bạn không có quyền xóa.", "danger")
        else:
            flash("Đã xóa giao dịch.", "success")
        return redirect(url_for("transactions"))

    @app.route("/categories")
    @login_required
    def categories():
        db, uid = get_db(), session["user_id"]
        rows = db.execute(
            """
            SELECT c.id, c.name, c.type,
                   (SELECT COUNT(*) FROM transactions t
                    WHERE t.category_id = c.id AND t.user_id = c.user_id) AS tx_count,
                   (SELECT COUNT(*) FROM budgets b
                    WHERE b.category_id = c.id AND b.user_id = c.user_id) AS budget_count
            FROM categories c
            WHERE c.user_id = ?
            ORDER BY c.type, c.id
            """,
            (uid,),
        ).fetchall()
        expense_cats = [r for r in rows if r["type"] == "expense"]
        income_cats = [r for r in rows if r["type"] == "income"]
        return render_template(
            "categories.html",
            expense_cats=expense_cats,
            income_cats=income_cats,
        )

    @app.route("/categories/add", methods=["POST"])
    @login_required
    def category_add():
        db, uid = get_db(), session["user_id"]
        name = request.form.get("name", "").strip()
        cat_type = request.form.get("type", "").strip()

        if not name:
            flash("Vui lòng nhập tên danh mục.", "danger")
        elif len(name) > 50:
            flash("Tên danh mục tối đa 50 ký tự.", "danger")
        elif cat_type not in VALID_TYPES:
            flash("Loại danh mục không hợp lệ.", "danger")
        else:
            existing_names = db.execute(
                "SELECT name FROM categories WHERE user_id = ? AND type = ?",
                (uid, cat_type),
            ).fetchall()
            if any(row["name"].casefold() == name.casefold() for row in existing_names):
                flash("Danh mục này đã tồn tại.", "warning")
            else:
                try:
                    with db:
                        db.execute(
                            "INSERT INTO categories (user_id, name, type) VALUES (?, ?, ?)",
                            (uid, name, cat_type),
                        )
                    flash(f"Đã thêm danh mục \"{name}\".", "success")
                except sqlite3.IntegrityError:
                    flash("Danh mục này đã tồn tại.", "warning")
        return redirect(url_for("categories"))

    @app.route("/categories/<int:cat_id>/edit", methods=["POST"])
    @login_required
    def category_edit(cat_id):
        db, uid = get_db(), session["user_id"]
        cat = db.execute(
            "SELECT id, name, type FROM categories WHERE id = ? AND user_id = ?",
            (cat_id, uid),
        ).fetchone()
        if not cat:
            flash("Không tìm thấy danh mục hoặc bạn không có quyền chỉnh sửa.", "danger")
            return redirect(url_for("categories"))

        new_name = request.form.get("name", "").strip()
        if not new_name:
            flash("Tên danh mục không được để trống.", "danger")
        elif len(new_name) > 50:
            flash("Tên danh mục tối đa 50 ký tự.", "danger")
        elif new_name == cat["name"]:
            flash("Tên danh mục chưa có thay đổi.", "info")
        else:
            other_names = db.execute(
                "SELECT name FROM categories WHERE user_id = ? AND type = ? AND id != ?",
                (uid, cat["type"], cat_id),
            ).fetchall()
            if any(row["name"].casefold() == new_name.casefold() for row in other_names):
                flash(f"Danh mục \"{new_name}\" đã tồn tại.", "warning")
            else:
                try:
                    with db:
                        db.execute(
                            "UPDATE categories SET name = ? WHERE id = ? AND user_id = ?",
                            (new_name, cat_id, uid),
                        )
                    flash(f"Đã đổi tên danh mục \"{cat['name']}\" thành \"{new_name}\".", "success")
                except sqlite3.IntegrityError:
                    flash(f"Danh mục \"{new_name}\" đã tồn tại.", "warning")
        return redirect(url_for("categories"))

    @app.route("/categories/<int:cat_id>/delete", methods=["POST"])
    @login_required
    def category_delete(cat_id):
        db, uid = get_db(), session["user_id"]
        cat = db.execute(
            """
            SELECT c.id, c.name,
                   (SELECT COUNT(*) FROM transactions t
                    WHERE t.category_id = c.id AND t.user_id = c.user_id) AS tx_count,
                   (SELECT COUNT(*) FROM budgets b
                    WHERE b.category_id = c.id AND b.user_id = c.user_id) AS budget_count
            FROM categories c
            WHERE c.id = ? AND c.user_id = ?
            """,
            (cat_id, uid),
        ).fetchone()

        if not cat:
            flash("Không tìm thấy danh mục hoặc bạn không có quyền xóa.", "danger")
            return redirect(url_for("categories"))

        if cat["tx_count"] > 0 or cat["budget_count"] > 0:
            reasons = []
            if cat["tx_count"] > 0:
                reasons.append(f"{cat['tx_count']} giao dịch")
            if cat["budget_count"] > 0:
                reasons.append(f"{cat['budget_count']} hạn mức")
            flash(
                f"Không thể xóa danh mục \"{cat['name']}\" vì đang được sử dụng bởi {' và '.join(reasons)}.",
                "warning",
            )
            return redirect(url_for("categories"))

        try:
            with db:
                db.execute(
                    "DELETE FROM categories WHERE id = ? AND user_id = ?",
                    (cat_id, uid),
                )
            flash(f"Đã xóa danh mục \"{cat['name']}\".", "success")
        except sqlite3.IntegrityError:
            flash("Không thể xóa danh mục đang được sử dụng.", "warning")
        return redirect(url_for("categories"))
