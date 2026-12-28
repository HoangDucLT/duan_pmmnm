# Sổ Chi Tiêu - Quản lý Chi tiêu Cá nhân
Đồ án môn Phần mềm Mã nguồn mở (nhóm 3 người).
## Tính năng
- [x] Đăng ký, đăng nhập, đăng xuất
- [x] Quên mật khẩu (gửi link qua Gmail)
- [x] Đăng nhập bằng Google
- [x] Trang tổng quan
- [ ] Giao dịch và hạn mức
- [ ] Thống kê

## Công nghệ
Python (Flask), SQLite3, Authlib, HTML5, CSS3, Bootstrap 5.

## Cài đặt và chạy
```bash
git clone https://github.com/HoangDucLT/duan_pmmnm.git
cd duan_pmmnm
python -m venv venv
venv\Scripts\activate          # Windows (CMD, PowerShell)
# source venv/Scripts/activate # Windows (Git Bash)
# source venv/bin/activate     # macOS / Linux
pip install -r requirements.txt
python app.py
```
Mở http://127.0.0.1:5000. Cơ sở dữ liệu được tự tạo trong `instance/`.

## Cấu hình Gmail và Google để đăng nhập bằng gmail và sử dụng quên mật khẩu
Tạo `.env` rồi điền:

| Biến | Ý nghĩa |
|---|---|
| `MAIL_USERNAME` | Gmail dùng để gửi thư |
| `MAIL_PASSWORD` | Mật khẩu ứng dụng của Gmail |
| `GOOGLE_CLIENT_ID` | Client ID trên Google Cloud |
| `GOOGLE_CLIENT_SECRET` | Client secret trên Google Cloud |

Authorized redirect URI: `http://127.0.0.1:5000/login/google/callback`

**Không đưa file `.env` lên GitHub.**

## Giấy phép
[MIT](LICENSE)