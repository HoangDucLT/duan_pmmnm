"""Nghiệp vụ hạn mức chi tiêu, thống kê Chart.js và xuất báo cáo CSV (Giai đoạn 3/3)."""
import calendar
import csv
import io
from datetime import date, datetime

from flask import (Response, flash, redirect, render_template, request,
                   session, url_for, jsonify)

from database import get_db
from transactions import MAX_AMOUNT, build_filter_query, format_vnd


def _parse_month(value):
    """Kiểm tra chuỗi tháng dạng YYYY-MM, nếu rỗng/sai thì trả về tháng hiện tại."""
    if value:
        try:
            dt = datetime.strptime(value.strip(), "%Y-%m")
            return dt.strftime("%Y-%m")
        except ValueError:
            pass
    return date.today().strftime("%Y-%m")


def _month_label(month_year):
    """Chuyển 'YYYY-MM' thành 'MM/YYYY'."""
    year, month = month_year.split("-")
    return f"{month}/{year}"


def _last_n_months(end_month_year, n=6):
    """Trả về danh sách n tháng liên tiếp dạng YYYY-MM kết thúc tại end_month_year."""
    year, month = map(int, end_month_year.split("-"))
    months = []
    for i in range(n - 1, -1, -1):
        m = month - i
        y = year
        while m <= 0:
            m += 12
            y -= 1
        months.append(f"{y:04d}-{m:02d}")
    return months


def _csv_safe(value):
    """Chống CSV formula injection khi mở bằng Excel."""
    text = "" if value is None else str(value)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text


def _get_statistics_data(db, user_id, month_year):
    """Tổng hợp dữ liệu thống kê cho trang /statistics và API /api/statistics."""
    # Tổng thu / chi trong tháng được chọn
    totals = dict(db.execute(
        """
        SELECT type, COALESCE(SUM(amount), 0)
        FROM transactions
        WHERE user_id = ? AND substr(date, 1, 7) = ?
        GROUP BY type
        """,
        (user_id, month_year),
    ).fetchall())
    income = totals.get("income", 0)
    expense = totals.get("expense", 0)
    balance = income - expense

    # Cơ cấu chi tiêu theo danh mục trong tháng
    cat_rows = db.execute(
        """
        SELECT c.name AS category, COALESCE(SUM(t.amount), 0) AS amount
        FROM transactions t
        JOIN categories c ON c.id = t.category_id AND c.user_id = t.user_id
        WHERE t.user_id = ? AND t.type = 'expense' AND substr(t.date, 1, 7) = ?
        GROUP BY c.id, c.name
        HAVING amount > 0
        ORDER BY amount DESC, c.name ASC
        """,
        (user_id, month_year),
    ).fetchall()

    category_breakdown = []
    for row in cat_rows:
        pct = round((row["amount"] / expense) * 100, 1) if expense > 0 else 0.0
        category_breakdown.append({
            "category": row["category"],
            "amount": row["amount"],
            "percent": pct,
        })

    # So sánh Thu - Chi 6 tháng gần nhất (kết thúc ở tháng được chọn)
    months = _last_n_months(month_year, 6)
    placeholders = ",".join("?" for _ in months)
    monthly_rows = db.execute(
        f"""
        SELECT substr(date, 1, 7) AS ym, type, COALESCE(SUM(amount), 0) AS total
        FROM transactions
        WHERE user_id = ? AND substr(date, 1, 7) IN ({placeholders})
        GROUP BY ym, type
        """,
        [user_id, *months],
    ).fetchall()

    monthly_map = {m: {"income": 0, "expense": 0} for m in months}
    for row in monthly_rows:
        if row["ym"] in monthly_map and row["type"] in ("income", "expense"):
            monthly_map[row["ym"]][row["type"]] = row["total"]

    return {
        "month": month_year,
        "month_label": _month_label(month_year),
        "summary": {
            "income": income,
            "expense": expense,
            "balance": balance,
            "saving_rate": round((balance / income) * 100, 1) if income > 0 else 0.0,
        },
        "category_breakdown": category_breakdown,
        "monthly_comparison": {
            "months": months,
            "labels": [_month_label(m) for m in months],
            "income": [monthly_map[m]["income"] for m in months],
            "expense": [monthly_map[m]["expense"] for m in months],
        },
    }


