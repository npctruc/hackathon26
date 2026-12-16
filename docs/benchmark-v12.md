# Benchmark solver v12 (weak-file split climb) — 20 file chuẩn

Số liệu đo end-to-end `solver/solve.py --time-limit 110` (đề cho tối đa
120 s/file), chạy **tuần tự từng file** trên VM dùng chung (quota CPU
hiệu dụng ~1,5 nhân dù `cpu_count=4`, tải nền thay đổi trong lúc đo),
verify độc lập `solver/verify_external.py` PASS 20/20,
min_gap >= 1,0300 mm. Mẫu 20 file = 8 train đầu + 12 phân tầng,
không phải toàn bộ 1.000 file train.

Thay đổi v12 so v11: (1) deadline pha PackingSolver 97s -> 104s (vẫn
dưới trần 110s, hậu xử lý ổn); (2) leo bậc cho file yếu: khi util của
nghiệm đương nhiệm < 75% và còn > 50s, attempt leo K trên bin thường
bị cap ở 30% thời gian còn lại (kẹp 15-30s), fail thì retry cùng K
trên bin nới 1,1*L (callback vẫn đòi xmax <= L) với toàn bộ thời gian
còn lại. File mạnh giữ nguyên leo toàn ngân sách của v11. Lý do: tìm
kiếm trên bin nới đi qua được vùng layout tạm thời không khả thi rồi
nén về xmax <= 6000 — set_000750 K9 fit trên bin nới (50s) trong khi
bin thường không fit trong ~95s; chia 40/60 trước đó hụt ở
xmax = 6001,19 mm (thừa 1,19 mm) nên cap bin thường được rút xuống
30%/tối đa 30s. Rủi ro đã biết: file yếu mà bin thường cần > 30s để
fit và bin nới kém hơn có thể mất bộ; trên mẫu 20 file không file nào
tụt, nhưng chưa có holdout ngoài mẫu này.

| File train | Số bộ n | Tỉ lệ sử dụng vải | Thời gian solver | Khe nhỏ nhất | Verify |
|---|---:|---:|---:|---:|---|
| set_000000 | 29 | 80,85% | 104,5 s | 1,0312 | PASS |
| set_000001 | 22 | 78,14% | 104,4 s | 1,0307 | PASS |
| set_000002 | 27 | 84,12% | 104,5 s | 1,0300 | PASS |
| set_000003 | 16 | 77,88% | 104,2 s | 1,0310 | PASS |
| set_000004 | 14 | 80,79% | 104,2 s | 1,0300 | PASS |
| set_000005 | 21 | 80,06% | 104,4 s | 1,0303 | PASS |
| set_000006 | 15 | 74,43% | 104,0 s | 1,0301 | PASS |
| set_000007 | 14 | 76,15% | 104,6 s | 1,0301 | PASS |
| set_000050 | 19 | 80,68% | 104,6 s | 1,0302 | PASS |
| set_000100 | 16 | 76,08% | 104,3 s | 1,0300 | PASS |
| set_000150 | 8 | 74,05% | 105,6 s | 1,0303 | PASS |
| set_000250 | 35 | 83,32% | 104,4 s | 1,0301 | PASS |
| set_000350 | 9 | 74,59% | 105,1 s | 1,0300 | PASS |
| set_000450 | 28 | 77,00% | 104,4 s | 1,0301 | PASS |
| set_000500 | 10 | 77,77% | 104,2 s | 1,0301 | PASS |
| set_000550 | 9 | 72,08% | 104,2 s | 1,0300 | PASS |
| set_000650 | 15 | 79,49% | 104,2 s | 1,0301 | PASS |
| set_000750 | 9 | 81,74% | 104,9 s | 1,0314 | PASS |
| set_000850 | 13 | 77,38% | 104,2 s | 1,0300 | PASS |
| set_000950 | 22 | 76,49% | 104,2 s | 1,0300 | PASS |
| **Tổng / trung bình / thấp nhất** | **351 bộ** | **78,15% / min 72,08%** | **max 105,6 s** | | **20/20 PASS** |

So v11 (350 bộ, TB 77,70%, min 72,08%): v12 +1 bộ
(set_000750 8 -> 9, 72,65% -> 81,74%), 19 file còn lại giữ nguyên n,
không file nào tụt, min giữ nguyên 72,08% (set_000550).
Mốc min 75% chưa đạt: set_000550 K10 = 80,09% vẫn chưa fit
(xmax tốt nhất quan sát 6031-6050 mm trên bin nới).
