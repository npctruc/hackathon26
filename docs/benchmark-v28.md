# Solver v28 (compaction penalty-ramp + nối lịch snapshot) — 2026-12-18

Đa AI vòng này (text-only, Chrome Ken, đóng hết tab): ChatGPT xếp
**A > B > D > C > F > E**, Gemini **A > D > B > F > C > E**, Duck.ai
(GPT-6 Luna) **A > D > B > F > C > E** (A = penalty-ramp/repair
compaction, B = race compaction đa seed, D = chốt lịch snapshot,
C = quét cờ PackingSolver, F = tăng tốc code compaction,
E = compaction riêng cho 350). Claude/DeepSeek/Qwen/Copilot đòi đăng
nhập, Grok kẹt Cloudflare, Perplexity ô nhập không nhận text — ghi
bằng chứng, không bấm login. Đồng thuận: snapshot excess ≤15 mm,
solver tới ~65–75 s, compaction 30–45 s, chừa verify, không ghi đè
incumbent đã verify.

## A — penalty-ramp đo trên seed 950 K23 excess 9,28 mm

Máy Yu tranh tải nặng cả vòng (load 3–18, render truyện + bench
laptop Ken chạy song song phía Ken) nên moves/s chỉ ~500–900 so với
~2.200 sạch; so sánh theo moves-to-fit:

- Control v27 PEN cố định 30, cap −5: feasible ~198k moves (90 s sạch).
- Ramp PEN 30→300, cap −2, STEP0 1,0: **first-fit 56,6 s / 49k moves**,
  verify min_gap 1,0316.
- Ramp PEN 30→1000, cap −1: first-fit 56,0 s / 54k moves, min_gap 1,0319.
- STEP0 2,5 (ramp 600) và 2,0 (ramp 300, seed khác): không fit 60 s,
  excess còn ~1,8–2,1 mm — step lớn tệ hơn, giữ STEP0 1,0.
- Bản production `compact_to_info` (ramp 300/cap −2/early-stop):
  fit 71,6 s dưới load 18 (35,5k moves), `verify_info` độc lập PASS
  min_gap 1,03004, đủ 552 item.

## Nối lịch (gate chặt, không đổi đường solo)

- Engine: callback gửi snapshot nghiệm hoàn chỉnh khi excess ≤30 mm
  và cải thiện ≥1 mm (throttle), `poll_race` giữ snapshot tốt nhất.
  Mock test snapshot queue PASS.
- `solve.py`: trong `spec_check`, khi incumbent = spec_k−1, snapshot
  excess ≤15 mm, còn ≥28 s: main process (core thứ 8 vốn rảnh) chạy
  compaction tối đa 45 s trong lúc worker race/spec vẫn chạy; nhận
  nghiệm chỉ sau `verify_info` như mọi fit PackingSolver. Một lần duy
  nhất, tắt bằng `HACKATHON_COMPACTION=0`. Máy <8 nhân không có spec
  worker nên đường solo giữ nguyên.

## Bảng số

Chưa đổi: **354 bộ, TB 79,26%, min 74,59% (set_000350)**,
set_000550 80,09% — chưa claim +1 bộ 950 vì chưa có vòng e2e 110 s
sạch tải chứng minh pipeline (spec snapshot ≤15 mm kịp lúc + compaction
fit trong phần còn lại). Laptop Ken đang chạy bench v26 20 file theo
yêu cầu Ken 19:35 18/12 nên A/B affinity 8 nhân chưa đo vòng này
(device list phía Yu rỗng; không tranh máy bench).
Vòng sau: (1) e2e 950 máy 8 nhân sạch (laptop Ken sau bench) claim
bảng nếu fit; (2) race compaction đa seed B nếu A đơn chưa đủ;
(3) quét cờ C còn nợ. Hạn đăng ký 23:59 20/12/2026: Ken còn form
fanpage + mẫu khai báo AI riêng + ký hồ sơ.