def _get_budget_overview(db, user_id, month_year):
    """Lấy danh sách hạn mức chi tiêu và số tiền đã tiêu theo từng danh mục chi."""
    rows = db.execute(
        """
        SELECT c.id AS category_id,
               c.name AS category_name,
               b.id AS budget_id,
               COALESCE(b.amount_limit, 0) AS amount_limit,
               COALESCE((
                   SELECT SUM(t.amount)
                   FROM transactions t
                   WHERE t.user_id = c.user_id
                     AND t.category_id = c.id
                     AND t.type = 'expense'
                     AND substr(t.date, 1, 7) = ?
               ), 0) AS spent
        FROM categories c
        LEFT JOIN budgets b
               ON b.category_id = c.id
              AND b.user_id = c.user_id
              AND b.month_year = ?
        WHERE c.user_id = ? AND c.type = 'expense'
        ORDER BY (b.id IS NULL) ASC, c.id ASC
        """,
        (month_year, month_year, user_id),
    ).fetchall()

    items = []
    total_limit = 0
    total_spent_budgeted = 0
    total_spent_all = 0
    over_count = 0
    warning_count = 0

    for r in rows:
        limit = r["amount_limit"]
        spent = r["spent"]
        total_spent_all += spent

        if limit > 0:
            total_limit += limit
            total_spent_budgeted += spent
            percent = round((spent / limit) * 100, 1)
            bar_width = min(percent, 100)
            remaining = limit - spent
            if percent >= 100:
                status = "danger"
                bar_class = "bg-danger"
                over_count += 1
            elif percent >= 80:
                status = "warning"
                bar_class = "bg-warning"
                warning_count += 1
            else:
                status = "success"
                bar_class = "bg-success"
        else:
            percent = 0
            bar_width = 0
            remaining = 0
            status = "none"
            bar_class = "bg-secondary"

        items.append({
            "category_id": r["category_id"],
            "category_name": r["category_name"],
            "budget_id": r["budget_id"],
            "amount_limit": limit,
            "spent": spent,
            "remaining": remaining,
            "percent": percent,
            "bar_width": bar_width,
            "status": status,
            "bar_class": bar_class,
        })

    overall_percent = round((total_spent_budgeted / total_limit) * 100, 1) if total_limit > 0 else 0
    summary = {
        "total_limit": total_limit,
        "total_spent_budgeted": total_spent_budgeted,
        "total_spent_all": total_spent_all,
        "overall_percent": overall_percent,
        "over_count": over_count,
        "warning_count": warning_count,
        "budgeted_count": sum(1 for x in items if x["budget_id"] is not None),
    }
    return items, summary


