# Solver v20 (band-stall + slope checkpoint stage 1,04L cascade solo)

Thay đổi v20 so v19 (chỉ lịch solo file yếu, stage bin nới 1,04L;
portfolio máy >= 8 nhân không đổi):

1. **Band-stall**: abort stage 1,04L khi excess trong (20, 50] mm,
   stage <= 45 s và 6 s không cải thiện. Probe quỹ đạo 2026-12-18:
   set_000550 K10 bin1,04 xuống excess 37,34 mm ở 36,27 s rồi đứng
   yên (checkpoint phẳng cũ chỉ abort ở 45 s, sau đó 1,02L fit
   28,7 s, tổng 100,5 s/110 s — biên mỏng). Band-stall cắt ở
   ~42,3 s, trả ~2,7 s cho stage 1,02L.
2. **Slope checkpoint** thay checkpoint phẳng (45 s, excess <= 15 mm):
   (45 s, <=15 mm, drop từ 25 s >= 30 mm) và (70 s, <=10 mm, drop
   từ 50 s >= 20 mm). Checkpoint phẳng cũ giết trajectory
   150-like trên máy chậm hơn: probe set_000150 K9 bin1,04 excess
   134,76 mm @35 s, 98,05 @45 s (drop 49 mm/20 s), vào band
   <=50 mm chỉ ở ~64 s rồi fit — cả checkpoint phẳng 45 s lẫn đề
   xuất checkpoint sớm 35 s <=25 mm của đa AI vòng này đều abort
   oan. Trần 45 s của band-stall cũng miễn trừ 150 (vào band muộn).

3. **Band checkpoint reserve**: tại điểm còn ~32 s (và ~20 s) ngân
   sách stage, excess near-miss (15, 60] mm abort sang fallback
   1,02L, excess > 60 mm đang giảm (150-like) giữ stage. Không có
   reserve, slope checkpoint có thể đốt hết ngân sách: e2e 550
   dưới tải VM cao stage 1,04 chạy 64 s, 1,02L không được chạy,
   tụt K10 — lỗi bắt được ở cổng e2e vòng này và sửa trước merge.

Logic quyết định tách thành hàm thuần `stall_band_abort` /
`checkpoint_abort` / `band_checkpoint_abort` trong
`solver/packingsolver_engine.py`, unit test 17/17 PASS trên quỹ đạo
probe thật (550 abort 42,3 s; 150 giữ ở cả hai checkpoint; band
checkpoint 550 abort/150 giữ; plain/no-complete giữ hành vi cũ).

Cổng cơ chế e2e set_000550 solo 110 s (2026-12-18 chiều): stage
1,04 abort ở 40,6 s (band-stall, excess 37,34 mm), stage 1,02L
được chạy 35,9 s — nhưng K10 không fit trên VM hiện tại (n=9,
104,3 s). Probe riêng 550 bin1,02: first complete 30,1 s, excess
16,60 mm @53,3 s, chưa fit ở 70 s, trong khi bench v15 sáng cùng
ngày 1,02L fit 28,7 s — VM/quota hiện chậm hơn rõ rệt, cascade
550 không thể fit 110 s ở điều kiện này kể cả lịch v19 (checkpoint
45 s chỉ cho 1,02L ~28 s). v20 cho fallback nhiều thời gian hơn
và giữ 150-like lâu hơn; không claim bảng số mới từ cổng này.
Probe phụ: set_000150 bin1,02 không nghiệm hoàn chỉnh trong 70 s
(1,04L là đường fit duy nhất của 150, không hard-cap stage được).

## Phản tư đa AI (2026-12-18, text-only)
ChatGPT + Gemini trả lời; Claude/DeepSeek/Copilot đòi đăng nhập,
Qwen hết lượt khách, Perplexity đòi đăng ký, Grok chặn Cloudflare —
không bấm Login with Google. ChatGPT: F > R > P2 > S2 > D. Gemini:
F > R > D > P2 > S2. Cả hai: làm F (full pack) trước, R chỉ probe/
điều chỉnh hẹp, probe quỹ đạo 150/550 trước khi merge — đã làm.
Ngưỡng checkpoint sớm hai AI đề xuất bị bác bằng số probe ở trên
(excess 150 @35 s = 134,76 mm, không phải ~25 mm như giả định).

## Full pack v19 (hướng F, cùng vòng)
Full pack dựng mới hoàn toàn từ HEAD f024170 + Google Doc hồ sơ đã
sửa v19 (không dùng pack v14.3 cũ): source zip (git archive),
hồ sơ DOCX/PDF 6 trang (số v19 đúng, không còn v14.3/352/78,55),
khai-bao-ai.md, CHECKLIST.md, MANIFEST.sha256 verify OK khi giải
nén thư mục sạch. Đã upload asset lên GitHub Release v19:
hackathon26-fullpack-v19-f024170.zip (SHA-256
fc88b477ac66c9a904391330e99662c7fcac3ebb51fe67806e02f10e8d8e8033).
Ken còn: form fanpage + mẫu khai báo AI riêng + ký hồ sơ + kiểm
tra A5, hạn 23:59 20/12/2026.

## Bảng số
Chưa đổi: **354 bộ, TB 79,26%, min 74,59% (set_000350)**,
set_000550 80,09%. v20 là robustness lịch solo (biên runtime
550, chống giết 150-like trên máy chậm), không claim tăng bộ;
mốc min 75% chưa đạt. A/B affinity-8 laptop Ken vẫn chờ
(device list trống).
