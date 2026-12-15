# Benchmark solver v7 (PackingSolver MIT + tìm kiếm K thích ứng) — 20 file chuẩn

Số liệu đo end-to-end bằng `solver/solve.py --time-limit 110` (đề thi cho
tối đa 120 s/file), 4 tiến trình song song trên máy phát triển dùng chung,
kiểm chứng độc lập từng bố trí bằng `solver/verify_external.py`: đủ bộ,
nằm trong biên vải, cạnh cứng khớp, khe nhỏ nhất thật ≥ 1,0300 mm (trên
khe tối thiểu 1 mm của đề thi). Mẫu 20 file = 8 file train đầu + 12 file
phân tầng cách đều (set_000050…set_000950); đây **không phải** toàn bộ
1.000 file train và không suy ra kết quả trên test ẩn từ bảng này.

Engine chính: PackingSolver của Florian Fontan, package Python chính thức
`packingsolver==0.1.1446`, giấy phép MIT
(https://github.com/fontanf/packingsolver) — strip packing
`OpenDimensionX` trên đa giác lõm thật, xoay liên tục 0–360°, không lật,
khe giữa mọi cặp mảnh ≥ 1,03 mm. Lịch attempt: nhắm K70 (số bộ đạt ≥70%
diện tích vải) ngân sách 70 s, dừng sớm khi vừa vải, leo K+1 với
25 s/attempt khi còn giờ, lùi K70−1/K70−2 khi attempt đầu thất bại. Mọi
ứng viên qua kiểm chứng toàn cục trên đa giác thật trước khi xuất; engine
dự phòng tự viết (hull + NFP + mixK, bản v5/v6) chạy khi package không có
sẵn hoặc engine chính không đạt 60%.

| File train | Số bộ n | Tỉ lệ sử dụng vải | Thời gian solver | Khe nhỏ nhất | Verify |
|---|---:|---:|---:|---:|---|
| set_000000 | 27 | 75,28% | 65,3 s | 1,0303 | PASS |
| set_000001 | 22 | 78,14% | 65,0 s | 1,0306 | PASS |
| set_000002 | 25 | 77,89% | 52,3 s | 1,0300 | PASS |
| set_000003 | 15 | 73,01% | 37,7 s | 1,0301 | PASS |
| set_000004 | 13 | 75,02% | 31,8 s | 1,0300 | PASS |
| set_000005 | 20 | 76,25% | 54,5 s | 1,0303 | PASS |
| set_000006 | 15 | 74,43% | 54,0 s | 1,0301 | PASS |
| set_000007 | 14 | 76,15% | 57,8 s | 1,0301 | PASS |
| set_000050 | 18 | 76,44% | 49,5 s | 1,0300 | PASS |
| set_000100 | 16 | 76,08% | 60,3 s | 1,0300 | PASS |
| set_000150 | 8 | 74,05% | 31,6 s | 1,0303 | PASS |
| set_000250 | 33 | 78,56% | 69,5 s | 1,0300 | PASS |
| set_000350 | 9 | 74,59% | 39,9 s | 1,0300 | PASS |
| set_000450 | 26 | 71,50% | 55,0 s | 1,0303 | PASS |
| set_000500 | 10 | 77,77% | 53,4 s | 1,0301 | PASS |
| set_000550 | 9 | 72,08% | 31,0 s | 1,0300 | PASS |
| set_000650 | 14 | 74,19% | 31,8 s | 1,0300 | PASS |
| set_000750 | 8 | 72,65% | 32,0 s | 1,0304 | PASS |
| set_000850 | 13 | 77,38% | 37,7 s | 1,0300 | PASS |
| set_000950 | 21 | 73,02% | 37,1 s | 1,0301 | PASS |
| **Tổng / trung bình / thấp nhất** | **336 bộ** | **75,22% / min 71,50%** | **trung vị 50,9 s, max 69,5 s** | | **20/20 PASS** |

So với bản v5 (134 bộ, util trung bình 66,8% trên 8 file đầu; benchmark
phân tầng 12 file trung bình 61,5%): v7 đạt 151 bộ trên cùng 8 file đầu
(util trung bình 75,8%) và **không file nào trong 20 file dưới 71,5%** —
mốc hiệu suất thấp nhất xấp xỉ 70% đã đạt và vượt. Thời gian gồm cả
attempt leo K+1 thất bại cuối cùng (25 s); dừng ngay khi attempt đầu vừa
vải sẽ nhanh hơn nhiều nhưng mất cơ hội thêm bộ, đánh đổi có chủ đích vì
một bộ thêm vào giảm WA đúng bằng diện tích một bộ, thời gian chỉ là tiêu
chí phụ khi tổng WA chênh dưới 0,01 mm².