def init_reports(app, login_required):
    """Đăng ký các route hạn mức, thống kê, API JSON và xuất CSV."""

    # ---------- Hạn mức chi tiêu (Budgeting) ----------
    @app.route("/budgets")
    @login_required
    def budgets():
        db, uid = get_db(), session["user_id"]
        month_year = _parse_month(request.args.get("month"))
        items, summary = _get_budget_overview(db, uid, month_year)
        return render_template(
            "budgets.html",
            month=month_year,
            month_label=_month_label(month_year),
            items=items,
            summary=summary,
        )

    @app.route("/budgets/save", methods=["POST"])
    @login_required
    def budget_save():
        db, uid = get_db(), session["user_id"]
        month_year = _parse_month(request.form.get("month_year"))
        raw_cat = request.form.get("category_id", "").strip()
        raw_limit = request.form.get("amount_limit", "").strip()
        raw_scale = request.form.get("amount_scale", "1").strip()
        scale = 1000 if raw_scale == "1000" else 1

        try:
            category_id = int(raw_cat)
        except ValueError:
            flash("Vui lòng chọn danh mục chi tiêu hợp lệ.", "danger")
            return redirect(url_for("budgets", month=month_year))

        cat = db.execute(
            "SELECT id, name FROM categories WHERE id = ? AND user_id = ? AND type = 'expense'",
            (category_id, uid),
        ).fetchone()
        if not cat:
            flash("Danh mục không tồn tại hoặc không phải danh mục chi.", "danger")
            return redirect(url_for("budgets", month=month_year))

        cleaned_limit = raw_limit.replace(".", "").replace(",", "").replace(" ", "")
        if not cleaned_limit.isdigit():
            flash("Hạn mức phải là số nguyên dương.", "danger")
            return redirect(url_for("budgets", month=month_year))

        amount_limit = int(cleaned_limit) * scale
        if amount_limit <= 0:
            flash("Hạn mức phải lớn hơn 0.", "danger")
            return redirect(url_for("budgets", month=month_year))
        if amount_limit > MAX_AMOUNT:
            flash("Hạn mức vượt quá giới hạn cho phép.", "danger")
            return redirect(url_for("budgets", month=month_year))

        with db:
            db.execute(
                """
                INSERT INTO budgets (user_id, category_id, amount_limit, month_year)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(user_id, category_id, month_year)
                DO UPDATE SET amount_limit = excluded.amount_limit
                """,
                (uid, category_id, amount_limit, month_year),
            )

        flash(
            f"Đã lưu hạn mức {format_vnd(amount_limit)} cho \"{cat['name']}\" tháng {_month_label(month_year)}.",
            "success",
        )
        return redirect(url_for("budgets", month=month_year))

    @app.route("/budgets/<int:budget_id>/delete", methods=["POST"])
    @login_required
    def budget_delete(budget_id):
        db, uid = get_db(), session["user_id"]
        month_year = _parse_month(request.form.get("month_year"))
        with db:
            cur = db.execute(
                "DELETE FROM budgets WHERE id = ? AND user_id = ?",
                (budget_id, uid),
            )
        if cur.rowcount == 0:
            flash("Không tìm thấy hạn mức cần xóa.", "danger")
        else:
            flash("Đã xóa hạn mức chi tiêu.", "success")
        return redirect(url_for("budgets", month=month_year))

    # ---------- Thống kê & API biểu đồ Chart.js ----------
    @app.route("/statistics")
    @login_required
    def statistics():
        db, uid = get_db(), session["user_id"]
        month_year = _parse_month(request.args.get("month"))
        stats = _get_statistics_data(db, uid, month_year)
        return render_template(
            "statistics.html",
            month=month_year,
            month_label=_month_label(month_year),
            stats=stats,
        )

    @app.route("/api/statistics")
    @login_required
    def api_statistics():
        db, uid = get_db(), session["user_id"]
        month_year = _parse_month(request.args.get("month"))
        return jsonify(_get_statistics_data(db, uid, month_year))

    # ---------- Xuất báo cáo CSV (UTF-8 BOM cho Excel tiếng Việt) ----------
    @app.route("/transactions/export")
    @login_required
    def transactions_export():
        db, uid = get_db(), session["user_id"]

        # Hỗ trợ xuất theo tháng (?month=YYYY-MM) nếu không truyền khoảng ngày cụ thể
        raw_month = request.args.get("month", "").strip()
        args = request.args.to_dict(flat=True)
        filename_suffix = date.today().strftime("%Y%m%d")

        if raw_month and not args.get("start_date") and not args.get("end_date"):
            month_year = _parse_month(raw_month)
            year, month = map(int, month_year.split("-"))
            last_day = calendar.monthrange(year, month)[1]
            args["start_date"] = f"{month_year}-01"
            args["end_date"] = f"{month_year}-{last_day:02d}"
            filename_suffix = month_year
        elif args.get("start_date") or args.get("end_date"):
            s = args.get("start_date") or "tu_dau"
            e = args.get("end_date") or "den_nay"
            filename_suffix = f"{s}_{e}"

        where_sql, params, _, _ = build_filter_query(uid, args)
        rows = db.execute(
            f"""
            SELECT t.id, t.date, t.type, c.name AS category_name, t.amount, t.note
            FROM transactions t
            JOIN categories c ON c.id = t.category_id AND c.user_id = t.user_id
            WHERE {where_sql}
            ORDER BY t.date DESC, t.id DESC
            """,
            params,
        ).fetchall()

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["ID", "Ngày", "Loại", "Danh mục", "Số tiền (VNĐ)", "Ghi chú"])
        for r in rows:
            tx_type_label = "Thu" if r["type"] == "income" else "Chi"
            writer.writerow([
                r["id"],
                r["date"],
                tx_type_label,
                _csv_safe(r["category_name"]),
                r["amount"],
                _csv_safe(r["note"] or ""),
            ])

        csv_bytes = output.getvalue().encode("utf-8-sig")
        filename = f"bao_cao_chi_tieu_{filename_suffix}.csv"
        return Response(
            csv_bytes,
            mimetype="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
