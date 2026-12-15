# Benchmark solver v10 (incumbent-first jump) — 20 file chuẩn

Số liệu đo end-to-end `solver/solve.py --time-limit 110` (đề cho tối đa
120 s/file), chạy **tuần tự từng file** trên VM 4 nhân dùng chung (tải nền
thay đổi trong lúc đo), verify độc lập `solver/verify_external.py` PASS
20/20, min_gap >= 1,0300 mm; checker repo trên set_000450: errors=0.
Mẫu 20 file = 8 train đầu + 12 phân tầng, không phải toàn bộ 1.000 file
train.

Thay đổi v10 so v9: sau khi race K70 lấy incumbent, nếu K75 (số bộ cho
util >= 75%) bỏ qua ít nhất một bậc trung gian (K75 - best >= 2) và còn
>= 55 s ngân sách, solver nhảy thẳng K75 bằng một worker solo
`additive_tight` trên bin nới 1,1*L (callback vẫn đòi xmax <= L); fail thì
giữ incumbent. Lý do: race 2 scheme chia CPU không bao giờ fit
set_000450 K28, còn solo trọn một nhân fit trong 69,1 s sau K70 16,2 s.
File có K75 - best < 2 giữ nguyên lịch leo bậc v9. Cả 4 file chuẩn có
gap >= 2 (set_000001/002/250/450) đều jump fit trong lần đo này.

| File train | Số bộ n | Tỉ lệ sử dụng vải | Thời gian solver | Khe nhỏ nhất | Verify |
|---|---:|---:|---:|---:|---|
| set_000000 | 28 | 78,07% | 97,6 s | 1,0304 | PASS |
| set_000001 | 22 | 78,14% | 99,1 s | 1,0307 | PASS |
| set_000002 | 26 | 81,01% | 98,0 s | 1,0301 | PASS |
| set_000003 | 16 | 77,88% | 98,9 s | 1,0310 | PASS |
| set_000004 | 13 | 75,02% | 98,7 s | 1,0300 | PASS |
| set_000005 | 20 | 76,25% | 99,3 s | 1,0303 | PASS |
| set_000006 | 15 | 74,43% | 97,7 s | 1,0301 | PASS |
| set_000007 | 14 | 76,15% | 97,4 s | 1,0301 | PASS |
| set_000050 | 18 | 76,44% | 98,6 s | 1,0300 | PASS |
| set_000100 | 16 | 76,08% | 98,9 s | 1,0300 | PASS |
| set_000150 | 8 | 74,05% | 98,7 s | 1,0303 | PASS |
| set_000250 | 34 | 80,94% | 98,5 s | 1,0300 | PASS |
| set_000350 | 9 | 74,59% | 98,3 s | 1,0300 | PASS |
| set_000450 | 28 | 77,00% | 97,5 s | 1,0301 | PASS |
| set_000500 | 10 | 77,77% | 98,9 s | 1,0301 | PASS |
| set_000550 | 9 | 72,08% | 97,6 s | 1,0300 | PASS |
| set_000650 | 15 | 79,49% | 98,3 s | 1,0301 | PASS |
| set_000750 | 8 | 72,65% | 100,6 s | 1,0304 | PASS |
| set_000850 | 13 | 77,38% | 97,8 s | 1,0300 | PASS |
| set_000950 | 22 | 76,49% | 98,4 s | 1,0300 | PASS |
| **Tổng / trung bình / thấp nhất** | **344 bộ** | **76,60% / min 72,08%** | **max 100,6 s** | | **20/20 PASS** |

So v9 (343 bộ, TB 76,46%, min 72,08%): v10 +1 bộ (set_000450 27 -> 28,
74,25% -> 77,00%), không file nào tụt, min giữ nguyên 72,08%
(set_000550). Rủi ro đã biết: nếu jump fail trên một file gap >= 2 chưa
thấy, bậc trung gian mà leo bậc có thể fit sẽ bị bỏ lỡ (incumbent K70
vẫn giữ); ngưỡng còn >= 55 s và gap >= 2 là để hạn chế rủi ro này.
Mốc min 75% chưa đạt: file yếu set_000550 K10=80,09%, set_000750
K9=81,73% vẫn chưa fit trong ngân sách.
