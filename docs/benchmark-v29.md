# Solver v29 (tăng tốc compaction ~+25% moves/CPU) — 2026-12-18

Đa AI vòng này (text-only, Chrome Ken, đóng hết tab): ChatGPT xếp
**A > B > D > G > H > F > C > E**, Gemini **A > G > D > F > E > B > C > H**,
Duck.ai (Claude Haiku 5.5) **A > H > E > C > D > F > G > B**
(A = e2e 950 máy 8 nhân sạch để claim bảng, B = race compaction đa
seed, D = nới gate snapshot, G = compaction mọi file/K, E = tăng tốc
code compaction, F = LNS phá 350, C = quét cờ PackingSolver).
Claude.ai/DeepSeek/Copilot đòi đăng nhập, Grok kẹt Cloudflare,
Perplexity/Qwen chặn khách sau khi gửi — ghi bằng chứng, không login.
Đồng thuận 3/3: A đứng đầu; F không phá 350 trong một vòng; cảnh báo
chung là hard deadline compaction + verify trong trần 110 s và giữ
incumbent feasible làm đường lui.

A chưa làm được vòng này: laptop Ken đang bench v26 20 file theo yêu
cầu Ken 19:35 (không tranh máy), máy Yu 4 nhân load 9–21 tranh render
nên e2e 8 nhân không tái lập được. Thay vào đó làm E (Duck hạng 3,
profile trước khi sửa) vì đo được bằng moves/CPU-giây bất chấp tranh
tải và không đổi lịch/gate khi chưa có dữ liệu A (Duck cảnh báo D/G
nới mù là sớm; gate giữ nguyên excess ≤15 mm, còn ≥28 s).

## Profile + sửa (seed 950 K23 excess 9,28 mm, 552 mảnh)

Điểm nóng CPU/move: distance cặp gần ~23 µs × ~3,6 lần/move,
`Polygon(verts)` ~36 µs, `score()` O(n) ~17 µs, quét toàn bộ
`pair_viol` mỗi accept. Sửa giữ nguyên thuật toán/lịch SA:

- `shapely.polygons([verts])[0]` thay `Polygon(verts)` (~26 µs,
  hình học identical: area/bounds/distance khớp; fallback Polygon
  nếu shapely cũ không có ufunc).
- `score()` O(1): running sum xmax + sorted xmax (max/candidate max
  không quét 552 phần tử), không mutate xmax trước quyết định.
- Adjacency `item_pairs[i]` thay quét toàn bộ `pair_viol` khi accept.
- Neighbours dedup bằng stamp array thay set; inline bbox-check
  trước khi gọi distance.

## Đo A/B (cùng seed, máy tranh tải, so moves/CPU-giây)

- 25 s wall ×2 lượt đảo thứ tự: bản cũ 24.218 + 18.960 moves
  (4.666 + 4.580 moves/CPU-s), bản mới 32.233 + 24.378 moves
  (5.936 + 5.670 moves/CPU-s) — **~+25% moves/CPU**.
- Invariant sau chạy khớp tính lại từ đầu: sum/sorted xmax, adjacency
  hai chiều, số cặp viol.
- First-fit seed 950: **42,2 s wall dưới load ~9** (v28: 56,6 s),
  52.984 moves, excess −2,775 mm, verify độc lập min_gap 1,0305.
- Đường production `compact_to_info` → `verify_info` của solve.py:
  PASS, min_gap 1,0301, đủ 552 mảnh.
- `verify_snapshot` chỉ 0,056 s CPU nên reserve 3 s cuối lịch
  (`secs = min(remaining−3, 45)`) đủ cho verify kể cả tranh tải —
  trả lời cảnh báo deadline của ChatGPT/Duck.ai bằng số đo.

## Bảng số

Chưa đổi: **354 bộ, TB 79,26%, min 74,59% (set_000350)**,
set_000550 80,09% — vẫn chưa claim +1 bộ 950 vì thiếu e2e 110 s
máy 8 nhân sạch (hướng A, đồng thuận 3/3). Vòng sau: (1) A trên
laptop Ken sau khi bench v26 xong, log t_snapshot/t_trigger/
t_feasible/t_verify, chạy ≥2 lần; (2) tùy dữ liệu A mới xét D
(gate 22–25 mm, trigger còn ≥35–40 s, restart khi snapshot tốt hơn
≥5–8 mm — tham số ChatGPT/Gemini) hoặc B race đa seed; (3) C quét
cờ offline còn nợ. Hạn đăng ký 23:59 20/12/2026: Ken còn form
fanpage + mẫu khai báo AI riêng + ký hồ sơ (giao file đính kèm chat
theo Ken 20:11 18/12, không dùng Google Doc nữa).
