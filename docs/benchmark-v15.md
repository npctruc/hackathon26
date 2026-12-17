# Benchmark solver v15 (solo cascade checkpoint cho file yếu) — đo 8 file

Thay đổi v15 so v14.3: lịch solo (máy < 8 nhân) khi đương nhiệm < 75% và
còn > 50 s không còn thử 1,02L rồi 1,10L theo cap cố định, mà chạy cascade
stage theo dấu vân tay quỹ đạo excess(t) = xmax hoàn chỉnh tốt nhất − L:
1,03L (checkpoint watchdog process cha: 10 s excess ≤ 140 mm, 35 s ≤ 70 mm)
→ 1,10L (12 s ≤ 150 mm) → 1,04L (45 s ≤ 15 mm, stall-abort excess > 50 mm
và 15 s không cải thiện) → 1,02L phần thời gian còn lại. Watchdog ở process
cha vì callback của engine thưa (abort trong callback từng trễ 35 s → 83,8 s;
attempt không nghiệm hoàn chỉnh không bao giờ abort). Portfolio ≥ 8 nhân
không đổi.

Đo end-to-end `--time-limit 110` tuần tự 2026-12-18, verify độc lập
`solver/verify_external.py` PASS 8/8, min_gap ≥ 1,0300 mm, runtime ≤ 104,5 s:

| File | n v13 | n v15 | Util v15 | Ghi chú |
|---|---:|---:|---:|---|
| set_000006 | 15 | **16** | 79,39% | stage 1,03L fit 79,2 s |
| set_000150 | 8 | **9** | 83,31% | 1,03 abort 10 s, 1,10 abort 12 s, 1,04 fit 62,4 s |
| set_000350 | 9 | 9 | 74,59% | cascade không fit K10 (spec tốt nhất vẫn addtY1.08 thừa 61,1 mm ở portfolio) |
| set_000550 | 10 | 10 | 80,09% | 1,04 chạy đủ checkpoint 45 s (excess 31,3 mm), 1,02 fit 28,7 s, tổng 100,5 s — biên mỏng, vòng sau đo quỹ đạo để siết stall |
| set_000750 | 9 | 9 | 81,74% | 1,03 abort 10 s, 1,10 fit 51,8 s |
| set_000000 | 29 | 29 | 80,85% | đối chứng, không tụt |
| set_000002 | 27 | 27 | 84,12% | đối chứng, không tụt |
| set_000007 | 14 | 14 | 76,15% | đối chứng, không tụt |

Chiếu lên bảng 20 file v13 (352 bộ, TB 78,55%, min 74,05%): +2 bộ →
**354 bộ, TB ≈ 79,26%, min 74,59% (set_000350)** nếu 12 file còn lại giữ
nguyên n — cascade cũng kích hoạt giữa chừng ở file có đương nhiệm < 75%
nên 12 file đó phải bench lại trọn bộ trước khi khẳng định bảng 20 file
v15. Mốc min 75% chưa đạt: set_000350 74,59% là file duy nhất còn chặn.

## Bench bổ sung 12 file còn lại (2026-12-18, vòng 03:42)

Đo end-to-end `--time-limit 110` tuần tự 12 file còn lại của bảng 20
(001/003/004/005/050/100/250/450/500/650/850/950), verify độc lập
PASS 12/12, min_gap >= 1,0300 mm, runtime <= 105,6 s: 10 file giữ
nguyên n/util như v13. Hai file tụt trong lượt đầu dưới tải VM cao
(set_000250 K34 thay K35 ở load 5,1; set_000450 K26 thay K28) đều
fit lại đúng n khi đo lại lúc máy rảnh (450 K28 fit attempt 59,7 s;
250 K35 fit attempt 39,7 s) — tụt do tranh CPU, không phải regression
cascade. Bảng 20 file v15 chính thức: **354 bộ, TB 79,26%,
min 74,59% (set_000350)**, verify 20/20. Mốc min 75% chưa đạt.

Probe set_000350 K10 addtY1.08 (90 s, máy rảnh): excess giảm đều
từng nấc 1,613 mm từ 120,00 mm (9,5 s) xuống 61,13 mm (77,3 s) rồi
đứng yên tới 90 s; thang xấp xỉ mịn hơn (initial 0,005/min 0,00025)
cho quỹ đạo giống hệt — solver deterministic theo spec, không có
đa dạng seed. Layout excess 61,13 mm đã lưu scratch để thử LNS/defect
vòng sau (hướng B được ChatGPT + Gemini cùng xếp số 1).
