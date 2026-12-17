# Benchmark solver v13 (weak-file tight-bin retry) — 20 file chuẩn

Thay đổi v13 so v12: nhánh leo bậc file yếu (util đương nhiệm < 75%)
thử bin nới **chặt 1,02*L** trước (cap 45 s, dừng sớm ở 30 s nếu xmax
hoàn chỉnh tốt nhất vẫn > 1,0075*L), fail mới retry bin nới 1,1*L của
v12 với thời gian còn lại; cap leo bin thường rút 30% còn lại -> 8 s.
Lý do: bin nới quá rộng (1,1*L) làm mất áp lực hình học — set_000550
K10 trên bin 1,1*L không xuống dưới xmax 6031 mm cả khi chạy dài,
trong khi bin 1,02*L fit K10 (xmax 5998,6 mm) sau ~37 s attempt;
set_000750 trên bin 1,02*L đi quỹ đạo thua (xmax 6065 mm ở 30 s) nên
bị dừng sớm và vẫn còn ~60 s cho retry 1,1*L fit K9 như v12. Đua song
song hai bin đã thử và thua (chia CPU quota, set_000750 mất fit).

Đo kiểm chứng v13: 8 file đo lại end-to-end `--time-limit 110` tuần tự
trên VM dùng chung, verify độc lập `solver/verify_external.py` PASS
8/8, min_gap >= 1,0300 mm — 5 file yếu của mẫu (006/150/350/550/750:
550 tăng 9 -> 10 bộ, 4 file còn lại giữ nguyên n) + 3 file đối chứng
000/002/007 giữ nguyên n. 12 file còn lại không đổi code path so v12
(chỉ nhánh file yếu thay đổi) nên giữ số v12 trong bảng; tổng 352 bộ,
TB 78,55%, min 74,05% (set_000150). Mốc min 75% chưa đạt: ba file
150 (74,05%), 006 (74,43%), 350 (74,59%) chưa fit thêm một bộ.

| File train | Số bộ n | Tỉ lệ sử dụng vải | Thời gian solver | Khe nhỏ nhất | Verify |
|---|---:|---:|---:|---:|---|
| set_000000 | 29 | 80,85% | 104,6 s | 1,0312 | PASS |
| set_000001 | 22 | 78,14% | 104,4 s | 1,0307 | PASS |
| set_000002 | 27 | 84,12% | 104,7 s | 1,0300 | PASS |
| set_000003 | 16 | 77,88% | 104,2 s | 1,0310 | PASS |
| set_000004 | 14 | 80,79% | 104,2 s | 1,0300 | PASS |
| set_000005 | 21 | 80,06% | 104,4 s | 1,0303 | PASS |
| set_000006 | 15 | 74,43% | 104,1 s | 1,0301 | PASS |
| set_000007 | 14 | 76,15% | 104,3 s | 1,0301 | PASS |
| set_000050 | 19 | 80,68% | 104,6 s | 1,0302 | PASS |
| set_000100 | 16 | 76,08% | 104,3 s | 1,0300 | PASS |
| set_000150 | 8 | 74,05% | 104,4 s | 1,0303 | PASS |
| set_000250 | 35 | 83,32% | 104,4 s | 1,0301 | PASS |
| set_000350 | 9 | 74,59% | 104,3 s | 1,0300 | PASS |
| set_000450 | 28 | 77,00% | 104,4 s | 1,0301 | PASS |
| set_000500 | 10 | 77,77% | 104,2 s | 1,0301 | PASS |
| set_000550 | 10 | 80,09% | 104,7 s | 1,0317 | PASS |
| set_000650 | 15 | 79,49% | 104,2 s | 1,0301 | PASS |
| set_000750 | 9 | 81,74% | 100,6 s | 1,0314 | PASS |
| set_000850 | 13 | 77,38% | 104,2 s | 1,0300 | PASS |
| set_000950 | 22 | 76,49% | 104,2 s | 1,0300 | PASS |
| **Tổng / trung bình / thấp nhất** | **352 bộ** | **78,55% / min 74,05%** | **max 104,7 s** | | **20/20 PASS** |

