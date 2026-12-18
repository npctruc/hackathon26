# Solver v22 (R2 trajectory band + replay-oracle) — 450 K29 fit, 2026-12-18

Không đổi logic solver; vòng này đo trajectory đầy đủ theo hướng R2 mà
ChatGPT + Gemini cùng xếp hạng 1 (Claude/DeepSeek/Copilot đòi đăng nhập,
Grok Cloudflare, Perplexity/Qwen đòi đăng ký/giới hạn guest — không
Login with Google, đóng hết tab), rồi replay mọi chính sách stall trên
trajectory đã ghi (hướng E của ChatGPT). Cập nhật comment cũ trong
`solver/solve.py` vốn ghi 450/950 "dead" — số đo mới bác điều đó.

## Probe R2 (VM 4 nhân, tuần tự, defX1.03, budget 105 s, SAFE 1,03)

| File | K+1 | Kết quả | excess @45/60/75/90 s | Plateau dài nhất trong band 20–50 mm |
|---|---:|---|---|---|
| set_000100 | 17 | **FIT −2,74 mm @88,1 s** | 94,04 / 69,70 / 27,34 / −2,74 | 4,5 s |
| set_000450 | 29 | **FIT −2,74 mm @90,2 s** | — / 94,04 / 57,57 / 3,27 | 3,0 s |
| set_000950 | 23 | excess 3,27 mm @105 s, chưa fit | 167,65 / 94,04 / 27,34 / 9,28 | 14,1 s (@74,6 s, excess 27,34) |
| set_000500 | 11 | không nghiệm hoàn chỉnh 105 s | — | — |

set_000450 K29 fit được tái lập lần hai (89,5 s) và verify độc lập
`verify_external.py` PASS: n=29, min_gap 1,0305 mm. Trước đây 450
defX1.03 bị ghi "không nghiệm hoàn chỉnh"/excess 45,46 mm @100 s
(v16/v18) — trajectory sát biên, tốc độ nhân/tranh CPU quyết định.
set_000950 excess cuối 3,27 mm (trước: 27,34 mm @100 s) cũng sát fit
hơn nhiều so với ghi nhận cũ. Cả hai đều là ứng viên +1 bộ thật cho
band race/speculative worker trên máy >= 8 nhân nếu worker defX1.03
được ngân sách >= ~95 s; chưa claim vào bảng tới khi đo race 8 nhân.

## Replay-oracle chính sách stall (6 trajectory)

Áp band-stall (excess 20–50 mm, cửa sổ 4/6/8/10/12/15 s, chỉ stage
<= 45 s) lên trajectory 100/450/950/500 (defX1.03) + 150/550
(stage 1,04L đã ghi): cửa sổ 8 s của v21 cho **0 false kill** — hai
trajectory fit (100/450) không bị abort, chỉ set_000550 abort 44,3 s
như thiết kế. Các trajectory band vào band 20–50 mm sau 45 s nên
cap 45 s là thứ giữ an toàn: set_000950 plateau 14,1 s trong band ở
74,6 s rồi vẫn giảm xuống 3,27 mm — nới cap `until_s` sẽ cắt nhầm
trajectory kiểu này. Không siết thêm cửa sổ: tiết kiệm thêm tối đa
~4 s ở riêng set_000550, dưới ngưỡng đáng merge của đa AI (>= 8 s/run).

Adaptive kill v18 (65 s sau spawn, excess > 110 mm hoặc không nghiệm
hoàn chỉnh) được số mới xác nhận: excess @65 s của 100/450/950 là
45,46/75,78/94,04 mm (đều sống sót đúng), 500 không nghiệm hoàn
chỉnh (bị kill đúng).

## Bảng số

Chưa đổi: **354 bộ, TB 79,26%, min 74,59% (set_000350)**,
set_000550 80,09%. Min 75% chưa đạt. A/B affinity-8 trên laptop Ken
vẫn chờ device khả dụng. Hạn đăng ký 23:59 20/12/2026: Ken còn form
fanpage + mẫu khai báo AI riêng + ký hồ sơ.
