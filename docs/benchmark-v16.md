# Solver v16 (band 75–78% race trên máy >= 8 nhân) — probe + cổng cơ chế

Thay đổi v16 so v15: chỉ trên máy nhiều nhân (portfolio hiệu chuẩn probe,
tối đa 6 worker), ngưỡng race K+1 bin nới mở từ đương nhiệm < 75% lên
< 78%. File band 75–78% (set_000003 77,88%, set_000007 76,15%,
set_000100 76,08%, set_000450 77,00%, set_000500 77,77%,
set_000850 77,38%, set_000950 76,49%) trước đây chỉ climb bin đúng;
nay race specs [defX1.03, addtY1.08, defX1.00, defX1.10, defY1.04,
defX1.04, defX1.02] cắt theo số worker. Đương nhiệm đã verify trước
race nên n không thể tụt; nghiệm K+1 chỉ thay đương nhiệm sau verify
min_gap >= 1,03 trong bin thật. Solo (< 8 nhân) giữ nguyên v15.

## Bằng chứng probe (solo 1 nhân, budget 100 s, 2026-12-18)

| File | K+1 | Spec | Excess | Ghi chú |
|---|---:|---|---:|---|
| set_000100 | 17 | defX1.03 | **−2,74 mm @95,9 s** | FIT, verify độc lập min_gap 1,0311, xmax 5997,263 |
| set_000100 | 17 | defX1.035 | −3,70 mm @96,2 s | FIT, không nhanh hơn 1,03 |
| set_000100 | 17 | defX1.025 | 10,10 mm @94,7 s | không fit |
| set_000100 | 17 | defX1.045 | 78,52 mm @93,7 s | không fit |
| set_000100 | 17 | addtY1.08 | 16,48 mm @94,5 s | |
| set_000007 | 15 | addtY1.08 | 31,73 mm @88,1 s | |
| set_000950 | 23 | addtY1.08 | 24,09 mm @99,4 s | |
| set_000450 | 29 | addtY1.08 | 105,48 mm @62,5 s (65 s) | defX1.03 không nghiệm hoàn chỉnh |

End-to-end solo set_000100: đương nhiệm K16 xong ở 12,9 s, còn 91,4 s
cho K17 — trajectory defX1.03 cần 95,9 s trên nhân VM này nên fit
100K17 trong race thật phụ thuộc tốc độ nhân máy chấm; chưa khẳng định.

## Cổng cơ chế (giả lập HACKATHON_WORKERS=3 trên VM quota ~1,5 CPU)

- set_000100: n=16/76,08%, 106,1 s, verify_external PASS min_gap 1,0301
  (race K17 band chạy 60,4 s không fit dưới tranh CPU, không tụt n).
- set_000550 (đối chứng < 75%, race yếu cũ): n=9, 105,2 s, verify PASS
  min_gap 1,0300; mất K10 chỉ vì 3 worker chia quota 1,5 CPU — hành vi
  many-core cũ, không phải v16; probe thật trên máy >= 8 nhân sẽ hạ
  worker/solo nếu song song không thật.
- Kill worker: terminate → join deadline chung → kill (ps_race sẵn có).

## Phản tư đa AI (2026-12-18, text-only)

ChatGPT + Gemini + Qwen (khách) cùng xếp hạng 1: sửa thứ tự/thời gian
spec rồi merge có cổng, không merge nguyên trạng; bỏ band quay lại phá
set_000350 xếp cuối (excess 61,13 mm plateau mọi hướng). Thứ tự spec
v16 đã sửa theo đồng thuận (hai trajectory đã chứng minh trước, bin
đúng thứ ba, 1,02/1,04 gần trùng xuống cuối). Claude đòi đăng nhập
(claude.ai/login), không khả dụng. Gợi ý vòng sau: khởi động defX1.03
sớm song song với đương nhiệm, hoặc warm-start/checkpoint.

## Bảng số

Chưa đổi: **354 bộ, TB 79,26%, min 74,59% (set_000350)**,
set_000550 80,09%. v16 chỉ bật trên máy >= 8 nhân và chưa có benchmark
8 nhân thật (A/B affinity-8 trên laptop còn chờ); không claim +1 bộ
cho set_000100 tới khi đo race thật. Mốc min 75% chưa đạt.
