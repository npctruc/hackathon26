# Benchmark solver v9 (PackingSolver MIT + race scheme leo K) — 20 file chuẩn

Số liệu đo end-to-end `solver/solve.py --time-limit 110` (đề cho tối đa
120 s/file), 2 tiến trình file song song trên máy phát triển dùng chung
(mỗi attempt race thêm 2 scheme trên VM 4 nhân, 3 scheme khi máy >=8
nhân), verify độc lập `solver/verify_external.py` PASS 20/20,
min_gap >= 1,0300 mm. Mẫu 20 file = 8 train đầu + 12 phân tầng, không
phải toàn bộ 1.000 file train.

Thay đổi v9 so v7: attempt K70 race cap 35 s, attempt leo K+1 race song
song các scheme default (Multiplicative) / additive_tight (Additive +
approximation chặt) / profit_area (máy >=8 nhân) dùng toàn bộ thời gian
còn lại, scheme nào fit trước thắng. Bằng chứng chọn scheme: default
thắng set_000950 K22 + set_000003 K16, Additive thắng set_000450 K27
(v9-race). Engine PackingSolver chính thức MIT như v7, fallback legacy.

| File train | Số bộ n | Tỉ lệ sử dụng vải | Thời gian solver | Khe nhỏ nhất | Verify |
|---|---:|---:|---:|---:|---|
| set_000000 | 28 | 78,07% | 97,9 s | 1,0304 | PASS |
| set_000001 | 22 | 78,14% | 102,0 s | 1,0303 | PASS |
| set_000002 | 26 | 81,01% | 102,5 s | 1,0301 | PASS |
| set_000003 | 16 | 77,88% | 103,4 s | 1,0310 | PASS |
| set_000004 | 13 | 75,02% | 101,3 s | 1,0300 | PASS |
| set_000005 | 20 | 76,25% | 103,6 s | 1,0303 | PASS |
| set_000006 | 15 | 74,43% | 103,5 s | 1,0301 | PASS |
| set_000007 | 14 | 76,15% | 102,6 s | 1,0301 | PASS |
| set_000050 | 18 | 76,44% | 103,5 s | 1,0300 | PASS |
| set_000100 | 16 | 76,08% | 103,1 s | 1,0300 | PASS |
| set_000150 | 8 | 74,05% | 102,5 s | 1,0303 | PASS |
| set_000250 | 34 | 80,94% | 98,2 s | 1,0300 | PASS |
| set_000350 | 9 | 74,59% | 105,2 s | 1,0300 | PASS |
| set_000450 | 27 | 74,25% | 110,1 s | 1,0300 | PASS |
| set_000500 | 10 | 77,77% | 102,7 s | 1,0301 | PASS |
| set_000550 | 9 | 72,08% | 105,1 s | 1,0300 | PASS |
| set_000650 | 15 | 79,49% | 102,0 s | 1,0301 | PASS |
| set_000750 | 8 | 72,65% | 105,1 s | 1,0304 | PASS |
| set_000850 | 13 | 77,38% | 103,9 s | 1,0300 | PASS |
| set_000950 | 22 | 76,49% | 101,0 s | 1,0300 | PASS |
| **Tổng / trung bình / thấp nhất** | **343 bộ** | **76,46% / min 72,08%** | **max 110,1 s** | | **20/20 PASS** |

So v7 (336 bộ, TB 75,22%, min 71,50%): v9 +7 bộ (set_000000/002/003/
250/450/650/950 mỗi file +1), không file nào tụt, min tăng lên 72,08%
(set_000550). Đánh đổi: runtime ~100-110 s/file vì attempt leo cuối
dùng hết ngân sách; một bộ thêm giảm WA bằng diện tích một bộ, thời
gian chỉ là tiêu chí phụ. Sau benchmark, deadline nội bộ cắt 100->97 s
để runtime không vượt trần; kiểm lại set_000450 sau cắt vẫn n=27
util 74,25% trong 98,1 s (additive_tight thắng race K27 ở 48,6 s).
Mốc min 75% chưa đạt: file yếu set_000550 K10=80,09%, set_000750
K9=81,73%, set_000450 K28=77,00% đều chưa fit trong ngân sách.
