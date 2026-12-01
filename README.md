# auto-writer
lab.thuexemaynguyentu.com

## AUTO WRITER — LAB

Mục tiêu: tự động hóa nội dung hữu ích cho LAB bằng GitHub Actions, Qwen chạy CPU, Python, Excel Matrix và QA Gate. Không xây chatbot, không dùng API AI trả phí, không mua thêm hosting.

Website duy nhất: https://lab.thuexemaynguyentu.com/

### Luồng dự kiến
Excel Matrix → chọn một dòng hợp lệ → Qwen viết → QA → lưu bản nháp → đối chiếu WordPress → cập nhật checkpoint.

### Quy tắc
- Không tự động xuất bản trước khi chủ website duyệt quyền và QA thực tế.
- Kiểm tra bài đã có, ID/slug trùng, HOLD, intent và danh mục trước khi viết.
- Mỗi đoạn tối đa một internal link; 3–8 link liên quan khi phù hợp.
- Không bịa dữ liệu địa phương, giá, nguồn, tin thuê hoặc khả năng hoạt động của app.
- Nội dung phải có giá trị riêng; không đăng hàng loạt bài chỉ khác tên địa phương.
- Không sửa homepage, title/meta hiện có, permalink hoặc nội dung đã đăng.
- Không lưu mật khẩu trong repo; nếu cần kết nối WordPress, chỉ dùng GitHub Secrets và quyền tối thiểu.
- Repo private; kiểm tra hạn mức Actions miễn phí và không bật lịch tự động khi chưa đo chi phí.

### Checkpoint hiện tại (2026-12-02)
- [x] Khởi tạo repo và workflow `.github/workflows/phase1.yml`.
- [x] Thêm workflow thử Qwen CPU `.github/workflows/qwen-smoke.yml`.
- [ ] Xác minh kết quả chạy runner và Qwen thực tế.
- [ ] Nhập LAB-PSEO-MASTER-13420.xlsx; đối chiếu ID trùng và trạng thái WordPress.
- [ ] Kiểm thử một bài tiếng Việt, QA kỹ thuật và biên tập.
- [ ] Kết nối WordPress để tạo nháp sau khi được duyệt.
- [ ] Đo tốc độ, hạn mức và quyết định lịch chạy.

Trạng thái: TEST ONLY. Chưa có xác nhận Qwen chạy thành công; chưa bật Autopilot hoặc ghi vào WordPress.

### Cách kiểm thử
Vào Actions → Phase 1 - Runner smoke test hoặc Phase 2 - Local Qwen smoke → Run workflow. Đọc kết quả và log trước khi chuyển giai đoạn.
