# Solver v21 (band-stall 6s → 8s) — probe P2/S2 bị bác, 2026-12-18

Thay đổi v21 so v20: cửa sổ band-stall stage 1,04L (solo) nới 6s → 8s.
Lý do (phản tư đa AI 2026-12-18, text-only): ChatGPT đề xuất 8s, Gemini
9–10s; cả hai đồng thuận 6s quá ngắn, nguy cơ cắt trajectory fit-muộn
đang phẳng tạm thời trước bước nhảy, trong khi set_000550 phẳng thật ở
excess 37,34 mm từ 36,3 s nên +2 s chỉ dời abort ~42,3 s → ~44,3 s,
vẫn trước checkpoint 45 s. Slope checkpoint và band reserve giữ nguyên.
Unit test logic band-stall 6/6 (550 abort ≥44,3 s không abort 42,3 s;
150 excess 98 mm ngoài band; stage >45 s miễn; excess ≤20 mm miễn).

## Probe vòng này (VM 4 nhân, tuần tự, không chồng benchmark)

P2 (defX1.02, hướng ChatGPT vòng trước): set_000950 K23 bin1,02 70 s và
set_000450 K29 bin1,02 70 s đều **không có nghiệm hoàn chỉnh** — bin chặt
hơn không giúp band file. Mở rộng 950: bin1,04 70 s cũng không nghiệm
hoàn chỉnh; bin1,10 excess còn 385,65 mm @70 s. Đối chứng cũ: 950 K23
defX1,03 excess 27,34 mm @100 s, addtY1,08 24,09 mm @99,4 s — vẫn là
spec tốt nhất cho 950, chưa fit.

S2 (đa dạng hoá stage 1,02 cho 550, cả hai AI xếp đầu; engine không có
tham số seed nên thử scheme): set_000550 K10 bin1,02 — default/xfine
25 s chưa nghiệm hoàn chỉnh (first complete baseline ~30,1 s, probe
25 s quá ngắn); additive 45 s không nghiệm hoàn chỉnh; default_xfine
45 s excess 71,21 mm. Baseline default: excess 16,60 mm @53,3 s.
Tiêu chí AI đặt (excess ≤10 mm) không đạt ở scheme nào → S2 bị bác,
không merge.

## Phản tư đa AI (2026-12-18 14:34–14:53, text-only, Chrome Ken)

ChatGPT + Gemini trả lời; Claude/DeepSeek/Copilot đòi đăng nhập, Grok
Cloudflare, Perplexity/Qwen đòi đăng ký/đăng nhập sau prompt — không
Login with Google, đóng hết tab. Xếp hạng: ChatGPT S2 > R2 > P2 > D > A;
Gemini S2 > P2 > R2 > D > A. Đồng thuận: S2 trước, D (set_000350,
plateau 61,13 mm) thấp, A cuối (laptop 8 nhân chưa khả dụng),
band-stall 6 s nên nới 8–10 s. Probe thực tế bác S2/P2 như trên;
v21 thực hiện phần nới band-stall (8 s, đầu bảo thủ của khoảng AI đề
xuất).

## Bảng số

Chưa đổi: **354 bộ, TB 79,26%, min 74,59% (set_000350)**,
set_000550 80,09%. Min 75% chưa đạt. A/B affinity-8 trên laptop Ken
vẫn chờ device khả dụng. Hạn đăng ký 23:59 20/12/2026: Ken còn form
fanpage + mẫu khai báo AI riêng + ký hồ sơ (full pack v19 đã có trên
Release v19).
