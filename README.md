# Sổ Chi Tiêu — Ứng dụng Web Quản lý Chi tiêu Cá nhân

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.x-000000?logo=flask&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-3-003B57?logo=sqlite&logoColor=white)
![Bootstrap](https://img.shields.io/badge/Bootstrap-5.3-7952B3?logo=bootstrap&logoColor=white)
![Chart.js](https://img.shields.io/badge/Chart.js-4.4-FF6384?logo=chartdotjs&logoColor=white)
![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)

Ứng dụng web quản lý tài chính cá nhân mã nguồn mở, đồ án môn **Phần mềm Mã nguồn mở** (nhóm 3 thành viên). Hỗ trợ ghi chép thu/chi, quản lý danh mục, đặt hạn mức theo tháng với cảnh báo trực quan, biểu đồ thống kê tương tác và xuất báo cáo CSV chuẩn Excel tiếng Việt.

---

## Tính năng

### Giai đoạn 1 — Xác thực & Tổng quan
- [x] Đăng ký, đăng nhập, đăng xuất (mật khẩu băm bằng Werkzeug, bảo vệ CSRF cho mọi form `POST`)
- [x] Quên mật khẩu qua email Gmail (token có thời hạn 30 phút, tự vô hiệu sau khi đổi mật khẩu)
- [x] Đăng nhập bằng tài khoản Google (OAuth 2.0 / OpenID Connect với Authlib)
- [x] Trang tổng quan (`/`): tổng thu, tổng chi, chênh lệch tháng hiện tại và 5 giao dịch gần nhất

### Giai đoạn 2 — Giao dịch & Danh mục
- [x] Thêm, sửa, xóa giao dịch thu/chi kèm xác nhận modal và kiểm tra hợp lệ dữ liệu
- [x] Quản lý danh mục thu/chi cá nhân (chặn trùng tên, chặn xóa khi đang có giao dịch/hạn mức)
- [x] Tìm kiếm thông minh (hỗ trợ tiếng Việt không dấu, theo ghi chú, danh mục, số tiền) & lọc đa điều kiện

### Giai đoạn 3 — Thống kê, Hạn mức & Báo cáo
- [x] Biểu đồ tròn (**Doughnut Chart** — Chart.js): cơ cấu chi tiêu theo danh mục trong tháng được chọn
- [x] Biểu đồ cột (**Bar Chart** — Chart.js): so sánh Tổng Thu và Tổng Chi 6 tháng gần nhất
- [x] API JSON `/api/statistics?month=YYYY-MM` cung cấp dữ liệu động cho biểu đồ
- [x] Đặt hạn mức chi tiêu theo tháng cho từng danh mục chi (bảng `budgets`)
- [x] Thanh tiến độ Bootstrap Progress Bar cảnh báo theo ngưỡng: Xanh (`< 80%`), Vàng (`80% – 99%`), Đỏ + thông báo cảnh báo (`>= 100%`)
- [x] Xuất báo cáo CSV chuẩn **UTF-8 BOM** (mở trực tiếp bằng Microsoft Excel không lỗi font tiếng Việt), hỗ trợ xuất theo tháng hoặc theo đúng bộ lọc hiện tại

---

## Công nghệ sử dụng

- **Backend:** Python 3.10+, Flask 3.x, SQLite 3, Authlib, python-dotenv
- **Frontend:** HTML5, CSS3, Bootstrap 5.3, Bootstrap Icons, Chart.js 4.4 (CDN)
- **Bảo mật:** CSRF token, `PRAGMA foreign_keys = ON`, truy vấn SQL tham số hóa, chống CSV formula injection, quản lý bí mật qua `.env`

---

## Hướng dẫn cài đặt và chạy

### 1. Clone repository
```bash
git clone https://github.com/HoangDucLT/duan_pmmnm.git
cd duan_pmmnm
```

### 2. Tạo và kích hoạt môi trường ảo
```bash
python -m venv venv

# Windows (CMD / PowerShell)
venv\Scripts\activate

# Windows (Git Bash)
# source venv/Scripts/activate

# macOS / Linux
# source venv/bin/activate
```

### 3. Cài đặt thư viện
```bash
pip install -r requirements.txt
```

### 4. (Tùy chọn) Cấu hình biến môi trường `.env`
Nếu muốn sử dụng **Đăng nhập Google** và **Quên mật khẩu qua Gmail**, tạo file `.env` ở thư mục gốc và điền:

| Biến | Ý nghĩa |
|---|---|
| `SECRET_KEY` | Khóa bí mật Flask (nếu bỏ trống app tự sinh vào `instance/secret_key`) |
| `BASE_URL` | URL gốc của ứng dụng (mặc định: `http://127.0.0.1:5000`) |
| `MAIL_USERNAME` | Gmail dùng để gửi thư đặt lại mật khẩu |
| `MAIL_PASSWORD` | Mật khẩu ứng dụng (App Password) của Gmail |
| `GOOGLE_CLIENT_ID` | Client ID trên Google Cloud Console |
| `GOOGLE_CLIENT_SECRET` | Client Secret trên Google Cloud Console |

- **Authorized redirect URI:** `http://127.0.0.1:5000/login/google/callback`
- **Lưu ý:** Tuyệt đối **không commit file `.env`** lên GitHub (đã được thêm sẵn vào `.gitignore`).

### 5. Chạy ứng dụng
```bash
python app.py
```
Mở trình duyệt tại địa chỉ: `http://127.0.0.1:5000`  
Cơ sở dữ liệu SQLite sẽ được tự động khởi tạo tại `instance/chi_tieu.db`.

---

## Cấu trúc thư mục

```text
duan_pmmnm/
├── app.py                     # Khởi tạo Flask app, xác thực, CSRF, trang tổng quan
├── auth_extra.py              # Đăng nhập Google OAuth và quên mật khẩu qua Gmail
├── database.py                # Kết nối SQLite, schema 4 bảng chính, chuẩn hóa tiếng Việt
├── transactions.py            # CRUD giao dịch, danh mục, bộ lọc & tìm kiếm không dấu
├── reports.py                 # Hạn mức chi tiêu, thống kê, API JSON & xuất báo cáo CSV
├── requirements.txt           # Danh sách thư viện Python cần thiết
├── static/
│   └── css/
│       └── style.css          # CSS tùy chỉnh (màu chủ đạo, thẻ tóm tắt, biểu đồ, hạn mức)
├── templates/
│   ├── base.html              # Layout chung (navbar, flash messages, Bootstrap 5)
│   ├── dashboard.html         # Trang tổng quan
│   ├── login.html             # Đăng nhập
│   ├── register.html          # Đăng ký
│   ├── forgot.html            # Quên mật khẩu
│   ├── reset.html             # Đặt lại mật khẩu
│   ├── transactions.html      # Danh sách giao dịch, bộ lọc & nút xuất CSV
│   ├── transaction_form.html  # Form thêm / sửa giao dịch
│   ├── categories.html        # Quản lý danh mục thu / chi
│   ├── budgets.html           # Đặt hạn mức chi tiêu & thanh tiến độ cảnh báo
│   └── statistics.html        # Biểu đồ Chart.js (Doughnut & Bar) + bảng tỷ trọng
├── CONTRIBUTING.md            # Hướng dẫn đóng góp mã nguồn
├── LICENSE                    # Giấy phép MIT
└── README.md                  # Tài liệu dự án
```

---

## API Endpoints chính

| Phương thức | Đường dẫn | Mô tả |
|---|---|---|
| `GET` | `/` | Trang tổng quan (yêu cầu đăng nhập) |
| `GET/POST` | `/transactions` | Danh sách giao dịch & lọc/tìm kiếm |
| `GET` | `/transactions/export` | Xuất CSV (UTF-8 BOM) theo `?month=YYYY-MM` hoặc bộ lọc hiện tại |
| `GET` | `/budgets` | Trang hạn mức chi tiêu theo `?month=YYYY-MM` |
| `POST` | `/budgets/save` | Thêm hoặc cập nhật hạn mức theo danh mục & tháng |
| `POST` | `/budgets/<id>/delete` | Xóa hạn mức chi tiêu |
| `GET` | `/statistics` | Trang thống kê biểu đồ Chart.js |
| `GET` | `/api/statistics?month=YYYY-MM` | Trả về dữ liệu JSON cho Doughnut Chart & Bar Chart |

---

## Thành viên đóng góp

| Thành viên | Vai trò / Phụ trách |
|---|---|
| **Dang (Quang)** | Giai đoạn 1: Xác thực người dùng, đăng nhập Google, quên mật khẩu qua Gmail, trang tổng quan |
| **Nguyễn Văn Khoa (`nguyenkhoa205`)** | Giai đoạn 2: CRUD giao dịch thu/chi, quản lý danh mục, bộ lọc & tìm kiếm tiếng Việt không dấu |
| **Hoàng Đức (`HoangDucLT`)** | Giai đoạn 3: Biểu đồ thống kê Chart.js, hạn mức & cảnh báo, xuất báo cáo CSV, tài liệu mã nguồn mở |

---

## Đóng góp

Mọi đóng góp (báo lỗi, đề xuất tính năng, Pull Request) đều được hoan nghênh! Vui lòng xem chi tiết quy trình tại [CONTRIBUTING.md](CONTRIBUTING.md).

## Giấy phép

Dự án được phát hành theo giấy phép [MIT License](LICENSE).
