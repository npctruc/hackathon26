# Phản biện ChatGPT — tối ưu solver & qua vòng loại (13/12/2026)

Tóm tắt ý kiến ChatGPT sau khi nhận số liệu thí nghiệm của đội (restart cố định
tốn 78–82% thời gian không tăng n; thứ tự nhiễu lognormal tìm được +1 bộ ở
set_000007; hạ SAFE/thêm góc 45° không tăng n; bỏ verify từng mảnh giảm
14–21% thời gian; hull phồng 7,5–17,4%).

## Kết luận chính

- Không đầu tư NFP đa giác lõm thật hay giảm SAFE trước hạn hồ sơ. Giữ
  SAFE = 1,03 mm: mua độ tin cậy gần như miễn phí.
- Thắng vòng loại bằng độ tin cậy và bằng chứng: racing có ngân sách, checker
  độc lập 0 lỗi, benchmark đủ rộng, demo SVG rõ ràng, khai báo AI minh bạch.
- Săn +1 bộ bằng đa dạng thứ tự có kiểm soát (seed cố định, nhiều mức sigma),
  tránh overfit vào 8 file đầu.

## Quy tắc dừng restart

+1 bộ gần như luôn đáng giá hơn tie-break runtime. Chạy thứ tự area trước lấy
incumbent an toàn, sau đó racing thứ tự nhiễu. Ngân sách mềm gợi ý: run đầu lâu
và không near-miss thì 45–60s; decoder nhanh thì 75–90s; có near-miss rõ
(đặt gần hết bộ tiếp theo) thì 100–110s; đạt cận trên thì dừng ngay. Luôn giữ
incumbent tốt nhất đã verify, nghiệm chưa verify không ghi đè nghiệm an toàn.

## LNS / SA / objective

- Decoder chậm (>10s/run): racing chọn lọc + LNS quanh incumbent tốt hơn
  SA/tabu trên thứ tự. LNS tháo vùng biên phải/trên hoặc bộ xấu, ghi tồn kho
  từng loại, chèn lại đúng số lượng hoặc thử thêm một bộ hoàn chỉnh, chỉ chấp
  nhận khi checker toàn cục xác nhận.
- Objective đặt mảnh: test rẻ min-y→min-x vs min-x→min-y vs weighted x+λy
  cùng ngân sách, so tổng n trước, runtime sau. Contact-score để sau nếu còn
  thời gian.

## Hồ sơ vòng loại

- Nhấn mạnh: checker 0 lỗi + min-gap thật, tính tái lập (seed cố định), benchmark
  có phương pháp, demo một màn hình (n/util/min-gap/runtime/trạng thái hợp lệ),
  quyết định kỹ thuật có số liệu, AI có trách nhiệm.
- Diễn đạt góc xoay là "tập góc ứng viên trong hệ chuẩn hull, thêm góc 45° chậm
  gấp đôi không tăng n theo thực nghiệm", không tuyên bố tối ưu xoay tự do.
- Cảnh báo demo BTC: lập bảng đối chiếu checker độc lập 0 lỗi, min-gap 1,033mm;
  chưa rõ nguyên nhân thì không dùng demo BTC làm bằng chứng chính.
- Repo: minh bạch để hợp lệ theo thể lệ (code có trước phải công khai trước
  khai mạc + khai báo nếu muốn dùng lại), nhưng chỉ công khai phần cần thiết;
  cân nhắc hỏi BTC bằng văn bản về ranh giới "công khai".

## Thứ tự việc tới hạn hồ sơ

1. Mở rộng benchmark ngoài 8 file đầu.
2. Chốt racing + ngân sách dừng bằng dữ liệu.
3. Bảng đối chiếu cảnh báo demo BTC.
4. Hoàn thiện demo/SVG một màn hình.
5. Viết hồ sơ quanh bằng chứng.
6. LNS/contact-score chỉ khi còn thời gian.
