# auto-writer
lab.thuexemaynguyentu.com

## AUTO WRITER — LAB

Mục tiêu: tự động hóa nội dung hữu ích cho LAB bằng GitHub Actions, Qwen chạy CPU, Python, Excel Matrix và QA Gate. Không xây chatbot, không dùng API AI trả phí, không mua thêm hosting.

Website duy nhất: https://lab.thuexemaynguyentu.com/

### V2 · Chờ nghiệm thu

- [Nghiên cứu giấy phép và điều khoản vận hành](docs/research-v2.md) · [Kết quả và checkpoint](docs/benchmark-v2.md)
- Chạy kiểm thử với `python scripts/test_writer.py` và `python scripts/auto_writer.py validate` sau khi cài requirements.txt.
- Trên Linux x64, chạy `QWEN_SIZE=1.7 bash scripts/cpu.sh python scripts/qwen_pilot.py` hoặc đặt `QWEN_SIZE=4`. Mỗi phiên dùng một server cục bộ. Chỉ tải runtime và model khi cần. Để đo tốc độ mới, dùng thư mục làm việc mới. Nếu giữ out/local/sections, phiên sau dùng lại các phần có cùng ID, dữ liệu Matrix, model và prompt.
- Pilot ngoại tuyến chạy ba ca thử độc lập. Chỉ bản sao trong bộ nhớ có ngưỡng 1.000–1.500 từ. Bản nháp JSON lưu tạm trong out/local, thống kê trong out/pilot/qa.json. Không đưa thư mục out lên Git. Kết quả REVIEW_ONLY còn cần biên tập và đối chiếu G01–G10.
- Writer chính giữ giới hạn Matrix, kiểm tra kho bài và liên kết. Adapter chỉ tạo bản xem trước HTML. Workflow trên repo công khai tắt các chế độ truy cập WordPress. Không có lịch sản xuất.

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

### SEO / AEO / GEO — QA GATE bắt buộc

QA gồm kiểm tra tự động bằng Python và đánh giá nội dung bằng AI trọng số mở. Không coi điểm tự chấm AI là bằng chứng xác thực. Mọi gate bắt buộc phải PASS trước khi bài đủ điều kiện tạo nháp; quyền xuất bản vẫn cần phê duyệt riêng.

| Gate | Tiêu chí nghiệm thu |
|---|---|
| G01 — Matrix | ID duy nhất, trạng thái hợp lệ, không HOLD; đúng địa danh, phương tiện, intent, danh mục và slug. |
| G02 — Search intent & cannibalization | Đối chiếu bài/slug/tiêu đề/intent hiện có, kể cả bản nháp và bài hẹn giờ; không tạo trang cạnh tranh cùng intent. Không bịa search volume hoặc kết quả SERP. |
| G03 — Data & E-E-A-T | Địa danh, pháp lý, thông số và các khẳng định thực tế phải có nguồn phù hợp; phân biệt tên cũ/mới; không giả lập kinh nghiệm, đánh giá, giá thuê, số lượng xe, tin đăng hoặc app đang hoạt động. Thiếu bằng chứng thì HOLD hoặc loại bỏ khẳng định không cần thiết. |
| G04 — On-page SEO | Title riêng biệt, chính xác, ưu tiên 50–60 ký tự, tối đa 65 theo Matrix LAB; meta description tự nhiên khoảng 140–155 ký tự; slug đúng Matrix; một H1 trên trang sau render; H2/H3 hợp lý; không nhồi từ khóa. |
| G05 — Helpful content | Trả lời đúng nhu cầu ngay đầu bài; tiếng Việt tự nhiên; 1.200–3.000 từ khi chủ đề cần, không kéo dài vô ích; có thông tin địa phương và hướng dẫn thực sự hữu ích, không chỉ thay tên tỉnh/xã. Bảng, so sánh, FAQ khi có ích. |
| G06 — Internal links | 3–8 link nội bộ liên quan khi phù hợp, mỗi đoạn tối đa một link, không ép link; anchor tự nhiên; kiểm tra URL thực tế, tránh lỗi 404, redirect thừa và link chéo website nhân tạo. |
| G07 — AEO/GEO | Đoạn trả lời trực tiếp, thực thể và địa danh rõ, dữ liệu có thể kiểm chứng, nguồn phù hợp, không hứa app hay dịch vụ chưa có. FAQ chỉ khi hữu ích. |
| G08 — Technical SEO | HTML hợp lệ, không script nguy hiểm, đúng tiếng Việt, category chính xác, canonical/indexability phù hợp trên trang thật; kiểm tra schema do theme/plugin tạo, không thêm schema trùng hoặc dữ liệu ảo. Không sửa cấu hình SEO toàn site. |
| G09 — Editorial QA | Kiểm tra trùng lặp bằng so khớp văn bản và ngữ nghĩa; kiểm tra lỗi chính tả, câu vô nghĩa, mâu thuẫn, nội dung thiếu nguồn; AI chỉ hỗ trợ đánh giá, không tự hợp thức hóa dữ liệu bịa. |
| G10 — Resource & release | Giới hạn phút chạy Actions, không gọi API AI trả phí, mỗi lần thử một bài; lưu báo cáo QA và checkpoint; chỉ tạo nháp khi đã cấp quyền; kiểm tra lại dữ liệu WordPress sau khi ghi. |

