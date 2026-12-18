# Khai báo sử dụng công cụ AI — IT Hackathon 2026

## 1. Thông tin đội thi

- Tên đội: Thi thử nên không đặt tên ai ngờ vô chung kết
- Tên đề tài: Tối ưu hóa sơ đồ cắt vải bằng thuật toán xếp đa giác bất quy tắc có xoay tự do
- Nhóm trưởng: Nguyễn Phạm Cương Trực
- Vòng thi khai báo: Vòng loại 

## 2. Công cụ AI đã sử dụng

| Công cụ | Nhà cung cấp | Phạm vi sử dụng | Mục đích |
| --- | --- | --- | --- |
| Muse (trợ lý lập trình AI, đội gọi là "Yu") | Meta | Triển khai mã nguồn bộ giải (solver), bộ kiểm tra độc lập (checker), bộ chuyển đổi định dạng demo và giao diện web minh họa theo thiết kế, hướng dẫn của nhóm trưởng; chạy benchmark trên dữ liệu huấn luyện; hỗ trợ soạn thảo, rà soát hồ sơ thuyết minh đề tài | Tăng tốc triển khai và kiểm chứng; nhóm trưởng tập trung vào thiết kế thuật toán, giám sát, kiểm tra và chịu trách nhiệm giải thích toàn bộ mã nguồn |
| ChatGPT | OpenAI | Trao đổi, phản biện hướng tối ưu thuật toán (phương án cải tiến, đánh đổi hiệu suất/thời gian chạy) | Kiểm chứng chéo ý tưởng trước khi nhóm quyết định áp dụng vào mã nguồn |
| Gemini | Google | Phản biện hướng tối ưu thuật toán và thiết kế lịch chạy song song (band 75–78%, worker speculative, guard/checkpoint) | Kiểm chứng chéo ý tưởng trước khi nhóm quyết định áp dụng vào mã nguồn |
| Qwen | Alibaba | Phản biện hướng tối ưu thuật toán và thiết kế lịch chạy song song (band 75–78%, worker speculative, guard/checkpoint) | Kiểm chứng chéo ý tưởng trước khi nhóm quyết định áp dụng vào mã nguồn |

## 3. Vai trò và trách nhiệm của đội thi

- Nhóm trưởng là người thiết kế hướng giải quyết, ra yêu cầu (prompt), giám sát
  quá trình triển khai, kiểm tra kết quả bằng bộ kiểm tra độc lập và chịu trách
  nhiệm giải thích toàn bộ mã nguồn trước Ban Giám khảo (Điều 10.2 Thể lệ).
- Mọi bố trí đầu ra đều được kiểm chứng bằng hình học vector chính xác
  (biến đổi cứng, biên vải, khe cắt ≥ 1 mm, đủ bộ) trước khi ghi nhận kết quả;
  kết quả do AI hỗ trợ tạo ra không được sử dụng nếu chưa qua kiểm chứng này.
- Đội không nhập dữ liệu cá nhân của người khác, dữ liệu bí mật của nhà tài trợ
  hay thông tin thuộc bí mật nhà nước vào công cụ AI bên ngoài (Điều 10.4 Thể lệ).

## 4. Tài nguyên bên thứ ba

- Bộ dữ liệu huấn luyện ITHackathon do Ban Tổ chức cung cấp
  (https://github.com/miqua2308/ITHackathon), chỉ dùng để phát triển và
  benchmark bộ giải.
- Thư viện Shapely (giấy phép BSD) chỉ dùng trong bộ kiểm tra độc lập.
- Engine xếp hình chính từ bản v7: **PackingSolver** của Florian Fontan,
  package Python chính thức `packingsolver` (phiên bản 0.1.1446), giấy phép
  **MIT**, mã nguồn https://github.com/fontanf/packingsolver. Đội dùng thư
  viện này qua API công khai (bài toán strip packing đa giác bất quy tắc,
  xoay liên tục, khe tối thiểu 1,03 mm) và tự viết phần tích hợp: tìm kiếm
  thích ứng số bộ K, dừng sớm khi vừa vải, leo K+1, kiểm chứng toàn cục
  trên đa giác thật và bộ giải dự phòng tự viết (hull + No-Fit Polygon +
  trộn mảnh mixK). Đội không dùng wrapper `pyckingsolver` (AGPL-3.0).
  Việc dùng thư viện mã nguồn mở này được khai báo rõ tại đây và trong
  README của repo; đội sẵn sàng đối chiếu với Ban Tổ chức về phạm vi thư
  viện ngoài được phép theo Thể lệ.
- Tài liệu tham khảo thuật toán được trích dẫn đầy đủ trong hồ sơ thuyết minh
  đề tài (mục B4).

## 5. Cam kết

Đội cam kết khai báo trung thực tên công cụ, phạm vi và mục đích sử dụng AI
theo Điều 10 Thể lệ; tự chịu trách nhiệm kiểm tra, hiểu và giải thích được mã
nguồn, nội dung do công cụ AI tạo ra; tuân thủ điều khoản sử dụng của nhà cung
cấp công cụ và giấy phép của mã nguồn mở, bộ dữ liệu được sử dụng. Nếu đội sử
dụng thêm công cụ AI hoặc mở rộng phạm vi sử dụng ở vòng chung kết, đội sẽ cập
nhật bản khai báo này và nộp lại cho Ban Tổ chức.

Ngày 18 tháng 12 năm 2026

**Nhóm trưởng**
(Họ tên, chữ ký)

Nguyễn Phạm Cương Trực