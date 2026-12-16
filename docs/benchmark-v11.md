# Benchmark solver v11 (solo default climb) — 20 file chuẩn

Số liệu đo end-to-end `solver/solve.py --time-limit 110` (đề cho tối đa
120 s/file), chạy **tuần tự từng file** trên VM dùng chung (quota CPU
hiệu dụng ~1,5 nhân dù `cpu_count=4`, tải nền thay đổi trong lúc đo),
verify độc lập `solver/verify_external.py` PASS 20/20,
min_gap >= 1,0300 mm. Mẫu 20 file = 8 train đầu + 12 phân tầng,
không phải toàn bộ 1.000 file train.

Thay đổi v11 so v10: attempt leo K không còn race 2 worker
(default + additive_tight) trên máy dưới 8 CPU khai báo — chỉ chạy
solo `default` để worker duy nhất giữ trọn CPU hiệu dụng; attempt
jump K75 vẫn solo `additive_tight` trên bin nới 1,1*L như v10, và
máy >= 8 CPU vẫn race 3 scheme (default/additive_tight/profit_area)
như trước. Lý do: trên VM quota thấp, worker thứ hai chia CPU làm
attempt leo chậm lại và mất bộ; bỏ nó cho +6 bộ trên cùng 20 file,
không file nào tụt. Rủi ro đã biết: nếu máy chấm có nhiều nhân thật
nhưng khai báo dưới 8 CPU, solver bỏ lỡ scheme thắng trên một số
file (đổi lại an toàn thời gian, ít biến động); ngưỡng 8 CPU là để
giữ race khi mỗi worker chắc chắn có trọn một nhân.

| File train | Số bộ n | Tỉ lệ sử dụng vải | Thời gian solver | Khe nhỏ nhất | Verify |
|---|---:|---:|---:|---:|---|
| set_000000 | 29 | 80,85% | 97,4 s | 1,0312 | PASS |
| set_000001 | 22 | 78,14% | ~97 s | 1,0307 | PASS |
| set_000002 | 27 | 84,12% | 96,3 s | 1,0300 | PASS |
| set_000003 | 16 | 77,88% | ~97 s | 1,0310 | PASS |
| set_000004 | 14 | 80,79% | ~97 s | 1,0300 | PASS |
| set_000005 | 21 | 80,06% | ~97 s | 1,0303 | PASS |
| set_000006 | 15 | 74,43% | ~97 s | 1,0301 | PASS |
| set_000007 | 14 | 76,15% | 97,2 s | 1,0301 | PASS |
| set_000050 | 19 | 80,68% | 97,3 s | 1,0302 | PASS |
| set_000100 | 16 | 76,08% | 97,2 s | 1,0300 | PASS |
| set_000150 | 8 | 74,05% | 97,5 s | 1,0303 | PASS |
| set_000250 | 35 | 83,32% | 97,5 s | 1,0301 | PASS |
| set_000350 | 9 | 74,59% | 97,7 s | 1,0300 | PASS |
| set_000450 | 28 | 77,00% | 97,2 s | 1,0301 | PASS |
| set_000500 | 10 | 77,77% | 97,2 s | 1,0301 | PASS |
| set_000550 | 9 | 72,08% | 97,2 s | 1,0300 | PASS |
| set_000650 | 15 | 79,49% | 97,2 s | 1,0301 | PASS |
| set_000750 | 8 | 72,65% | 97,6 s | 1,0304 | PASS |
| set_000850 | 13 | 77,38% | 97,2 s | 1,0300 | PASS |
| set_000950 | 22 | 76,49% | 97,2 s | 1,0300 | PASS |
| **Tổng / trung bình / thấp nhất** | **350 bộ** | **77,70% / min 72,08%** | **max ~98 s** | | **20/20 PASS** |

So v10 (344 bộ, TB 76,60%, min 72,08%): v11 +6 bộ
(set_000000 28 -> 29, set_000002 26 -> 27, set_000004 13 -> 14,
set_000005 20 -> 21, set_000050 18 -> 19, set_000250 34 -> 35),
không file nào tụt, min giữ nguyên 72,08% (set_000550).
Mốc min 75% chưa đạt: file yếu set_000550 K10 = 80,09%,
set_000750 K9 = 81,73% vẫn chưa fit trong ngân sách.
