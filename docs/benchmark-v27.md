# Solver v27 (compaction tự viết phá plateau 950 — chưa nối lịch) — 2026-12-18

Đa AI vòng này (text-only, Chrome Ken, đóng hết tab): ChatGPT xếp
**D > G > J > C > I > H**, Gemini **D > J > C > G > I > H**, Duck.ai
(GPT-6 Luna) **D > G > J > C > I > H** (D = compaction tự viết,
G = quét cờ OptimizeParameters chưa bật, J = dồn lịch một spec,
C = diagnostic K±1, I = phân rã không gian, H = giới hạn góc xoay).
Claude/DeepSeek/Perplexity/Qwen/Copilot đòi đăng nhập, Grok kẹt
Cloudflare bot-check — ghi bằng chứng, không bấm login. Cả 3 xếp D
hạng 1, H hạng cuối; ngưỡng D trên 950: giảm ≥0,5–1,5 mm trong vài
phút đầu mới đáng tiếp tục.

## D — compaction penalty SA, set_000950 K23

Module mới `solver/compaction.py`: lấy nghiệm hoàn chỉnh của
PackingSolver (kể cả khi excess > 0), local search warm-start thật —
dịch/xoay từng item, thiên vị frontier xmax, score = excess +
30×(vi phạm khe 1,03 + vi phạm biên) + tie-break mean xmax; khoảng
cách Shapely + lưới bbox, ~2.200–5.700 move/s tuỳ tải máy; trạng
thái feasible tốt nhất được verify độc lập toàn cặp (prune bbox).

- Control capture defX1.03 105 s (máy đang tranh tải, load tới 3,69):
  excess **9,28 mm** (không tái lập 3,27 mm của vòng sạch v26 —
  quỹ đạo chậm hơn hẳn khi tranh CPU).
- Compaction seed 9,28 mm, 90 s: excess feasible **−6,875 mm**,
  verify độc lập PASS (552 item, xmax 5993,125, min_gap 1,0307,
  0 cặp vi phạm, 0 ngoài biên). **K23 fit được** — plateau 3,27 mm
  của PackingSolver không phải giới hạn hình học.
- Lặp seed khác 30 s: excess (còn vi phạm khe 0,0016 mm tổng) xuống
  0,69 mm; feasible-fit cần pha repair/penalty-ramp cuối để chốt.
- Pipeline 70 s solver + 40 s compaction: seed excess 94,04 →
  feasible 73,87 mm (biến thể mean-weight/step lớn: 73,23 mm) —
  tốc độ nén ~0,5 mm/s, chưa đủ khi seed còn xa. Điểm chia tối ưu
  nằm ở solver chạy tới excess ≲20 mm rồi compaction chốt; trên máy
  8 nhân compaction có thể chạy song song một worker riêng.

## D trên set_000350 K10 — chậm

Capture addtY1.08 70 s: excess 100,67 mm (tranh tải). Compaction
trục Y (khung phản chiếu) 20 s: excess 99,70 mm còn vi phạm nhỏ,
chưa feasible cải thiện — tốc độ nén trên 350 chậm hơn 950 nhiều,
không cứu min 74,59% trong ngân sách 110 s bằng đường này. (Bản
compaction trục Y đầu tiên có bug khung toạ độ làm excess tăng —
đã sửa bằng khung phản chiếu piece'/ang'=−ang/offset swap, số trên
là sau sửa.)

## C — biên K±1 (phân tích diện tích)

350: K9 74,59% / K10 82,88% / K11 91,17%. 950: K22 76,49% /
K23 79,97% / K24 83,45%. 550 K11 88,09%, 150 K10 92,57% — các
K+1 còn lại đều ở util rất cao, 950 K23 là K+1 khả thi nhất và nay
đã có nghiệm fit qua compaction.

## Bảng số

Chưa đổi: **354 bộ, TB 79,26%, min 74,59% (set_000350)**,
set_000550 80,09% — compaction chưa nối vào lịch chạy nên chưa
claim +1 bộ (950) vào bảng. Vòng sau: (1) nối compaction vào lịch
(worker song song máy ≥8 nhân + stage chốt solo khi excess nhỏ,
penalty-ramp/repair cuối, verify trước khi nhận); (2) đo pipeline
trọn 110 s trên 950 sạch tải; (3) quét cờ G (direct_trigonometry,
linear_programming, sequential_value_correction, dichotomic,
solution_pool) còn nợ; (4) đo race 8 nhân thật laptop Ken.
Hạn đăng ký 23:59 20/12/2026: Ken còn form fanpage + mẫu khai báo
AI riêng + ký hồ sơ.
