# IT Hackathon 2026 — Vòng loại: Xếp rập cắt vải (fabric nesting)

Solver cho bài toán lập sơ đồ cắt vải: xếp nhiều **bộ rập hoàn chỉnh** nhất lên tấm vải
6000×1500 mm, mỗi mảnh xoay tự do (không lật), khe dao cắt ≥ 1 mm, tối đa 2 phút/bộ.

## Chạy

```bash
python3 solver/solve.py <input.json> <output.json> [--time-limit 110] [--safe 1.03] [--svg out.svg]
```

- Chỉ cần Python 3 stdlib. **Không cần Shapely** (nếu có Shapely thì dùng cho bước
  kiểm chứng cuối; nếu không có thì dùng fallback thuần Python — kết quả như nhau).
- Không dùng mạng, không hard-code theo tên file/test — bố cục được tính hoàn toàn từ input.
- Output: `{"placements": [...]}` đúng định dạng đề bài (9 chữ số thập phân).

## Kiểm chứng độc lập

```bash
python3 solver/checker.py <input.json> <output.json>
```

Checker cần Shapely (`pip install -r requirements-checker.txt`). Checker tự viết theo đúng spec: khớp phép xoay+dời (sai số 1e-6 mm), nằm trong vải,
khoảng cách mọi cặp mảnh ≥ 1 mm (STRtree), đếm bộ hoàn chỉnh, tính n / WA / tỉ lệ dùng vải.

## Thuật toán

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

## Kết quả trên tập train (đã kiểm chứng 0 lỗi bằng checker)

| file | mảnh/bộ | UB diện tích | n | tỉ lệ dùng vải | thời gian |
|------|---------|--------------|---|----------------|-----------|
| set_000000 | 12 | 35 | **24** | 66.9% | 60.5 s |
| set_000001 | 19 | 28 | **20** | 71.0% | 100.1 s |
| set_000002 | 26 | 32 | **23** | 71.7% | 105.9 s |
| set_000003 | 25 | 20 | **13** | 63.3% | 75.4 s |
| set_000004 | 30 | 17 | **11** | 63.5% | 75.5 s |
| set_000005 | 13 | 26 | **18** | 68.6% | 76.8 s |
| set_000006 | 14 | 20 | **13** | 64.5% | 41.9 s |
| set_000007 | 21 | 18 | **12** | 65.3% | 75.5 s |

Tổng 134 bộ trên 8 file (bản v4: 129 bộ; trộn mảnh mixK nhắm đúng
incumbent+1 bộ cứu thêm 1 bộ ở set_000000, 1, 2, 5, 6). Thời gian đo trên
máy phát triển dùng chung nên cao hơn máy rảnh, vẫn trong giới hạn. Tất cả đều đạt kiểm chứng độc lập (đủ bộ, trong biên, khe nhỏ
nhất thật 1.030–1.035 mm), xong trong giới hạn 110 s/bộ. Output đã kiểm
chứng nằm ở `results/`. Đây là benchmark 8 file train đầu, chưa chạy toàn bộ
1000 file.

Kịch bản khe 2 mm (`--safe 2.03`, thử 4 file): set_000000 giữ 23 bộ,
set_000002 còn 21, set_000005 còn 16, set_000007 còn 11 — khe 2 mm tốn
khoảng 1 bộ/file. Đề thi ghi g = 1 mm nhưng buổi giải thích đề có nhắc
2 mm; đội đã soạn câu hỏi BTC (`docs/cau-hoi-btc.md`) và giữ SAFE = 1.03 mm
theo đề thi cho tới khi có xác nhận chính thức.

Nhận xét: mảnh train gần lồi (44% gần như lồi hoàn toàn, không có hình tròn trong
1000 file train) nên hull là xấp xỉ tốt; mảnh dài/mỏng (dài trung vị 171 mm, ngắn 69 mm)
nên xếp ngang theo chiều dài vải hiệu quả nhất.

## Cấu trúc

```
solver/
  solve.py     solver chính (stdlib only, Shapely optional)
  checker.py   checker độc lập theo spec (cần Shapely)
  to_demo.py   chuyển output PDF-format sang định dạng nạp được của web demo
dataset/train/ 8 file train đầu (set_000000..set_000007) để chạy/kiểm chứng ngay;
               bộ đầy đủ 1000 file: https://github.com/miqua2308/ITHackathon
results/       output JSON đã kiểm chứng cho các file đã chạy
web/index.html giao diện web minh họa (mở trực tiếp, nạp input + placement JSON,
               vẽ sơ đồ SVG, số liệu n/util/WA, bảng benchmark, tải SVG)
docs/khai-bao-ai.md  bản nháp khai báo sử dụng AI theo Điều 10 Thể lệ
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
