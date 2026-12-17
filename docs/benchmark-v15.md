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
