# Benchmark solver v5 (mixK + continuation) — 8 file train đầu

Số liệu dưới đây đo trên máy phát triển của nhóm với giới hạn nội bộ
`--time-limit 110` (đề thi cho tối đa 120 s/file), chạy tuần tự từng file và
kiểm chứng độc lập từng bố trí: đủ bộ, nằm trong biên vải, cạnh cứng khớp
sai số ≤ 1e-6 mm, khe nhỏ nhất thật 1,030–1,035 mm (trên khe tối thiểu 1 mm
của đề thi). Đây là benchmark **8 file train đầu tiên**, chưa phải toàn bộ
1.000 file train; không suy ra kết quả trên test ẩn từ bảng này.

| File train | Số bộ n | Tỉ lệ sử dụng vải | Thời gian |
|---|---:|---:|---:|
| set_000000 | 24 | 66,9% | 60,5 s |
| set_000001 | 20 | 71,0% | 100,1 s |
| set_000002 | 23 | 71,7% | 105,9 s |
| set_000003 | 13 | 63,3% | 75,4 s |
| set_000004 | 11 | 63,5% | 75,5 s |
| set_000005 | 18 | 68,6% | 76,8 s |
| set_000006 | 13 | 64,5% | 41,9 s |
| set_000007 | 12 | 65,3% | 75,5 s |
| **Tổng / trung bình** | **134 bộ** | **66,8%** | **~76 s/file** |

So với bản v4 (tổng 129 bộ trên cùng 8 file), v5 thêm được một bộ ở mỗi
file set_000000, set_000001, set_000002, set_000005, set_000006 nhờ trộn
mảnh mixK và giữ nguyên n ở 3 file còn lại. Thời gian đo trên máy phát
triển dùng chung với các luồng khác nên cao hơn máy rảnh; mọi file vẫn
xong trong giới hạn nội bộ 110 s. Đổi lại, thời gian
chạy trung bình cao hơn v1 vì ngân sách được dùng để racing thêm thứ tự —
đánh đổi có chủ đích: một bộ thêm vào giảm WA đúng bằng diện tích một bộ,
trong khi thời gian chạy chỉ là tiêu chí phụ khi tổng WA chênh dưới
0,01 mm².

## Phương pháp v5 (mixK + continuation + scheduler v4)

Hình học giữ nguyên từ các bản trước: convex hull thay mảnh thật, bottom-left
với No-Fit Polygon chính xác, trượt khít theo NFP, xếp theo từng bộ hoàn
chỉnh với retry đổi thứ tự khi một bộ xếp dở, SAFE = 1,03 mm. Phần thay đổi
là cách phân bổ ngân sách thời gian giữa các lần chạy (restart):

- **Trộn mảnh mixK**: xếp toàn bộ mảnh của đúng K = incumbent+1 bộ trong
  một dòng theo diện tích giảm dần, bỏ qua mảnh không đặt được, đếm bộ
  hoàn chỉnh ở cuối và cắt phần thừa; thành công thì lặp K+1, thất bại
  thì thử hai seed nhiễu sigma 0,5. Nhắm đúng K là điều kiện sống còn —
  trộn không nhắm K sụp đổ trong thí nghiệm. Emit gán set_id round-robin
  theo loại mảnh để mỗi bộ đủ mảnh.
- **Continuation**: run đầu bị cắt ở 60% trần mà n < 0,75·UB thì resume
  chính run đó (giữ Packer và cache NFP) tới trần cứng thay vì restart;
  bằng chứng ngoài 8 file đầu: set_000250 13→15, set_000650 9→12,
  set_000950 15→18 bộ.
- **Racing hai họ thứ tự**: thứ tự deterministic (diện tích, chiều cao,
  chiều rộng, chu vi, diện tích tăng dần) và thứ tự nhiễu
  `area × lognormal(0, sigma)` với seed cố định, nên kết quả tái lập được.
- **Ngân sách thích ứng theo tốc độ decoder**: run đầu tiên (thứ tự diện
  tích) được đo thời gian; file decoder nhanh racing nhiều seed nhiễu với
  ngân sách mềm và giới hạn số seed liên tiếp không cải thiện; file decoder
  chậm ưu tiên chạy hết suite deterministic; run đầu đã quá nửa ngân sách
  thì dừng và giữ nghiệm tốt nhất hiện có thay vì đốt phần còn lại vào các
  run không kịp hoàn thành.
- **Near-miss**: nếu một run suýt xếp thêm được bộ tiếp theo (đặt được
  ≥ 90% mảnh của bộ đó ở mức nghiệm tốt nhất hiện tại) hoặc vừa cải thiện
  được n, ngân sách mềm được kéo dài một lần duy nhất.
- **Verify toàn cục trước khi xuất**: bỏ kiểm chứng từng mảnh trong lúc
  xếp; bố trí tốt nhất được kiểm chứng một lần trên đa giác thật (đủ bộ,
  trong biên, khoảng cách mọi cặp gần nhau) và chỉ xuất ra khi đạt — nghiệm
  chưa verify không bao giờ ghi đè nghiệm an toàn.

## Kịch bản khe 2 mm (`--safe 2.03`)

Trong buổi giải thích đề của BTC có điểm chưa rõ: đề thi ghi khe tối thiểu
giữa hai mảnh là 1 mm, nhưng phần trình bày có nhắc khoảng cách 2 mm (mỗi
mảnh chừa 1 mm quanh rìa). Đội đã soạn câu hỏi gửi BTC
(`docs/cau-hoi-btc.md`) và trong lúc chờ xác nhận, solver có tùy chọn
`--safe 2.03` để chạy với khe an toàn 2,03 mm. Thử trên 4 file:

| File train | n với SAFE 1,03 | n với SAFE 2,03 |
|---|---:|---:|
| set_000000 | 23 | 23 |
| set_000002 | 22 | 21 |
| set_000005 | 17 | 16 |
| set_000007 | 12 | 11 |

Nếu checker chính thức thực thi khe 2 mm, mỗi file mất khoảng một bộ;
bản chính vẫn giữ SAFE = 1,03 mm theo đề thi PDF cho tới khi BTC xác nhận
khác. Theo record BTC, vòng loại nộp proposal (ý tưởng + kết quả sơ bộ),
không bắt buộc website nhưng BTC khuyến khích có giao diện; đội tự chạy
solver và nộp file JSON kết quả, BTC không chạy mã nguồn của đội.

## Ghi chú về số liệu không dùng

Một vòng benchmark trung gian (v2/v3) từng được chạy trên máy khác và cho
số liệu không nhất quán: log trả về không khớp với file solver đã gửi
(dãy sigma và định dạng dòng log khác), tỉ lệ sử dụng vải của vài file không
khớp diện tích bộ rập trong dataset. Các số đó **không được dùng** ở bất kỳ
đâu trong hồ sơ; bảng trên là số đo lại và kiểm chứng độc lập trên máy phát
triển của nhóm.
