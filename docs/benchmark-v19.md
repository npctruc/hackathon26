# Solver v19 (async portfolio race + poll drain/hardening, máy >= 8 nhân)

Thay đổi v19 so v18 (chỉ đường many-core; solo < 8 nhân giữ nguyên v15):

1. `poll_race` luôn drain mọi message đã xếp hàng kể cả `timeout=0`.
   Bản cũ return `None` ngay khi `timeout=0` mà không đọc queue, nên
   `best_xmax` (cơ sở adaptive kill v18) bị stale/`None` và một fit xếp
   sau progress message có thể bị mất ở adaptive kill / cuối solve.
2. `attempt_race` khi có specs chạy async: vòng lặp 0,25 s gọi
   `spec_check()` trong lúc jump/climb/band race đang chạy, nên fit của
   worker speculative được nhận giữa race và adaptive kill nổ đúng hẹn
   thay vì chờ blocking `ps_race` trả về. Solo (`specs=None`) giữ
   blocking `ps_race` cũ.
3. Hardening theo phản biện đa AI 2026-12-18 (ChatGPT + Gemini, cả hai
   yêu cầu sửa trước merge): race deadline bị cap bởi
   `t0 + time_limit - 4,5 s` (dự trữ teardown `kill_race` <= 4 s, không
   còn budget+2 + teardown vượt trần); worker chết không gửi message
   được reconcile thành no-fit sau một grace drain 0,3 s (feeder thread
   flush muộn vẫn bắt được fit); `kill_race` đóng queue +
   `cancel_join_thread()` tránh treo lúc thoát.

## Kiểm chứng

- Test tổng hợp `poll_race` 10/10 PASS: drain progress+fit ở
  timeout=0, progress-only cập nhật best_xmax, no-fit rồi fit, all
  no-fit, queue rỗng worker sống/chết, deadline timeout không nhân đôi,
  progress flood không kéo dài deadline, grace drain bắt fit flush muộn
  sau khi worker chết, crash reconcile no-fit trong 0,30 s.
- Cổng cơ chế e2e (VM quota ~1,5 CPU, giả lập `HACKATHON_WORKERS=3`,
  set_000007, `--time-limit 110`): K13 fit, speculative K15 spawn,
  K14 fit 76,15% (min_gap 1,0311), adaptive kill nổ spawn+65 s ngay
  trong lúc race đang chạy, n = 14 giữ nguyên, runtime 104,5–105,3 s
  (2 lượt), checker độc lập errors=0. Đây là test orchestration, không
  phải đo hiệu năng 8 nhân.

## Phản tư đa AI (2026-12-18, text-only, Chrome Ken)

ChatGPT + Gemini trả lời; Claude/DeepSeek/Copilot đòi đăng nhập, Qwen
hết lượt khách, Perplexity đòi đăng ký, Grok chặn Cloudflare — không
bấm Login with Google. Cả hai xếp hạng giống nhau:
F (hồ sơ/release) > R (robustness cascade 550) > P2 (probe spec khác
950/450) > S2 (speculative thứ hai) > D (phá set_000350). Cả hai yêu
cầu hardening v19 trước merge (overrun budget+2+teardown, worker crash
không reconcile, queue feeder khi terminate) — đã thực hiện ở mục 3.

## Bảng số

Chưa đổi: **354 bộ, TB 79,26%, min 74,59% (set_000350)**,
set_000550 80,09%. v19 chỉ bật trên máy >= 8 nhân thật, chưa benchmark
8 nhân (A/B affinity-8 trên laptop còn chờ, device list trống);
mốc min 75% chưa đạt.
