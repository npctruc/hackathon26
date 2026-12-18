# Solver v23 (950 K23 scheme/bin sweep — plateau cấu trúc) — 2026-12-18

Không đổi logic solver. Đa AI vòng này (text-only, Chrome Ken, đóng hết
tab): ChatGPT + Gemini cùng xếp hạng **B > D > A > C** (B = phá
set_000950 K23 còn thiếu 3,27 mm; D = lịch race 8 nhân giữ claim
100/450; A = seed-freeze FixedItem; C = phá min set_000350).
Claude/DeepSeek đòi đăng nhập, Perplexity đòi đăng ký sau câu đầu,
Qwen hết guest limit — không Login with Google. Ngưỡng merge B cả hai
AI thống nhất: fit <=110 s hoặc excess@105 <=0,5–1,0 mm; reject nếu
không cấu hình nào <2,0 mm @105 s.

## Probe B (VM 4 nhân, tuần tự, budget 105 s, SAFE 1,03, K23)

| Cấu hình | excess @60/75/90/105 s | Kết quả |
|---|---|---|
| default bin1,03 (v22 baseline) | 94,04 / 27,34 / 9,28 / **3,27** | plateau cuối |
| default_xfine bin1,03 | 94,04 / 27,34 / 3,27 / **3,27** | chạm 3,27 sớm @89,6 s rồi đứng |
| default_manyhi bin1,03 | 94,04 / 45,46 / 27,34 / **3,27** | cùng điểm cuối, chậm hơn |
| additive bin1,03 | — / — / 112,36 / 69,70 | tệ hẳn, nghiệm hoàn chỉnh đầu @79,5 s |
| additive_tight bin1,03 | — / — / 112,36 / 69,70 | trùng additive |
| default bin1,04 | 61,55 / 37,34 / 25,27 / 19,25 | bin lỏng hơn lại tệ hơn |
| default bin1,02 | — / — / 101,66 / 65,14 | ép chặt cũng tệ |

Ba scheme multiplicative hội tụ đúng excess 3,27 mm (bước giảm lượng tử
~6,03 mm) — plateau cấu trúc, không phải thiếu tốc độ/độ phân giải.
Additive phá trajectory (đúng cảnh báo ChatGPT), bin 1,02/1,04 đều thua
1,03. Theo ngưỡng đa AI: **reject B**, không merge. 950 K23 chỉ còn
đường race 8 nhân (nhiều worker đa dạng chạy song song) hoặc
seed-freeze (A).

API kiểm tra thêm: OptimizeParameters không có initial-solution;
FixedItem tồn tại — A khả thi kỹ thuật, cả hai AI cảnh báo chỉ ghim
item ổn định/consensus 30–50%, giữ worker không freeze đối chứng.

## Bảng số

Chưa đổi: **354 bộ, TB 79,26%, min 74,59% (set_000350)**,
set_000550 80,09%. Min 75% chưa đạt. A/B affinity-8 trên laptop Ken
vẫn chờ device khả dụng (device list trống vòng này). Vòng sau: A
seed-freeze consensus có đối chứng, hoặc C K−1 diagnostic cho 350
(ChatGPT + Gemini cùng đề xuất). Hạn đăng ký 23:59 20/12/2026: Ken còn
form fanpage + mẫu khai báo AI riêng + ký hồ sơ.
