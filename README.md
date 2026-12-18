# IT Hackathon 2026 — Vòng loại: Xếp rập cắt vải (fabric nesting)

Solver cho bài toán lập sơ đồ cắt vải: xếp nhiều **bộ rập hoàn chỉnh** nhất lên tấm vải
6000×1500 mm, mỗi mảnh xoay tự do (không lật), khe dao cắt ≥ 1 mm, tối đa 2 phút/bộ.

## Chạy

```bash
pip install -r requirements.txt   # PackingSolver chính thức (MIT), Python >= 3.12
python3 solver/solve.py <input.json> <output.json> [--time-limit 110] [--safe 1.03] [--svg out.svg]
```

- Engine chính: **PackingSolver** của Florian Fontan, package Python chính
  thức `packingsolver==0.1.1446`, giấy phép **MIT**
  (https://github.com/fontanf/packingsolver). Không dùng wrapper
  `pyckingsolver` (AGPL-3.0). Nếu package không có sẵn, solver tự chuyển
  sang engine dự phòng tự viết chỉ dùng Python stdlib (kết quả thấp hơn).
  Trên máy không cài hệ thống, có thể giải nén package vào `tools/pylibs`
  cạnh thư mục repo, solver tự nhận.
- Không dùng mạng, không hard-code theo tên file/test — bố cục được tính hoàn toàn từ input.
- Output: `{"placements": [...]}` đúng định dạng đề bài (9 chữ số thập phân).

## Kiểm chứng độc lập

```bash
python3 solver/checker.py <input.json> <output.json>
```

Checker cần Shapely (`pip install -r requirements-checker.txt`). Checker tự viết theo đúng spec: khớp phép xoay+dời (sai số 1e-6 mm), nằm trong vải,
khoảng cách mọi cặp mảnh ≥ 1 mm (STRtree), đếm bộ hoàn chỉnh, tính n / WA / tỉ lệ dùng vải.

## Thuật toán

### Engine chính v7: PackingSolver (MIT) + tìm kiếm K thích ứng

Bài toán được đưa về **strip packing** (`OpenDimensionX`): vải rộng cố định
1500 mm, tối thiểu chiều dài đã dùng, trên **đa giác lõm thật** (không qua
convex hull), xoay liên tục 0–360°, không lật, khe giữa mọi cặp mảnh
≥ SAFE = 1,03 mm, chạm mép vải được phép. Mỗi attempt nhắm đúng K bộ hoàn
chỉnh (`copies = copies_min = K × quantity` từng loại mảnh) và **dừng ngay
khi vừa vải** (callback báo đủ mảnh và xmax ≤ 6000) nên attempt thành công
chỉ tốn thời gian tới lúc vừa, không đốt hết ngân sách.

Lịch attempt trong trần 110 s/file: attempt đầu nhắm
K70 = ⌈0,70 × 6000 × 1500 / diện tích một bộ⌉ với ngân sách 70 s; thành
công thì leo K+1 (25 s/attempt) tới khi hết giờ hoặc attempt thất bại;
thất bại thì lùi K70−1, K70−2. Mọi ứng viên đều qua **kiểm chứng toàn cục
trên đa giác thật** (đủ bộ, trong biên, khe mọi cặp) trước khi thành
nghiệm tốt nhất; `--safe 2.03` đổi khe áp đặt thành 2,03 mm cho kịch bản
khe 2 mm. Nếu package không có sẵn hoặc engine chính không đạt 60% mà còn
thời gian, engine dự phòng tự viết dưới đây chạy phần ngân sách còn lại và
nghiệm đã kiểm chứng tốt hơn thắng.

Phần đội tự viết: tích hợp engine, lịch tìm kiếm K thích ứng, dừng sớm,
kiểm chứng độc lập, emit đúng định dạng (set_id round-robin theo loại
mảnh), engine dự phòng và giao diện minh họa. Thư viện ngoài và giấy phép
được khai báo tại đây và trong `docs/khai-bao-ai.md`.

### Engine dự phòng tự viết (v4–v6): hull + NFP + mixK

1. **Convex hull thay cho mảnh thật.** Hull chứa mảnh nên `dist(hull) ≥ 1mm ⇒ dist(mảnh) ≥ 1mm`,
   hull trong vải ⇒ mảnh trong vải. Mất ~7% diện tích (area/hull trung vị 0.935) nhưng
   biến bài toán thành packing của đa giác lồi — nhanh và an toàn.
2. **Bottom-left với No-Fit Polygon (NFP) chính xác.** Với mỗi mảnh và mỗi góc xoay
   (0°/90°/180°/270° trong hệ chuẩn mà đường kính hull nằm ngang), vị trí thấp nhất
   (y nhỏ nhất, rồi x nhỏ nhất) được tìm bằng giao của NFP (tổng Minkowski của hull
   đã nở 1.03 mm với hull đối tác) với đường ngang y = đỉnh của mảnh đã đặt.
   Thêm góc xoay khác (mỗi 30°/45°) đã thử và **không tốt hơn** (thậm chí tệ hơn).
3. **Trượt khít (slide) chính xác theo NFP**: sau khi đặt, trượt xuống rồi sang trái
   tới khi chạm NFP của mảnh khác (không dùng binary search xấp xỉ).
4. **Xếp theo bộ**: mỗi bộ xếp các mảnh theo diện tích giảm dần; xếp xong 1 bộ mới
   sang bộ tiếp. Khi 1 bộ xếp dở → thử lại bộ đó với thứ tự khác (cao nhất, rộng
   nhất, diện tích tăng dần, mảnh lỗi lên trước) — bước này cứu được nhiều bộ
   (VD set_000002: 18 → 22 bộ).
5. **Trộn mảnh mixK + continuation (v5)**: nếu run đầu bị cắt thời gian mà
   còn xa giới hạn trên (n < 0,75·UB) thì resume chính run đó tới trần cứng
   thay vì restart. Sau đó thử xếp toàn bộ mảnh của đúng K = incumbent+1 bộ
   trong một dòng theo diện tích giảm dần (bỏ kỷ luật từng bộ, mảnh không
   đặt được thì bỏ qua, đếm bộ hoàn chỉnh ở cuối); thành công thì lặp K+1,
   thất bại thì thử hai seed nhiễu sigma 0,5. Luôn giữ nghiệm tốt nhất đã
   kiểm chứng nên không tụt n so với bản trước.
6. **Racing thích ứng (v4)**: run đầu (thứ tự diện tích) được đo thời gian để
   phân loại tốc độ decoder. File nhanh: đua các thứ tự nhiễu
   `area × lognormal(0, sigma)` với seed cố định (deterministic), dừng sau 7 seed
   không cải thiện, ngân sách mềm tối đa 60 s. File chậm: chạy suite thứ tự
   deterministic (cao/rộng/chu vi/diện tích tăng dần) với cap chia đều phần thời
   gian còn lại. Chỉ kéo dài ngân sách một lần khi suýt thêm được bộ tiếp theo
   (đặt được ≥90% mảnh của bộ nữa). Luôn giữ nghiệm tốt nhất đã kiểm chứng.
7. **Verify toàn cục**: nghiệm tốt nhất được kiểm chứng trên đa giác thật
   (đủ bộ, trong biên, khe mọi cặp) trước khi xuất; nếu vi phạm thì thử ứng
   viên kế tiếp hoặc cắt bỏ bộ nguyên vẹn — không bao giờ xuất bố cục vi phạm.
   Mặc định khe an toàn SAFE = 1.03 mm; `--safe 2.03` chạy kịch bản khe 2 mm.

## Kết quả trên tập train (đã kiểm chứng 0 lỗi bằng checker độc lập)

Benchmark hiện tại (bản ổn định v26; lịch solo v15, v16–v21 thêm cơ chế
máy >= 8 nhân và độ bền lịch chạy, v22–v26 là kiểm chứng/loại hướng
không đổi logic, chưa bench máy 8 nhân thật) trên **20 file chuẩn**
(8 file train đầu + 12 file phân tầng cách đều), `--time-limit 110`, chạy tuần tự từng file, verify
độc lập 20/20: **tổng 354 bộ, tỉ lệ dùng vải trung bình 79,26%, thấp
nhất 74,59% (set_000350), set_000550 80,09%**, khe nhỏ nhất thật
≥ 1,0300 mm, thời gian solver tối đa ~106 s. Chi tiết:
`docs/benchmark-v15.md` … `docs/benchmark-v27.md`.
Đây là mẫu 20 file, chưa chạy toàn bộ 1000 file; mốc min 75% chưa đạt
(set_000350 chặn). Lịch sử: v13 đạt 352 bộ, TB 78,55%, min 74,05%
(`docs/benchmark-v13.md`).

**v14 (máy chấm nhiều nhân):** máy khai báo >= 8 CPU được probe thông lượng
song song thật (~1,8 s); chỉ khi song song là thật solver mới chạy portfolio
tối đa 6 worker hiệu chuẩn theo probe (mỗi spec một nhân trọn ngân sách:
bin nới trục X 1,02/1,10/1,04/1,03×L, trục Y 1,08/1,04×W...), worker thua bị kill ngay khi
có fit. Các spec yếu đã fit solo tái lập: set_000550 K10 (bin 1,02L),
set_000750 K9 (1,10L), set_000150 K9 83,31% (1,04L, 72,8–80,1 s),
set_000006 K16 79,39% (1,03L, 86,7–90,2 s). Máy < 8 nhân hoặc probe cho
thấy quota CPU ẩn: chạy lịch solo v15 dưới đây. Benchmark 20 file ở trên
là của lịch solo v13; portfolio 8 nhân chưa có benchmark trọn bộ trên máy
8 nhân thật.

**v15 (solo cascade checkpoint):** file yếu (đương nhiệm < 75%) chạy tuần
tự stage bin nới 1,03L → 1,10L → 1,04L → 1,02L với checkpoint watchdog ở
process cha theo quỹ đạo excess(t), stage sai dấu vân tay bị cắt ở
10–45 s để stage đúng factor còn đủ ngân sách fit. Đo 2026-12-18
(5 file yếu + 3 đối chứng, verify độc lập PASS 8/8): set_000150
8 → **9 bộ/83,31%**, set_000006 15 → **16 bộ/79,39%**, set_000550 giữ
10/80,09%, set_000750 giữ 9/81,74%, set_000350 giữ 9/74,59% (file duy nhất
còn chặn min 75%), đối chứng 000/002/007 không tụt. Bảng 20 file v15 đã bench trọn bộ
(12 file còn lại đo 2026-12-18, verify 20/20): **354 bộ, TB 79,26%,
min 74,59% (set_000350)**. Chi tiết: `docs/benchmark-v15.md`.

**v16 (band 75–78% trên máy >= 8 nhân):** portfolio mở ngưỡng race K+1
bin nới từ đương nhiệm < 75% lên < 78% (spec defX1.03/addtY1.08 trước,
bin đúng thứ ba); đương nhiệm đã verify nên không tụt n, solo giữ v15.
Probe solo set_000100 K17 defX1.03 fit excess −2,74 mm ở 95,9 s
(verify min_gap 1,0311) nhưng race thật còn ~91 s nên chưa claim tăng
bảng: vẫn **354 bộ, TB 79,26%, min 74,59% (set_000350)** tới khi đo
trên máy 8 nhân thật. Chi tiết: `docs/benchmark-v16.md`.

**v17 (speculative defX1.03 sớm, máy >= 8 nhân):** sau khi K70
secured (spawn budget 20 s), một worker nền defX1.03 nhắm K75+1 chạy
xuyên climb tới band race, portfolio khác giảm 1 worker, guard
util(K75+1) <= 83% + checkpoint kill 35 s; set_000100 worker nền có
budget 100,8 s thay cửa sổ race 91,4 s cho trajectory fit 95,9 s.
Bảng chưa đổi **354 bộ, TB 79,26%, min 74,59% (set_000350)** tới khi
đo máy 8 nhân thật. Chi tiết: `docs/benchmark-v17.md`.

**v18 (adaptive kill speculative, máy >= 8 nhân):** probe defX1.03 K+1
band còn lại (007/003/450/850/950) 0/5 fit, excess @60 s >= 136,87 mm
hoặc không nghiệm hoàn chỉnh, trong khi set_000100 excess @60 s
81,86 mm — worker nền nay bị kill 65 s sau spawn nếu excess > 110 mm
hoặc chưa có nghiệm hoàn chỉnh, core trả cho spec band tiếp theo.
Bảng chưa đổi **354 bộ, TB 79,26%, min 74,59% (set_000350)**.
Chi tiết: `docs/benchmark-v18.md`.

**v19 (async portfolio race + poll drain/hardening, máy >= 8 nhân):**
portfolio race chạy async để worker speculative được poll giữa
jump/climb/band race (fit nhận ngay, adaptive kill đúng hẹn);
`poll_race` drain hết queue kể cả timeout=0; race deadline cap dự trữ
teardown, worker crash được reconcile sau grace drain 0,3 s. Test
tổng hợp 10/10 + cổng cơ chế set_000007 n=14/76,15% giữ nguyên,
checker độc lập errors=0. Bảng chưa đổi **354 bộ, TB 79,26%, min
74,59% (set_000350)**. Chi tiết: `docs/benchmark-v19.md`.

**v20 (band-stall + slope checkpoint stage 1,04L, solo):** stage
1,04L abort sớm khi excess trong (20, 50] mm, stage <= 45 s và 6 s
không cải thiện (set_000550 excess 37,34 mm @36,3 s rồi đứng yên,
cắt ~42,3 s thay checkpoint 45 s, nới biên 100,5 s/110 s); checkpoint
phẳng 45 s đổi slope-aware để không giết trajectory 150-like trên
máy chậm (excess 98,05 mm @45 s nhưng drop 49 mm/20 s, vào band
<=50 mm ở ~64 s). Unit test logic 17/17 trên quỹ đạo probe. Bảng chưa
đổi **354 bộ, TB 79,26%, min 74,59% (set_000350)**. Chi tiết:
`docs/benchmark-v20.md`.

**v21 (band-stall 6 s → 8 s, solo):** phản tư đa AI 2026-12-18
(ChatGPT 8 s, Gemini 9–10 s) đồng thuận cửa sổ stall 6 s quá ngắn,
dễ cắt trajectory fit-muộn đang phẳng tạm thời; set_000550 phẳng thật
nên abort chỉ dời ~42,3 s → ~44,3 s. Probe cùng vòng bác P2
(defX1,02 cho 950 K23/450 K29: 70 s không nghiệm hoàn chỉnh) và S2
(550 K10 bin1,02 đổi scheme additive/xfine: không nghiệm hoàn chỉnh
45 s / excess 71,21 mm, thua default 16,60 mm @53,3 s). Bảng chưa đổi
**354 bộ, TB 79,26%, min 74,59% (set_000350)**. Chi tiết:
`docs/benchmark-v21.md`.

**v22 (R2 trajectory band + replay-oracle):** ChatGPT + Gemini cùng
xếp R2 hạng 1; đo trajectory defX1.03 đầy đủ: set_000100 K17 fit
-2,74 mm @88,1 s, **set_000450 K29 fit -2,74 mm @90,2 s** (tái lập
89,5 s, verify độc lập PASS min_gap 1,0305 — trước đây ghi "dead"),
set_000950 K23 excess 3,27 mm @105 s chưa fit, set_000500 K11 không
nghiệm hoàn chỉnh. Replay band-stall 8 s trên 6 trajectory: 0 false
kill, cap stage <=45 s là thứ giữ an toàn (950 plateau 14,1 s trong
band ở 74,6 s rồi vẫn giảm). Adaptive kill v18 được xác nhận đúng
trên số mới. Bảng chưa đổi **354 bộ, TB 79,26%, min 74,59%
(set_000350)** tới khi đo race 8 nhân thật. Chi tiết:
`docs/benchmark-v22.md`.

**v23 (950 K23 scheme/bin sweep):** ChatGPT + Gemini cùng xếp phá
set_000950 K23 (thiếu 3,27 mm) hạng 1; đo 6 biến thể (xfine, manyhi,
additive, additive_tight, bin 1,02/1,04) — ba scheme multiplicative
hội tụ đúng excess 3,27 mm, additive/bin lệch đều tệ hơn: plateau cấu
trúc, reject theo ngưỡng đa AI, không merge logic. Bảng chưa đổi
**354 bộ, TB 79,26%, min 74,59% (set_000350)**. Chi tiết:
`docs/benchmark-v23.md`.

**v24 (ejection/seed-freeze FixedItem):** ChatGPT xếp right-tail
ejection hạng 1, Gemini xếp lịch race 8 nhân hạng 1 và seed-freeze
cuối; đo ejection trên set_000950 K23 từ seed excess 3,27 mm (ghim
536/552 item, thả 16 item tail, 40 s) cho excess 99,81 mm — solver
restart local search, không warm-start, mọi tỉ lệ thả đều thua seed:
reject cơ chế FixedItem, không merge logic. Bảng chưa đổi **354 bộ,
TB 79,26%, min 74,59% (set_000350)**. Chi tiết:
`docs/benchmark-v24.md`.

**v25 (audit race + diagnostic 350):** ChatGPT + Gemini cùng xếp
audit lịch race 8 nhân > diagnostic set_000350 K10 > đổi SAFE/seed >
compaction. Mock test race primitives 12/12 PASS (drain fit sau
progress, kill/reconcile bounded, overhead poll 0,004 ms/call),
adaptive kill replay đúng trên trajectory v22, guard speculative
qua đúng 100/450/950 — nhưng chưa đo 8 nhân thật nên chưa claim
+2 bộ. Diagnostic 350 K10: addtY1.08 excess **54,89 mm @105 s** và
còn giảm 6,24 mm/20 s cuối (bác số cũ "plateau 61,13 mm"), addtY
1,05/1,12 thua (65,57/67,93 mm), defX1.03/1,04 không nghiệm hoàn
chỉnh — giữ addtY1.08, ngoại suy còn ~175 s mới fit nên 350 vẫn
chặn min. Bảng chưa đổi **354 bộ, TB 79,26%, min 74,59%
(set_000350)**. Chi tiết: `docs/benchmark-v25.md`.

**v26 (seed-racing / SAFE / 950 hai giai đoạn — reject):** ChatGPT
xếp F>A>B>E>D>C, Gemini A>F>E>B>D>C. Xáo trộn thứ tự chi tiết cho set_000350 K10:
seed tốt nhất @35 s hơn gốc chỉ 6,31 mm (dưới ngưỡng 8–10 mm) và
@105 s excess 65,82 mm thua gốc 54,89 mm — dẫn trước sớm bị đảo
ngược, reject racing seed. Giảm safe xuống 0,95 mm khi tìm cho
excess 65,82 mm, thua mốc 1,03 mm. set_000950 K23 bin khít nghiệm
cũ (6003,27 mm) quay lại đúng plateau 3,27 mm. Bảng chưa đổi
**354 bộ, TB 79,26%, min 74,59% (set_000350)**. Chi tiết:
`docs/benchmark-v26.md`.

**v27 (compaction tự viết phá plateau 950):** ChatGPT/Gemini/Duck.ai
cùng xếp compaction hạng 1. Module `solver/compaction.py` (penalty SA
warm-start, thiên vị frontier, Shapely) nén nghiệm set_000950 K23 từ
excess +9,28 mm xuống **−6,875 mm feasible trong 90 s, verify độc lập
PASS min_gap 1,0307** — K23 fit được, plateau 3,27 mm không phải giới
hạn hình học. Tốc độ nén ~0,5 mm/s từ seed xa; 350 K10 nén chậm, chưa
cứu min. Chưa nối vào lịch chạy nên bảng chưa đổi **354 bộ, TB
79,26%, min 74,59% (set_000350)**. Chi tiết: `docs/benchmark-v27.md`.

**v28 (compaction penalty-ramp + nối lịch):** ChatGPT/Gemini/Duck.ai
cùng xếp penalty-ramp hạng 1, compaction riêng cho 350 hạng cuối.
Ramp PEN 30→300 + cap excess −2 + early-stop: seed 950 K23 excess
9,28 mm first-fit **49k moves** (control v27 ~198k moves), verify
min_gap 1,0316; step lớn 2,0–2,5 tệ hơn. Đã nối vào lịch máy ≥8 nhân:
spec worker gửi snapshot khi excess ≤30 mm, main process chạy
compaction khi snapshot excess ≤15 mm và còn ≥28 s, nhận nghiệm sau
verify độc lập (`HACKATHON_COMPACTION=0` để tắt; solo không đổi).
Chưa có e2e 110 s sạch tải nên bảng chưa đổi **354 bộ, TB 79,26%,
min 74,59% (set_000350)**. Chi tiết: `docs/benchmark-v28.md`.

**v29 (tăng tốc compaction):** đa AI đồng thuận e2e 950 máy 8 nhân
sạch đứng đầu nhưng laptop đang bench v26 nên chưa đo được; thay vào
đó profile + tối ưu code compaction (shapely.polygons, score O(1),
adjacency index, stamp neighbours): **~+25% moves/CPU**, first-fit
seed 950 K23 42,2 s dưới tranh tải (v28: 56,6 s), verify min_gap
1,0305, đường production `compact_to_info` → `verify_info` PASS.
Gate/lịch giữ nguyên, bảng chưa đổi **354 bộ, TB 79,26%, min 74,59%
(set_000350)**. Chi tiết: `docs/benchmark-v29.md`.

**v30 (quét cờ 350):** đa AI xếp quét cờ file yếu + tăng tốc
compaction đứng đầu khi thiếu máy 8 nhân sạch. Solo đối chứng
set_000350 K10 cùng máy/cùng ngày: manyhiY1.08 excess 83,15 mm
@105 s hơn ctrl addtY1.08 97,47 mm (complete đầu 32,7 so với
48,7 s; quota ~1,5 CPU nên chỉ claim thứ hạng tương đối, không so
số tuyệt đối với diag v25). manyhiY1.08 vào vị trí 5 của weak
race, addtY1.08 giữ vị trí 6; đương nhiệm secured trước race nên
không tụt n, solo không đổi. Bảng chưa đổi **354 bộ, TB 79,26%,
min 74,59% (set_000350)**. Chi tiết: `docs/benchmark-v30.md`.

| file | n | tỉ lệ dùng vải | thời gian |
|------|---:|---------------:|----------:|
| set_000000 | **29** | 80,85% | ~97 s |
| set_000001 | **22** | 78,14% | ~97 s |
| set_000002 | **27** | 84,12% | ~97 s |
| set_000003 | **16** | 77,88% | ~97 s |
| set_000004 | **14** | 80,79% | ~97 s |
| set_000005 | **21** | 80,06% | ~97 s |
| set_000006 | **16** | 79,39% | ~97 s |
| set_000007 | **14** | 76,15% | ~97 s |

8 file đầu: tổng **159 bộ**, trung bình **79,67%** (bản v5 tự viết: 134 bộ,
66,8%). Output đã kiểm chứng của 8 file đầu nằm ở `results/`.

Kịch bản khe 2 mm (`--safe 2.03`, thử 4 file): set_000000 giữ 23 bộ,
set_000002 còn 21, set_000005 còn 16, set_000007 còn 11 — khe 2 mm tốn
khoảng 1 bộ/file. Đề thi ghi g = 1 mm nhưng buổi giải thích đề có nhắc
2 mm; đội giữ SAFE = 1.03 mm theo đề thi cho tới khi có xác nhận chính thức.

Nhận xét: mảnh train gần lồi (44% gần như lồi hoàn toàn, không có hình tròn trong
1000 file train) nên hull là xấp xỉ tốt; mảnh dài/mỏng (dài trung vị 171 mm, ngắn 69 mm)
nên xếp ngang theo chiều dài vải hiệu quả nhất.

## Cấu trúc

```
solver/
  solve.py     solver chính v26 hybrid (PackingSolver MIT + fallback tự viết)
  packingsolver_engine.py  tích hợp package chính thức packingsolver (MIT)
  checker.py   checker độc lập theo spec (cần Shapely)
  to_demo.py   chuyển output PDF-format sang định dạng nạp được của web demo
dataset/train/ 8 file train đầu (set_000000..set_000007) để chạy/kiểm chứng ngay;
               bộ đầy đủ 1000 file: https://github.com/miqua2308/ITHackathon
results/       output JSON đã kiểm chứng cho các file đã chạy
web/index.html giao diện web minh họa (mở trực tiếp, nạp input + placement JSON,
               vẽ sơ đồ SVG, số liệu n/util/WA, bảng benchmark, tải SVG)
docs/khai-bao-ai.md  khai báo sử dụng AI + thư viện ngoài theo Điều 10 Thể lệ
docs/benchmark-v29.md benchmark/cơ chế v29 (tăng tốc compaction +25% moves/CPU)
docs/benchmark-v28.md benchmark/cơ chế v28 (compaction ramp + nối lịch snapshot)
docs/benchmark-v27.md benchmark/cơ chế v27 (compaction phá plateau 950)
docs/benchmark-v26.md benchmark/cơ chế v26 (seed-racing/SAFE/950 hai giai đoạn — reject)
docs/benchmark-v25.md benchmark/cơ chế v25 (audit race + diagnostic 350)
docs/benchmark-v24.md benchmark/cơ chế v24 (ejection FixedItem — reject)
docs/benchmark-v23.md benchmark/cơ chế v23 (950 K23 scheme/bin sweep — reject)
docs/benchmark-v22.md benchmark/cơ chế v22 (trajectory band + replay-oracle)
docs/benchmark-v21.md benchmark/cơ chế v21 (band-stall 8 s, solo)
docs/benchmark-v20.md benchmark/cơ chế v20 (band-stall + slope checkpoint 1,04L, solo)
docs/benchmark-v19.md benchmark/cơ chế v19 (async race + poll drain, máy >= 8 nhân)
docs/benchmark-v18.md benchmark/cơ chế v18 (adaptive kill speculative, máy >= 8 nhân)
docs/benchmark-v17.md benchmark/cơ chế v17 (speculative defX1.03, máy >= 8 nhân)
docs/benchmark-v16.md benchmark/cơ chế v16 (band 75-78%, máy >= 8 nhân)
docs/benchmark-v15.md benchmark v15 trên 20 file chuẩn (354 bộ)
docs/benchmark-v13.md benchmark v13 trên 20 file chuẩn
docs/benchmark-v12.md benchmark v12 trên 20 file chuẩn
docs/benchmark-v11.md benchmark v11 trên 20 file chuẩn
docs/benchmark-v10.md benchmark v10 trên 20 file chuẩn
docs/benchmark-v9.md benchmark v9 trên 20 file chuẩn
docs/benchmark-v7.md benchmark v7 trên 20 file chuẩn
requirements.txt     packingsolver==0.1.1446 (MIT)
```

## Kiểm chứng bằng checker của web demo

Output của solver đúng theo đề thi (piece_id = id gốc trong input, xoay góc
bất kỳ), nhưng web demo đổi id mảnh thành chữ cái (A, B, C, … theo thứ tự
input) khi nạp file, rồi gắn thêm tiền tố tên file (`set_000000.json::B`),
nên bộ nạp bố trí chỉ khớp piece_id dạng `"<tên file>::<chữ>"` KHÔNG có số
thứ tự bản sao (vd `set_000000.json::B`); đã kiểm chứng thực tế: `"B"`,
`"B1"` và `"set_000000.json::B1"` đều bị từ chối, chỉ
`"set_000000.json::B"` nạp được. Bộ nạp cũng chỉ suy ra được góc xoay
0/90/180/270 từ vertices — nên không nạp trực tiếp được file output của
solver. `to_demo.py` chuyển sang định dạng native của demo
(piece_id = `"<tên file>::<chữ>"`, x/y/rotation quanh trọng tâm, rotation
chuẩn hoá về [0, 360) vì checker của demo từ chối góc âm, và nudge 0.001 mm
giữ các đỉnh sát mép vải không bị làm tròn ra ngoài) để checker của demo tự
kiểm chứng hình học:

```bash
python3 solver/to_demo.py dataset/train/set_000000.json results/set_000000.json results/set_000000.demo.json
# rồi trên demo: "Mở tệp JSON" <- set_000000.json, "Nạp bố trí" <- set_000000.demo.json, "Nộp"
```

Chuyển đổi đã tự kiểm chứng cục bộ: dựng lại 276 mảnh theo đúng mô hình của
demo, sai số đỉnh tối đa 0.001 mm (chính bằng nudge). Lưu ý demo giới hạn
tối đa 400 mảnh nạp vào (set_000002 với 572 mảnh không nạp được vào demo).

**Kết quả kiểm chứng trên demo (2026-12-09, 2 lần chạy độc lập):** bố trí
nạp đủ 276 mảnh / 23 bộ, không lỗi nạp; sau khi sửa góc xoay, demo vẫn báo
12 vi phạm "khe dao (< 1 mm)" và Submit cho n = 0, KHÔNG HỢP LỆ. Nhưng dựng
lại đúng file đã nạp bằng Shapely cho thấy khe hở nhỏ nhất giữa 2 mảnh là
**1.033 mm** — không có cặp nào vi phạm khe 1 mm thật sự; các cách tính
khác (khe hình tròn bao, bbox, hull, làm tròn góc, đặt sai tâm xoay…) cũng
không cho ra đúng 12. Giao diện demo không cho biết 12 vi phạm là cặp mảnh
nào (bấm vào dòng vi phạm không highlight). Quy tắc trên trang xác nhận khe
đo giữa 2 đường viền, ≥ 1 mm, chạm mép vải vẫn hợp lệ — khớp đề PDF.
Kết luận hiện tại: bố trí đúng theo đề PDF (checker độc lập `checker.py`:
0 lỗi, n = 23); 12 vi phạm trên demo nhiều khả năng là quirk/bug của
checker demo, chưa xác định được nguyên nhân chính xác (chưa đọc được code
JS của checker). **Đề PDF mới là chuẩn chấm chính thức**, demo chỉ là công
cụ xem trước.

**Thí nghiệm bisection (2026-12-09 ~03:37–03:41):** nạp từng phần bố trí
lên demo và đếm vi phạm: bộ 1 = 0, bộ 2 = 0, quý 1 (bộ 1–5) = 0, quý 2
(bộ 6–11) = 2, quý 3 (bộ 12–17) = 2, quý 4 (bộ 18–23) = 2, nửa A
(bộ 1–11) = 3, nửa B (bộ 12–23) = 6, toàn bộ = 12. Suy ra: 1 cặp vi phạm
vắt qua quý 1–2, 2 cặp vắt qua quý 3–4, 3 cặp vắt qua hai nửa — tức 12 cặp
trải đều khắp bố trí, không tập trung ở một bộ hay một vùng nào, và bộ đơn
lẻ nạp lên đều sạch (0 vi phạm). Quan trọng hơn: các cặp bị gắn cờ KHÔNG
phải là các cặp gần nhau nhất theo hình học — 26 cặp gần nhất (khe
< 1.0345 mm) phân bố hoàn toàn khác (7 cặp trong quý 1, nơi demo báo 0).
Một checker đo đúng khoảng cách đường viền sẽ gắn cờ các cặp gần nhất
trước; checker demo thì không, nên nó không đo khoảng cách như đề PDF quy
định. Các file bố trí từng phần nằm ở `results/partials/`.

## Hạn chế đã biết

- Dùng hull nên bỏ qua khả năng lồng mảnh vào chỗ lõm của mảnh khác (hiếm: chỉ
  ~3% mảnh có area/hull < 0.8). Có thể cải thiện bằng NFP cho đa giác lõm thật.
- Greedy bottom-left không có tìm kiếm toàn cục (VD simulated annealing trên thứ tự);
  với file khó (>25 mảnh/bộ) thời gian 110 s có thể cắt ngang trước khi xếp xong.
- Chưa xử lý riêng hình tròn ngoài việc xấp xỉ bằng 48-giác ngoại tiếp (an toàn,
  đúng spec; train không có hình tròn).
