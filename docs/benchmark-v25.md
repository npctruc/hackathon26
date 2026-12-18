# Solver v25 (audit race C + diagnostic 350 B) — 2026-12-18

Không đổi logic solver (chỉ cập nhật comment spec 350 theo số đo mới).
Đa AI vòng này (text-only, Chrome Ken, đóng hết tab; ChatGPT/Gemini
đều hiện nút đăng nhập nhưng cho chat khách, không Login with
Google): **cả hai xếp C > B > E > F** — C audit lịch race 8 nhân giữ
claim 100/450, B diagnostic trajectory set_000350 K10, E đổi
SAFE/seed K−1, F compaction tự viết. Cả hai cảnh báo "false
confidence": mô phỏng máy ít nhân chỉ chứng minh logic, không chứng
minh hiệu năng 8 nhân thật (tranh cache/thermal có thể ăn biên
20–22 s của trajectory fit 88–90 s trong budget ~100 s). Ngưỡng:
C merge khi mock spawn/kill/accept đúng, overhead <1–2%; B giữ spec
350 nếu giảm ≥5 mm/20 s cuối (ChatGPT) hoặc slope >0,5 mm/10 s
(Gemini), loại nếu phẳng; E/F reject nếu thắng nhờ khe <1,03.

## C — audit + mock test lịch race/speculative

Mock test primitives race (queue giả + process thật): **12/12 PASS**
— fit xếp sau progress vẫn được drain ở `poll_race(timeout=0)`,
`best_xmax` cập nhật đúng, all-finished-no-fit không treo, worker
chết được reconcile sau grace drain 0,3 s, `kill_race` 5 process
teardown ~0 s không zombie, overhead poll 0,004 ms/call. Replay
adaptive kill 65 s (excess >110 mm) trên trajectory v22: 100/450/950
sống đúng, 500 bị kill đúng. Guard speculative qua đúng cho 100
(K17 util 80,8%), 450 (K29 79,7%), 950 (K23 80,0%); 350/550/500/150/
750/006 bị loại đúng thiết kế. Audit tĩnh: checkpoint kill 35 s gần
như không bao giờ bắn oan (climb/jump race chạy hết budget còn lại
nên vòng while chỉ quay lại khi đã fit hoặc hết giờ; speculative
được poll liên tục trong `attempt_race` async và drain cuối).
Điểm yếu còn lại đúng như đa AI cảnh báo: chưa đo race 8 nhân thật
nên **chưa claim +2 bộ (100/450)** vào bảng; affinity-8 trên laptop
Ken vẫn chờ.

## B — diagnostic trajectory set_000350 K10 (solo, 105 s/spec, SAFE 1,03)

| Spec | excess @30/60/85/105 s | Ghi chú |
|---|---|---|
| addtY1.08 | 83,15 / 64,25 / 61,13 / **54,89 mm** | còn giảm 6,24 mm trong 20 s cuối, cải thiện cuối 104,2 s |
| addtY1.12 | 106,04 / 75,80 / 71,08 / 67,93 mm | thua 1,08 |
| addtY1.05 | — / — / — / 65,57 mm | nghiệm hoàn chỉnh đầu ~88,7 s |
| defY1.04 | — / — / — / 60,00 mm | nghiệm hoàn chỉnh đầu 104,0 s |
| defX1.03, defX1.04 | không nghiệm hoàn chỉnh trong 105 s | trục X chết hẳn cho 350 K10 |

Số cũ "addtY1.08 plateau 61,13 mm từ 77,3 s" bị bác: trajectory
đứng yên 75,3–100,8 s rồi giảm tiếp từng nấc ~1,56 mm tới 54,89 mm
@105 s. Theo ngưỡng đa AI: **giữ addtY1.08** (slope cuối đạt cả hai
ngưỡng), 1,08 là điểm ngọt của họ addtY (1,05/1,12 đều thua), trục
X không đáng worker cho 350. Ngoại suy slope cuối (~0,31 mm/s) còn
cần ~175 s nữa mới fit — ngoài trần 110 s, nên 350 K10 vẫn chưa khả
thi bằng spec hiện tại; hướng sau phải đổi cơ chế chứ không đổi bin.

## Bảng số

Chưa đổi: **354 bộ, TB 79,26%, min 74,59% (set_000350)**,
set_000550 80,09%. Min 75% chưa đạt. Hạn đăng ký 23:59 20/12/2026:
Ken còn form fanpage + mẫu khai báo AI riêng + ký hồ sơ.
