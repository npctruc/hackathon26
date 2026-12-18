# Solver v24 (ejection/seed-freeze FixedItem — reject) — 2026-12-18

Không đổi logic solver. Đa AI vòng này (text-only, Chrome Ken, đóng
hết tab): ChatGPT xếp **D (right-tail ejection) > A (seed-freeze) >
C (race schedule) > B (K±1 diagnostic 350)**; Gemini xếp ngược
**C > B > D > A**. Cả hai cùng cảnh báo freeze 30–50% toàn cục khóa
nghiệm xấu; Gemini xếp A cuối vì FixedItem có thể phá copies_min/
rotation, ChatGPT chỉ cho freeze consensus x<0,7L, 20–35%. Claude/
DeepSeek/Copilot đòi đăng nhập, Grok kẹt Cloudflare, Perplexity/
Qwen hết guest — không Login with Google. Ngưỡng merge D của
ChatGPT: fit K23 ≤105 s ở ≥2/3 lần chạy, hoặc excess ≤1,0 mm @90 s
lặp lại được, không mất claim đã fit trên ≥5 file; reject nếu sau
các ejection set excess vẫn ≥2,5 mm @105 s.

## Kiểm chứng API FixedItem

`InstanceBuilder.add_bin_type` không nhận fixed items trực tiếp,
nhưng JSON instance có: build → `instance.write()` → chèn
`bin_types[0].fixed_items=[{item_type_id, bl_corner, angle, mirror}]`
→ `InstanceBuilder.read()` → build. Test nhỏ: item ghim giữ nguyên
vị trí/góc, tính vào copies_min (copies_fixed=1, nghiệm đủ 10/10).
A/D khả thi kỹ thuật, đúng như vòng v23 ghi.

## Probe ejection set_000950 K23 (VM, tuần tự, SAFE 1,03)

Seed: default bin1,03L chạm excess **3,27 mm @88,3 s** (tái lập đúng
trajectory v22/v23; control riêng cũng 3,27 @88,7 s). Ejection:
ghim 536/552 item (xmax ghim ≤5992,2), thả 16 item tail xmax lớn
nhất, chạy lại 40 s → excess **99,81 mm** (nghiệm hoàn chỉnh đầu
174,01 @4,9 s, plateau cuối 99,81). Các biến thể trên seed yếu hơn
(excess 39,41, do callback copy item làm chậm search — xem dưới):
thả 83 item (freeze 85%) → 155,32 mm; thả 16 item → 126,18 mm;
thả 6 item (freeze 99%) → 62,92 mm plateau từ 14,8 s. Mọi tỉ lệ
thả đều thua seed rất xa: solver restart local search cho item tự
do, không warm-start từ nghiệm seed, nên ejection/FixedItem không
phá được plateau trong ngân sách còn lại. Theo ngưỡng đa AI:
**reject D và A dạng FixedItem**, không merge.

Bài học đo: callback copy toàn bộ 552 item mỗi improvement làm
trajectory chậm hẳn (excess @105 s 39,41 thay vì 3,27; nghiệm hoàn
chỉnh đầu 60,2 s thay vì 42,4 s). Capture nghiệm trong callback
phải throttle (chỉ khi excess giảm ≥3 mm) mới giữ nguyên tốc độ
search — production hiện chỉ gửi progress xmax nên không dính.

## Bảng số

Chưa đổi: **354 bộ, TB 79,26%, min 74,59% (set_000350)**,
set_000550 80,09%. Min 75% chưa đạt. A/B affinity-8 trên laptop
Ken vẫn chờ device khả dụng (device list trống vòng này). Vòng
sau theo Gemini: C lịch race 8 nhân giữ claim 100/450 + B
diagnostic 350, hoặc hướng phá plateau không qua FixedItem.
Hạn đăng ký 23:59 20/12/2026: Ken còn form fanpage + mẫu khai báo
AI riêng + ký hồ sơ.
