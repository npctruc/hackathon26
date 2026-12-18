# Solver v26 (seed-racing / SAFE / 950 hai giai đoạn — reject) — 2026-12-18

Không đổi logic solver. Đa AI vòng này (text-only, Chrome Ken, đóng
hết tab): ChatGPT xếp **F > A > B > E > D > C**, Gemini xếp
**A > F > E > B > D > C** (A = đổi seed/xáo trộn thứ tự chi tiết,
F = racing nhiều seed theo đường cong cải thiện, B = giảm safe khi
tìm, E = 950 hai giai đoạn bin khít nghiệm cũ, D = compaction tự
viết, C = thử K±1). Claude đòi đăng nhập (claude.ai/login, không
chat khách) — không bấm đăng nhập, ghi bằng chứng và bỏ qua.
Ngưỡng bác bỏ: A/F seed tốt nhất @35 s phải hơn gốc ≥8–10 mm và
@105 s dưới 45 mm; B safe 0,95 phải cải thiện ≥10 mm so với
54,89 mm; E excess 950 phải xuống <1,5–2,0 mm.

## A/F — xáo trộn thứ tự chi tiết, set_000350 K10 addtY1.08

Sàng lọc 35 s solo: gốc excess 79,98 mm (tái lập đúng trajectory
v25 @30 s = 83,15 mm); 6 seed xáo trộn: 75,25 / 78,40 / 75,25 /
87,91 / **73,67 (seed5)** / 75,25 mm. Seed tốt nhất chỉ hơn gốc
6,31 mm — dưới ngưỡng 8–10 mm của cả hai AI. Kiểm chứng tiền đề
racing: seed5 chạy tiếp 105 s cho excess **65,82 mm**, thua gốc
54,89 mm và đứng yên từ 63,4 s — dẫn trước @35 s bị đảo ngược,
trajectory sớm không dự báo được trajectory muộn. **Reject A/F**:
không racing seed, không đổi thứ tự đầu vào.

## B — giảm safe khi tìm

safe = 0,95 mm, addtY1.08, 105 s solo: excess **65,82 mm**, thua
cả mốc safe 1,03 (54,89 mm) — nới khe không mở thêm không gian
nén hữu ích, trajectory còn chậm hơn ở đầu (@30 s 89,50/75,25 mm
so với 83,15 mm). **Reject B**, giữ SAFE = 1,03 mm.

## E — set_000950 K23 hai giai đoạn

Bin ảo khít nghiệm cũ (6003,27 mm, default trục x), 105 s solo:
nghiệm hoàn chỉnh đầu @87,8 s ở đúng excess **3,27 mm** rồi đứng
— quay lại đúng plateau cấu trúc v23, không xuống dưới ngưỡng
1,5–2,0 mm. **Reject E**. Control defX1.03 đo lại cùng vòng tái
lập đúng 3,27 mm @105 s (94,04 @60 s, 27,34 @85 s).

## Ghi chú đo lường

Giữa vòng, vòng lặp OKI chạy flutter test tranh CPU (load 5,49/4
nhân) làm control 950 tụt xuống excess 167,65 mm; các probe chạy
trong khoảng tranh chấp đã đo lại khi tải hạ (seed5, safe, E đều
tái lập cùng kết quả). Probe bật
`use_local_search_nonlinear_programming` cho 350 bị OOM-kill —
không kết luận, không thử lại trong vòng này. Mọi probe sau này
phải kiểm tra load trước khi đo và kèm control tái lập.

## Bảng số

Chưa đổi: **354 bộ, TB 79,26%, min 74,59% (set_000350)**,
set_000550 80,09%. Min 75% chưa đạt. Còn lại chưa thử: D
compaction tự viết, C K±1 diagnostic, đo race 8 nhân thật trên
laptop Ken (claim 100/450). Hạn đăng ký 23:59 20/12/2026: Ken còn
form fanpage + mẫu khai báo AI riêng + ký hồ sơ.
