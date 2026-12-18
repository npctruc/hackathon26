# Solver v30 (quét cờ 350: manyhiY1.08 vào weak race) — 2026-12-18

Đa AI vòng này (text-only, Chrome Ken, đóng hết 10 tab): ChatGPT
**A>E>C>D>H>F>G>B**, Gemini **C>E>D>A>B** (loại H/G/F), Duck.ai
(GPT-6 Luna Reasoning) **C>A>E>F>D>H>G>B** (A = e2e 950 máy 8 nhân
sạch, C = quét cờ file yếu, E = tăng tốc compaction, D = nới gate
compaction hai tầng, F = LNS 350, H = nới guard speculative,
G = compaction mọi K, B = race compaction đa seed). Claude.ai/
DeepSeek/Copilot đòi đăng nhập (Google tới trang "Email or phone"
trống, không phiên sẵn), Grok kẹt Cloudflare, Perplexity/Qwen chặn
khách — ghi bằng chứng, không login. Đồng thuận: C+E đứng đầu khi
thiếu máy 8 nhân sạch; A là cổng claim bắt buộc; B cuối vì tranh
tải; H/G toàn cục dễ regression; D chỉ nới có điều kiện.

A chưa làm được: laptop Ken bench v26 từ 19:35, máy Yu quota
~1,5 CPU. Làm C tập trung file chặn min set_000350 K10.

## Quét cờ 350 K10 (SAFE 1,03)

Batch song song 4 process 90 s: xfineY1.08 excess 107,09 mm
(complete đầu 71,6 s) hơn ctrl addtY1.08 118,38 mm (84,3 s);
addtY1.12 135,22 mm (complete sớm 14,1 s nhưng excess cuối cao);
addtY1.04 không complete. Bốn process tranh quota nên số tuyệt đối
không so được với solo v25 — chỉ thứ hạng trong batch.

Solo đối chứng (cùng máy, cùng ngày, quota ~1,5 CPU nên excess
tuyệt đối cao hơn hẳn diag v25 54,89 mm @105 s; chỉ claim tương
đối): manyhiY1.08 (`default_manyhi`: many_items thresholds 64/16)
excess **83,15 mm @105 s**, complete đầu 32,7 s, mốc 99,07 mm
@~46,5 s tái lập 3/3 lần chạy; ctrl addtY1.08 **97,47 mm @105 s**,
complete đầu 48,7 s. manyhi hơn ctrl 14,3 mm dù lượt manyhi chịu
load nền cao hơn (3,56 so với 0,65). addtY1.06 không complete
trong 60 s solo; addtY1.12 solo 60 s excess 127,07 mm — họ addtY
vẫn thua, khớp kết luận v25 (1,08 là điểm ngọt, đổi bin không cứu
350). Theo ngưỡng Duck.ai (excess <25 mm trước 90 s mới đáng
compaction): không cấu hình nào đạt — compaction không cứu được
350, hướng cấu trúc còn lại là F (LNS) ở vòng sau.

## Thay đổi v30

`weak_specs`: manyhiY1.08 vào vị trí 5 (probe 5 worker vẫn chạy
được cho 350), addtY1.08 giữ vị trí 6 (trajectory v25 đã chứng
minh), defY1.04 xuống 7 (150 đã có defX1.04 ở vị trí 3). Đương
nhiệm đã secured trước weak race, nghiệm chỉ nhận sau verify độc
lập nên đổi thứ tự không làm tụt n; solo không đổi.

## Bảng số

Chưa đổi: **354 bộ, TB 79,26%, min 74,59% (set_000350)**,
set_000550 80,09%. Vòng sau: (1) A e2e 950 laptop Ken sau bench
v26, ≥2 lần, log t_snapshot/t_trigger/t_feasible/t_verify;
(2) F LNS 350 hoặc E tăng tốc compaction (spatial hash 8–16 mm,
mục tiêu 8–10k moves/CPU-s — ChatGPT); (3) D gate hai tầng chỉ
sau dữ liệu A. Nhắc Ken: form fanpage + khai báo AI + ký hồ sơ
trước 23:59 20/12/2026.
