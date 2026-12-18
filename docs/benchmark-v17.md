# Solver v17 (speculative defX1.03 khởi động sớm, máy >= 8 nhân)

Thay đổi v17 so v16: chỉ trên máy nhiều nhân (portfolio hiệu chuẩn
probe), sau khi incumbent K70 đã secured và còn trong spawn budget
20 s (scale theo time-limit), solver spawn một worker nền defX1.03
(bin 1,03L, callback vẫn đòi xmax <= L) nhắm K_spec = K75 + 1 — đúng
target band của 7/7 file band 75–78% (K75 bằng incumbent ở cả 7
file). Worker nền chạy xuyên climb/jump; tới band stage nó race tiếp
cùng các spec band còn lại (addtY1.08, defX1.00, ...), nghiệm đầu
tiên verify độc lập min_gap >= 1,03 thắng. Incumbent đã verify trước
nên n không thể tụt; solo (< 8 nhân) giữ nguyên v15/v16.

Guard (phản tư đa AI 2026-12-18, xem dưới): chỉ spawn khi
util(K_spec) <= 83% và (util(K_spec) <= 81% hoặc per-set <= 6%) —
loại file yếu per-set lớn 150/350/550/750/006 (util K_spec
84,4–92,6%) và 500 (85,5%, per-set 7,78%). Khi worker nền chạy, các
portfolio climb/band/weak/jump giảm 1 worker để tổng worker không
đổi; race K70 giữ nguyên đủ worker (spawn sau K70). Checkpoint kill:
tới 35 s incumbent vẫn dưới K75 thì kill worker nền trả worker cho
climb/weak race; incumbent đạt K_spec cũng kill ngay. Không kill ở
weak race khi incumbent còn là bậc trung gian (set_000100 K15 =
71,3% climb tiếp lên K16 — lỗi này đã bắt được ở scratch vòng đầu).
Kill-switch: `HACKATHON_SPECULATIVE=0` tắt, `1` spawn từ t=0,
`3` không giảm portfolio (chỉ để A/B).

Động lực số đo: set_000100 incumbent K16 xong 12,9 s, cửa sổ race
K17 chỉ 91,4 s trong khi trajectory defX1.03 solo cần 95,9 s (fit
excess −2,74 mm, verify min_gap 1,0311). Spawn sau K70 (đo scratch:
t = 3,2 s) cho worker nền budget 100,8 s > 95,9 s trajectory.

## Phản tư đa AI (2026-12-18, text-only, Chrome Ken)

Hỏi ChatGPT + Gemini + Qwen (khách); Claude/DeepSeek/Copilot đòi
đăng nhập, Grok chặn Cloudflare, Perplexity hiện hộp đăng nhập sau
khi gửi — không bấm Login with Google. Xếp hạng biến thể: ChatGPT
A2 > A1 > A3, Gemini A2 > A1 > A3, Qwen A3 > A2 > A1 (A1 = spawn t=0
cắt portfolio K70; A2 = spawn sau K70; A3 = thêm worker không giảm
portfolio). Đồng thuận 3/3: A1 rủi ro nhất (cắt diversity race K70),
guard 83% đơn độc chưa đủ cần guard thời gian/checkpoint, giữ
addtY1.08 + defX1.00 đầu spec band, không thêm defX1.035 (Gemini:
tương quan gần hoàn hảo với 1,03). v17 chốt A2 + guard siết theo
Gemini (81%/per-set 6%) + spawn budget + checkpoint kill; A3 chỉ để
A/B qua env vì ChatGPT/Gemini cảnh báo thermal/HT trên 8 nhân logic.

## Cổng cơ chế (VM quota ~1,5 CPU, giả lập HACKATHON_WORKERS=3)

- set_000100 A2 full 110 s: K15 fit 2,8 s, speculative K17 spawn
  t = 3,2 s budget 100,8 s, K16 fit 48,6 s, band stage race chung tới
  deadline, n = 16/76,08% giữ nguyên, runtime 104,2 s, verify độc
  lập PASS min_gap 1,0301, không zombie. K17 không fit dưới tranh
  CPU quota 1,5 — đúng kỳ vọng, không claim +1 bộ.
- set_000100 A1 (spawn t=0, bản scratch trước phản biện): n = 16,
  104,6 s, verify PASS; phát hiện lỗi kill oan ở weak race bậc
  trung gian, đã sửa trước khi merge.
- set_000350 (guard loại): không spawn, K9/74,59% giữ nguyên,
  verify PASS. set_000500 (guard loại): không spawn, K10/77,77%,
  verify PASS.

## Bảng số

Chưa đổi: **354 bộ, TB 79,26%, min 74,59% (set_000350)**,
set_000550 80,09%. v17 chỉ bật trên máy >= 8 nhân thật và chưa có
benchmark 8 nhân (A/B affinity-8 trên laptop còn chờ); kỳ vọng +1 bộ
set_000100 (K17) nếu nhân máy chấm giữ trajectory 95,9 s, chưa khẳng
định tới khi đo race thật. Mốc min 75% chưa đạt.
