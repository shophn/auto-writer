# Benchmark Auto Writer V2 · 12/12/2026

**Chưa duyệt Autopilot.** Không có bài nào qua đầy đủ G01–G10. Không xuất bản, không bật lịch. [Checkpoint thử nghiệm và kết quả từng gate](benchmark-v2.json) lưu riêng, không thay đổi checkpoint sản xuất.

| Lượt chạy | Qwen3 | Giây/job | Token/s | Ghép xong | 1.000–1.500 | Qua kiểm tra tự động | Job |
|---|---|---:|---:|---:|---:|---:|---|
| [49022114932](https://github.com/shophn/auto-writer/actions/runs/49022114932/job/150785977121) | 1.7B Q8_0 | 298 | 19.20 | 1/3 | 0/3 | 0/3 | failure |
| [49022187082](https://github.com/shophn/auto-writer/actions/runs/49022187082/job/150786208930) | 4B Q4_K_M | 435 | 8.88 | 3/3 | 3/3 | 1/3 | failure |
| [49022744633](https://github.com/shophn/auto-writer/actions/runs/49022744633/job/150787997900) | 4B Q4_K_M | 593 | 6.96 | 3/3 | 3/3 | 1/3 | failure |
| [49022744633](https://github.com/shophn/auto-writer/actions/runs/49022744633/job/150787998125) | 1.7B Q8_0 | 258 | 18.60 | 2/3 | 2/3 | 0/3 | failure |

| Run | Model | Matrix ID | Từ | Giây sinh | Token/s | Bổ sung | Kết quả | Cờ QA |
|---|---|---|---:|---:|---:|---:|---|---|
| 49022114932 | 1.7B Q8_0 | AG-002-1 | — | — | — | — | HOLD | PUBLIC_MATCH |
| 49022114932 | 1.7B Q8_0 | BN-002-1 | 1554 | 97.83 | 19.34 | 0 | FAIL | CHECK_STRUCTURE, FAIL_LENGTH |
| 49022114932 | 1.7B Q8_0 | CM-002-1 | — | 86.75 | 19.04 | 0 | HOLD | — |
| 49022187082 | 4B Q4_K_M | AG-002-1 | 1025 | 127.53 | 9.08 | 0 | REVIEW_ONLY | — |
| 49022187082 | 4B Q4_K_M | BN-002-1 | 1025 | 129.2 | 9.08 | 0 | FAIL | CHECK_STRUCTURE |
| 49022187082 | 4B Q4_K_M | CM-002-1 | 1026 | 140.25 | 8.52 | 1 | FAIL | CHECK_STRUCTURE |
| 49022744633 | 4B Q4_K_M | BN-002-1 | 1023 | 175.56 | 7.04 | 1 | FAIL | FAIL_PRICE |
| 49022744633 | 4B Q4_K_M | CT-002-1 | 1004 | 178.45 | 6.99 | 1 | FAIL | FAIL_PRICE |
| 49022744633 | 4B Q4_K_M | CB-002-1 | 1051 | 183.96 | 6.85 | 2 | REVIEW_ONLY | — |
| 49022744633 | 1.7B Q8_0 | BN-002-1 | 1013 | 65.41 | 18.71 | 0 | FAIL | FAIL_PRICE |
| 49022744633 | 1.7B Q8_0 | CT-002-1 | — | 80.24 | 18.92 | 0 | HOLD | — |
| 49022744633 | 1.7B Q8_0 | CB-002-1 | 1089 | 74.66 | 18.15 | 1 | FAIL | FAIL_PRICE |

## Phạm vi

So sánh trực tiếp hai job cuối ở commit 7327269 trên Ubuntu 24.04, 4 luồng CPU, llama.cpp b12110, một lần nạp mỗi job. Hai lượt đầu dùng phiên bản khác nhau. Lượt 1.7B ban đầu có đối chiếu dữ liệu công khai và kiểm tra link. Lượt 4B đầu chạy ngoại tuyến trước khi nhận kết quả đối chiếu. AG-002-1 trùng một khóa bài công khai, giữ chặn G02 bất kể kết quả offline. CM-002-1 và CT-002-1 có tín hiệu HOLD, không tự đưa lại vào hàng đợi. Không dùng bài đang HOLD để suy ra năng suất.

Số từ theo hàm word_count của writer gồm H2 nội dung, câu hỏi FAQ và văn bản, không gồm meta hoặc H1. Mảng parts đo riêng nội dung 5 mục và nhóm FAQ, một số phần ngắn hơn 150 từ. Token/s bằng tổng completion token chia tổng thời gian gọi model, kể cả yêu cầu bị dừng. Thời gian job từ started_at đến completed_at, gồm thiết lập và cache. Dấu — là không có số đo hoặc không có cờ lỗi cụ thể.

G01–G10 trong JSON là kết quả thô từng lần chạy. REVIEW hoặc UNVERIFIED còn cần xác minh. HOLD trước khi ghép nghĩa là chưa kiểm tra nội dung. Cờ CHECK_STRUCTURE ở hai lượt đầu gộp nhiều điều kiện của hàm qa, không đủ dữ liệu để kết luận nguyên nhân chi tiết. FAIL_PRICE là bộ lọc phát hiện mức giá cần nguồn, chưa phải kết luận về tính đúng sai. G06 cần kiểm tra anchor ngay cả khi có ba HTTP 200. G08 chưa có trang render. G10 luôn chặn phát hành. Không suy ra chất lượng biên tập từ độ dài.

Không ghi nội dung bài hoặc inventory riêng vào báo cáo. Không có chi phí API sinh bài, GPU trả phí hoặc tạo ảnh. Chưa xác thực tổng chi phí vận hành hay 12 bài đạt chuẩn mỗi ngày. Xem [đánh giá điều khoản](research-v2.md) trước khi cân nhắc runner tự quản.

## Quyết định

4B đạt độ dài thử nghiệm 3/3 nhưng chỉ CB-002-1 đủ điều kiện xem xét tiếp (1.051 từ), vẫn dưới 1.200 từ chính thức. 1.7B nhanh hơn khoảng 2,67 lần về token/s nhưng không bài nào qua QA tự động trong lượt đối chứng. Bốn đầu ra bị chặn do bộ lọc giá. Cần duyệt nguồn và kiểm tra mức giá trong môi trường riêng trước khi đánh giá lại. Không tự động gỡ HOLD. Lượt thủ công tiếp theo thay CT bằng DL-002-1 vì CT có tín hiệu HOLD. DL chưa được benchmark.
