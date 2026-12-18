# Solver v18 (adaptive kill cho speculative defX1.03) — probe band + cổng cơ chế

Thay đổi v18 so v17: worker speculative defX1.03 (máy >= 8 nhân) nay
báo best complete xmax qua progress queue; 65 s sau spawn, nếu chưa có
nghiệm hoàn chỉnh hoặc excess = xmax − L > 110 mm thì kill worker nền
và thay bằng spec band tiếp theo bị cắt bởi số worker (nếu có), thay
vì đốt trọn ngân sách cho một trajectory đã chết. Guard/spawn/checkpoint
v17 giữ nguyên; solo giữ v15.

## Bằng chứng probe (solo 1 nhân, budget 100 s, 2026-12-18)

Probe defX1.03 K+1 cho band 75–78% còn lại (hướng P, đa AI xếp đầu):

| File | K+1 | Excess @60 s | Excess @100 s | Kết luận |
|---|---:|---:|---:|---|
| set_000007 | 15 | 143,01 mm | 118,48 mm | chết |
| set_000003 | 17 | không nghiệm hoàn chỉnh | không nghiệm hoàn chỉnh | chết |
| set_000450 | 29 | 173,82 mm | 45,46 mm | chết (first complete 57,7 s) |
| set_000850 | 14 | không nghiệm hoàn chỉnh | không nghiệm hoàn chỉnh | chết (guard v17 đã loại: util K_spec 83,34%) |
| set_000950 | 23 | 136,87 mm | 27,34 mm | chết |
| set_000100 | 17 | 81,86 mm | 9,28 mm (lượt này) | trajectory sống duy nhất |

0/5 fit. Không ngưỡng util/per-set nào tách được set_000100
(util K_spec 80,84%, per-set 4,755%) khỏi 450/950 (util thấp hơn) —
guard tĩnh không đủ, cần kill theo excess trajectory. Ngưỡng
65 s/110 mm tách sạch: file chết excess @60 s ≥ 136,87 mm hoặc không
nghiệm hoàn chỉnh; set_000100 excess @60 s 81,86 mm.

Lưu ý trung thực: lượt lặp lại set_000100 K17 lần này excess 9,28 mm
@100 s, không fit như probe trước (−2,74 mm @95,9 s) — trajectory sát
biên, tốc độ nhân/tranh CPU quyết định; vẫn không claim +1 bộ.

## Phản tư đa AI (2026-12-18, text-only, Chrome Ken)

ChatGPT + Gemini + Qwen trả lời; Claude/DeepSeek/Perplexity/Copilot đòi
đăng nhập, Grok chặn Cloudflare — không bấm Login with Google.
Xếp hạng: ChatGPT P > F > G > S > W > R > D; Gemini F > P > G > S > W >
R > D; Qwen P > G > F > S > R > W > D (P probe band, F hồ sơ/release,
G guard, S spec thứ hai, W warm-start, R robustness, D phá set_000350).
Đồng thuận: probe P trước khi chỉnh guard; addtY1.08 yếu nên S thấp;
D cuối (plateau 61,13 mm). Tiêu chí chốt của ChatGPT/Qwen: 0–1/5 fit
thì siết guard/trả worker cho portfolio — v18 thực hiện bằng adaptive
kill theo excess slope (gợi ý ngoài danh sách của ChatGPT + Qwen).
Hồ sơ F: README/web/khai báo AI đã đồng bộ v17 cùng vòng (commit
eb8070e, khai thêm Gemini + Qwen); hồ sơ đăng ký Google Doc + release
mới còn pending.

## Cổng cơ chế (VM quota ~1,5 CPU, giả lập HACKATHON_WORKERS=3)

set_000007 full 110 s: K13 fit 4,8 s, speculative K15 spawn t = 5,1 s
budget 98,9 s, K14 fit 36,0 s (76,15%), adaptive kill t = 70,2 s
(spawn + 65 s), thay bằng defX1.00, n = 14 giữ nguyên, runtime
104,7 s, verify độc lập PASS min_gap 1,0301, complete/bounds/rigid
đều đúng, không zombie.

## Bảng số

Chưa đổi: **354 bộ, TB 79,26%, min 74,59% (set_000350)**,
set_000550 80,09%. v18 chỉ bật trên máy >= 8 nhân thật, chưa benchmark
8 nhân (A/B affinity-8 trên laptop còn chờ, device list trống vòng
này); mốc min 75% chưa đạt.