**Quy tắc xử lý:** PASS = đủ điều kiện sang bước kế tiếp; FAIL = dừng bài và ghi lỗi; HOLD = thiếu nguồn, trùng intent, thiếu quyền hoặc chưa xác minh được. Không tự chuyển FAIL/HOLD sang PASS. Giới hạn tự sửa lỗi để tránh lãng phí runner; không dùng độ dài hoặc điểm SEO đơn lẻ làm tiêu chí xuất bản.

Báo cáo cho từng dòng Matrix: ID, keyword, intent, slug, nguồn, trạng thái từng gate, lý do lỗi, số từ, link, thời gian chạy, WP post ID/URL nếu có, checkpoint. Giữ nguyên Matrix gốc; cập nhật trạng thái trên bản làm việc.

V2 tự kiểm tra một phần và ghi rõ mục còn chờ duyệt. Phải lập trình và kiểm thử từng gate với mẫu PASS/FAIL/HOLD trước khi bật Autopilot.

### Chính sách Autopilot — duyệt ngày 2026-12-02

- Mục tiêu tối đa 12 bài đạt QA/ngày (giờ Việt Nam), không phải chỉ tiêu bắt buộc. Không bù số lượng bằng bài kém chất lượng.
- Dự kiến 3 phiên/ngày, tối đa 4 bài/phiên; lịch chỉ được bật sau khi nghiệm thu Qwen, Matrix, QA Gate và kết nối WordPress.
- Giới hạn chi phí AI và Actions phát sinh: 0 đồng. Kiểm tra ngân sách chung của tài khoản; dừng trước khi hết phần miễn phí. Giữ repo private.
- Ưu tiên nội dung, không tạo ảnh trong workflow; ảnh đại diện sẽ được chủ website bổ sung sau. Không coi thiếu ảnh là lỗi chặn bài.
- Chỉ chọn dòng Matrix đã xác minh đủ điều kiện, không trùng bài hiện có, không HOLD; ghi checkpoint sau từng bài. Không chạy chồng phiên, không thử lại vô hạn.
- Chủ website đồng ý hướng vận hành tự động 12 bài/ngày sau khi các điều kiện nghiệm thu đạt. Hiện chưa bật lịch, chưa có quyền ghi WordPress đã kiểm chứng và chưa có kết quả Qwen thực tế. Không đánh dấu đã đăng nếu chưa kiểm tra production.

### Checkpoint hiện tại (2026-12-02)
- [x] Khởi tạo repo và workflow `.github/workflows/phase1.yml`.
- [x] Thêm workflow thử Qwen CPU `.github/workflows/qwen-smoke.yml`.
- [ ] Xác minh kết quả chạy runner và Qwen thực tế.
- [x] Nhập [Master Matrix](matrix/LAB-PSEO-MASTER-13420.xlsx); phát hiện ID trùng và đối chiếu bài công khai trên LAB.
- [ ] Chạy preflight xác thực để đối chiếu cả bài nháp, hẹn giờ và các trạng thái nội bộ.
- [ ] Lập trình 10 SEO QA Gate; kiểm thử PASS/FAIL/HOLD và một bài tiếng Việt.
- [ ] Kết nối WordPress để tạo nháp sau khi được duyệt.
- [ ] Đo tốc độ, hạn mức và quyết định lịch chạy.

Trạng thái: TEST ONLY. Chưa có xác nhận Qwen chạy thành công; chưa bật Autopilot hoặc ghi vào WordPress.

### Cách kiểm thử
Vào Actions → Phase 1 - Runner smoke test hoặc Phase 2 - Local Qwen smoke → Run workflow. Đọc kết quả và log trước khi chuyển giai đoạn.

Xem [hướng dẫn LAB Auto Writer](matrix/README.md) để kiểm tra Matrix, đối chiếu LAB và tạo bản nháp biên tập bằng Qwen CPU.
