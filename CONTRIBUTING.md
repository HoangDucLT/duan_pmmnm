# Hướng dẫn Đóng góp (Contributing Guide)

Cảm ơn bạn đã quan tâm và muốn đóng góp cho **Sổ Chi Tiêu**! Tài liệu này mô tả quy trình chuẩn để cộng tác, gửi báo lỗi và đóng góp mã nguồn hiệu quả.

---

## 1. Báo lỗi hoặc đề xuất tính năng

Trước khi tạo Issue mới, hãy kiểm tra xem vấn đề đó đã được báo cáo trước chưa trong mục **Issues**.

Khi mở Issue mới, vui lòng cung cấp:
- **Mô tả ngắn gọn** lỗi hoặc tính năng mong muốn.
- **Các bước tái hiện lỗi** (nếu là bug): URL, thao tác, kết quả thực tế vs kết quả mong đợi.
- **Môi trường:** Hệ điều hành, phiên bản Python, trình duyệt (nếu liên quan giao diện).
- Ảnh chụp màn hình hoặc log lỗi (lưu ý **xóa thông tin nhạy cảm** như mật khẩu, token, file `.env`).

---

## 2. Quy trình đóng góp mã nguồn (Fork → Branch → Pull Request)

### Bước 1: Fork repository
Bấm nút **Fork** ở góc trên bên phải của repository gốc để tạo bản sao về tài khoản GitHub của bạn.

### Bước 2: Clone repository về máy
```bash
git clone https://github.com/<ten-tai-khoan-cua-ban>/duan_pmmnm.git
cd duan_pmmnm
```

Thêm remote `upstream` để dễ đồng bộ code mới nhất từ repo gốc:
```bash
git remote add upstream https://github.com/HoangDucLT/duan_pmmnm.git
```

### Bước 3: Cài đặt môi trường phát triển
```bash
python -m venv venv
venv\Scripts\activate          # Windows (CMD / PowerShell)
# source venv/bin/activate     # macOS / Linux
pip install -r requirements.txt
```

### Bước 4: Tạo nhánh (branch) mới từ `main`
Không commit trực tiếp lên nhánh `main`. Hãy đặt tên nhánh rõ ràng theo quy ước:
- `feat/<ten-tinh-nang>`: Thêm tính năng mới (ví dụ: `feat/budget-alerts`)
- `fix/<ten-loi>`: Sửa lỗi (ví dụ: `fix/csv-encoding`)
- `docs/<noi-dung>`: Cập nhật tài liệu (ví dụ: `docs/update-readme`)
- `refactor/<pham-vi>`: Tối ưu code không đổi hành vi

```bash
git checkout main
git pull upstream main
git checkout -b feat/ten-tinh-nang
```

### Bước 5: Thực hiện thay đổi & kiểm tra
- Tuân thủ phong cách code hiện tại của dự án (PEP 8 cho Python, Bootstrap 5 cho giao diện).
- Giữ phạm vi thay đổi nhỏ, tập trung vào một mục tiêu duy nhất.
- Mọi form `POST` mới **bắt buộc** phải có `csrf_token`.
- Mọi truy vấn SQL phải dùng **tham số hóa (`?`)** và luôn lọc theo `user_id` của người dùng đang đăng nhập.
- **Không commit** file `.env`, `instance/`, `*.db`, `venv/`, hoặc `__pycache__/`.

### Bước 6: Commit theo quy ước rõ ràng
```bash
git status
git add <cac-file-da-sua>
git commit -m "feat: them bieu do co cau chi tieu theo danh muc"
```

Gợi ý tiền tố commit:
- `feat:` tính năng mới
- `fix:` sửa lỗi
- `docs:` tài liệu
- `style:` định dạng giao diện/CSS
- `refactor:` tái cấu trúc code
- `test:` bổ sung/cập nhật kiểm thử

### Bước 7: Push nhánh lên Fork & tạo Pull Request (PR)
```bash
git push origin feat/ten-tinh-nang
```
Sau đó mở trang GitHub repository gốc và chọn **Compare & pull request**. Trong mô tả PR, hãy nêu rõ:
1. Thay đổi này giải quyết vấn đề gì (gắn link Issue nếu có, ví dụ `Closes #12`).
2. Các file / chức năng chính bị ảnh hưởng.
3. Cách bạn đã kiểm thử thay đổi.
4. Ảnh chụp màn hình nếu có thay đổi về UI.

---

## 3. Quy tắc Review Code & Merge

- Mọi PR cần ít nhất **1 thành viên khác review** trước khi merge vào `main`.
- Nếu có comment góp ý, hãy chỉnh sửa trên cùng nhánh rồi `git push` để PR tự động cập nhật.
- Đảm bảo không còn merge conflict trước khi merge.

---

## 4. Quy tắc ứng xử (Code of Conduct)

- Tôn trọng, trao đổi mang tính xây dựng và hỗ trợ lẫn nhau.
- Không công kích cá nhân trong Issues hoặc Pull Requests.
- Giữ không gian cộng tác chuyên nghiệp, cởi mở với người mới.

Cảm ơn bạn đã góp phần xây dựng **Sổ Chi Tiêu**!
