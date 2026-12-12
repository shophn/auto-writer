# Đánh giá công nghệ Auto Writer V2 · 12/12/2026

Đọc tĩnh ở các commit dưới đây. Không cài framework, chạy mã tham khảo, sao chép mã, dữ liệu hay prompt. Các quyết định thương mại áp dụng cho mã nguồn ở phiên bản đã đọc. Dữ liệu, thương hiệu, dịch vụ bên ngoài và trọng số mô hình cần quyền riêng.

| Mẫu và commit | Giấy phép và khả năng dùng thương mại | Phụ thuộc, rủi ro và quyết định |
|---|---|---|
| [STORM](https://github.com/stanford-oval/storm/tree/fb951af) | MIT, cho phép thương mại khi giữ thông báo bản quyền và giấy phép nếu phân phối lại | DSPy, sentence-transformers, Qdrant, LiteLLM, trình trích xuất web. Tách thu thập bằng chứng, dàn ý và soạn bài. Chỉ dùng URL nguồn Matrix làm đầu mối, không cấp quyền truy cập web cho model. Không nhập dữ liệu FreshWiki. |
| [AgentWriter-AI](https://github.com/entbappy/AgentWriter-AI/tree/a3c1bd7) | LICENSE Apache-2.0 nhưng README nói MIT. Cả hai cho phép thương mại với nghĩa vụ khác nhau. Chờ tác giả làm rõ trước khi dùng mã | LangGraph, Postgres checkpoint, Tavily, Gemini, FastAPI. Học cách tách worker và ghép theo thứ tự. Không nhập chuỗi phụ thuộc hoặc khóa dịch vụ. |
| [Blog-writing-agent-application](https://github.com/adimantamu/Blog-writing-agent-application/tree/7e7eb4f) | Không tìm thấy LICENSE. Chưa có quyền tái sử dụng thương mại được xác minh | Streamlit, LangGraph, Ollama, Tavily không ghim phiên bản. Chỉ tham khảo phân luồng nghiên cứu và đề cương. Tránh gửi dữ liệu đến nhà cung cấp và không tạo ảnh. |
| [wordpress-ai-blog-writer](https://github.com/IamRamgarhia/wordpress-ai-blog-writer/tree/bde82fb) | GPL v2, header/tài liệu cho phép phiên bản sau. Có thể dùng thương mại. Nếu phân phối bản phái sinh phải giữ thông báo, giấy phép tương thích GPL và cung cấp mã nguồn tương ứng theo GPL | PHP WordPress, Composer require rỗng, công cụ dev PHPUnit và wp-env. Tham khảo kiểm tra quyền và nonce. Không cài plugin, không mở AJAX hoặc thêm tải hosting. |
| [Autogen-Blog-Maker](https://github.com/adityaanand-tech/Autogen-Blog-Maker/tree/babc84e) | MPL-2.0 cho phép thương mại, phải cung cấp nguồn file thuộc MPL khi phân phối theo điều khoản MPL | AutoGen AgentChat, Ollama, DuckDuckGo. Áp dụng giới hạn vòng bổ sung. Bỏ đối thoại nhiều agent và truy vấn tìm kiếm không tin cậy. |
| [ai-blog-generator](https://github.com/irfanaslam-io/ai-blog-generator/tree/f4fa284) | LICENSE Apache-2.0, header PHP và README GPL v2+. Chưa rõ phạm vi. Không dùng mã trước khi làm rõ | WordPress, HTTP đến nhà cung cấp, lưu khóa trong options. Chỉ tham khảo tách adapter khỏi logic sinh bài. Không lưu khóa trên WP. |

GitHub Advisory Database trả về [GHSA-gr75-jv2w-4656](https://github.com/advisories/GHSA-gr75-jv2w-4656) cho langchain 1.3.2 và [GHSA-6hmw-9432-67qq](https://github.com/advisories/GHSA-6hmw-9432-67qq), [GHSA-47pj-3jcm-6whg](https://github.com/advisories/GHSA-47pj-3jcm-6whg) cho langgraph-checkpoint-postgres 3.1.0 trong AgentWriter-AI. Tra cứu các phiên bản Python ghim trực tiếp không bao phủ phụ thuộc bắc cầu, gói không ghim, npm, PHP hoặc mọi lỗi bảo mật.

## Phương án triển khai

Giữ openpyxl 3.1.5 (MIT, không thấy advisory khớp tại lần tra cứu), [llama.cpp](https://github.com/ggml-org/llama.cpp/releases/tag/b12110) (MIT), [Qwen3 1.7B](https://huggingface.co/Qwen/Qwen3-1.7B-GGUF) và [4B](https://huggingface.co/Qwen/Qwen3-4B-GGUF) (Apache-2.0). Nếu phân phối lại, giữ giấy phép và thông báo, ghi thay đổi và chuyển tiếp NOTICE nếu có theo Apache-2.0. Repo chỉ tải bản chính thức về runner, kiểm tra SHA-256 trước khi chạy. Không dùng API sinh nội dung bên ngoài.

Nhánh thử nghiệm chỉ xuất thống kê theo ID, không tải bản nháp hoặc danh sách bài riêng tư lên artifact. Không in server log. Cache chỉ chứa gói runtime và model đã ghim. Lịch sử main được rà mẫu token GitHub, khóa riêng, AWS và khóa dạng sk- trong file văn bản, chưa thấy khớp. Đây không phải chứng nhận không có bí mật. Cần rà quyền truy cập, log và artifact lab-preflight cũ trước khi nghiệm thu. Không xóa lịch sử hoặc artifact cũ. Không đưa runner tự quản có secrets vào pull request từ repo công khai.

## Vận hành

[Điều khoản GitHub Actions](https://docs.github.com/en/site-policy/github-terms/github-terms-for-additional-products-and-features#actions) giới hạn runner GitHub-hosted vào sản xuất, kiểm thử, triển khai hoặc phát hành phần mềm của repo. Benchmark kiểm thử writer thuộc phạm vi phát triển. Sản xuất bài SEO định kỳ cho website là công việc nội dung, không nên dựa vào runner GitHub-hosted. Giới hạn chống lạm dụng vẫn áp dụng với Actions self-hosted.

Sau nghiệm thu, ưu tiên máy Linux có sẵn, tách khỏi hosting WordPress, dùng systemd timer nội bộ và khóa chống chạy chồng. Nếu cần self-hosted Actions, cô lập runner trong repo điều phối riêng tư, chỉ nhận commit đã duyệt. Mục tiêu ba phiên bốn bài là kế hoạch, chưa được bật. Không cam kết chi phí điện, thiết bị, lưu trữ hoặc quota bằng 0. Không tự động hóa xuất bản trước khi xác minh nguồn, intent, tồn kho WP, ngữ nghĩa, anchor và trang render thực tế.
